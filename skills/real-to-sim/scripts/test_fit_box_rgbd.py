#!/usr/bin/env python3
"""fit_box_rgbd 검사 — 알려진 상자를 광선 추적으로 그린 합성 깊이에서 위치·yaw 를 되찾는가.

  python3 test_fit_box_rgbd.py
"""
import importlib.util
import json
import math
import os
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("fb", os.environ.get("FIT_BOX_IMPL", os.path.join(HERE, "fit_box_rgbd.py")))
fb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fb)
fails = []


def check(name, cond, info=""):
    print(("  PASS  " if cond else "  FAIL  ") + name + ("" if cond else f" — {info}"))
    if not cond:
        fails.append(name)


# ── 합성 장면 ─────────────────────────────────────────────────────────
TABLE_Z = 0.70
DIMS = (0.52, 0.36, 0.215)        # 바깥 L W H
WALL = 0.012
K = (300.0, 300.0, 320.0, 200.0)
HW = (400, 640)


def look_at(eye, target):
    """OpenCV 광학 좌표 카메라 → world (z 앞, y 아래)."""
    z = np.asarray(target, float) - eye
    z /= np.linalg.norm(z)
    x = np.cross(z, [0, 0, 1.0])
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    T = np.eye(4)
    T[:3, :3] = np.stack([x, y, z], axis=1)
    T[:3, 3] = eye
    return T


def box_parts(center_xy, yaw, WALL=WALL):
    """열린 상자 = 바닥 + 벽 4개. (중심 world, 반치수 box frame, R)"""
    L, W, H = DIMS
    c, s = math.cos(yaw), math.sin(yaw)
    R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
    o = np.array([center_xy[0], center_xy[1], TABLE_Z])
    local = [((0, 0, WALL / 2), (L / 2, W / 2, WALL / 2)),
             ((L / 2 - WALL / 2, 0, H / 2), (WALL / 2, W / 2, H / 2)),
             ((-L / 2 + WALL / 2, 0, H / 2), (WALL / 2, W / 2, H / 2)),
             ((0, W / 2 - WALL / 2, H / 2), (L / 2, WALL / 2, H / 2)),
             ((0, -W / 2 + WALL / 2, H / 2), (L / 2, WALL / 2, H / 2))]
    return [(o + R @ np.array(p), np.array(h), R) for p, h in local]


def render(T_wc, parts):
    """광선마다 가장 가까운 교차 → (z-depth, 상자 마스크, 탁자 마스크)."""
    fx, fy, cx, cy = K
    v, u = np.mgrid[0:HW[0], 0:HW[1]]
    d_cam = np.stack([(u + 0.0 - cx) / fx, (v + 0.0 - cy) / fy, np.ones(HW)], -1).reshape(-1, 3)
    d_w = d_cam @ T_wc[:3, :3].T
    eye = T_wc[:3, 3]
    t_best = np.full(len(d_w), np.inf)
    hit_box = np.zeros(len(d_w), bool)
    with np.errstate(divide="ignore", invalid="ignore"):
        t_tab = (TABLE_Z - eye[2]) / d_w[:, 2]
    t_tab[t_tab <= 0] = np.inf
    t_best = np.minimum(t_best, t_tab)
    for c, h, R in parts:                         # slab 방법 (box frame)
        o = (eye - c) @ R
        dl = d_w @ R
        with np.errstate(divide="ignore", invalid="ignore"):
            t1, t2 = (-h - o) / dl, (h - o) / dl
        tmin = np.nanmax(np.minimum(t1, t2), axis=1)
        tmax = np.nanmin(np.maximum(t1, t2), axis=1)
        ok = (tmax >= tmin) & (tmax > 0)
        t = np.where(ok, np.maximum(tmin, 0), np.inf)
        closer = t < t_best
        hit_box |= closer
        t_best = np.where(closer, t, t_best)
        hit_box &= ~((t_tab <= t_best) & ~closer & False)
    box_mask = hit_box & np.isfinite(t_best)
    # 탁자가 더 가까우면 상자 아님
    box_mask &= ~(t_tab <= t_best - 1e-9)
    depth = (t_best * d_cam[:, 2]).reshape(HW)   # 방향의 z 성분 = 1 이므로 t 가 곧 z
    depth[~np.isfinite(depth)] = 0
    table_mask = (np.isfinite(t_tab) & (np.abs(t_tab - t_best) < 1e-9) & ~box_mask).reshape(HW)
    return depth, box_mask.reshape(HW), table_mask


