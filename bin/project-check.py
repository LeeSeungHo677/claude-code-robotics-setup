#!/usr/bin/env python3
"""프로젝트 점검 — 이 프로젝트에서 켤 만한 우리 스킬·opt-in 훅을 근거 파일과 함께 보여 준다. 읽기만 한다.

  python3 ~/.claude/bin/project-check.py [프로젝트 경로]   (기본: 현재 디렉토리)

왜: 8월에 "사용 0회" 기준으로 전역에서 끈 스킬(vda5050·system-design·ml-pipeline 등)이
그 뒤 실제 업무(관제 콘솔·학습 레포)에서 필요해졌는데, 아무도 알려 주지 않았다 (2026-12-11 검수).
프로젝트 `.claude/settings.local.json` 의 skillOverrides 를 "on" 으로 두면 그 프로젝트에서만 켜진다
(하네스 실측 2026-12-11: 프로젝트 값이 키 단위로 전역을 덮는다).
"""
import fnmatch
import json
import os
import re
import sys

HOME = os.path.expanduser("~")
C = os.path.join(HOME, ".claude")
SKIP_DIRS = {".git", "node_modules", "build", "install", "log", "__pycache__", ".venv", "venv",
             "dist", ".mypy_cache", ".pytest_cache", "site-packages", "datasets", "outputs", "models"}
MAX_FILES = 4000

# (스킬, 근거 정규식, 찾을 파일 글롭) — 의존성·설정 파일만 본다 (소스 전체 grep 은 오탐이 많다)
DEP_GLOBS = ["requirements*.txt", "pyproject.toml", "setup.py", "setup.cfg", "package.json",
             "environment*.yml", "Pipfile", "package.xml", "docker-compose*.yml", "compose*.yml", "*.launch.py"]
RULES = [
    ("vda5050", r"(?i)vda ?5050|uagv/"),
    ("multi-robot-fleet", r"(?i)vda ?5050|open-rmf|rmf_|fleet"),
    ("fleet-ops", r"(?i)vda ?5050|fleet"),
    ("system-design", r"(?i)paho-mqtt|aiomqtt|mosquitto|emqx|kafka|redis|timescale|celery|rabbitmq"),
    ("websocket-engineer", r"(?i)\bwebsockets?\b|socket\.io|\bws\b\"|starlette"),
    ("postgres-pro", r"(?i)psycopg|asyncpg|timescale|postgres|sqlalchemy"),
    ("monitoring-expert", r"(?i)prometheus|grafana|opentelemetry"),
    ("ros2-web-integration", r"(?i)rosbridge|roslibjs|roslib|foxglove"),
    ("ml-pipeline", r"(?i)\btorch\b|pytorch|lightning|wandb|mlflow|hydra-core"),
    ("imitation-learning", r"(?i)lerobot|robomimic|diffusion[_-]?policy|\bact\b|imitation"),
    ("vla-vlm-robotics", r"(?i)openvla|\bpi0|octo-|gr00t|vla\b|transformers"),
    ("deep-learning-vision", r"(?i)torchvision|ultralytics|timm|segmentation[_-]models|detectron"),
    ("gpu-optimization", r"(?i)tensorrt|onnxruntime|\bonnx\b|cuda-python|triton"),
    ("mujoco", r"(?i)\bmujoco\b|mjlab"),
    ("nvidia-isaac", r"(?i)isaac ?(sim|lab)|omni\.isaac"),
    ("gazebo", r"(?i)gazebo|gz-sim|ros_gz"),
]


def walk(root):
    n = 0
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.startswith(".") or x == ".claude"]
        for f in files:
            n += 1
            if n > MAX_FILES:
                return
            yield os.path.join(d, f)


def read(p, limit=200_000):
    try:
        with open(p, encoding="utf-8", errors="ignore") as f:
            return f.read(limit)
    except Exception:
        return ""


def overrides(root):
    merged, sources = {}, {}
    for p in (os.path.join(C, "settings.json"), os.path.join(root, ".claude", "settings.json"),
              os.path.join(root, ".claude", "settings.local.json")):
        try:
            so = json.load(open(p, encoding="utf-8")).get("skillOverrides") or {}
        except Exception:
            continue
        for k, v in so.items():
            merged[k], sources[k] = v, p
    return merged, sources


