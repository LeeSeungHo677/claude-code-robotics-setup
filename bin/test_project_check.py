#!/usr/bin/env python3
"""project-check.py 검사 — 임시 HOME·임시 프로젝트에서만 돈다."""
import importlib.util
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
fails = []


def check(name, cond, info=""):
    print(("  PASS  " if cond else "  FAIL  ") + name + ("" if cond else f" — {info}"))
    if not cond:
        fails.append(name)


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


with tempfile.TemporaryDirectory() as home:
    os.environ["HOME"] = home
    for s in ("vda5050", "system-design", "postgres-pro", "ml-pipeline", "imitation-learning", "mujoco"):
        w(os.path.join(home, ".claude", "skills", s, "SKILL.md"), f"---\nname: {s}\ndescription: x\n---\n")
    w(os.path.join(home, ".claude", "settings.json"),
      json.dumps({"skillOverrides": {"vda5050": "off", "system-design": "off", "postgres-pro": "off",
                                     "ml-pipeline": "off", "mujoco": "off"}}))
    spec = importlib.util.spec_from_file_location("pc", os.path.join(HERE, "project-check.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)

    # 플릿 관제형 프로젝트
    fleet = tempfile.mkdtemp(dir=home)
    w(os.path.join(fleet, "control-plane", "requirements.txt"), "fastapi\npaho-mqtt\npsycopg[binary]\n")
    w(os.path.join(fleet, "shared", "pyproject.toml"), "[project]\nname='x'\ndescription='VDA5050 contracts'\n[tool.ruff]\n")
    w(os.path.join(fleet, "tests", "test_a.py"), "def test_a(): pass\n")
    w(os.path.join(fleet, "node_modules", "x", "package.json"), '{"dependencies":{"torch":"1"}}')   # 제외 폴더
    w(os.path.join(fleet, ".claude", "settings.local.json"), json.dumps({"skillOverrides": {"vda5050": "on"}}))
    r = m.analyze(fleet)
    got = {s["skill"]: s for s in r["skills"]}
    check("VDA5050 근거로 vda5050 추천", "vda5050" in got, got)
    check("프로젝트에서 켠 것은 '켜짐·프로젝트'", got.get("vda5050", {}).get("state") == "켜짐"
          and got["vda5050"]["set_in"] == "프로젝트", got.get("vda5050"))
    check("MQTT·DB 근거로 system-design·postgres-pro (꺼짐)",
          got.get("system-design", {}).get("state") == "꺼짐" and "postgres-pro" in got, got)
    check("node_modules 안 의존성은 무시 (ml-pipeline 없음)", "ml-pipeline" not in got, got)
    hooks = {h["hook"]: h for h in r["hooks"]}
    check("ruff 설정 → lint-on-edit 권함", "ruff" in hooks["lint-on-edit"]["why"], hooks)
    check("tests → protected-checks 권함", hooks["protected-checks-guard"]["why"] != "", hooks)
    text = m.report(r)
    check("보고서에 꺼진 것만 켜는 JSON", '"system-design": "on"' in text and '"vda5050": "on"' not in text, text)

    # 학습형 프로젝트
    learn = tempfile.mkdtemp(dir=home)
    w(os.path.join(learn, "requirements.txt"), "torch\nlerobot\nmujoco\n")
    got = {s["skill"] for s in m.analyze(learn)["skills"]}
    check("학습 레포 → ml-pipeline·imitation-learning·mujoco", {"ml-pipeline", "imitation-learning", "mujoco"} <= got, got)
    check("학습 레포에 플릿 스킬은 안 나옴", "vda5050" not in got, got)

    # 우리 세팅에 없는 스킬은 추천하지 않는다
    os.remove(os.path.join(home, ".claude", "skills", "mujoco", "SKILL.md"))
    got = {s["skill"] for s in m.analyze(learn)["skills"]}
    check("설치 안 된 스킬은 추천 안 함", "mujoco" not in got, got)

print()
print("실패 0건 — 전부 통과" if not fails else f"실패 {len(fails)}건: {fails}")
sys.exit(1 if fails else 0)
