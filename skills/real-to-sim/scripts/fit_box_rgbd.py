#!/usr/bin/env python3
"""치수를 아는 상자(열린 운반상자·닫힌 상자)의 위치·yaw 를 RGB-D 한 장에서 맞춘다.

  python3 fit_box_rgbd.py config.json [--out result.json]

config.json (단위 m·rad, 경로는 config 기준 상대경로 허용):
  depth        HxW .npy — z-depth(광축 거리). 단위는 depth_scale 로 m 로 바꾼다 (예: mm 면 0.001)
  depth_scale  기본 1.0
  depth_is_range  true 면 값이 광선 길이(유클리드) — z 로 바꾼다
  mask         HxW .npy (bool) — 상자 픽셀. **depth 와 같은 픽셀 격자**여야 한다 (색 영상 마스크면 정렬된 depth 를 쓴다)
  K            [fx, fy, cx, cy] — depth 격자의 내부 파라미터
  T_world_cam  4x4 — 카메라(OpenCV 광학 좌표: x 오른쪽, y 아래, z 앞) 점을 world 로 옮기는 변환. **필수, 기본값 없음**
  dims         [L, W, H] 바깥 치수 (L 이 긴 변)
  wall         벽 두께 (열린 상자). 닫힌 상자는 생략 → 윗면 점은 '안쪽'으로만 쓴다.
               **보이는 벽 높이(윗면 아래 1–10 cm)에서의 두께**를 실측해 넣는다 — 벽이 기울어 아래로 두꺼워지면 그 높이 값.
               안쪽 면 한 장만 보이는 축은 이 값이 틀린 만큼 중심이 틀린다 (경고가 나온다)
  plane        {"n": [..], "d": ..}  world 지지면 n·p + d = 0 (n 은 위쪽). 없으면 plane_mask 로 RANSAC
  plane_mask   HxW .npy (bool) — 지지면 픽셀 (plane 이 없을 때)
  init_yaw     선택 — 시작 yaw(rad). 없으면 minAreaRect 로 시작하고 90° 돌린 것도 함께 시도

출력 JSON: 상자 바닥 중심(world), yaw(지지면 위, 아래 e1 기준), 4x4 자세, 잔차(m), 관측된 변, 벽마다 보인 면(바깥/안쪽), 경고.
벽 점은 카메라 위치로 '보이는 면'(카메라가 벽 바깥이면 바깥 면, 안쪽이면 안쪽 면)을 정해 그 면까지 거리로 맞춘다.
이 스크립트는 카메라 자세가 맞다는 전제에서만 맞다 — 같은 방법을 **치수·위치를 아는 다른 물체**에 먼저 돌려 오차를 기록한다.
"""
import argparse
import json
import math
import os
import sys

import numpy as np

try:
    import cv2
except ImportError:                      # minAreaRect 대신 PCA 로 시작
    cv2 = None
from scipy.optimize import least_squares


# ── 기하 ────────────────────────────────────────────────────────────
def backproject(depth, K, mask, depth_is_range=False):
    """mask 픽셀의 depth → 카메라 좌표 (N,3). 0·NaN·음수는 버린다."""
    fx, fy, cx, cy = K
    v, u = np.nonzero(mask)
    z = depth[v, u].astype(float)
    ok = np.isfinite(z) & (z > 0)
    u, v, z = u[ok] + 0.0, v[ok] + 0.0, z[ok]
    x_n, y_n = (u - cx) / fx, (v - cy) / fy
    if depth_is_range:                   # 광선 길이 → z
        z = z / np.sqrt(1.0 + x_n ** 2 + y_n ** 2)
    return np.stack([x_n * z, y_n * z, z], axis=1)


def to_world(T, P):
    T = np.asarray(T, float)
    return P @ T[:3, :3].T + T[:3, 3]


