// 抖音定时发布（一期一条）。在 ego 浏览器的脚本环境里运行（用到 taskSpace / page.cdp）。
// 安全默认：没有设置 globalThis.GO = true 时，只填表、做发前核对，停在「发布」按钮前，不点发布。

// 每期发布信息由调用方传入：globalThis.DY_ITEMS = { ep12: { video, v(3:4竖封面), h(4:3横封面), title(≤30字), desc, tags:[...], at:'YYYY-MM-DD HH:MM' } }
export const ITEMS = globalThis.DY_ITEMS || {};

const SHOT = globalThis.SHOT_DIR || "./shots/";  // 截图存放目录，可改

// Screenshots are evidence only; restore a minimized window and never fail the run on them.
async function shot(page, path) {
  try {
    const w = await page.cdp("Browser.getWindowForTarget", {});
    await page.cdp("Browser.setWindowBounds", { windowId: w.windowId, bounds: { windowState: "maximized" } });
    await page.waitForTimeout(500);
    await page.screenshot({ path });
  } catch (e) {
    console.log("screenshot skipped:", e.message.split("\n")[0]);
  }
}

// Fix the page's layout size regardless of the window (window can be shrunk by the user).
export async function bigViewport(page) {
  try { await page.cdp("Emulation.setDeviceMetricsOverride", { width: 1695, height: 900, deviceScaleFactor: 1, mobile: false }); } catch (e) { console.log("viewport:", e.message.split("\n")[0]); }
}
async function rectOfText(page, text, last = false) {
  return page.evaluate(({ text, last }) => {
    const nodes = [...document.querySelectorAll("*")].filter((n) => n.childElementCount === 0 && n.textContent.trim() === text && n.getBoundingClientRect().width > 0);
    const n = last ? nodes[nodes.length - 1] : nodes[0];
    if (!n) return null;
    const r = n.getBoundingClientRect();
    return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
  }, { text, last });
}

async function uploadCover(page, file, label) {
  const r = await rectOfText(page, "上传封面", true);
  if (!r) throw new Error("no 上传封面 button");
  const chooserP = page.waitForFileChooser({ timeout: 10000 });
  await page.mouse.click(r.x, r.y, { label });
  try {
    await (await chooserP).setFiles(file);
  } catch {
    // Fallback: hand the file to the cover dialog's own image input.
    const n = await page.evaluate(() => {
      document.querySelectorAll("#__cover_in").forEach((x) => x.removeAttribute("id"));
      const ins = [...document.querySelectorAll("input[type=file]")].filter((i) => /image/.test(i.accept));
      if (!ins.length) return 0;
      ins[ins.length - 1].id = "__cover_in";
      return ins.length;
    });
    if (!n) throw new Error("no cover image input");
    await page.setInputFiles("#__cover_in", [file]);
  }
  await page.waitForTimeout(5000);
}

