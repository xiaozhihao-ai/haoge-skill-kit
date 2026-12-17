#!/usr/bin/env python3
"""公众号公开文章抓成 Markdown + JSON。用法见同目录 SKILL.md。"""
import argparse, datetime as dt, json, os, re, sys, time, urllib.request
from lxml import html as LH

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def get(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://mp.weixin.qq.com/"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
    return data if binary else data.decode("utf-8", "replace")


def safe(name):
    return re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", name).strip()[:80] or "未命名"


def text_of(el):
    return re.sub(r"\s+", " ", el.text_content()).strip()


def inline(el):
    """段落内文字，保留加粗。"""
    parts = []
    if el.text:
        parts.append(el.text)
    for ch in el:
        t = inline(ch)
        if ch.tag in ("strong", "b") and t.strip():
            t = f"**{t.strip()}**"
        if ch.tag == "br":
            t = "\n"
        parts.append(t)
        if ch.tail:
            parts.append(ch.tail)
    return "".join(parts)


def to_md(content, imgs):
    out = []
    for el in content.iter():
        if el.tag == "img":
            src = el.get("data-src") or el.get("src") or ""
            if src.startswith("http"):
                imgs.append(src)
                out.append(f"![图{len(imgs)}]({src})")
        elif el.tag in ("h1", "h2", "h3", "h4"):
            t = text_of(el)
            if t:
                out.append("## " + t)
        elif el.tag in ("p", "section") and not el.xpath(".//p|.//section|.//h1|.//h2|.//h3"):
            t = re.sub(r"[ \t ]+", " ", inline(el)).strip()
            if t:
                out.append(t)
        elif el.tag == "blockquote":
            t = text_of(el)
            if t:
                out.append("> " + t)
    # 去掉连续重复（嵌套结构偶尔重复取到）
    dedup = []
    for x in out:
        if not dedup or dedup[-1] != x:
            dedup.append(x)
    return "\n\n".join(dedup)


def grab(url, outdir, with_img):
    page = get(url)
    if "环境异常" in page or "完成验证" in page:
        raise RuntimeError("遇到验证页，停止（不绕过验证）")
    doc = LH.fromstring(page)
    title = (doc.xpath('string(//meta[@property="og:title"]/@content)') or doc.xpath("string(//h1)")).strip()
    account = doc.xpath('string(//*[@id="js_name"])').strip()
    author = doc.xpath('string(//meta[@name="author"]/@content)').strip()
    m = re.search(r'var ct\s*=\s*"?(\d{9,11})', page) or re.search(r'create_time\s*[:=]\s*[\'"]?(\d{9,11})', page)
    when = dt.datetime.fromtimestamp(int(m.group(1)), dt.timezone(dt.timedelta(hours=8))).strftime("%Y-%m-%d %H:%M") if m else ""
    box = doc.xpath('//*[@id="js_content"]')
    if not box:
        raise RuntimeError("页面里没有正文（可能已删除或不是文章页）")
    imgs = []
    body = to_md(box[0], imgs)
    words = len(re.sub(r"!\[.*?\]\(.*?\)|[\s#>*]", "", body))
    name = safe(title)
    os.makedirs(outdir, exist_ok=True)
    if with_img and imgs:
        imgdir = os.path.join(outdir, name + "_图片")
        os.makedirs(imgdir, exist_ok=True)
        for i, u in enumerate(imgs, 1):
            ext = re.search(r"wx_fmt=(\w+)", u)
            fn = f"{i:02d}.{ext.group(1) if ext else 'jpg'}"
            try:
                with open(os.path.join(imgdir, fn), "wb") as f:
                    f.write(get(u, binary=True))
                body = body.replace(f"]({u})", f"]({name}_图片/{fn})", 1)
            except Exception as e:  # 单张图失败不影响全文
                print(f"  图 {i} 下载失败：{e}", file=sys.stderr)
            time.sleep(0.3)
    head = f"# {title}\n\n> 来源：{account or '未知公众号'}｜作者：{author or '未署名'}｜发布：{when or '未知'}｜原文：{url}\n\n---\n\n"
    md_path = os.path.join(outdir, name + ".md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(head + body + "\n")
    meta = {"标题": title, "公众号": account, "作者": author, "发布时间": when, "链接": url,
            "正文字数": words, "图片数": len(imgs), "抓取时间": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "文件": md_path}
    with open(os.path.join(outdir, name + ".json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return meta


def main():
    ap = argparse.ArgumentParser(description="公众号公开文章抓成 Markdown")
    ap.add_argument("urls", nargs="+")
    ap.add_argument("--out", default=os.path.join("output", "公众号抓取", dt.date.today().isoformat()))
    ap.add_argument("--img", action="store_true", help="同时下载图片到本地")
    a = ap.parse_args()
    ok = 0
    for i, u in enumerate(a.urls):
        if not re.match(r"https?://mp\.weixin\.qq\.com/", u):
            print(f"跳过（不是公众号文章链接）：{u}")
            continue
        if i:
            time.sleep(2)
        try:
            m = grab(u, a.out, a.img)
        except Exception as e:
            print(f"失败｜{u}｜{e}")
            continue
        if m["正文字数"] == 0:
            print(f"失败｜{u}｜正文 0 字")
            continue
        ok += 1
        print(f"已抓｜{m['标题']}｜公众号：{m['公众号']}｜{m['发布时间']}｜正文 {m['正文字数']} 字｜图 {m['图片数']} 张｜{m['文件']}")
    print(f"共 {len(a.urls)} 个链接，成功 {ok} 篇")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    main()