def scene(center=(0.62, -0.10), yaw=math.radians(23), eye=(0.0, 0.0, 1.45), noise=0.002, drop=0.2, seed=1,
          wall=WALL, target=(0.6, -0.05, TABLE_Z)):
    T = look_at(np.array(eye), target)
    depth, m, tm = render(T, box_parts(center, yaw, wall))
    rng = np.random.default_rng(seed)
    depth = depth + rng.normal(0, noise, depth.shape) * (depth > 0)
    m = m & (rng.random(m.shape) > drop)
    return depth, m, tm, T


def yaw_err(a, b):
    d = (a - b + math.pi / 2) % math.pi - math.pi / 2
    return abs(math.degrees(d))


TRUE_C, TRUE_YAW = np.array([0.62, -0.10]), math.radians(23)
depth, m, tm, T = scene()
check("합성 장면에 상자 픽셀이 충분", m.sum() > 2000, int(m.sum()))
P = fb.to_world(T, fb.backproject(depth, K, m))
plane = (np.array([0, 0, 1.0]), -TABLE_Z)
r = fb.fit_box(P, DIMS, plane, T[:3, 3], wall=WALL)
c = np.array(r["center_bottom_world"][:2])
check("열린 상자 중심 오차 < 5 mm", np.linalg.norm(c - TRUE_C) < 0.005, (c, np.linalg.norm(c - TRUE_C)))
check("yaw 오차 < 1°", yaw_err(r["yaw_rad"], TRUE_YAW) < 1.0, r["yaw_deg"])
check("두 방향 변이 관측됨 — 경고 없음", not r["warnings"], r["warnings"])
check("잔차 중앙값 < 3 mm", r["residual_m"]["median"] < 0.003, r["residual_m"])

# 평면을 plane_mask RANSAC 으로 구해도 같은가
Pp = fb.to_world(T, fb.backproject(depth, K, tm))
n, d, inl = fb.fit_plane_ransac(Pp)
r2 = fb.fit_box(P, DIMS, (n, d), T[:3, 3], wall=WALL)
c2 = np.array(r2["center_bottom_world"][:2])
check("RANSAC 평면으로도 중심 < 5 mm", np.linalg.norm(c2 - TRUE_C) < 0.005, np.linalg.norm(c2 - TRUE_C))
check("RANSAC 평면 높이 ≈ 탁자 (2 mm)", abs(-d * n[2] - TABLE_Z) < 0.002 or abs(d * n[2] - TABLE_Z) < 0.002, (n, d))

# 큰 yaw (minAreaRect 가 90° 헷갈리는 쪽) 도 되찾는가
for yaw_deg in (-70, 85):
    dd, mm, _, TT = scene(yaw=math.radians(yaw_deg), seed=3)
    rr = fb.fit_box(fb.to_world(TT, fb.backproject(dd, K, mm)), DIMS, plane, TT[:3, 3], wall=WALL)
    check(f"yaw {yaw_deg}° 되찾음 (< 1°)", yaw_err(rr["yaw_rad"], math.radians(yaw_deg)) < 1.0, rr["yaw_deg"])

# 잘못된 프레임: 깊이 센서와 색 카메라 사이 2.5 cm 를 빠뜨리면 그만큼 치우친다 — 프레임 인자가 결과를 좌우한다
T_wrong = T.copy()
T_wrong[:3, 3] += T[:3, :3] @ np.array([0.025, 0, 0])
rw = fb.fit_box(fb.to_world(T_wrong, fb.backproject(depth, K, m)), DIMS, plane, T_wrong[:3, 3], wall=WALL)
err_w = np.linalg.norm(np.array(rw["center_bottom_world"][:2]) - TRUE_C)
check("카메라 자세 2.5 cm 틀리면 중심이 ≥ 2 cm 치우친다 (잔차로는 안 드러날 수 있다)", err_w > 0.02, err_w)

