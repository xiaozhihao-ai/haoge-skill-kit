# 新 Mac 装机指南

一步步在新苹果电脑上装好 4 个 AI 工具，最后装上本仓库的技能包：

1. Antigravity（反重力，Google 出品）
2. Claude：Claude 桌面版 + Claude Code（命令行）
3. Codex（OpenAI 出品）：桌面版或命令行版
4. Orca（同时管理多个 AI 助手的桌面软件）
5. 技能包（本仓库的 `install.sh`）

所有下载地址都是各家官网或官方 GitHub，2026-12-17 逐个打开核实过。网页改版时，以官网当前页面为准；**不要从第三方网站、网盘或别人转发的安装包安装**。

> **登录、付费、订阅这几步，一律由你本人完成。** 本指南不提供、也不需要任何别人的账号。每个软件用哪种账号、买不买套餐，你自己决定。

---

## 第 0 步：先看清楚你的电脑

1. 点屏幕左上角苹果图标 →「关于本机」。
2. 看「芯片」一行：
   - 写着 **Apple M1 / M2 / M3 / M4 / M5……**：你是 **Apple 芯片**（下文选「Apple Silicon」版本）。
   - 写着 **Intel**：你是 **Intel 芯片**（下文选「Intel」或「x64」版本）。
3. 看「macOS」版本：建议 **macOS 13（Ventura）或更新**（Antigravity、Claude Code 要求 13，Orca 要求 13.4）。更老的先在「系统设置 → 通用 → 软件更新」里升级。

打开「终端」：启动台搜索「终端」（Terminal）。下文灰色框里的命令都复制到终端里运行。

## 第 1 步：前置工具

| 工具 | 要不要装 | 用来干什么 |
|---|---|---|
| 命令行开发者工具（含 git） | **要** | 下载技能包、Claude Code 和 Codex 改代码都要用 git |
| Homebrew | 可选，不装也行 | 以后装别的软件方便；本指南的步骤都不依赖它 |
| Node.js | 可选，不装也行 | 本指南用官方「一键安装」方式装 Claude Code 和 Codex 命令行，不需要 Node.js |

**装命令行开发者工具（含 git）：**

```bash
xcode-select --install
```

弹出窗口点「安装」，等几分钟。装完验证：

```bash
git --version
```

能看到 `git version 2.xx` 就好了。（git 官方 Mac 说明页：https://git-scm.com/downloads/mac ）

**（可选）装 Homebrew**：打开官网 https://brew.sh ，复制首页那一行安装命令到终端运行，中途要输入这台 Mac 的开机密码（由你本人输入）。装完运行 `brew --version` 能看到版本号即可。

**（可选）装 Node.js**：只有以后某个工具明确要求时再装，从官网 https://nodejs.org/en/download 下载 macOS 安装包。装完运行 `node --version`。

## 第 2 步：Antigravity（反重力）

- 官方下载页：https://antigravity.google/download
- 在页面里找「Antigravity App」，按芯片选：
  - Apple 芯片 →「Download for Apple Silicon」
  - Intel 芯片 →「Download for Intel」
- 要求：macOS 13 或更新，两种芯片都支持。

**安装**：双击下载的 `Antigravity.dmg`，把 Antigravity 图标拖进「应用程序」文件夹。第一次打开如果提示「来自互联网」，点「打开」。

**登录**：打开后按提示登录 Google 账号。**这一步由你本人完成。**

**验证**：在「应用程序」里能打开 Antigravity，看到主界面；菜单栏「Antigravity → 关于 Antigravity」能看到版本号。

## 第 3 步：Claude 桌面版

- 官方下载页：https://claude.com/download （旧地址 https://claude.ai/download 会自动跳到这里）
- 选「macOS」下载。Mac 版是通用安装包，**Apple 芯片和 Intel 都能用**。

**安装**：双击下载的 dmg，把 Claude 拖进「应用程序」。

**登录与套餐**：打开后登录 Claude 账号；要不要订阅付费套餐，**由你本人决定并完成**。

**验证**：打开 Claude，能看到对话界面，发一句「你好」能收到回复。

