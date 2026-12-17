# haoge-skill-kit

一套给 Claude Code、Codex 等 AI 助手用的中文 Skill（技能）安装包，共 55 个技能，适用于 macOS。

## 新电脑从零开始

还没装 Antigravity、Claude、Codex、Orca 的，先看 [新 Mac 装机指南.md](新%20Mac%20装机指南.md)，一步步装好软件，最后一步就是装本技能包。

## 安装

在本页面点绿色的「Code」按钮复制仓库地址，然后在终端运行：

```bash
git clone <复制的仓库地址>
cd haoge-skill-kit
bash install.sh
```

技能会装到 `~/.claude/skills/` 和 `~/.agents/skills/`。先演练不写入：`bash install.sh --dry-run`。

## 更新

```bash
cd haoge-skill-kit
git pull
bash install.sh
```

脚本可以反复运行：没改过的文件自动更新；你改过的文件不会被覆盖，新版本放到 `~/.haoge-skill-kit/待合并/` 供比对；从不删除文件。装完或更新后重开 Claude Code / Codex。

## 使用

每个技能的一句话用途、怎么叫出来，见 [使用说明.md](使用说明.md)。

本仓库不含任何账号、密码或密钥；用到需要登录的平台时，请自己登录。