def fit_plane_ransac(P, iters=300, tol=0.004, seed=0):
    """점 (N,3) → (n, d), n·p + d = 0. 가장 많은 inlier 의 평면을 SVD 로 다시 맞춘다."""
    rng = np.random.default_rng(seed)
    best = None
    for _ in range(iters):
        a, b, c = P[rng.choice(len(P), 3, replace=False)]
        n = np.cross(b - a, c - a)
        if np.linalg.norm(n) < 1e-9:
            continue
        n /= np.linalg.norm(n)
        inl = np.abs((P - a) @ n) < tol
        if best is None or inl.sum() > best.sum():
            best = inl
    Q = P[best]
    c = Q.mean(0)
    n = np.linalg.svd(Q - c, full_matrices=False)[2][-1]
    return n, -float(n @ c), int(best.sum())


def plane_frame(n, d, up_hint):
    """지지면 위 2D 좌표계 (원점 o, 축 e1·e2, 법선 n). n 은 up_hint(카메라 쪽) 를 향하게."""
    n = np.asarray(n, float) / np.linalg.norm(n)
    if n @ up_hint < 0:
        n, d = -n, -d
    o = -d * n
    ref = np.array([1.0, 0, 0]) if abs(n[0]) < 0.9 else np.array([0, 1.0, 0])
    e1 = ref - (ref @ n) * n
    e1 /= np.linalg.norm(e1)
    return o, e1, np.cross(n, e1), n, d


def _rect_sd(params, pts2, L, W):
    """바깥 사각형까지의 부호 거리 (안쪽 음수)."""
    x, y = _box_xy(params, pts2)
    dx, dy = np.abs(x) - L / 2, np.abs(y) - W / 2
    return np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0)


def _rect_residual(params, pts2, L, W, band):
    """점이 바깥 사각형 테두리에서 band 두께 안에 있으면 0, 밖이면 거리."""
    cx, cy, th = params
    c, s = math.cos(th), math.sin(th)
    q = pts2 - (cx, cy)
    x = q[:, 0] * c + q[:, 1] * s
    y = -q[:, 0] * s + q[:, 1] * c
    hx, hy = L / 2, W / 2
    # 바깥 사각형까지의 부호 거리 (안쪽 음수)
    dx, dy = np.abs(x) - hx, np.abs(y) - hy
    outside = np.hypot(np.maximum(dx, 0), np.maximum(dy, 0))
    inside = np.minimum(np.maximum(dx, dy), 0)          # ≤ 0
    sd = outside + inside
    # 허용 구간 [-band, 0]
    return np.where(sd > 0, sd, np.where(sd < -band, -band - sd, 0.0))


# 벽 면 판정 (2026-12-11 실데이터 불합격 후 추가).
# 벽 띠 잔차만 쓰면 점이 두께 안 어디에 있어도 0 이라, 안쪽 면만 보이는 벽은 바깥 면이 안쪽 면 자리로 끌려간다.
# 수직 면은 카메라가 그 면의 바깥 방향에 있을 때만 보인다 → 카메라 위치로 '보이는 면' 을 정해 그 면까지 거리를 잔차로 준다.
RIM_TOL = 0.012      # 윗면에서 이만큼 안쪽(아래)까지는 테두리 윗면으로 본다 — 두께 전체에 퍼져 있으니 띠 잔차


def _box_xy(params, pts2):
    cx, cy, th = params
    c, s = math.cos(th), math.sin(th)
    q = pts2 - (cx, cy)
    return q[:, 0] * c + q[:, 1] * s, -q[:, 0] * s + q[:, 1] * c