## 第 4 步：Claude Code（命令行）

- 官方安装说明：https://code.claude.com/docs/en/setup
- 要求：macOS 13 或更新，Apple 芯片和 Intel 都支持。官方一键安装方式**不需要 Node.js**。

**安装**（终端运行）：

```bash
curl -fsSL https://claude.ai/install.sh | bash
```

装完关掉终端再开一个新的。

**验证**：

```bash
claude --version
```

能看到版本号就装好了。再运行 `claude doctor` 可以检查安装是否健康。

**登录**：在任意文件夹运行 `claude`，按提示在浏览器里登录。**登录和订阅由你本人完成。**

## 第 5 步：Codex

Codex 有两种，按芯片选：

| 你的芯片 | 装哪个 |
|---|---|
| Apple 芯片 | 桌面版（推荐）+ 命令行版（可选） |
| Intel | 只装命令行版（桌面版目前只有 Apple 芯片版本） |

### 5A. Codex 桌面版（仅 Apple 芯片）

- 官方页面：https://developers.openai.com/codex/app （会跳到 OpenAI 的 learn.chatgpt.com 说明页）
- 点页面上的「Download for macOS (Apple Silicon)」。

**安装**：双击 `Codex.dmg`，把 Codex 拖进「应用程序」。

**登录**：打开后选择用 ChatGPT 账号登录。**登录和套餐由你本人完成。**

**验证**：打开 Codex，能看到项目和对话界面。

### 5B. Codex 命令行版（两种芯片都可以）

- 官方安装说明：https://developers.openai.com/codex/cli
- 官方一键安装方式**不需要 Node.js**。

**安装**（终端运行）：

```bash
curl -fsSL https://chatgpt.com/codex/install.sh | sh
```

装完关掉终端再开一个新的。

**验证**：

```bash
codex --version
```

能看到版本号就装好了。第一次运行 `codex` 会让你登录，**由你本人完成**。

## 第 6 步：Orca

- 官网：https://orca.dev
- 官方 GitHub 发布页：https://github.com/stablyai/orca/releases/latest
- 按芯片下载：
  - Apple 芯片：`orca-macos-arm64.dmg`
  - Intel 芯片：`orca-macos-x64.dmg`
- 要求：macOS 13.4 或更新。

**安装**：双击 dmg，把 Orca 拖进「应用程序」。

**连接 AI 助手**：Orca 使用你自己已经装好、登录好的 Claude Code、Codex、Antigravity 等，所以最好最后装它。需要登录或授权的地方**由你本人完成**。

**验证**：打开 Orca，能看到主界面；菜单栏「Orca → 关于 Orca」能看到版本号。

## 第 7 步：装技能包

先在本仓库首页点绿色的「Code」按钮，复制仓库地址（https 开头），然后终端运行（把 `<仓库地址>` 换成刚复制的）：

```bash
cd ~/Downloads
git clone <仓库地址>
cd haoge-skill-kit
bash install.sh --dry-run
bash install.sh
```

- 先演练（`--dry-run`）不写入任何文件，确认没问题再正式装。
- 技能会装到 `~/.claude/skills/` 和 `~/.agents/skills/`。
- **验证**：

  ```bash
  ls ~/.claude/skills | wc -l
  ls ~/.agents/skills | wc -l
  ```

  两个数字都是 55 就装好了。

- 装完**重开** Claude Code、Codex、Orca，让它们读到新技能。
- 每个技能怎么用，看本仓库的 [使用说明.md](使用说明.md)。
- 以后更新：`cd ~/Downloads/haoge-skill-kit && git pull && bash install.sh`。

## 常见问题

- **提示「无法打开，因为无法验证开发者」**：在「系统设置 → 隐私与安全性」页面底部点「仍要打开」。只对上面官网下载的软件这么做。
- **终端提示 `command not found: claude` 或 `codex`**：关掉终端重新开一个；还不行，重新跑一遍对应的安装命令。
- **下载很慢或打不开官网**：网络问题请自行处理，不要改用来路不明的安装包。
