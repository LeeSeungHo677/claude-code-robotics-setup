#!/usr/bin/env python3
"""캘리퍼로 잰 단면을 활 모양으로 압출해 '정확히 볼록한' 조각들과 MuJoCo MJCF 를 만든다.

  python3 extrude_profile.py spec.json --out <폴더>

왜: MuJoCo 는 mesh geom 을 **항상 볼록 껍질**로 충돌시킨다. 오목한 단면(리브·턱)을 메시 하나로 넣으면
속이 찬 덩어리가 된다. 단면을 볼록 다각형으로 나누고 길이 방향도 N 조각으로 나누면 조각마다 정확히 볼록 —
CoACD 같은 근사 분해가 필요 없다 (사진측량 메시처럼 모양을 모르는 물체에만 CoACD 를 쓴다).

spec.json (단위 m·kg):
  name      "bar"
  length    현 길이 L (양 끝을 잇는 직선 거리 — 줄자로 잰 값)
  sagitta   활 처짐 s (현 가운데에서 중심선까지, 0 이면 직선). 부호가 휜 방향
  bow       "y" (옆으로 휨) | "z" (위아래로 휨)
  segments  길이 방향 조각 수 (기본 12)
  mass      실측 질량 kg — 밀도를 부피에서 역산한다 (필수: 추정 밀도는 쓰지 않는다)
  parts     [{"poly": [[y, z], ...], "x": [x0, x1](선택, 0..L 중 그 부분만), "name": "rib"}, ...]
            또는 "profile": [[y, z], ...] (오목해도 됨 → 볼록 조각으로 자동 분할)
            y = 단면 가로(중심선 기준), z = 위(바닥 0). x = 한쪽 끝에서 현을 따라 잰 위치
  rgba      시각 색 (선택)

출력: <name>_visual.obj (전체), <name>_c<i>.obj (충돌 조각들), <name>.xml (단독 컴파일되는 MJCF),
      report.json (조각 수·부피·밀도·경고). 좌표: 원점 = 현의 가운데 바닥, x = 현 방향, z = 위.
"""
import argparse
import json
import math
import os
import sys

import numpy as np
from scipy.spatial import ConvexHull


# ── 2D 다각형 ─────────────────────────────────────────────────────────
def area(poly):
    p = np.asarray(poly, float)
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def ccw(poly):
    return [tuple(map(float, v)) for v in (poly if area(poly) > 0 else poly[::-1])]


def is_convex(poly, eps=1e-12):
    p = np.asarray(poly, float)
    n = len(p)
    for i in range(n):
        a, b, c = p[i], p[(i + 1) % n], p[(i + 2) % n]
        if (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]) < -eps:
            return False
    return True


def _in_tri(p, a, b, c):
    def cr(o, u, v):
        return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])
    return cr(a, b, p) >= 0 and cr(b, c, p) >= 0 and cr(c, a, p) >= 0


def triangulate(poly):
    """귀 자르기 (단순 다각형, 반시계)."""
    idx = list(range(len(poly)))
    tris = []
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for k in range(len(idx)):
            i, j, l = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = poly[i], poly[j], poly[l]
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 1e-15:
                continue
            if any(_in_tri(poly[m], a, b, c) for m in idx if m not in (i, j, l)):
                continue
            tris.append([i, j, l])
            idx.pop(k)
            break
        else:
            raise ValueError("삼각분할 실패 — 다각형이 자기 교차하거나 꼭짓점이 겹친다")
    tris.append(idx)
    return tris


def convex_parts(poly):
    """오목 다각형 → 볼록 다각형들 (귀 자르기 + Hertel–Mehlhorn 병합). 꼭짓점 인덱스 순서 유지."""
    poly = ccw(poly)
    if is_convex(poly):
        return [poly]
    parts = [list(t) for t in triangulate(poly)]
    merged = True
    while merged:
        merged = False
        for a in range(len(parts)):
            for b in range(a + 1, len(parts)):
                P, Q = parts[a], parts[b]
                for i in range(len(P)):
                    u, v = P[i], P[(i + 1) % len(P)]
                    if v in Q and u in Q and Q[(Q.index(v) + 1) % len(Q)] == u:
                        # 공유 변 u-v 를 지우고 합친다
                        qi = Q.index(u)
                        q_rest = [Q[(qi + k) % len(Q)] for k in range(1, len(Q) - 1)]
                        cand = P[:i + 1] + q_rest + P[i + 1:]
                        if is_convex([poly[k] for k in cand]):
                            parts[a] = cand
                            parts.pop(b)
                            merged = True
                            break
                if merged:
                    break
            if merged:
                break
    return [[poly[k] for k in p] for p in parts]