def _face_labels(params, pts2, hts, L, W, H, wall, cam2):
    """점마다 (벽, 면): 벽 0..3 = +L -L +W -W, 면 1=바깥 · -1=안쪽 · 0=테두리 윗면/판정 불가. 그리고 면 좌표."""
    x, y = _box_xy(params, pts2)
    kx, ky = _box_xy(params, cam2[None, :])
    kx, ky = float(kx[0]), float(ky[0])
    on_l = (L / 2 - np.abs(x)) <= (W / 2 - np.abs(y))
    sgn = np.where(on_l, np.sign(x), np.sign(y))
    sgn[sgn == 0] = 1
    half = np.where(on_l, L / 2, W / 2)
    cam_n = np.where(on_l, kx, ky) * sgn                  # 카메라의 그 벽 바깥 방향 좌표
    t = wall or 0.0
    face = np.where(cam_n > half, 1, np.where((cam_n < half - t) & (t > 0), -1, 0))
    face = np.where(hts > H - RIM_TOL, 0, face)
    if not wall:                                         # 닫힌 상자: 옆면은 바깥 면뿐
        face = np.where((hts <= H - RIM_TOL) & (cam_n > half), 1, np.where(hts > H - RIM_TOL, 0, face))
    wall_id = np.where(on_l, np.where(sgn > 0, 0, 1), np.where(sgn > 0, 2, 3))
    return wall_id, face, x, y, sgn, half


def _box_residual(params, pts2, hts, L, W, H, wall, cam2, band, min_pts=30):
    wall_id, face, x, y, sgn, half = _face_labels(params, pts2, hts, L, W, H, wall, cam2)
    on_l = wall_id < 2
    # 바깥 면이 보이는 축에서는 안쪽 면을 '바깥 사각형을 넘지 않는다' 는 한쪽 제약으로만 쓴다.
    # 면 잔차·띠 잔차 모두 wall 값에 기대므로, wall 이 틀리면 바깥 면이 정한 위치를 안쪽 면이 끌어당긴다 (테스트로 확인: 0.8 cm).
    weak = np.zeros(len(face), bool)
    for ax_mask in (on_l, ~on_l):
        if ((face > 0) & ax_mask).sum() >= min_pts:
            weak |= ax_mask & (face < 0)
    target = sgn * np.where(face > 0, half, half - (wall or 0.0))
    normal = np.where(on_l, x, y) - target
    tang = np.where(on_l, np.maximum(np.abs(y) - W / 2, 0), np.maximum(np.abs(x) - L / 2, 0))
    r_face = np.hypot(normal, tang)
    r_band = _rect_residual(params, pts2, L, W, band)
    r_out = np.maximum(_rect_sd(params, pts2, L, W), 0)
    return np.where(weak, r_out, np.where(face != 0, r_face, r_band))


def _edge_support(params, pts2, L, W, band, min_pts):
    cx, cy, th = params
    c, s = math.cos(th), math.sin(th)
    q = pts2 - (cx, cy)
    x = q[:, 0] * c + q[:, 1] * s
    y = -q[:, 0] * s + q[:, 1] * c
    tol = band + 0.01
    near = {"+L": (np.abs(x - L / 2) < tol) & (np.abs(y) < W / 2),
            "-L": (np.abs(x + L / 2) < tol) & (np.abs(y) < W / 2),
            "+W": (np.abs(y - W / 2) < tol) & (np.abs(x) < L / 2),
            "-W": (np.abs(y + W / 2) < tol) & (np.abs(x) < L / 2)}
    return {k: int(v.sum()) for k, v in near.items()}, [k for k, v in near.items() if v.sum() >= min_pts]


def _init(pts2, L, W):
    if cv2 is not None:
        (cx, cy), (w, h), ang = cv2.minAreaRect(pts2.astype(np.float32))
        th = math.radians(ang) if w >= h else math.radians(ang + 90)
        return [cx, cy, th]
    c = pts2.mean(0)
    ev = np.linalg.eigh(np.cov((pts2 - c).T))[1][:, -1]
    return [c[0], c[1], math.atan2(ev[1], ev[0])]


