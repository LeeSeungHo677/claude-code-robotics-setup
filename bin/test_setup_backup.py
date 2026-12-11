#!/usr/bin/env python3
"""setup-backup.py 검사 — 임시 HOME 에서만 돈다 (실제 ~/.claude/backups 를 건드리지 않음)."""
import datetime
import importlib.util
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
fails = []


def check(name, cond):
    print(("  PASS  " if cond else "  FAIL  ") + name)
    if not cond:
        fails.append(name)


def load(home):
    os.environ["HOME"] = home
    spec = importlib.util.spec_from_file_location("sb", os.path.join(HERE, "setup-backup.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


with tempfile.TemporaryDirectory() as home:
    m = load(home)
    check("보관 위치가 임시 HOME 아래", m.ROOT.startswith(home))
    a = os.path.join(home, "a.md")
    with open(a, "w", encoding="utf-8") as f:
        f.write("원본 내용\n")
    os.chmod(a, 0o640)
    missing = os.path.join(home, "new.md")
    link = os.path.join(home, "l.md")
    os.symlink(a, link)

    now = datetime.datetime(2026, 12, 11, 12, 0, 0)
    d, bad = m.backup("t", [a, missing, link], now)
    man = json.load(open(os.path.join(d, "MANIFEST.json"), encoding="utf-8"))
    kinds = {os.path.basename(e["path"]): e for e in man["files"]}
    check("지문 확인 통과", bad == [])
    check("파일은 보관·지문 기록", kinds["a.md"]["kind"] == "파일" and len(kinds["a.md"]["sha256"]) == 64)
    check("권한 기록", kinds["a.md"]["mode"] == "0o640")
    check("없는 파일은 '없음'", kinds["new.md"]["kind"] == "없음" and "stored" not in kinds["new.md"])
    check("링크는 실제 대상과 링크 정보 기록", kinds["l.md"]["kind"] == "링크" and kinds["l.md"]["target"] == a)
    check("보관본 바이트 동일", open(os.path.join(d, "files", kinds["a.md"]["stored"]), "rb").read()
          == "원본 내용\n".encode())

    d2, _ = m.backup("t", [a], now)
    check("같은 시각 두 번이면 -2 로 새 폴더", d2 == d + "-2")

    r = open(os.path.join(d, "RESTORE.md"), encoding="utf-8").read()
    check("RESTORE 에 cp 되돌리기 명령", f"cp -p '{d}/files/" in r)
    check("RESTORE 에 sha256sum 확인", "sha256sum -c -" in r)
    check("RESTORE 에 새 파일 목록", "new.md" in r)
    check("RESTORE 가 되돌리기 전 재보관을 안내", "pre-restore" in r)

    # 보관본 변조 → verify 가 잡는다 (변이 검사)
    with open(os.path.join(d, "files", kinds["a.md"]["stored"]), "a") as f:
        f.write("x")
    check("보관본이 바뀌면 verify 가 잡음", m.verify(d) == [a])

    # 실제 cp 되돌리기가 원본을 복원하는가
    with open(a, "w", encoding="utf-8") as f:
        f.write("고친 내용\n")
    d3, _ = m.backup("t3", [a], now)
    with open(a, "w", encoding="utf-8") as f:
        f.write("또 고침\n")
    cmds = [ln for ln in open(os.path.join(d3, "RESTORE.md"), encoding="utf-8") if ln.startswith("cp -p")]
    subprocess.run(cmds[0].split("#")[0], shell=True, check=True)
    check("RESTORE 의 cp 로 원본 복원", open(a, encoding="utf-8").read() == "고친 내용\n")

    rc = subprocess.run([sys.executable, os.path.join(HERE, "setup-backup.py"), "--verify", d3],
                        env={**os.environ, "HOME": home}, capture_output=True, text=True)
    check("CLI --verify 정상 종료 0", rc.returncode == 0 and "지문 일치" in rc.stdout)

print()
print("실패 0건 — 전부 통과" if not fails else f"실패 {len(fails)}건: {fails}")
sys.exit(1 if fails else 0)