# 한쪽만 보일 때: 경고가 나와야 한다
half = m.copy()
cols = np.nonzero(m.any(0))[0]
half[:, : (cols.min() + cols.max()) // 2 + 40] = False
rows = np.nonzero(half.any(1))[0]
half[: (rows.min() + rows.max()) // 2, :] = False
rh = fb.fit_box(fb.to_world(T, fb.backproject(depth, K, half)), DIMS, plane, T[:3, 3], wall=WALL)
err_h = np.linalg.norm(np.array(rh["center_bottom_world"][:2]) - TRUE_C)
# 처음 판은 경고 없이 24 cm 틀렸다 — 모서리 하나는 어느 팔이 긴 변인지 못 가른다. 맞히거나, 못 맞히면 반드시 경고
check("모서리만 보이면: 1 cm 안이거나 모호함/변 부족 경고", err_h < 0.01 or any(("모호" in w) or ("직교" in w) for w in rh["warnings"]),
      (err_h, rh["warnings"]))

# ── 2026-12-11 실데이터 불합격 재현: 벽을 안쪽 면으로만 볼 때 ─────────────────────────────
# 실기 머리 카메라는 상자 위에서 내려다봐 옆벽(-W)을 안쪽 면으로만 보고, 몸 쪽 벽(+W)은 탁자에 가렸다.
# 처음 판은 벽 띠 잔차(벽 두께 안 어디든 0)라 바깥 면을 안쪽 면 자리에 놓아 벽 두께만큼 끌려갔고 경고도 없었다.
THICK = 0.0225
C2, Y2 = np.array([0.62, -0.10]), math.radians(3)
d2, m2, _, T2 = scene(center=C2, yaw=Y2, eye=(0.30, -0.06, 1.35), wall=THICK, seed=5, target=(0.66, -0.10, TABLE_Z))
P2 = fb.to_world(T2, fb.backproject(d2, K, m2))
cy_, sy_ = math.cos(Y2), math.sin(Y2)
yb = -(P2[:, 0] - C2[0]) * sy_ + (P2[:, 1] - C2[1]) * cy_       # 상자 좌표 y
P2 = P2[yb < DIMS[1] / 2 - THICK - 0.01]                          # +W 벽(안·위) 가림
P2 = P2[P2[:, 2] - TABLE_Z < DIMS[2] - 0.012]                      # 얇은 테두리 윗면은 깊이가 거의 안 잡힌다
r5 = fb.fit_box(P2, DIMS, plane, T2[:3, 3], wall=THICK)
e5 = np.linalg.norm(np.array(r5["center_bottom_world"][:2]) - C2)
check("안쪽 면만 보이는 벽 — 중심 < 6 mm", e5 < 0.006, (e5, r5["center_bottom_world"], r5.get("faces_observed")))
check("안쪽 면만 보이는 벽 — yaw < 1°", yaw_err(r5["yaw_rad"], Y2) < 1.0, r5["yaw_deg"])
check("안쪽 면 한 장뿐인 축은 '벽 두께 가정' 경고", any("벽 두께" in w for w in r5["warnings"]), r5["warnings"])
# wall 을 1 cm 틀리게 주면 그 축만 ~1 cm 움직인다 — 경고가 말한 그대로
r6 = fb.fit_box(P2, DIMS, plane, T2[:3, 3], wall=THICK - 0.01)
dv = np.array(r6["center_bottom_world"][:2]) - np.array(r5["center_bottom_world"][:2])
ew = np.array([-sy_, cy_])
check("wall 1 cm 오차 → W 축으로 0.6–1.4 cm, L 축으로 < 4 mm", 0.006 < abs(dv @ ew) < 0.014 and abs(dv @ np.array([cy_, sy_])) < 0.004,
      (dv @ ew, dv @ np.array([cy_, sy_])))

# 바로 위에서 보면 네 벽 모두 안쪽 면 — 한 축의 두 안쪽 면이 보이면 중심은 wall 값에 기대지 않는다
d7, m7, _, T7 = scene(center=C2, yaw=Y2, eye=(0.63, -0.09, 1.40), wall=THICK, seed=7, target=(0.62, -0.10, TABLE_Z))
P7 = fb.to_world(T7, fb.backproject(d7, K, m7))
P7 = P7[P7[:, 2] - TABLE_Z < DIMS[2] - 0.012]
r7 = {w: fb.fit_box(P7, DIMS, plane, T7[:3, 3], wall=w) for w in (THICK - 0.01, THICK, THICK + 0.01)}
e7 = [np.linalg.norm(np.array(r["center_bottom_world"][:2]) - C2) for r in r7.values()]
check("위에서 본 상자(안쪽 면 4장) — wall ±1 cm 에도 중심 < 4 mm", max(e7) < 0.004, e7)
check("위에서 본 상자 — 벽 두께 경고 없음", not any("벽 두께" in w for w in r7[THICK]["warnings"]), r7[THICK]["warnings"])

# 여러 시점·yaw 에서 반복 (N=12): 처음 판이 경고 없이 1 cm 넘게 틀리던 조건
ok = 0
for i, (ex, ey, yd) in enumerate([(x, y, yd) for x in (0.25, 0.32) for y in (-0.10, -0.02) for yd in (-4, 3, 8)][:12]):
    dd, mm, _, TT = scene(center=C2, yaw=math.radians(yd), eye=(ex, ey, 1.35), wall=THICK, seed=20 + i,
                          target=(0.66, -0.10, TABLE_Z))
    PP = fb.to_world(TT, fb.backproject(dd, K, mm))
    PP = PP[PP[:, 2] - TABLE_Z < DIMS[2] - 0.012]
    rr = fb.fit_box(PP, DIMS, plane, TT[:3, 3], wall=THICK)
    ok += np.linalg.norm(np.array(rr["center_bottom_world"][:2]) - C2) < 0.006 and yaw_err(rr["yaw_rad"], math.radians(yd)) < 1.0
check("테두리 윗면 없는 시점 12개 중 12개가 중심 < 6 mm · yaw < 1°", ok == 12, ok)

# 광선 길이 depth 변환
fx, fy, cx, cy = K
v, u = np.nonzero(m)
rng_d = depth.copy()
rng_d[v, u] = depth[v, u] * np.sqrt(1 + ((u - cx) / fx) ** 2 + ((v - cy) / fy) ** 2)
Pr = fb.backproject(rng_d, K, m, depth_is_range=True)
check("depth_is_range 변환이 z-depth 와 같은 점을 준다", np.allclose(Pr, fb.backproject(depth, K, m), atol=1e-9))

# CLI: T_world_cam 없으면 멈춘다 / 있으면 JSON
with tempfile.TemporaryDirectory() as t:
    np.save(os.path.join(t, "d.npy"), depth)
    np.save(os.path.join(t, "m.npy"), m)
    np.save(os.path.join(t, "p.npy"), tm)
    cfg = {"depth": "d.npy", "mask": "m.npy", "K": list(K), "dims": list(DIMS), "wall": WALL, "plane_mask": "p.npy"}
    json.dump(cfg, open(os.path.join(t, "c.json"), "w"))
    p = subprocess.run([sys.executable, os.path.join(HERE, "fit_box_rgbd.py"), os.path.join(t, "c.json")],
                       capture_output=True, text=True)
    check("CLI: T_world_cam 이 없으면 실패하고 이유를 말한다", p.returncode != 0 and "T_world_cam" in (p.stderr + p.stdout),
          p.stderr[-200:])
    cfg["T_world_cam"] = T.tolist()
    json.dump(cfg, open(os.path.join(t, "c.json"), "w"))
    p = subprocess.run([sys.executable, os.path.join(HERE, "fit_box_rgbd.py"), os.path.join(t, "c.json"),
                        "--out", os.path.join(t, "o.json")], capture_output=True, text=True)
    ok = p.returncode == 0 and os.path.exists(os.path.join(t, "o.json"))
    cc = np.array(json.load(open(os.path.join(t, "o.json")))["center_bottom_world"][:2]) if ok else None
    check("CLI: 결과 JSON 과 중심 < 5 mm", ok and np.linalg.norm(cc - TRUE_C) < 0.005, p.stderr[-300:])

print()
print("실패 0건 — 전부 통과" if not fails else f"실패 {len(fails)}건: {fails}")
sys.exit(1 if fails else 0)
