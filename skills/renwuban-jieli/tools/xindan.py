#!/usr/bin/env python3
"""在任务板上开一张新单（只加一行，不领单）。开完再用 commander_board.py claim 领单。

规矩：
  - 同一单号在任务板上只能有一行，已存在就拒绝；
  - 只往任务板分支加一个提交，不碰本地工作区；推送后读回核对。

用法（在你的仓库目录里运行）：
  python xindan.py 单号 优先级 项目 执行端 "事项" "验收标准" ["备注"]
例：
  python xindan.py WEEKLY-20270105 P2 个人 Win·Claude·个人宣传 "每周一 09:00 出周报" "每周一条回执，写清条数"

环境变量：AI_BOARD_REPO=仓库目录（默认当前 git 仓库），AI_BOARD_BRANCH=任务板分支（默认 commander-sync）
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

BOARD = "指挥中心/任务板.md"
SECTION = "## 新单"
HEADER = "| 编号 | 优先级 | 项目 | 执行端 | 事项 | 验收 | 回执 / 领单与进度 |\n|---|---|---|---|---|---|---|\n"
CST = timezone(timedelta(hours=8))


def repo() -> Path:
    env = os.environ.get("AI_BOARD_REPO")
    if env:
        return Path(env).resolve()
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("找不到 git 仓库：请在仓库目录里运行，或设置 AI_BOARD_REPO。")
    return Path(r.stdout.strip())


REPO = repo()
BRANCH = os.environ.get("AI_BOARD_BRANCH", "commander-sync")


def git(*args, env=None, inp=None, check=True) -> str:
    r = subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=REPO, capture_output=True, env=env, input=inp)
    if check and r.returncode:
        raise SystemExit(f"git {args[0]} 失败：{r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout.decode("utf-8", "replace").strip()


def cell(s: str) -> str:
    s = s.replace("|", "｜").replace("\r", " ").replace("\n", " ").strip()
    if not s:
        raise SystemExit("表格字段不能为空")
    return s


def main(a: list[str]) -> None:
    if len(a) < 7:
        print(__doc__)
        raise SystemExit(1)
    task, pri, proj, who, what, check = a[1:7]
    note = a[7] if len(a) > 7 else f"{datetime.now(CST):%Y-%m-%d} 开单"
    if not re.fullmatch(r"[A-Z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*", task):
        raise SystemExit("单号格式：大写字母开头，字母数字和短横线，例如 WEEKLY-20270105")
    row = "| " + " | ".join(cell(x) for x in (task, pri, proj, who, what, check, note)) + " |\n"
    for attempt in range(3):
        git("fetch", "--quiet", "origin", f"+refs/heads/{BRANCH}:refs/remotes/origin/{BRANCH}")
        head = git("rev-parse", f"origin/{BRANCH}")
        board = git("show", f"{head}:{BOARD}", check=False)
        if not board:
            raise SystemExit(f"任务板分支 {BRANCH} 上没有 {BOARD}，先按安装说明建好。")
        if re.search(r"^\|\s*" + re.escape(task) + r"\s*\|", board, re.M):
            raise SystemExit(f"单号 {task} 已经在任务板上了，不能再开第二行。")
        text = board.rstrip("\n") + "\n"
        if SECTION not in text:
            text += f"\n{SECTION}\n\n{HEADER}"
            text += row
        else:
            text += row  # 新单统一追加在文件末尾的「新单」表里
        blob = git("hash-object", "-w", "--stdin", inp=text.encode("utf-8"))
        fd, idx = tempfile.mkstemp(prefix="xindan-index-")
        os.close(fd)
        os.unlink(idx)
        env = dict(os.environ, GIT_INDEX_FILE=idx)
        try:
            git("read-tree", head, env=env)
            git("update-index", "--add", "--cacheinfo", f"100644,{blob},{BOARD}", env=env)
            tree = git("write-tree", env=env)
        finally:
            if os.path.exists(idx):
                os.unlink(idx)
        commit = git("commit-tree", tree, "-p", head, "-m", f"开新单 {task}")
        r = subprocess.run(["git", "push", "--quiet", "origin", f"{commit}:refs/heads/{BRANCH}"], cwd=REPO, capture_output=True)
        if r.returncode == 0:
            git("fetch", "--quiet", "origin", f"+refs/heads/{BRANCH}:refs/remotes/origin/{BRANCH}")
            back = git("show", f"origin/{BRANCH}:{BOARD}")
            n = len(re.findall(r"^\|\s*" + re.escape(task) + r"\s*\|", back, re.M))
            print(f"已开单 {task}（提交 {commit[:9]}）｜读回：任务板上这张单 {n} 行" + ("，正常" if n == 1 else "，不对，请检查"))
            return
        print(f"第 {attempt + 1} 次推送失败，重读重试…", file=sys.stderr)
    raise SystemExit("推送失败 3 次，没开成，请检查网络后再试。")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    main(sys.argv)
