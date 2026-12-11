#!/usr/bin/env python3
"""extrude_profile 검사 — 볼록 분할·부피·활 처짐·MJCF 컴파일·낙하 정착.

  python3 test_extrude_profile.py      (mujoco 가 있으면 컴파일·낙하까지, 없으면 그 둘만 건너뜀)
"""
import importlib.util
import math
import os
import sys
import tempfile
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec_ = importlib.util.spec_from_file_location("ep", os.path.join(HERE, "extrude_profile.py"))
ep = importlib.util.module_from_spec(spec_)
spec_.loader.exec_module(ep)
fails = []


def check(name, cond, info=""):
    print(("  PASS  " if cond else "  FAIL  ") + name + ("" if cond else f" — {info}"))
    if not cond:
        fails.append(name)


# 리브 + 턱이 있는 T 자 단면 (오목) — 폭 4.6 cm 윗판, 리브 1.0 cm × 2.2 cm 아래로
T = [(-0.023, 0.022), (0.023, 0.022), (0.023, 0.030), (-0.023, 0.030)]
T_SHAPE = [(-0.005, 0.0), (0.005, 0.0), (0.005, 0.022), (0.023, 0.022), (0.023, 0.030),
           (-0.023, 0.030), (-0.023, 0.022), (-0.005, 0.022)]
A_T = 0.046 * 0.008 + 0.010 * 0.022

parts = ep.convex_parts(T_SHAPE)
check("T 단면은 볼록이 아니다", not ep.is_convex(ep.ccw(T_SHAPE)))
check("볼록 조각마다 볼록", all(ep.is_convex(p) for p in parts), parts)
check("볼록 조각 넓이 합 = 원래 넓이", abs(sum(ep.area(p) for p in parts) - A_T) < 1e-12, sum(ep.area(p) for p in parts))
check("T 는 3 조각 이하로 합쳐진다 (삼각형 6개 그대로가 아님)", len(parts) <= 3, len(parts))
U = [(-0.02, 0), (0.02, 0), (0.02, 0.02), (0.015, 0.02), (0.015, 0.005), (-0.015, 0.005), (-0.015, 0.02), (-0.02, 0.02)]
pu = ep.convex_parts(U)
check("U 채널도 볼록 조각·넓이 보존", all(ep.is_convex(p) for p in pu) and abs(sum(ep.area(p) for p in pu) - ep.area(U)) < 1e-12)

L, S = 0.505, 0.03
base = {"name": "bar", "length": L, "bow": "y", "segments": 16, "mass": 0.150, "profile": T_SHAPE}

# 직선: 부피가 정확히 넓이 × 길이
pcs, vol, _ = ep.build(dict(base, sagitta=0.0))
check("직선 압출 부피 = 넓이 × 길이 (1e-9)", abs(vol - A_T * L) < 1e-9, (vol, A_T * L))

# 활: Pappus — 단면 도심이 중심선에서 벗어난 만큼 부피가 바뀐다. y 대칭 단면이면 넓이 × 호 길이
pcs, vol, _ = ep.build(dict(base, sagitta=S))
R = (L * L / 4 + S * S) / (2 * S)
arc = 2 * R * math.asin(L / (2 * R))
check("활 압출 부피 ≈ 넓이 × 호 길이 (0.5 %)", abs(vol / (A_T * arc) - 1) < 0.005, vol / (A_T * arc))
c_mid = ep.place(L / 2, 0, 0, L, S, "y")
c_end = ep.place(0, 0, 0, L, S, "y")
check("가운데 처짐 = sagitta", abs(c_mid[1] - S) < 1e-12, c_mid)
check("양 끝은 현 위 (y = 0, x = ±L/2)", abs(c_end[1]) < 1e-12 and abs(c_end[0] + L / 2) < 1e-12, c_end)
cz = ep.place(L / 2, 0, 0, L, -S, "z")
check("bow=z, 음수 sagitta 는 아래로 휜다", abs(cz[2] + S) < 1e-12, cz)

# 조각마다 닫힌 볼록 메시 (모든 변이 정확히 두 면에 공유)
def watertight(F):
    e = Counter()
    for a, b, c in F:
        for u, v in ((a, b), (b, c), (c, a)):
            e[tuple(sorted((u, v)))] += 1
    return all(n == 2 for n in e.values())
check("충돌 조각 전부 닫힌 메시", all(watertight(p["F"]) for p in pcs))
check("조각 수 = 볼록 단면 수 × 길이 조각 수", len(pcs) == len(parts) * 16, len(pcs))

