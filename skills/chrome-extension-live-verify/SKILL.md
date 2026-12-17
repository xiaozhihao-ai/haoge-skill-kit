---
name: chrome-extension-live-verify
description: 要在本机 Chrome 上真机验证或驱动一个未打包扩展时用 — 替用户点「重新加载」、在扩展面板里点按钮跑端到端、核对落盘产物，或排查 SPA 里扩展「读不到数据 / 表单未渲染」。涵盖 AppleScript 的 JS 通道被 Chrome 重启重置或没有辅助访问权限时改用 CDP（拷贝 profile + 调试端口 + 零依赖 WebSocket 客户端）、同一域名多账号用「多开实例」、vxe-table 虚拟滚动与冻结列拆表，以及导出插件静默丢数据的缺陷清单
---

## 何时用

- 交付了 Chrome 扩展（MV3、未打包）后要**真机验证**，而不是只跑单测；
- 要让扩展自己重载、要在面板 DOM 上点按钮、要轮询面板状态；
- 后台标签页里的重 SPA 报「表单未渲染」「读不到数据」；
- 页面表格是 vxe-table（虚拟滚动 + 冻结列克隆表），扩展只读到一屏行数。

## 名词速查（术语看不懂先查这里）

| 术语 | 大白话 |
|---|---|
| AppleScript / `osascript` | macOS 自带的脚本接口，能让别的程序指挥 Chrome 干活 |
| `execute … javascript` | 通过 AppleScript 在网页里直接跑一段 JS，并把结果取回来 |
| 未打包扩展 | 用「加载已解压的扩展程序」装进来的插件（不是从应用商店装的） |
| profile（配置目录） | Chrome 的「个人数据文件夹」：登录 cookie、已装插件、扩展存储都在里面 |
| `--user-data-dir` | 启动 Chrome 时指定用哪个配置目录（换个目录 = 换一套登录态） |
| `--remote-debugging-port` | 调试端口：给 Chrome 开个「遥控入口」，外部程序可以连进去指挥它 |
| CDP（Chrome DevTools Protocol） | Chrome 的遥控协议，按 F12 开发者工具用的就是它 |
| WebSocket | 一条双向长连接，用来持续收发遥控指令 |
| `Runtime.evaluate` | CDP 指令：在页面里执行 JS 并把返回值取出来 |
| `chrome.storage` | 扩展自己的本机存储（保存的账号密码就放这儿） |
| shadow DOM | 网页内部「套娃」结构，普通查元素的方式取不到里面的按钮，要逐层进 `shadowRoot` |
| `getClientRects()` | 判断元素有没有真的渲染出来（有没有实际尺寸）——后台标签页里可能全是空的 |
| `scrollTop` / `scrollHeight` / `clientHeight` | 已经滚到哪 / 全部内容多高 / 可视区域多高 |
| vxe-table / 虚拟滚动 | 一种前端表格组件；为省性能，只把「当前看得见的那几行」放进页面 |
| 冻结列 | 表格左侧固定不动的列；在页面里其实是**另一张克隆表** |
| MV3（Manifest V3） | 新版 Chrome 扩展规范 |
| `sha256` / `bytes` | 文件指纹和字节数，用来确认「下载到的文件」和「回执记录的」是同一个 |
| SPA | 单页应用：整站只有一个页面，换页只是局部刷新 |

## 前置检查（别假设，先验）

1. AppleScript 通道：`osascript -e 'tell application "Google Chrome" to return URL of tabs of window 1'` 有输出。
2. Chrome 的 **View > Developer > Allow JavaScript from Apple Events** 必须打开，否则 `execute … javascript` 静默失败。
3. 从 profile 读出扩展 ID 与加载路径（**不要猜**）：

```bash
python3 - <<'PY'
import json, glob, os
base = os.path.expanduser('~/Library/Application Support/Google/Chrome')
for p in glob.glob(base + '/*/Secure Preferences'):
    try: d = json.load(open(p, encoding='utf-8'))
    except Exception: continue
    for k, v in d.get('extensions', {}).get('settings', {}).items():
        if v.get('location') == 4:      # 4 = 未打包
            print(k, v.get('path'))
PY
```

未打包扩展的 ID 由**绝对路径**派生：升级要**原位覆盖文件**，不要改目录名或换目录，否则 ID 变、`chrome.storage` 里已保存的账号密码全丢。

## 通道选择：优先 CDP，AppleScript 只当备用

AppleScript 的 `execute javascript` 有个致命限制：Chrome **每次重启都会把「允许 Apple 事件中的 JavaScript」重置为关闭**（偏好文件里写着 `allow_javascript_apple_events: true` 也没用，以内存态为准）；而想用菜单把它点回来，又需要 macOS 辅助访问权限（会报 `osascript 不允许辅助访问`，-1719）。所以用户一重启 Chrome，这条路就断了。

