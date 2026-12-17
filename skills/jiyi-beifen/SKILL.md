---
name: jiyi-beifen
description: 记忆与技能备份：把 AI 助手的记忆、用户级和项目里的规矩文件、技能、定时任务说明打成一个带清单的压缩包，存在本机，备份完逐个文件核对；能核对旧备份、解压到新目录查看。跳过登录凭据、聊天记录和像钥匙的文件。用于换电脑前、大改技能前、每周例行备份。
---

# 记忆与技能备份

## 一、备份什么、不备份什么

| 备份 | 不备份 |
|---|---|
| 用户级 `CLAUDE.md`、各项目的记忆文件夹 | 登录凭据、`.claude.json`、`settings*.json` |
| 用户级技能、定时任务说明 | 会话聊天记录（`*.jsonl`）、缓存、字体、音视频 |
| 项目里的 `.claude/skills/`、`CLAUDE.md`、`AGENTS.md` | 内容里像钥匙、密码的文件（跳过并报出文件名） |

- 项目列表用环境变量 `AI_BEIFEN_REPOS` 改（多个用分号隔开）；不设就只备份当前所在的项目。
- 备份目录用 `AI_BEIFEN_DIR` 改；不设就放在 `~/AI备份/AI记忆/`。

## 二、命令

```
python .claude/skills/jiyi-beifen/beifen.py backup              # 备份并自动核对
python .claude/skills/jiyi-beifen/beifen.py list                # 看有几份
python .claude/skills/jiyi-beifen/beifen.py verify 某份.zip      # 核对一份旧备份
python .claude/skills/jiyi-beifen/beifen.py restore 某份.zip 新的空目录   # 解压到新目录
```

- 每份压缩包里有 `_清单.json`：每个文件的大小和哈希、跳过了哪些、来自哪台电脑。
- `restore` 只解压到一个**空的新目录**，不覆盖原位置。要放回哪个文件，自己挑着拷。
- `--keep N` 只保留本工具最近 N 份，默认不删旧备份。删旧备份前先问用户。

## 三、规矩

- 备份包里是私人记忆：**只存本机**，不发群、不传公开网盘、不推公开仓库。
- 备份完必须看到「读回核对：全部一致」才算成功。
- 「跳过｜像有钥匙」的文件：把文件名报给用户，**不打开、不打印内容**。
- 换电脑恢复时，先 `restore` 到新目录，对照着拷，不整包覆盖。