# 부분 길이에만 있는 블록 (x 범위) + 겹침 경고
spec_b = dict(base, sagitta=S, profile=None, parts=[
    {"name": "rib", "poly": [(-0.005, 0), (0.005, 0), (0.005, 0.022), (-0.005, 0.022)]},
    {"name": "top", "poly": T},
    {"name": "block", "poly": [(-0.012, 0.030), (0.012, 0.030), (0.012, 0.047), (-0.012, 0.047)], "x": [0.231, 0.267]}])
spec_b.pop("profile")
with tempfile.TemporaryDirectory() as t:
    rep, pcs_b = ep.make(spec_b, t)
    check("겹치지 않는 부품이면 경고 없음", not rep["warnings"], rep["warnings"])
    check("블록은 그 x 범위에만 (조각 수 = 16 + 16 + 블록 칸)", len(pcs_b) > 32 and len(pcs_b) <= 32 + 3, len(pcs_b))
    bad = dict(spec_b, parts=spec_b["parts"] + [{"name": "dup", "poly": [(-0.01, 0.025), (0.01, 0.025), (0.01, 0.028), (-0.01, 0.028)]}])
    rep_bad, _ = ep.make(bad, os.path.join(t, "bad"))
    check("단면이 겹치면 경고", any("겹친다" in w for w in rep_bad["warnings"]), rep_bad["warnings"])
    mm = dict(spec_b, parts=[dict(p, poly=[(y * 1000, z * 1000) for y, z in p["poly"]]) for p in spec_b["parts"]])
    rep_mm, _ = ep.make(mm, os.path.join(t, "mm"))
    check("mm 로 넣으면 밀도 경고", any("밀도" in w for w in rep_mm["warnings"]), rep_mm["warnings"])
    try:
        ep.build({k: v for k, v in base.items() if k != "mass"})
        check("mass 없으면 거부", False)
    except ValueError:
        check("mass 없으면 거부", True)

    # MuJoCo: 컴파일 · 질량 · 낙하 정착
    try:
        import mujoco
    except ImportError:
        mujoco = None
        print("  SKIP  mujoco 없음 — MJCF 컴파일·낙하는 검증 안 됨")
    if mujoco is not None:
        xml_path = os.path.join(t, "bar.xml")
        scene = open(xml_path, encoding="utf-8").read().replace(
            "  <worldbody>\n", '  <worldbody>\n    <geom name="floor" type="plane" size="1 1 0.01"/>\n')
        scene_path = os.path.join(t, "scene.xml")
        open(scene_path, "w", encoding="utf-8").write(scene)
        m = mujoco.MjModel.from_xml_path(scene_path)
        d = mujoco.MjData(m)
        bid = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "bar")
        check(f"MuJoCo {mujoco.__version__} 컴파일 · 질량 = 실측 (1 %)", abs(m.body_mass[bid] / 0.150 - 1) < 0.01, m.body_mass[bid])
        vis = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, "bar_visual")
        check("시각 geom 은 충돌 안 함", m.geom_contype[vis] == 0 and m.geom_conaffinity[vis] == 0)
        for _ in range(3000):
            mujoco.mj_step(m, d)
        zmin = min(d.geom_xpos[g][2] - 0 for g in range(m.ngeom) if g != vis and m.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH)
        speed = float(np.linalg.norm(d.qvel))
        check("낙하 후 정지 (|qvel| < 1e-2)", speed < 1e-2, speed)
        # 가장 낮은 정점이 바닥 근처 — 오목 단면이 껍질로 메워졌다면 리브가 아니라 판으로 서지 않는다
        lowest = np.inf
        for g in range(m.ngeom):
            if m.geom_type[g] != mujoco.mjtGeom.mjGEOM_MESH or g == vis:
                continue
            mid = m.geom_dataid[g]
            v0, nv = m.mesh_vertadr[mid], m.mesh_vertnum[mid]
            V = m.mesh_vert[v0:v0 + nv] @ d.geom_xmat[g].reshape(3, 3).T + d.geom_xpos[g]
            lowest = min(lowest, V[:, 2].min())
        check("가장 낮은 점이 바닥에서 ±3 mm (관통·뜸 없음)", abs(lowest) < 0.003, lowest)

print()
print("실패 0건 — 전부 통과" if not fails else f"실패 {len(fails)}건: {fails}")
sys.exit(1 if fails else 0)