**CDP 通道（推荐，全程不需要用户点任何东西）**：Chrome 只禁止「默认 profile 目录 + 调试端口」，自定义 `--user-data-dir` 是允许的 —— 拷一份 profile、用自定义目录启动即可拿到调试端口，而且**自带用户的登录会话与已装扩展**：

```bash
# 1. 拷贝 profile（rsync = 增量拷贝工具；Singleton 是「此目录正被占用」的锁文件，必须排除）
rsync -a --exclude 'Singleton*' --exclude '*/Singleton*' \
  "$HOME/Library/Application Support/Google/Chrome/" /tmp/dsh-cdp-profile/
# 2. 用自定义配置目录 + 调试端口另起一个实例（open -na = 再开一个独立实例；可与用户在用的 Chrome 并存）
open -na "Google Chrome" --args --user-data-dir=/tmp/dsh-cdp-profile \
  --remote-debugging-port=9250 --no-first-run --no-default-browser-check about:blank
# 3. 开标签页 / 列目标（调试端口自带两个 HTTP 接口：/json/new 开新标签页、/json/list 列标签页；新版 Chrome 必须用 PUT）
curl -s -X PUT "http://127.0.0.1:9250/json/new?chrome-extension://<ID>/panel.html"
curl -s "http://127.0.0.1:9250/json/list"
```

Node ≥22 自带全局 `WebSocket`，可直接写零依赖客户端：连 `webSocketDebuggerUrl` → `Runtime.evaluate {expression, returnByValue:true, awaitPromise:true}`。浏览器级命令（`Browser.getWindowForTarget` / `Browser.setWindowBounds`）要用 `/json/version` 里的 browser WS URL —— 用它把窗口摆到屏幕半边，就实现了「分屏操作、不影响用户工作」。

拷贝 profile 的注意点：cookie 由 macOS Keychain 的 Chrome Safe Storage 密钥加密，**同机拷贝仍能解密**；`chrome.storage`、扩展注册、站点会话都在副本里，所以副本内的写入**不会**污染用户真实 profile（反过来也意味着你在副本里做的绑定，用户自己的 Chrome 里没有，需要告诉他或让他补点一次）。

**同一域名两个账号不能并存**（例如两个后台共用同一个仓储系统域名）：再拷一份 profile、再起一个实例（`--remote-debugging-port=9251`），各自持有一个会话。这比依赖扩展「先登出再重登」可靠得多 —— 后者的退出入口常常定位不到。

## 步骤

1. **在页面里跑 JS**：把 JS 写到临时文件，避免引号地狱。

```bash
osascript - "$JSFILE" <<'EOF'
on run argv
  set jsCode to read (POSIX file (item 1 of argv)) as «class utf8»
  tell application "Google Chrome"
    tell window 1
      repeat with t in tabs
        if (URL of t) contains "目标URL片段" then return execute t javascript jsCode
      end repeat
    end tell
  end tell
end run
EOF
```

   读**当前活动标签**：`execute (active tab of window 1) javascript jsCode`；
   标签不存在：`make new tab at end of tabs with properties {URL:"…"}` 后 `delay 2` 再执行。
   JS 一律包 `(() => { try { … } catch (e) { return 'JSERR: ' + e.message } })()`：Chrome 遇到异常只返回 `missing value`，没有 try 就没有线索。

2. **让扩展自己重载**（不必人手点）：在 `chrome://extensions` 里走 shadow DOM 点该卡片的「重新加载」：

```js
const items = [];
const collect = r => { r.querySelectorAll('*').forEach(e => { if (e.tagName.toLowerCase() === 'extensions-item') items.push(e); if (e.shadowRoot) collect(e.shadowRoot); }); };
collect(document);
const it = items.find(x => x.id === '<扩展ID>');
it.shadowRoot.getElementById('dev-reload-button').click();
```

   验证：重新列一遍各 item 的 `shadowRoot.textContent`，看版本号是否真的变了（卡片上显示的才是 Chrome 内存里的版本）。

3. **在扩展面板里跑业务流程**：面板是扩展页，用第 1 步在 `chrome-extension://<ID>/panel.html` 里 `…querySelectorAll('button')` 找到按钮 `.click()`，再轮询面板 DOM 读状态/进度。

4. **核对产物，而不是只看界面**：找到下载目录里的文件，用回执里记录的 `bytes` 与 `sha256` 跟磁盘文件比对，再校验行数、列数、关键列是否非空。

