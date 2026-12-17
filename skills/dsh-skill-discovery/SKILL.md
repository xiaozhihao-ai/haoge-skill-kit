---
name: dsh-skill-discovery
description: 明明写好的 SKILL.md 却加载不到时用 — 比如 skill 工具回 "unknown or no longer available"，或本地技能一直不出现、不自动加载；用它确认文件系统技能提供方是否真的生效，并显式挂载一个技能。
---

## 何时用

- `skill <name>` 对磁盘上确实存在的 skill 报 `unknown or no longer available`；
- 新建/编辑 SKILL.md 后模型侧毫无变化，也没有技能目录刷新；
- 同时 `skill office-docx`（随包的 Office 技能）却能正常加载。

## 名词速查（术语看不懂先查这里）

| 术语 | 大白话 |
|---|---|
| skill provider（技能提供方） | 往系统里"供货"技能的插件；本地文件技能由 `dsh-skill-filesystem` 供货 |
| 随包技能 vs 本地文件技能 | 前者由插件代码直接注册（如 Office 技能）；后者靠扫描磁盘目录发现 |
| rank | 多个扫描根的优先级（项目级优先于用户级，数字越小越优先） |
| 状态 `inactive` / `schema` | 那行插件配置的状态：`inactive` = 没激活（于是不扫描任何目录）；`schema` = 已装载 |
| profile（这里是 DSH 的配置档） | 一组 DSH 插件配置，例如 `~/.dsh/profiles/desktop` |
| patch（`cordis.patch.yml`） | 给配置档追加/覆盖内容的补丁文件，就是改这个来补插件行 |
| live profile | 改动保存后立刻生效、不用重启的配置档 |
| 目录（catalog） | 系统发给模型的"现在有哪些技能"清单；清单不发，模型就永远不知道有技能 |
| 探针技能（probe） | 临时造一个最小技能，用来验证通道通不通；验完删掉 |

## 关键事实

DSH 里 skill 有两条互不相干的来源：

1. **随包技能**由插件直接 `ctx.skills.registerProvider(...)` 注册（Office 技能就是桌面端 `dsh-desktop-host` 直接 `ctx.plugin(officeSkills, {...})` 挂上的，配置由宿主算好）；
2. **本地文件技能**由 `@deepseek-ai/dsh-skill-filesystem` 提供，按 `<name>/SKILL.md` 或 `<name>.md` 扫描下面这些根：

| rank | 来源 | 路径 |
|---|---|---|
| 100 | project-dsh | `<项目根>/.dsh/skills` |
| 200 | project-agents | `<项目根>/.agents/skills` |
| 300 | custom | 配置 `customSkillDirs` |
| 400 | user-dsh | `~/.dsh/skills` |
| 500 | user-agents | `~/.agents/skills` |
| 600 | bundled | `$DSH_BUNDLED_SKILL_DIR` / 配置 `bundledSkillDir` |

`<项目根>` = 最近的含 `.git` 的祖先目录，没有则用 cwd。**只扫一层**，不认嵌套 `**/SKILL.md`。

## 诊断步骤

1. 先做对照：`skill office-docx`。
   - 对照成功、本地 skill 失败 → 注册表与 `skill` 工具是好的，问题在 filesystem provider。
2. 查 provider 行是否活着（Host Config inspector）：

   ```
   cordis_inspect_query(platform="host", provider="Config", method="listConfigs",
                        input={"name": "@deepseek-ai/dsh-skill-filesystem"})
   ```

   - 状态 `inactive` → 这一行**没有激活**，任何根目录都不会被扫描。这就是根因。
   - 出现 `...-local` 之类你在 profile patch 里加的行且状态为 `schema` → 已装载。
3. 别浪费时间在这几件事上（都试过、都不解决问题）：
   - 把用户根临时移走（排除“坏根拖垮整次 list()”）；
   - 反复重建文件、换平铺/目录两种形态、跨多个模型步骤重试。

## 修复：显式挂一个 host-plane provider

原因是 web 组合把主平面的 `skill-filesystem` 行禁用（"presets own local discovery"），
而 preset 里的那一行常常没有激活。直接在 profile patch 里补一行（`dshHome` 与
`agentsHome` 都给，别依赖默认值）：

```yaml
# ~/.dsh/profiles/desktop/cordis.patch.yml 末尾追加
- insert:
    - id: skill-filesystem-local
      name: "@deepseek-ai/dsh-skill-filesystem"
      config:
        providerName: filesystem-local
        dshHome: /Users/<you>/.dsh
        agentsHome: /Users/<you>/.agents
```

这个 profile 是 live 的：保存后当场生效，**不用重启**——再用步骤 2 复查会出现新的
`include:skill-filesystem-local` 行，然后 `skill <name>` 应能加载。

## 验证

```bash
printf -- '---\nname: verify-probe\ndescription: Temporary probe skill.\n---\n\nprobe\n' > ~/.dsh/skills/verify-probe.md
```

然后 `skill verify-probe`：能返回 `<skill_content>` 就成了。验完把探针删掉。

## 坑

- **根里不能放 `README.md`**：`<root>/<name>.md` 也算 skill，缺 frontmatter 的文件会被静默跳过（只在宿主日志里留 warning，模型侧只看到“unknown”，分不清“不存在”和“写坏了”）。
- `description` 是唯一的路由面（模型只看到 `name` + `description`，默认截断 500 字符）；`whenToUse` 不进目录。
- **技能目录（catalog）可能仍然不发布**，此时 `skill <name>` 能加载、但模型永远不知道有哪些 skill。判据很硬：模型自己收到的 `<available_skills>` 块（或会话日志里 `kind: "skill-catalog"` 的用户消息）一次都没有。定位方法：
  - `tool-skill` 只在“当前可见的 `skill` 工具就是自己注册的那个定义实例”时才发布目录（`ctx.tools.get("skill", agent) === skillTool`）。身份不符 → 目录静默不发布。
  - 排除“快照不完整”这条：随包 Office provider 的 `list()` 返回纯数组（`complete: true`）且注册后至少 3 个模型可调用 skill，若仍无目录，就不是完整性门，而是工具身份门。
  - 常见成因是 `skill` 工具被重复挂载（两个 `tool-skill` 实例互相遮蔽）。**先重启一次再看目录**；仍无则用下面的兜底。
- **兜底（推荐常备）**：`agent-instructions` 会注入用户全局 `~/.dsh/AGENTS.md` 与项目级 `AGENTS.md`，且文件改动当步刷新。在里面写一句“收尾时先加载 skill-capture”，就不依赖技能目录了——写完可在下一步的 system-reminder 里直接确认已注入。
- 写坏的 skill 不会报错，只会消失；写完务必 `skill <name>` 自检一次。