export async function publish(key, { dryRun = !globalThis.GO } = {}) {
  const it = ITEMS[key];
  const task = await taskSpace(globalThis.DY_SPACE ?? "抖音定时发布");
  const page = task.page(globalThis.DY_PAGE ?? "p1");
  const log = (...a) => console.log(`[${key}]`, ...a);

  try {
    const w = await page.cdp("Browser.getWindowForTarget", {});
    await page.cdp("Browser.setWindowBounds", { windowId: w.windowId, bounds: { windowState: "maximized" } });
  } catch (e) { log("maximize skipped:", e.message.split("\n")[0]); }
  await bigViewport(page);
  try { await page.goto("https://creator.douyin.com/creator-micro/content/upload", { timeout: 45000 }); }
  catch (e) { if (!/PageNavigationTimeout|timed out/.test(String(e))) throw e; await page.waitForTimeout(5000); }
  await page.waitForSelector("input[type=file]", { state: "attached", timeout: 60000 });
  await page.waitForTimeout(2000);
  await page.setInputFiles("input[type=file]", [it.video]);
  await page.waitForSelector("input[placeholder*='填写作品标题']", { state: "visible", timeout: 180000 });
  await page.waitForTimeout(2000);

  await page.fill("input[placeholder*='填写作品标题']", it.title);
  await page.click("[contenteditable=true]", { label: "focus description editor" });
  await page.keyboard.insertText(it.desc);
  for (const tag of it.tags) {
    await page.keyboard.type(" #" + tag);
    await page.waitForTimeout(1200);
    await page.keyboard.press("Space");
    await page.waitForTimeout(500);
  }
  await page.keyboard.press("Escape");
  await page.mouse.click(1450, 300, { label: "click blank area to collapse topics" });
  await page.waitForTimeout(800);

  if (it.at !== "now") {  // "now" = 立即发布 (Douyin only allows schedules 2h+ ahead)
    // 页面推荐位置/活动多时“定时发布”会在可视区外，先滚到中间
    await page.evaluate(() => [...document.querySelectorAll("*")].find((n) => n.childElementCount === 0 && n.textContent.trim() === "定时发布")?.scrollIntoView({ block: "center" }));
    await page.waitForTimeout(800);
    await page.click("text=\"定时发布\"", { label: "choose scheduled publish" });
    await page.waitForTimeout(1200);
    await page.click("input[placeholder='日期和时间']", { label: "open schedule date input" });
    await page.keyboard.press("ControlOrMeta+a");
    await page.keyboard.type(it.at);
    await page.waitForTimeout(800);
    await page.keyboard.press("Enter");
    await page.waitForTimeout(800);
    await page.keyboard.press("Escape");
    await page.waitForTimeout(500);
  }
  log("filled; waiting upload");

  await page.waitForFunction(() => !/已上传：/.test(document.body.innerText) && /重新上传/.test(document.body.innerText), undefined, { timeout: 900000 });
  await page.waitForTimeout(3000);
  await finish(key, { dryRun });
}

export async function finish(key, { dryRun = !globalThis.GO } = {}) {
  const it = ITEMS[key];
  const task = await taskSpace(globalThis.DY_SPACE ?? "抖音定时发布");
  const page = task.page(globalThis.DY_PAGE ?? "p1");
  const log = (...a) => console.log(`[${key}]`, ...a);

  // covers (hover-to-open needs a visible window)
  await bigViewport(page);
  await shot(page, SHOT + key + "-before-covers.png");
  const dialogOpen = await page.evaluate(() => /设置竖封面/.test(document.body.innerText));
  if (!dialogOpen) await openCoverDialog(page);
  await page.waitForTimeout(2500);
  await uploadCover(page, it.v, "upload vertical cover");
  const hb = await rectOfText(page, "设置横封面", true);
  await page.mouse.click(hb.x, hb.y, { label: "switch to horizontal cover" });
  await page.waitForTimeout(2500);
  await uploadCover(page, it.h, "upload horizontal cover");
  await afterCovers(page, key);
  await submit(key, { dryRun });
}

async function openCoverDialog(page) {
  await page.evaluate(() => [...document.querySelectorAll("*")].find((n) => n.childElementCount === 0 && n.textContent.trim() === "竖封面3:4").scrollIntoView({ block: "center" }));
  await page.waitForTimeout(800);
  const card = await rectOfText(page, "选择封面");
  await page.mouse.move(card.x, card.y, { label: "hover vertical cover" });
  await page.waitForTimeout(500);
  await page.mouse.click(card.x, card.y, { label: "open vertical cover" });
  await page.waitForFunction(() => /设置竖封面/.test(document.body.innerText), undefined, { timeout: 20000 });
}

async function afterCovers(page, key) {
  await shot(page, SHOT + key + "-covers.png");
  const done = await rectOfText(page, "完成", true);
  await page.mouse.click(done.x, done.y, { label: "confirm covers done" });
  await page.waitForFunction(() => ![...document.querySelectorAll("*")].some((n) => n.childElementCount === 0 && /横封面预览/.test(n.textContent) && n.getBoundingClientRect().width > 0), undefined, { timeout: 90000 });
  await page.waitForTimeout(2000);
}