def analyze(root):
    root = os.path.abspath(root)
    files = list(walk(root))
    deps = [p for p in files if any(fnmatch.fnmatch(os.path.basename(p), g) for g in DEP_GLOBS)]
    texts = {p: read(p) for p in deps}
    merged, sources = overrides(root)
    skills = []
    for name, rx in RULES:
        if not os.path.isfile(os.path.join(C, "skills", name, "SKILL.md")):
            continue
        hit = next((p for p, t in texts.items() if re.search(rx, t)), None)
        if not hit:
            continue
        v = merged.get(name)
        state = "켜짐" if v in (None, "on") else ("이름만" if v == "name-only" else "꺼짐")
        where = "프로젝트" if sources.get(name, "").startswith(root) else "전역"
        skills.append({"skill": name, "evidence": os.path.relpath(hit, root), "state": state,
                       "set_in": where if v is not None else "-"})
    py = any(p.endswith(".py") for p in files)
    ruff = any(re.search(r"(?m)^\[tool\.ruff", texts.get(p, "")) for p in deps) or \
        os.path.isfile(os.path.join(root, "ruff.toml")) or os.path.isfile(os.path.join(root, ".ruff.toml"))
    tests = any(re.search(r"(^|/)(tests?|test_[^/]+\.py)", os.path.relpath(p, root)) for p in files)
    hooks = [
        {"hook": "lint-on-edit", "marker": ".claude/lint-on-edit",
         "on": os.path.isfile(os.path.join(root, ".claude", "lint-on-edit")),
         "why": "Python + ruff 설정이 있음" if (py and ruff) else ("Python 이 있음(ruff 설정 없음)" if py else "")},
        {"hook": "protected-checks-guard", "marker": ".claude/protected-checks",
         "on": os.path.isfile(os.path.join(root, ".claude", "protected-checks")),
         "why": "테스트·검사 파일이 있음 — 에이전트가 검사를 고쳐 통과시키는 것을 막을 때" if tests else ""},
    ]
    docs = {n: os.path.isfile(os.path.join(root, n)) for n in ("CLAUDE.md", "README.md")}
    docs[".claude/HANDOFF.md"] = os.path.isfile(os.path.join(root, ".claude", "HANDOFF.md"))
    return {"root": root, "files": len(files), "skills": skills, "hooks": hooks, "docs": docs}


def report(r):
    L = [f"## 프로젝트 점검 — `{r['root']}`", "", f"파일 {r['files']}개를 훑었다 (빌드·데이터 폴더 제외). 아무것도 바꾸지 않았다.", "",
         "### 이 프로젝트에 맞는 스킬"]
    if r["skills"]:
        L += ["| 스킬 | 근거 파일 | 지금 | 설정 위치 |", "|---|---|---|---|"]
        L += [f"| `{s['skill']}` | `{s['evidence']}` | {s['state']} | {s['set_in']} |" for s in r["skills"]]
        off = [s["skill"] for s in r["skills"] if s["state"] != "켜짐"]
        if off:
            snippet = json.dumps({"skillOverrides": {s: "on" for s in off}}, ensure_ascii=False)
            L += ["", f"꺼진 {len(off)}개를 이 프로젝트에서만 켜려면 `.claude/settings.local.json` 에 병합:",
                  "```json", snippet, "```",
                  "(\"on\" 은 문서에 없는 값 — 하네스 실측으로 확인. 안 먹으면 문서 값 \"name-only\" 를 쓴다)"]
        else:
            L += ["", "맞는 스킬이 모두 켜져 있다."]
    else:
        L += ["- 의존성 파일에서 맞는 스킬을 찾지 못함"]
    L += ["", "### opt-in 훅"]
    for h in r["hooks"]:
        if h["on"]:
            L.append(f"- `{h['hook']}` — 켜져 있음 (`{h['marker']}`)")
        elif h["why"]:
            L.append(f"- `{h['hook']}` — 꺼짐. {h['why']} → 켜려면 `{h['marker']}` 파일 생성")
    L += ["", "### 문서"]
    L += [f"- `{k}` {'있음' if v else '없음'}" for k, v in r["docs"].items()]
    return "\n".join(L)


def main(argv):
    root = argv[0] if argv else os.getcwd()
    if not os.path.isdir(root):
        print(f"디렉토리가 아님: {root}")
        return 2
    print(report(analyze(root)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