# ── 활 모양 중심선 ─────────────────────────────────────────────────────
def arc_frame(x, L, s):
    """현 위치 x(0..L) → (중심선 점 c(2D: 현 방향, 휨 방향), 법선 nrm(2D)). s=0 이면 직선."""
    u = x - L / 2
    if abs(s) < 1e-12:
        return np.array([u, 0.0]), np.array([0.0, 1.0])
    R = (L * L / 4 + s * s) / (2 * abs(s))
    sign = 1.0 if s > 0 else -1.0
    w = math.sqrt(max(R * R - u * u, 0.0))
    c = np.array([u, sign * (w - (R - abs(s)))])
    center = np.array([0.0, sign * (abs(s) - R)])       # 원의 중심
    nrm = (c - center) / np.linalg.norm(c - center)
    return c, nrm


def place(x, py, pz, L, s, bow):
    """단면 점 (py, pz) at x → 3D (원점 = 현 가운데 바닥)."""
    c, nrm = arc_frame(x, L, s)
    if bow == "y":                    # 휨은 xy 평면, 단면 y 가 법선 방향
        return np.array([c[0] + py * nrm[0], c[1] + py * nrm[1], pz])
    # bow == "z": 휨은 xz 평면, 단면 z 가 법선 방향
    return np.array([c[0] + pz * nrm[0], py, c[1] + pz * nrm[1]])


def hull_mesh(pts):
    """볼록 점들 → (정점, 바깥을 향한 삼각형, 부피)."""
    h = ConvexHull(pts)
    V = pts
    cen = V[h.vertices].mean(0)
    F = []
    for f in h.simplices:
        a, b, c = V[f]
        if np.dot(np.cross(b - a, c - a), a - cen) < 0:
            f = f[[0, 2, 1]]
        F.append(f)
    used = sorted(set(np.asarray(F).ravel()))
    remap = {o: i for i, o in enumerate(used)}
    return V[used], np.array([[remap[i] for i in f] for f in F]), float(h.volume)


def write_obj(path, V, F):
    with open(path, "w", encoding="utf-8") as f:
        for v in V:
            f.write(f"v {v[0]:.7f} {v[1]:.7f} {v[2]:.7f}\n")
        for t in F:
            f.write(f"f {t[0] + 1} {t[1] + 1} {t[2] + 1}\n")


def build(spec):
    L, s = float(spec["length"]), float(spec.get("sagitta", 0.0))
    bow = spec.get("bow", "y")
    nseg = int(spec.get("segments", 12))
    if "mass" not in spec:
        raise ValueError("mass(실측 kg) 가 필요하다 — 추정 밀도로 관성을 만들지 않는다")
    warn = []
    parts = spec.get("parts") or [{"poly": spec["profile"], "name": "profile"}]
    pieces, total_vol = [], 0.0
    xs = np.linspace(0, L, nseg + 1)
    for pi, part in enumerate(parts):
        x0, x1 = part.get("x", [0.0, L])
        cuts = sorted({x0, x1, *[x for x in xs if x0 < x < x1]})
        for ci, cpoly in enumerate(convex_parts(part["poly"])):
            for a, b in zip(cuts[:-1], cuts[1:]):
                pts = np.array([place(x, py, pz, L, s, bow) for x in (a, b) for py, pz in cpoly])
                V, F, vol = hull_mesh(pts)
                pieces.append({"name": f"{part.get('name', 'p' + str(pi))}_{ci}_{len(pieces)}", "V": V, "F": F, "vol": vol})
                total_vol += vol
    return pieces, total_vol, warn


