#!/usr/bin/env python3
"""세팅 변경 전 백업 — 지문(SHA-256) 확인 + RESTORE.md 까지 한 번에.

  python3 ~/.claude/bin/setup-backup.py <label> <file> [<file> ...]
  python3 ~/.claude/bin/setup-backup.py --verify <backup-dir>

- 저장 위치: ~/.claude/backups/<label>-<YYYYmmdd-HHMMSS>/  (같은 이름이 있으면 -2, -3 …)
- files/NNN__<이름> 에 바이트 그대로 복사, MANIFEST.json 에 원래 경로·종류·크기·권한·SHA-256.
- 아직 없는 파일(이번에 새로 만들 파일)은 kind "없음" 으로 적는다 — 되돌릴 때 지울 대상.
- 복사 직후 지문을 다시 재서 하나라도 다르면 exit 1 (그때는 고치지 않는다).
- RESTORE.md 는 이 스크립트 없이도 따라 할 수 있게 cp·sha256sum 명령을 풀어 쓴다.

출처: deno-harness-checkup SKILL.md 「5. 보관」의 절차를 줄여 옮김 (2026-12-11, 아이디어만).
"""
import datetime
import hashlib
import json
import os
import shutil
import stat
import sys

HOME = os.path.expanduser("~")
ROOT = os.path.join(HOME, ".claude", "backups")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def new_dir(label, now=None):
    now = now or datetime.datetime.now()
    base = os.path.join(ROOT, f"{label}-{now:%Y%m%d-%H%M%S}")
    d, n = base, 2
    while os.path.exists(d):
        d, n = f"{base}-{n}", n + 1
    os.makedirs(os.path.join(d, "files"))
    return d


def backup(label, paths, now=None):
    d = new_dir(label, now)
    entries = []
    for i, p in enumerate(paths, 1):
        src = os.path.abspath(os.path.expanduser(p))
        e = {"path": src, "real": os.path.realpath(src)}
        if os.path.islink(src) and not os.path.exists(src):
            e.update(kind="깨진 링크", target=os.readlink(src))
        elif not os.path.exists(src):
            e["kind"] = "없음"
        elif os.path.isdir(src):
            e["kind"] = "디렉토리(보관 안 함 — 파일을 나열하세요)"
        else:
            name = f"{i:03d}__{os.path.basename(src)}"
            dst = os.path.join(d, "files", name)
            shutil.copy2(e["real"], dst)
            e.update(kind="링크" if os.path.islink(src) else "파일", stored=name,
                     size=os.path.getsize(e["real"]), sha256=sha256(e["real"]),
                     mode=oct(stat.S_IMODE(os.stat(e["real"]).st_mode)))
            if os.path.islink(src):
                e["target"] = os.readlink(src)
        entries.append(e)
    man = {"label": label, "created": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
           "dir": d, "files": entries}
    with open(os.path.join(d, "MANIFEST.json"), "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=2)
    bad = verify(d)
    write_restore(d, man)
    return d, bad


def verify(d):
    with open(os.path.join(d, "MANIFEST.json"), encoding="utf-8") as f:
        man = json.load(f)
    bad = []
    for e in man["files"]:
        if "stored" in e:
            got = sha256(os.path.join(d, "files", e["stored"]))
            if got != e["sha256"]:
                bad.append(e["path"])
    return bad


def write_restore(d, man):
    L = [f"# 되돌리기 — {man['label']}", "",
         f"보관 폴더: `{d}`  ", f"만든 시각: {man['created']}", "",
         "이 파일만 보고 그대로 따라 하면 된다 (스크립트 없이).", "",
         "## 1. 보관본이 온전한지 먼저 확인", "```bash", f"cd '{d}'"]
    for e in man["files"]:
        if "stored" in e:
            L.append(f"echo '{e['sha256']}  files/{e['stored']}' | sha256sum -c -")
    L += ["```", "", "## 2. 지금 상태도 따로 보관 (되돌린 것을 다시 되돌릴 수 있게)", "```bash",
          "python3 ~/.claude/bin/setup-backup.py pre-restore " +
          " ".join(f"'{e['path']}'" for e in man["files"]), "```", "",
          "## 3. 되돌리기", "```bash"]
    for e in man["files"]:
        if "stored" in e:
            L.append(f"cp -p '{d}/files/{e['stored']}' '{e['real']}'   # {e['path']}")
    L.append("```")
    gone = [e["path"] for e in man["files"] if e["kind"] == "없음"]
    if gone:
        L += ["", "## 4. 이번에 새로 만든 파일 (보관 당시 없었음) — 지우기 전에 내용을 본다", ""]
        L += [f"- `{p}`" for p in gone]
    other = [e for e in man["files"] if e["kind"] not in ("파일", "링크", "없음")]
    if other:
        L += ["", "## 보관하지 못한 항목", ""] + [f"- `{e['path']}` — {e['kind']}" for e in other]
    L += ["", "## 5. 확인", "되돌린 파일의 `sha256sum` 이 위 1번 값과 같은지 본다. "
          "훅·settings 를 되돌렸으면 새 세션에서 적용된다.", ""]
    with open(os.path.join(d, "RESTORE.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))


def main(argv):
    if len(argv) >= 2 and argv[0] == "--verify":
        bad = verify(argv[1])
        print("지문 일치" if not bad else "✗ 지문 불일치: " + ", ".join(bad))
        return 1 if bad else 0
    if len(argv) < 2:
        print(__doc__.strip().splitlines()[2])
        return 2
    d, bad = backup(argv[0], argv[1:])
    with open(os.path.join(d, "MANIFEST.json"), encoding="utf-8") as f:
        files = json.load(f)["files"]
    kept = sum(1 for e in files if "stored" in e)
    new = sum(1 for e in files if e["kind"] == "없음")
    print(f"보관: {d}\n  파일 {kept} · 새로 만들 파일 {new} · 되돌리기 {d}/RESTORE.md")
    if bad:
        print("✗ 지문 불일치 — 고치지 말 것: " + ", ".join(bad))
        return 1
    print("  지문 확인 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
