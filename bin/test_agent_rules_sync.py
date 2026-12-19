#!/usr/bin/env python3
"""agent-rules-sync.py 검사 — 임시 HOME 에서만 돈다."""
import contextlib
import importlib.util
import io
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("ars", os.path.join(HERE, "agent-rules-sync.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
fails = []


def check(name, cond, info=""):
    print(("  PASS  " if cond else "  FAIL  ") + name + ("" if cond else f" — {info}"))
    if not cond:
        fails.append(name)


def run(argv, home):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = m.main(argv, home=home)
    return rc, buf.getvalue()


MD = """# 글로벌
## 이 환경
환경 설명
## 로봇 작업 기본 규칙
- **하드웨어를 실제로 움직이는 명령은 내가 실행하지 않는다.** (`ros2 topic pub`)
## 응답 언어
한국어
## 안전
- 시크릿은 코드에 쓰지 않는다.
## 보고
끝
"""

with tempfile.TemporaryDirectory() as h:
    os.makedirs(os.path.join(h, ".claude"))
    os.makedirs(os.path.join(h, ".codex"))
    with open(os.path.join(h, ".claude", "CLAUDE.md"), "w", encoding="utf-8") as f:
        f.write(MD)
    out = m.render(MD)
    check("두 절만 옮긴다", "ros2 topic pub" in out and "시크릿" in out, out)
    check("Claude 전용 절은 안 옮긴다", "한국어" not in out and "환경 설명" not in out and "## 보고" not in out, out)
    check("생성 표식이 있다", m.MARK in out)

    rc, _ = run(["--check"], h)
    check("파일 없으면 --check 실패", rc == 1)
    rc, o = run([], h)
    a = os.path.join(h, ".codex", "AGENTS.md")
    check("생성", rc == 0 and os.path.exists(a), o)
    with tempfile.TemporaryDirectory() as h0:      # codex 가 없는 기계
        os.makedirs(os.path.join(h0, ".claude"))
        with open(os.path.join(h0, ".claude", "CLAUDE.md"), "w", encoding="utf-8") as f:
            f.write(MD)
        rc0, _ = run([], h0)
        check("없는 CLI 디렉토리는 만들지 않는다", rc0 == 0 and not os.path.exists(os.path.join(h0, ".codex")))
    rc, _ = run(["--check"], h)
    check("생성 직후 --check 통과", rc == 0)

    with open(os.path.join(h, ".claude", "CLAUDE.md"), "a", encoding="utf-8") as f:
        f.write("")
    txt = MD.replace("시크릿은 코드에 쓰지 않는다.", "시크릿은 코드·로그에 쓰지 않는다.")
    with open(os.path.join(h, ".claude", "CLAUDE.md"), "w", encoding="utf-8") as f:
        f.write(txt)
    rc, o = run(["--check"], h)
    check("CLAUDE.md 안전 절이 바뀌면 drift 로 잡는다", rc == 1 and "어긋남" in o, o)
    rc, _ = run([], h)
    check("재생성으로 복구", rc == 0 and "코드·로그" in open(a, encoding="utf-8").read())

    with open(a, "w", encoding="utf-8") as f:
        f.write("# 내가 손으로 쓴 codex 규칙\n")
    rc, o = run([], h)
    check("표식 없는 손글씨 파일은 덮어쓰지 않는다",
          rc == 1 and open(a, encoding="utf-8").read().startswith("# 내가 손으로"), o)

    try:
        m.extract("## 안전\nx\n")
        check("절이 빠지면 오류", False)
    except ValueError:
        check("절이 빠지면 오류", True)

print()
print("실패 0건 — 전부 통과" if not fails else f"실패 {len(fails)}건: {fails}")
sys.exit(1 if fails else 0)