def overlap_warning(parts, L):
    try:
        from matplotlib.path import Path as MPath
    except ImportError:
        return "단면 겹침 검사 건너뜀 (matplotlib 없음)"
    allp = np.vstack([np.asarray(p["poly"], float) for p in parts])
    gy, gz = np.meshgrid(np.linspace(allp[:, 0].min(), allp[:, 0].max(), 120),
                         np.linspace(allp[:, 1].min(), allp[:, 1].max(), 120))
    q = np.stack([gy.ravel(), gz.ravel()], 1)
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            ri, rj = parts[i].get("x", [0, L]), parts[j].get("x", [0, L])
            if min(ri[1], rj[1]) <= max(ri[0], rj[0]):
                continue                                   # 길이 방향으로 안 겹침
            a = MPath(parts[i]["poly"]).contains_points(q, radius=-1e-9)
            b = MPath(parts[j]["poly"]).contains_points(q, radius=-1e-9)
            if (a & b).mean() > 0.002:
                return f"단면 '{parts[i].get('name', i)}' 와 '{parts[j].get('name', j)}' 가 겹친다 — 부피가 두 번 세어져 밀도가 틀린다"
    return None


def make(spec, out):
    L = float(spec["length"])
    pieces, vol, warn = build(spec)
    parts = spec.get("parts") or [{"poly": spec["profile"], "name": "profile"}]
    ow = overlap_warning(parts, L)
    if ow:
        warn.append(ow)
    name = spec.get("name", "obj")
    rho = float(spec["mass"]) / vol
    if not 50 < rho < 25000:
        warn.append(f"밀도 {rho:.0f} kg/m³ — 질량 또는 단면 단위(mm↔m)를 확인")
    os.makedirs(out, exist_ok=True)
    Vs, Fs, off = [], [], 0
    for p in pieces:
        write_obj(os.path.join(out, f"{name}_c{len(Vs)}.obj"), p["V"], p["F"])
        Vs.append(p["V"])
        Fs.append(p["F"] + off)
        off += len(p["V"])
    write_obj(os.path.join(out, f"{name}_visual.obj"), np.vstack(Vs), np.vstack(Fs))
    rgba = " ".join(map(str, spec.get("rgba", [0.8, 0.1, 0.1, 1])))
    asset = [f'    <mesh name="{name}_visual" file="{name}_visual.obj"/>']
    geoms = [f'      <geom name="{name}_visual" type="mesh" mesh="{name}_visual" rgba="{rgba}" '
             f'contype="0" conaffinity="0" group="2" density="0"/>']
    for i in range(len(pieces)):
        asset.append(f'    <mesh name="{name}_c{i}" file="{name}_c{i}.obj"/>')
        geoms.append(f'      <geom name="{name}_c{i}" type="mesh" mesh="{name}_c{i}" group="3" '
                     f'density="{rho:.6g}" rgba="0.2 0.6 1 0.3"/>')
    xml = "\n".join([
        f'<mujoco model="{name}">',
        '  <!-- extrude_profile.py 생성. 시각 geom 은 density="0" (안 주면 질량이 두 번 들어간다), 충돌은 볼록 조각마다 하나. -->',
        '  <compiler meshdir="."/>',
        "  <asset>", *asset, "  </asset>",
        "  <worldbody>",
        f'    <body name="{name}" pos="0 0 0.1">',
        "      <freejoint/>",
        *geoms,
        "    </body>",
        "  </worldbody>",
        "</mujoco>", ""])
    open(os.path.join(out, f"{name}.xml"), "w", encoding="utf-8").write(xml)
    rep = {"name": name, "pieces": len(pieces), "volume_m3": vol, "density_kg_m3": rho,
           "mass_kg": float(spec["mass"]), "warnings": warn,
           "frame": "원점 = 현 가운데 바닥, x = 현 방향, z = 위, 단위 m"}
    json.dump(rep, open(os.path.join(out, "report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return rep, pieces


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("spec")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    rep, _ = make(json.load(open(a.spec, encoding="utf-8")), a.out)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
