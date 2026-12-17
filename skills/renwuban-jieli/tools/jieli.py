#!/usr/bin/env python3
"""岗位接力记录：A 电脑额度用完 / 断了，B 电脑读记录马上接着做。

记录存在你自己的 GitHub 私有仓库的任务板分支（默认 commander-sync）
`指挥中心/岗位接力/<岗位>.md`，一个岗位一个文件，两台电脑共用。

写入不碰本地工作区（不 stash、不切分支、不 reset），用临时索引直接在
远端任务板分支上加一个提交并普通推送；被别人抢先就重读重试。

仓库位置：默认是「当前目录所在的 git 仓库」；也可以用环境变量
  AI_BOARD_REPO=仓库目录   AI_BOARD_BRANCH=分支名
指定。

用法：
  python jieli.py show                 # 列出所有岗位最近状态
  python jieli.py show 个人宣传         # 看一个岗位的完整记录
  python jieli.py template 个人宣传     # 打印空白模板
  python jieli.py save 个人宣传 记录.md # 用文件内容【整份替换】该岗位记录
                                        # 注意：先 show 出原文，合并后再 save
"""
from __future__ import annotations

import os
import random
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path


def _repo_root() -> Path:
    env = os.environ.get("AI_BOARD_REPO")
    if env:
        return Path(env).resolve()
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("找不到 git 仓库：请在仓库目录里运行，或设置环境变量 AI_BOARD_REPO。")
    return Path(r.stdout.strip())


REPO = _repo_root()
BRANCH = os.environ.get("AI_BOARD_BRANCH", "commander-sync")
DIR = "指挥中心/岗位接力"
CST = timezone(timedelta(hours=8))  # 北京时间；别的时区改这里

TEMPLATE = """# {role}｜岗位接力记录

- 更新时间：{now}（北京时间）
- 当前执行端：哪台电脑 · 会话名（额度满/停下时写「暂停，等另一台接」）
- 关联任务号：无 / 任务板编号

## 正在做
一句话说清现在这件事和老板原话要求。

## 已完成（带证据）
- 做了什么｜仓库·分支·提交号｜产物路径或网盘路径｜读回结果

## 没交到 GitHub 的东西
- 未提交文件、只在本机的文件（另一台拿不到，写清在哪、多大、怎么补传）；没有就写「无」

## 外部写入（发布/群发/改价/改库存/发消息/付款）
- 已确认成功：…
- 结果不明（另一台接手前必须先查，不能重做）：…；没有就写「无」

## 下一步
1. 另一台接手第一件做什么（具体到文件、命令、页面）
2. …

## 等老板决定 / 老板要亲自做
- …；没有就写「无」
"""


