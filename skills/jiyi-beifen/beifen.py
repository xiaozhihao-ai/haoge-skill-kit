#!/usr/bin/env python3
"""记忆与技能备份：把AI 助手的记忆、规矩文件、技能、定时任务说明打成一个带清单的压缩包，存在本机。

  python beifen.py backup  [--to 备份目录] [--keep N]   # 备份；--keep 只保留本工具最近 N 份（默认不删旧的）
  python beifen.py verify  备份.zip                      # 逐个文件核对哈希
  python beifen.py restore 备份.zip 目标目录              # 解压到一个新目录查看（不覆盖原位置）
  python beifen.py list    [--to 备份目录]

备份什么（存在才备）：
  ~/.claude/CLAUDE.md                    用户级规矩
  ~/.claude/projects/*/memory/           每个项目的记忆
  ~/.claude/skills/                      用户级技能
  ~/.claude/scheduled-tasks/             定时任务说明
  <项目>/.claude/skills/、CLAUDE.md、AGENTS.md   项目列表见 AI_BEIFEN_REPOS（分号隔开），默认只备份当前目录
不备份：登录凭据、.claude.json、settings、会话聊天记录（*.jsonl）、缓存。像钥匙的文件跳过并报出文件名。
"""
import argparse, datetime as dt, hashlib, io, json, os, re, sys, zipfile

HOME = os.path.expanduser("~")
CL = os.path.join(HOME, ".claude")
DEFAULT_TO = os.environ.get("AI_BEIFEN_DIR", os.path.join(HOME, "AI备份", "AI记忆"))
REPOS = [r for r in os.environ.get("AI_BEIFEN_REPOS", os.getcwd()).split(";") if r]
SKIP_DIR = {"__pycache__", "node_modules", ".git", "cache", ".venv"}
SKIP_EXT = (".jsonl", ".pyc", ".lock", ".tmp", ".woff2", ".ttf", ".mp4", ".mp3", ".wav", ".zip")
SECRET = re.compile(rb"(sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}|xox[bp]-[A-Za-z0-9-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY|(?:api[_-]?key|secret|token|password)\s*[\"']?\s*[:=]\s*[\"'][^\"'\s]{12,})", re.I)
PREFIX = "AI记忆备份_"


def sources():
    out = []  # (压缩包内路径, 本机路径)
    def walk(base, arc):
        if os.path.isfile(base):
            out.append((arc, base)); return
        if not os.path.isdir(base):
            return
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in SKIP_DIR]
            for f in files:
                if f.endswith(SKIP_EXT):
                    continue
                full = os.path.join(root, f)
                out.append((arc + "/" + os.path.relpath(full, base).replace("\\", "/"), full))
    walk(os.path.join(CL, "CLAUDE.md"), "用户级/CLAUDE.md")
    walk(os.path.join(CL, "skills"), "用户级/skills")
    walk(os.path.join(CL, "scheduled-tasks"), "用户级/scheduled-tasks")
    pj = os.path.join(CL, "projects")
    if os.path.isdir(pj):
        for p in sorted(os.listdir(pj)):
            walk(os.path.join(pj, p, "memory"), f"记忆/{p}")
    for r in REPOS:
        name = os.path.basename(r.rstrip("/\\"))
        walk(os.path.join(r, ".claude", "skills"), f"仓库/{name}/.claude/skills")
        walk(os.path.join(r, "CLAUDE.md"), f"仓库/{name}/CLAUDE.md")
        walk(os.path.join(r, "AGENTS.md"), f"仓库/{name}/AGENTS.md")
    return out


def backup(to, keep):
    os.makedirs(to, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(to, f"{PREFIX}{stamp}.zip")
    manifest, skipped, total = [], [], 0
    with zipfile.ZipFile(path + ".tmp", "w", zipfile.ZIP_DEFLATED) as z:
        for arc, full in sources():
            try:
                data = open(full, "rb").read()
            except OSError as e:
                skipped.append(f"{arc}（读不了：{e.strerror}）"); continue
            if SECRET.search(data):
                skipped.append(f"{arc}（像有钥匙，跳过）"); continue
            z.writestr(arc, data)
            manifest.append({"文件": arc, "大小": len(data), "sha256": hashlib.sha256(data).hexdigest()})
            total += len(data)
        info = {"时间": stamp, "电脑": os.environ.get("COMPUTERNAME", ""), "文件数": len(manifest), "原始字节": total,
                "跳过": skipped, "清单": manifest}
        z.writestr("_清单.json", json.dumps(info, ensure_ascii=False, indent=1))
    os.replace(path + ".tmp", path)
    groups = {}
    for m in manifest:
        k = "/".join(m["文件"].split("/")[:2])
        groups[k] = groups.get(k, 0) + 1
    print(f"已备份 {len(manifest)} 个文件（原始 {total // 1024} KB，压缩后 {os.path.getsize(path) // 1024} KB）→ {path}")
    for k, v in sorted(groups.items()):
        print(f"  {k}：{v} 个")
    for s in skipped:
        print("  跳过｜" + s)
    ok = verify(path, quiet=True)
    print("读回核对：" + ("全部一致" if ok else "有不一致，见上面"))
    if keep:
        olds = sorted(f for f in os.listdir(to) if f.startswith(PREFIX) and f.endswith(".zip"))
        for f in olds[:-keep]:
            os.remove(os.path.join(to, f))
            print(f"  按 --keep {keep} 删掉旧备份：{f}")
    return 0 if ok and manifest else 1


def verify(path, quiet=False):
    with zipfile.ZipFile(path) as z:
        info = json.loads(z.read("_清单.json"))
        bad = [m["文件"] for m in info["清单"] if hashlib.sha256(z.read(m["文件"])).hexdigest() != m["sha256"]]
    if not quiet:
        print(f"{os.path.basename(path)}｜{info['时间']}｜{info['文件数']} 个文件｜不一致 {len(bad)} 个")
    for b in bad:
        print("  不一致｜" + b)
    return not bad


def restore(path, target):
    if os.path.exists(target) and os.listdir(target):
        raise SystemExit("目标目录不是空的。为防覆盖，请换一个新目录。")
    with zipfile.ZipFile(path) as z:
        z.extractall(target)
    print(f"已解压到 {target}（原位置没有动；要放回哪份，自己挑着拷）")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("backup"); b.add_argument("--to", default=DEFAULT_TO); b.add_argument("--keep", type=int, default=0)
    v = sub.add_parser("verify"); v.add_argument("zip")
    r = sub.add_parser("restore"); r.add_argument("zip"); r.add_argument("target")
    l = sub.add_parser("list"); l.add_argument("--to", default=DEFAULT_TO)
    a = ap.parse_args()
    if a.cmd == "backup":
        sys.exit(backup(a.to, a.keep))
    if a.cmd == "verify":
        sys.exit(0 if verify(a.zip) else 1)
    if a.cmd == "restore":
        restore(a.zip, a.target)
    if a.cmd == "list":
        fs = sorted(f for f in os.listdir(a.to) if f.startswith(PREFIX)) if os.path.isdir(a.to) else []
        for f in fs:
            print(f"{f}｜{os.path.getsize(os.path.join(a.to, f)) // 1024} KB")
        print(f"共 {len(fs)} 份｜{a.to}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
