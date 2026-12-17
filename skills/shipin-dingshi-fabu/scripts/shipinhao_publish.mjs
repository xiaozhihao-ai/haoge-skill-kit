// 视频号定时发表（一条）。在 ego 浏览器的脚本环境里运行（用到 taskSpace / page.cdp）。
// 前提：视频号助手已在这个任务空间的标签页里扫码登录（登录由账号主人本人扫码）。
// 安全默认：没有设置 globalThis.GO = true 时，只填表、截图，停在「发表」按钮前，不点发表。
// 用法：
//   globalThis.SPH = { space: "视频号发布", page: "p1", video: "成片.mp4", cover34: "封面3比4.jpg",
//                      desc: "描述", tags: ["话题1","话题2"], shortTitle: "短标题（不能有逗号）",
//                      at: "19:00",          // 只填时间 = 当天；排未来日期见技能说明
//                      original: false };    // true 才勾「声明原创」——协议要你自己读过同意
//   await import("file:///<本目录>/shipinhao_publish.mjs");
const S = globalThis.SPH;
const task = await taskSpace(S.space ?? "视频号发布");
const page = task.page(S.page || "p1");
try { await page.cdp("Emulation.setDeviceMetricsOverride", { width: 1695, height: 900, deviceScaleFactor: 1, mobile: false }); } catch {}
const shot = async (n) => { try { await page.screenshot({ path: (globalThis.SHOT_DIR || "./shots/") + n }); } catch {} };

// 1) 查重：内容管理里不能已有同描述
await page.click("text=\"视频\" >> nth=0", { label: "open video list" }).catch(() => {});
await page.waitForTimeout(5000);
if ((await page.url()).includes("login")) throw new Error("视频号登录已失效，请账号主人在该标签页扫码");
const listText = await page.evaluate(() => document.body.innerText);
if (listText.includes(S.desc.slice(0, 16))) throw new Error("已存在同内容视频，停止");

// 2) 发表视频 → 上传 + 描述 + 话题 + 短标题（表单在 shadow DOM，ego 选择器可穿透）
if (/[,，]/.test(S.shortTitle || "")) throw new Error("短标题不能有逗号，改成空格");
await page.click("text=发表视频", { label: "open publish video" });
await page.waitForTimeout(6000);
await page.setInputFiles("input[type=file][accept*=video]", [S.video]);
await page.waitForTimeout(3000);
await page.click(".input-editor", { label: "focus description" });
await page.keyboard.insertText(S.desc);
for (const tag of S.tags || []) { await page.keyboard.type(" #" + tag); await page.waitForTimeout(900); await page.keyboard.press("Space"); }
await page.fill("input[placeholder*='填写短标题']", S.shortTitle);

// 3) 定时：选“定时”，日期面板底部的“时间”框可直接输入 HH:MM（按页面时区！先跑 new Date().toString() 看时区）
await page.click("text=\"定时\"", { label: "choose scheduled publish" });
await page.waitForTimeout(1200);
await page.click("input[placeholder='请选择发表时间']", { label: "open time picker" });
await page.waitForTimeout(1000);
await page.mouse.move(1550, 300, { label: "move over page" });
await page.mouse.wheel(0, 400, { label: "reveal time row" });
await page.waitForTimeout(800);
const tf = await page.evaluate(() => { const i = [...document.querySelectorAll("input")].find((i) => /^\d\d:\d\d$/.test(i.value) && i.getBoundingClientRect().y > 600); if (!i) return null; const r = i.getBoundingClientRect(); return { x: r.x + 40, y: r.y + r.height / 2 }; });
if (tf) {
  await page.mouse.click(tf.x, tf.y, { label: "focus time field" });
  await page.keyboard.press("ControlOrMeta+a");
  await page.keyboard.type(S.at, { delay: 80 });
  await page.keyboard.press("Enter");
}
await page.mouse.click(1550, 250, { label: "close picker" });
await page.waitForTimeout(800);
await shot("sph-time.png");

// 4) 封面：悬停封面预览 → 编辑 → “上传封面” → 确认
await page.mouse.wheel(0, -2000, { label: "scroll to top" });
await page.waitForTimeout(800);
const cv = await page.evaluate(() => { const n = [...document.querySelectorAll("*")].find((n) => n.childElementCount === 0 && n.textContent.trim() === "封面预览" && n.getBoundingClientRect().width > 0); const r = n.getBoundingClientRect(); return { x: r.x + 125, y: r.y + 45 }; });
await page.mouse.move(cv.x, cv.y, { label: "hover cover" });
await page.waitForTimeout(500);
await page.mouse.click(cv.x, cv.y + 40, { label: "edit cover" });
await page.waitForTimeout(3000);
const up = await page.evaluate(() => { const n = [...document.querySelectorAll("*")].filter((n) => n.childElementCount === 0 && n.textContent.trim() === "上传封面" && n.getBoundingClientRect().width > 0).pop(); const r = n.getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y - 30 }; });
const cp = page.waitForFileChooser({ timeout: 8000 });
await page.mouse.click(up.x, up.y, { label: "upload cover image" });
try { await (await cp).setFiles(S.cover34); } catch { await page.setInputFiles("input[type=file][accept*=image]", [S.cover34]); }
await page.waitForTimeout(4000);
await page.click("text=\"确认\"", { label: "confirm cover" }).catch(() => {});
await page.waitForTimeout(2500);

// 5) 声明原创（可选）：只有 S.original === true 才勾，协议内容请账号主人自己读过
await page.mouse.wheel(0, 2000, { label: "scroll to bottom" });
await page.waitForTimeout(800);
if (S.original === true) {
  const oc = await page.evaluate(() => { const n = [...document.querySelectorAll("*")].find((n) => n.childElementCount === 0 && n.textContent.trim() === "声明原创" && n.getBoundingClientRect().width > 0); const r = n.getBoundingClientRect(); return { x: r.x + 95, y: r.y + r.height / 2 }; });
  await page.mouse.click(oc.x, oc.y, { label: "tick declare original" });
  await page.waitForTimeout(2000);
  const ag = await page.evaluate(() => { const n = [...document.querySelectorAll("*")].find((n) => n.childElementCount === 0 && n.textContent.includes("我已阅读并同意") && n.getBoundingClientRect().width > 0); if (!n) return null; const r = n.getBoundingClientRect(); return { x: r.x - 10, y: r.y + r.height / 2 }; });
  if (ag) {
    await page.mouse.click(ag.x, ag.y, { label: "agree original terms" });
    await page.waitForTimeout(500);
    await page.click("text=\"声明原创\" >> nth=-1", { label: "confirm declare original" }).catch(() => {});
    await page.waitForTimeout(1500);
  }
}
await shot("sph-before-publish.png");

// 6) 发表（定时）：默认不点，先人工看 sph-before-publish.png
if (globalThis.GO !== true) {
  console.log("已填好，停在「发表」前。请看截图 sph-before-publish.png，核对无误后设 globalThis.GO = true，再在页面上点发表（或重跑本步）。");
} else {
  await page.click("button:text-is(\"发表\")", { label: "publish scheduled" });
  await page.waitForTimeout(6000);
  console.log({ url: await page.url() });
  await shot("sph-after.png");
}