def fit_box(P_world, dims, plane, cam_pos, wall=None, init_yaw=None, min_edge_pts=30):
    """world 점(상자 마스크) → 결과 dict."""
    L, W, H = dims
    n0 = np.asarray(plane[0], float)
    o, e1, e2, n, d = plane_frame(n0, plane[1], cam_pos + plane[1] * n0)   # 지지면 → 카메라 방향
    h = (P_world - o) @ n                                  # 지지면 위 높이
    warn = []
    # 열린 상자: 바닥 안쪽(낮은 점)은 테두리 맞춤을 흐린다 — 위쪽 절반만. 닫힌 상자: 윗면 + 옆면 위쪽
    keep = (h > 0.5 * H) & (h < H + 0.02)
    if keep.sum() < 50:
        warn.append(f"상자 높이 대역의 점이 {int(keep.sum())}개 — 마스크·평면·T_world_cam 을 확인")
        keep = h > 0.01
    pts2 = np.stack([(P_world[keep] - o) @ e1, (P_world[keep] - o) @ e2], axis=1)
    hts = h[keep]
    cam2 = np.array([(cam_pos - o) @ e1, (cam_pos - o) @ e2])
    band = wall if wall else min(L, W) / 2                # 닫힌 상자: 사각형 안이면 0
    # 여러 시작점: yaw 4방향 × 사각형을 점 무리의 네 극단(최소/최대 x·y)에 붙인 중심.
    # 모서리 하나만 보이면 minAreaRect 중심이 상자 중심과 멀어 엉뚱한 모서리에 붙는다 (테스트로 확인).
    th0 = init_yaw if init_yaw is not None else _init(pts2, L, W)[2]
    yaws = [th0] if init_yaw is not None else [th0 + k * math.pi / 2 for k in range(4)]
    sols = []
    for th in yaws:
        c, s_ = math.cos(th), math.sin(th)
        R = np.array([[c, -s_], [s_, c]])
        q = pts2 @ R                                       # 상자 축 좌표
        for ax_ in (-1, 1):
            for ay_ in (-1, 1):
                lx = q[:, 0].min() + L / 2 if ax_ < 0 else q[:, 0].max() - L / 2
                ly = q[:, 1].min() + W / 2 if ay_ < 0 else q[:, 1].max() - W / 2
                c0 = R @ np.array([lx, ly])
                r = least_squares(_rect_residual, [c0[0], c0[1], th], args=(pts2, L, W, band),
                                  loss="soft_l1", f_scale=0.005)
                # 띠 잔차로 자리를 잡은 뒤, 보이는 면까지 거리로 다시 맞춘다 (면 판정이 자세에 따라 바뀌므로 2단계)
                r = least_squares(_box_residual, r.x, args=(pts2, hts, L, W, H, wall, cam2, band),
                                  loss="soft_l1", f_scale=0.005)
                sols.append(r)
    sols.sort(key=lambda r: r.cost)
    best = sols[0]
    # 거의 같은 비용인데 중심이 다른 해가 있으면 모호하다
    for r in sols[1:]:
        if r.cost <= best.cost * 1.15 + 1e-9 and np.hypot(*(r.x[:2] - best.x[:2])) > 0.02:
            warn.append(f"모호함: 중심이 {np.hypot(*(r.x[:2] - best.x[:2])) * 100:.1f} cm 다른 해가 거의 같은 잔차로 맞는다 "
                        "— 다른 시점 사진을 더하거나 init_yaw 를 준다")
            break
    cx, cy, th = best.x
    th = (th + math.pi / 2) % math.pi - math.pi / 2       # 180° 대칭 — (-90°, 90°] 로
    res = np.abs(_box_residual([cx, cy, th], pts2, hts, L, W, H, wall, cam2, band))
    counts, seen = _edge_support([cx, cy, th], pts2, L, W, band, min_edge_pts)
    if not ({"+L", "-L"} & set(seen) and {"+W", "-W"} & set(seen)):
        warn.append(f"직교하는 두 변이 다 보이지 않음 (관측: {seen or '없음'}) — 한 방향 위치가 정해지지 않는다")
    wid, face, *_ = _face_labels([cx, cy, th], pts2, hts, L, W, H, wall, cam2)
    names = ["+L", "-L", "+W", "-W"]
    faces = {nm: {"outer": int(((wid == i) & (face > 0)).sum()), "inner": int(((wid == i) & (face < 0)).sum()),
                  "rim_or_undecided": int(((wid == i) & (face == 0)).sum())} for i, nm in enumerate(names)}
    if wall:
        for axis, pair in (("L(긴 변)", ("+L", "-L")), ("W(짧은 변)", ("+W", "-W"))):
            outer = [k for k in pair if faces[k]["outer"] >= min_edge_pts]
            inner = [k for k in pair if faces[k]["inner"] >= min_edge_pts]
            if not outer and len(inner) == 1:
                warn.append(f"{axis} 방향 위치가 벽 두께 가정(wall={wall} m)에 기댄다 — 이 축은 {inner[0]} 벽의 안쪽 면만 보인다. "
                            "wall 이 1 cm 틀리면 중심도 그 축으로 1 cm 틀린다 → 벽 두께를 실측하거나 바깥 면이 보이는 시점을 더한다")
    if not wall:
        warn.append("닫힌 상자 모드: 윗면 점은 '안쪽' 제약뿐 — 옆면이 보이는 변만 위치를 정한다")
    center = o + cx * e1 + cy * e2
    ax = math.cos(th) * e1 + math.sin(th) * e2
    T = np.eye(4)
    T[:3, 0], T[:3, 1], T[:3, 2], T[:3, 3] = ax, np.cross(n, ax), n, center
    return {
        "center_bottom_world": center.round(5).tolist(),
        "yaw_rad": round(th, 5), "yaw_deg": round(math.degrees(th), 3),
        "yaw_reference": "지지면 위 e1 (world x 를 면에 투영) 기준, 법선 둘레 반시계. 상자 x = 긴 변 L. 180° 대칭",
        "T_world_box": T.round(6).tolist(),
        "plane": {"n": n.round(6).tolist(), "d": round(float(d), 6)},
        "residual_m": {"median": round(float(np.median(res)), 5), "p90": round(float(np.percentile(res, 90)), 5)},
        "n_points": int(len(pts2)), "edge_points": counts, "edges_observed": seen, "faces_observed": faces,
        "warnings": warn,
    }


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("config")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    base = os.path.dirname(os.path.abspath(a.config))
    cfg = json.load(open(a.config, encoding="utf-8"))
    for k in ("depth", "mask", "K", "T_world_cam", "dims"):
        if k not in cfg:
            sys.exit(f"config 에 '{k}' 가 없다 (T_world_cam 은 기본값이 없다 — 어느 센서의 자세인지 직접 정한다)")
    ld = lambda p: np.load(p if os.path.isabs(p) else os.path.join(base, p))
    depth = ld(cfg["depth"]) * float(cfg.get("depth_scale", 1.0))
    T = np.asarray(cfg["T_world_cam"], float)
    P = to_world(T, backproject(depth, cfg["K"], ld(cfg["mask"]).astype(bool), cfg.get("depth_is_range", False)))
    if "plane" in cfg:
        plane = (np.asarray(cfg["plane"]["n"], float), float(cfg["plane"]["d"]))
    elif "plane_mask" in cfg:
        Pp = to_world(T, backproject(depth, cfg["K"], ld(cfg["plane_mask"]).astype(bool), cfg.get("depth_is_range", False)))
        n, d, _ = fit_plane_ransac(Pp)
        plane = (n, d)
    else:
        sys.exit("plane 또는 plane_mask 가 필요하다")
    out = fit_box(P, cfg["dims"], plane, T[:3, 3], cfg.get("wall"), cfg.get("init_yaw"))
    txt = json.dumps(out, ensure_ascii=False, indent=2)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(txt + "\n")
    print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
