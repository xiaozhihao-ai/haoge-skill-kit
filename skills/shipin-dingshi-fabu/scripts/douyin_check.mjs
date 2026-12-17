// 抖音作品管理只读核对：列出顶部作品的时间、标题、状态（定时发布中 / 已发布 / 审核中…）。
// 用法：globalThis.DY_SPACE = "抖音定时发布"; await import("file:///<本目录>/douyin_check.mjs");
const task = await taskSpace(globalThis.DY_SPACE ?? "抖音定时发布");
const page = task.page(globalThis.DY_PAGE ?? "p1");
await page.goto("https://creator.douyin.com/creator-micro/content/manage");
await page.waitForTimeout(7000);
const rows = await page.evaluate(() => {
  const t = document.body.innerText.split("导出数据")[1] || "";
  const out = [];
  const re = /\n(\d\d:\d\d)\n([^\n]{0,40})[^\n]*\n(?:[^\n]*\n){0,4}?(定时发布中|已发布|审核中|未通过|发布中[^\n]*|处理中[^\n]*)\n?(定时: [^\n]*)?/g;
  let m;
  while ((m = re.exec(t)) && out.length < 12) out.push([m[1], m[2], m[3], m[4] || ""].join(" | "));
  return { count: (document.body.innerText.match(/作品 \((\d+)\)/) || [])[1], out };
});
console.log(JSON.stringify(rows, null, 1));