## 坑

- **注入上下文是隔离世界**：`typeof chrome.runtime === 'undefined'`，用不了 `chrome.*`，所以不能靠 `chrome.runtime.reload()` 自触发重载；但 DOM 事件会触发页面自己的监听器，**点按钮有效**。
- **改了磁盘 ≠ 扩展生效**：`chrome://extensions` 显示的是内存里的旧 manifest，必须点「重新加载」。扩展页（panel.html/panel.js）在新开标签时会读磁盘，但 manifest 版本要重载才更新。
- **后台标签页会骗你**：扩展用 `chrome.tabs.create({active:false})` 开的标签里，重 SPA 启动被节流，`getClientRects()` 可能为空 → 基于可见性的检测（登录表单、表格）误判「未渲染」。先让扩展在前台接管标签（用户界面里的「登录/查看」按钮就是干这个的），或延长等待，再下结论。
- **填了表单要确认真的提交**：SPA 刚渲染时点「登录」可能是空炮（字段随后被重置、页面毫无报错）。等页面 settle 后填+点就成功。要自动化就必须「点击后验证 + 重试」，不能点完就傻等。
- **陈旧页面会被误判成「账号不对」**：SPA 在切换账号**之前**渲染好的标签页，URL 已经等于目标页，扩展就不会重新导航，于是读到旧账号 → 判成身份不符 → 转去调网站的退出入口（往往还定位不到）→ 报「请退出当前账号再登录」。碰到这类报错先怀疑页面陈旧：**身份核对不通过时先 `chrome.tabs.reload()` 再核对一次**，确认仍不符才走登出重登。
- **空表快照会被当成一页数据**：表格翻页常先清空再重填，「连续 N 次采样相同就算稳定」的判据会把 0 行当成稳定页，**静默丢掉整页**（页面总数 743、只导出 693）。除 `total===0` 外，0 行不算稳定。
- **重载扩展后**：扩展页（panel.html 等）在新开标签时会重新读磁盘，但 manifest 版本要「重新加载」才更新；CDP 下同样在 `chrome://extensions` 里走 shadow DOM 点该卡片的「重新加载」，而且那里的 `Runtime.evaluate` 能直接用 `chrome.*`（chrome:// 是 WebUI 页面）。
- **vxe-table 三个坑**（`table.vxe-table--body`）：
  1. 滚动容器是 `.vxe-table--body-wrapper.body--wrapper`，不在 `.el-table__body-wrapper / .ant-table-body / .ivu-table-body` 之列；选择器漏了就等于「没找到可滚动容器」。
  2. **虚拟滚动**：如总数 19 行时 DOM 只保留约 11 行窗口，且**只改 `scrollTop` 不会重排**，必须 `el.dispatchEvent(new Event('scroll',{bubbles:true}))`；要**分段滚动 + 每步读行去重**才能拿全。
  3. **冻结列拆表**：主表前 N 列是空占位，真值在 `.vxe-table--body-wrapper.fixed-left--wrapper` 的克隆表里。按行号合并 `左克隆单元格 + 主表单元格.slice(左列数)`（表头以主表为准），否则导出里 SKU 列全空却报「成功」。
- **凭据卫生**：账号密码只写进扩展自己的 `chrome.storage.local`（面板的「账号设置」对话框），不要写进文档、安装包或长期留在临时脚本里；带过密码的临时 JS 用完立刻 `rm`。
- **不要绕过风控**：滑块/拼图类验证码交给真人完成，扩展只负责填表和等待；程序化破解属于绕过风控。

## 导出类插件：每轮跑完盯这几个数

1. 行数 == 页面总数（差一整页 = 空表或重复页竞态）
2. 关键列非空（冻结列没合并 → SKU 列全空却报「成功」）
3. 跨页重复 = 0
4. 结束复核：行集用**无序**比较（顺序抖动放行）；失败信息要给**差异列名与行数**，只给哈希等于没法定位
5. 回执 `bytes` / `sha256` == 磁盘文件
6. 改过共享代码后，非该类页面也要回归一遍

## 验证

- 版本四处一致：`manifest.json`、面板 HTML 顶部标识、content script 里的 version 常量、说明文档标题；打包后 `unzip -l` 的文件数与解压目录 `diff -rq` 一致（注意 `zip -r dir` 会多一个目录条目，用 `zip -Xq … dir/*` 才是纯文件条目）。
- 每次端到端跑完：回执 `bytes`/`sha256` == 磁盘文件；行数 == 页面总数；关键列非空；跨页重复为 0。
- 改共享代码后要**回归**其它入口：改动只对某类页面生效时，也要各跑一遍非该类页面的平台。