def git(*args: str, env: dict | None = None, check: bool = True, inp: bytes | None = None) -> str:
    r = subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=REPO,
                       capture_output=True, env=env, input=inp)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} 失败：{r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout.decode("utf-8", "replace").strip()


def safe_name(role: str) -> str:
    role = role.strip()
    # 去掉「电脑·软件·」前缀，两台电脑同一岗位写同一个文件
    role = re.sub(r"^(Mac|Win|Windows)\s*·\s*(Claude|Codex|DSH)\s*·\s*", "", role)
    role = re.sub(r"^(Mac|Win|Windows)\s*·\s*", "", role)
    role = re.sub(r'[\\/:*?"<>|\s]+', "-", role)
    if not role:
        raise SystemExit("岗位名不能为空")
    return role


def fetch() -> str:
    for attempt in range(1, 4):
        try:
            git("fetch", "--quiet", "origin", f"+refs/heads/{BRANCH}:refs/remotes/origin/{BRANCH}")
            break
        except RuntimeError:
            if attempt == 3:
                raise
            time.sleep(3 * attempt)
    return git("rev-parse", f"origin/{BRANCH}")


def show(role: str | None) -> None:
    head = fetch()
    if role:
        path = f"{DIR}/{safe_name(role)}.md"
        try:
            print(git("show", f"{head}:{path}"))
        except RuntimeError:
            print(f"还没有「{safe_name(role)}」的接力记录（{path}）。")
        return
    names = git("ls-tree", "--name-only", f"{head}:{DIR}", check=False)
    if not names:
        print("还没有任何岗位接力记录。")
        return
    print(f"{BRANCH} {head[:9]} 上的岗位接力记录：")
    for n in sorted(names.splitlines()):
        if not n.endswith(".md"):
            continue
        body = git("show", f"{head}:{DIR}/{n}", check=False)
        when = re.search(r"更新时间：([^\n（]+)", body)
        who = re.search(r"当前执行端：([^\n]+)", body)
        doing = re.search(r"## 正在做\n+([^\n]+)", body)
        print(f"- {n[:-3]}｜{when.group(1).strip() if when else '?'}｜{who.group(1).strip() if who else '?'}"
              f"｜{doing.group(1).strip()[:60] if doing else ''}")


def save(role: str, src: str) -> None:
    content = Path(src).read_bytes() if src != "-" else sys.stdin.buffer.read()
    text = content.decode("utf-8")
    # 粗查：像钥匙、密码的内容一律拒写
    if re.search(r"(sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY|password\s*[:=]\s*\S{6,}|密码\s*[:：=]\s*\S{4,})", text, re.I):
        raise SystemExit("记录里像是有密钥/密码，已拒绝写入。请删掉后再存。")
    name = safe_name(role)
    path = f"{DIR}/{name}.md"
    host = "Mac" if sys.platform == "darwin" else ("Win" if os.name == "nt" else sys.platform)
    for attempt in range(1, 9):
        head = fetch()
        blob = git("hash-object", "-w", "--stdin", inp=content)
        fd, idx = tempfile.mkstemp(prefix="jieli-index-")
        os.close(fd)
        os.unlink(idx)
        env = dict(os.environ, GIT_INDEX_FILE=idx)
        try:
            git("read-tree", head, env=env)
            git("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
            tree = git("write-tree", env=env)
        finally:
            if os.path.exists(idx):
                os.unlink(idx)
        if tree == git("rev-parse", f"{head}^{{tree}}"):
            print(f"内容没变，无需提交（{path} @ {head[:9]}）。")
            return
        msg = f"岗位接力({host})：{name} {datetime.now(CST):%m-%d %H:%M}"
        commit = git("commit-tree", tree, "-p", head, "-m", msg)
        r = subprocess.run(["git", "push", "--quiet", "origin", f"{commit}:refs/heads/{BRANCH}"],
                           cwd=REPO, capture_output=True)
        if r.returncode == 0:
            back = git("show", f"{fetch()}:{path}")
            ok = back.strip() == text.strip()
            print(f"已推送 {commit[:9]} 到 {BRANCH}：{path}｜读回{'一致' if ok else '不一致，请检查'}")
            return
        err = r.stderr.decode("utf-8", "replace").strip().splitlines()
        print(f"第 {attempt} 次推送失败：{err[-1] if err else '无报错输出'}；稍等重读重试…", file=sys.stderr)
        time.sleep(random.uniform(2, 6) * attempt)
    raise SystemExit("推送 8 次都失败：记录没同步上去，请如实说明，不要强推。")


def main(argv: list[str]) -> None:
    if len(argv) < 2 or argv[1] not in {"show", "save", "template"}:
        print(__doc__)
        raise SystemExit(1)
    cmd = argv[1]
    if cmd == "show":
        show(argv[2] if len(argv) > 2 else None)
    elif cmd == "template":
        role = argv[2] if len(argv) > 2 else "岗位名"
        print(TEMPLATE.format(role=safe_name(role), now=f"{datetime.now(CST):%Y-%m-%d %H:%M}"))
    else:
        if len(argv) < 4:
            raise SystemExit("用法：jieli.py save <岗位> <记录文件 或 ->")
        save(argv[2], argv[3])


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    main(sys.argv)