export async function submit(key, { dryRun = !globalThis.GO } = {}) {
  const it = ITEMS[key];
  const task = await taskSpace(globalThis.DY_SPACE ?? "抖音定时发布");
  const page = task.page(globalThis.DY_PAGE ?? "p1");
  const log = (...a) => console.log(`[${key}]`, ...a);
  await page.waitForFunction(() => /未见异常|发现异常|存在风险|不通过/.test(document.body.innerText), undefined, { timeout: 900000 }).catch(() => {});
  await page.waitForFunction(() => /封面效果检测通过|封面检测通过|封面[^\n]*不通过/.test(document.body.innerText) && !/封面检测中/.test(document.body.innerText), undefined, { timeout: 300000 }).catch(() => {});
  const st = await page.evaluate(() => {
    const t = document.body.innerText;
    return {
      title: document.querySelector("input[placeholder*='填写作品标题']").value,
      desc: document.querySelector("[contenteditable=true]").innerText,
      sched: document.querySelector("input[placeholder='日期和时间']")?.value,
      check: (t.match(/未见异常|发现异常[^\n]*|存在风险[^\n]*|封面效果检测通过|[^\n]*封面缺失/g) || []),
    };
  });
  log(JSON.stringify(st));
  await page.evaluate(() => [...document.querySelectorAll("*")].find((n) => n.childElementCount === 0 && n.textContent.trim() === "竖封面3:4").scrollIntoView({ block: "center" }));
  await page.waitForTimeout(600);
  await shot(page, SHOT + key + "-form.png");

  if (!st.check.includes("未见异常")) {
    log("ASSISTANT", await page.evaluate(() => { const t = document.body.innerText; const i = t.lastIndexOf("快速检测"); return t.slice(i, i + 300); }));
  }
  // Douyin's quick check only covers videos under 5 minutes; for longer ones that notice replaces 未见异常.
  const longVideo = await page.evaluate(() => /仅支持检测5分钟以内的视频/.test(document.body.innerText) && !/发现异常|存在风险/.test(document.body.innerText));
  const immediate = await page.evaluate(() => {
    const leaf = [...document.querySelectorAll("*")].find((n) => n.childElementCount === 0 && n.textContent.trim() === "立即发布");
    const box = leaf?.parentElement?.querySelector("input");
    return !!box?.checked && !document.querySelector("input[placeholder='日期和时间']");
  });
  const timeOk = it.at === "now" ? immediate : st.sched === it.at;
  const ok = st.title === it.title && timeOk &&(st.check.includes("未见异常") || longVideo) && st.check.includes("封面效果检测通过");
  if (!ok || dryRun) { log(ok ? "发前核对通过，停在「发布」前（真发请先人工看截图，再设 globalThis.GO = true 跑 submit）" : "发前核对没通过，不发布，请看截图"); return; }

  const pb = await page.evaluate(() => {
    const b = [...document.querySelectorAll("button")].find((x) => x.innerText.trim() === "发布");
    b.scrollIntoView({ block: "center" });
    const r = b.getBoundingClientRect();
    return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
  });
  await page.waitForTimeout(800);
  await page.mouse.click(pb.x, pb.y, { label: "publish scheduled" });
  await page.waitForURL(/content\/manage/, { timeout: 120000 }).catch(() => {});
  await page.waitForTimeout(3000);
  const url = await page.url();
  if (!/content\/manage/.test(url)) {
    await shot(page, SHOT + key + "-after.png");
    log("NOT REDIRECTED", url, "see", SHOT + key + "-after.png");
    return;
  }
  await page.waitForTimeout(3000);
  const top = await page.evaluate(() => document.body.innerText.split("导出数据")[1]?.slice(0, 260));
  log("RESULT", top.replace(/\n/g, " | "));
}
