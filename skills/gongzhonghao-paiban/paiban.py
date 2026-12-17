#!/usr/bin/env python3
"""公众号写稿排版工具：按固定 Markdown 格式写稿，一条命令出公众号排版 HTML。

命令：
  python paiban.py lint    稿件.md      检查写作习惯（默认：不用双引号、破折号），列出行号
  python paiban.py html    稿件.md      出排版 HTML（同目录 稿件.html），浏览器打开即可预览
  python paiban.py preview 稿件.md      同上，并把本地图片嵌进 HTML（预览用，文件会大一些）

稿件格式：
  # 标题
  摘要：一句话（变成文首导读框）
  ---
  正文段落……（段与段之间空一行）
  ## 一、小标题          → 自动编号 01、02 的标题条
  ### 小节标题
  > 一句金句             → 居中虚线框
  **整段加粗**           → 同上
  - 列表项               → 圆点列表
  ![图注](图片路径)      → 带图注的图片

样式、文末介绍、结尾固定句都在同目录 配置.json 里改，不用动代码。
本工具只在本机生成 HTML，不连接任何平台、不需要任何账号。
"""
import base64, html, json, mimetypes, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CFG_PATH = os.path.join(HERE, "配置.json")

DEFAULT_CFG = {
    "主色": "#a56f32",
    "结尾固定句": "",
    "文末标题": "关于作者",
    "文末介绍": ["这里写两句自我介绍。", "不要放二维码、微信号、手机号，平台会判导流。"],
    "禁用符号": {"“": "双引号", "”": "双引号", "\"": "双引号", "‘": "单引号", "’": "单引号", "——": "破折号", "—": "破折号"},
    "推荐阅读": []
}


def load_cfg():
    cfg = dict(DEFAULT_CFG)
    if os.path.exists(CFG_PATH):
        with open(CFG_PATH, encoding="utf-8") as f:
            cfg.update(json.load(f))
    return cfg


CFG = load_cfg()
C = CFG["主色"]
S_P = 'margin:0 0 18px;font-size:16px;line-height:1.9;letter-spacing:.04em;color:#333;text-align:justify;'
S_LEAD = 'margin:6px 0 30px;padding:18px 18px 16px;border:1px solid #eadfce;border-radius:8px;background:#faf6ef;font-size:14px;line-height:1.85;color:#6b6b6b;'
S_LEAD_TAG = f'display:inline-block;margin:0 0 8px;padding:2px 10px;border-radius:3px;background:{C};color:#fff;font-size:12px;letter-spacing:.2em;'
S_H2 = f'margin:42px 0 20px;padding:12px 14px;border-radius:6px;background:linear-gradient(90deg,#f5ece0,#fbf8f3);border-left:5px solid {C};font-size:18px;line-height:1.5;font-weight:700;color:#222;'
S_H2_NUM = f'margin-right:10px;font-size:22px;font-weight:800;color:{C};font-family:Georgia,serif;'
S_CALL = 'margin:22px 0 24px;padding:16px 18px;border-radius:6px;background:#fbf6ee;border:1px dashed #d8bf9a;font-size:16px;line-height:1.85;font-weight:700;color:#7a4f1f;text-align:center;'
S_H3 = 'margin:24px 0 12px;font-size:16px;line-height:1.7;font-weight:700;color:#8a5a25;'
S_STRONG = 'color:#8a5a25;'
S_MOTTO = 'margin:30px 0 0;padding:.6em 0;text-align:center;color:#b8860b;font-weight:bold;font-size:17px;letter-spacing:2px;'
S_IMG = 'margin:22px 0;text-align:center;'
S_CAP = 'margin:6px 0 0;font-size:13px;color:#999;text-align:center;'


def lint(text):
    probs = []
    for i, line in enumerate(text.splitlines(), 1):
        if line.startswith("!["):
            continue
        for k, name in CFG["禁用符号"].items():
            if k in line:
                probs.append((i, name, line.strip()[:60]))
    return probs


def parse_md(md_text):
    title = md_text.splitlines()[0].lstrip("# ").strip()
    m = re.search(r"摘要：(.+)", md_text)
    digest = m.group(1).strip() if m else ""
    body = md_text.split("\n---", 1)[1] if "\n---" in md_text else md_text
    return title, digest, body.strip()


def inline(s):
    s = html.escape(s, quote=False)
    return re.sub(r"\*\*(.+?)\*\*", rf'<strong style="{S_STRONG}">\1</strong>', s)


def img_html(path, cap, base_dir, embed):
    src = path
    full = path if os.path.isabs(path) else os.path.join(base_dir, path)
    if embed and os.path.exists(full):
        mime = mimetypes.guess_type(full)[0] or "image/jpeg"
        with open(full, "rb") as f:
            src = f"data:{mime};base64," + base64.b64encode(f.read()).decode()
    elif os.path.exists(full):
        src = "file:///" + os.path.abspath(full).replace("\\", "/")
    out = f'<section style="{S_IMG}"><img src="{html.escape(src)}" style="max-width:100%;border-radius:6px;" />'
    if cap:
        out += f'<p style="{S_CAP}">{html.escape(cap)}</p>'
    return out + "</section>"


def footer_html():
    parts = []
    rel = CFG.get("推荐阅读") or []
    if rel:
        rows = "".join(f'<p style="margin:0 0 10px;font-size:15px;line-height:1.7;"><span style="color:{C};">▸ </span>'
                       f'<a href="{html.escape(x["链接"])}" style="color:#576b95;text-decoration:none;">{html.escape(x["标题"])}</a></p>'
                       for x in rel[:4])
        parts.append(f'<section style="margin:36px 0 0;padding:18px 18px 8px;border-top:2px solid {C};background:#fbf8f3;">'
                     f'<p style="margin:0 0 12px;font-size:16px;font-weight:700;letter-spacing:.12em;color:{C};">推荐阅读</p>{rows}</section>')
    intro = "".join(f'<p style="margin:0 0 10px;font-size:15px;line-height:1.9;color:#444;">{html.escape(t)}</p>' for t in CFG["文末介绍"])
    if intro:
        parts.append(f'<section style="margin:44px 0 8px;padding:24px 20px;border:1px solid #e7dfd4;background:#faf8f4;">'
                     f'<p style="margin:0 0 14px;text-align:center;font-size:18px;font-weight:700;letter-spacing:.12em;color:{C};">{html.escape(CFG["文末标题"])}</p>{intro}</section>')
    return "\n".join(parts)


def to_html(md_text, base_dir, embed=False):
    title, digest, body = parse_md(md_text)
    parts = [f'<section style="{S_LEAD}"><p style="margin:0;"><span style="{S_LEAD_TAG}">导读</span></p>'
             f'<p style="margin:0;">{html.escape(digest)}</p></section>'] if digest else []
    n = 0
    imgs = 0
    motto = CFG.get("结尾固定句", "")
    for blk in re.split(r"\n\s*\n", body):
        blk = blk.strip()
        if not blk:
            continue
        if blk.startswith("### "):
            parts.append(f'<p style="{S_H3}">{inline(blk[4:].strip())}</p>')
        elif blk.startswith("## "):
            h = re.sub(r"^[一二三四五六七八九十]+、", "", blk[3:].strip())
            n += 1
            parts.append(f'<h2 style="{S_H2}"><span style="{S_H2_NUM}">{n:02d}</span>{html.escape(h)}</h2>')
        elif blk.startswith("> ") or re.fullmatch(r"\*\*[^*]+\*\*", blk):
            txt = blk[2:] if blk.startswith("> ") else blk[2:-2]
            parts.append(f'<section style="{S_CALL}">{html.escape(txt.replace(chr(10), ""))}</section>')
        elif motto and blk == motto:
            continue  # 结尾固定句由工具统一加，只出现一次
        elif re.match(r"^!\[.*\]\(.+\)$", blk):
            cap, path = re.match(r"^!\[(.*)\]\((.+)\)$", blk).groups()
            parts.append(img_html(path.strip(), cap, base_dir, embed))
            imgs += 1
        elif all(l.startswith("- ") for l in blk.splitlines()):
            for l in blk.splitlines():
                parts.append(f'<p style="{S_P}">· {inline(l[2:])}</p>')
        else:
            parts.append(f'<p style="{S_P}">{inline(blk.replace(chr(10), ""))}</p>')
    if motto:
        parts.append(f'<p style="{S_MOTTO}">{html.escape(motto)}</p>')
    parts.append(footer_html())
    return title, digest, "\n".join(parts), n, imgs


PAGE = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title></head><body style="margin:0;background:#eee;">
<div style="max-width:680px;margin:0 auto;padding:16px;background:#fff;">
<p style="font-size:12px;color:#999;margin:0 0 6px;">排版预览：全选下面的正文（从导读到文末），复制，粘贴到公众号编辑器。图片如没跟过去，在编辑器里按图注位置补插。</p>
<h1 style="font-size:22px;line-height:1.4;margin:10px 0 16px;">{title}</h1>
<div id="body">{body}</div></div></body></html>"""


def main(argv):
    if len(argv) < 3 or argv[1] not in ("lint", "html", "preview"):
        print(__doc__)
        sys.exit(1)
    cmd, path = argv[1], argv[2]
    with open(path, encoding="utf-8") as f:
        text = f.read()
    probs = lint(text)
    if cmd == "lint":
        for i, name, line in probs:
            print(f"第 {i} 行：{name}｜{line}")
        print("没有问题" if not probs else f"共 {len(probs)} 处")
        sys.exit(1 if probs else 0)
    title, digest, body, n, imgs = to_html(text, os.path.dirname(os.path.abspath(path)), embed=(cmd == "preview"))
    out = os.path.splitext(path)[0] + ".html"
    with open(out, "w", encoding="utf-8") as f:
        f.write(PAGE.format(title=html.escape(title), body=body))
    words = len(re.sub(r"\s|!\[.*?\]\(.*?\)|[#>*\-]", "", parse_md(text)[2]))
    print(f"已生成 {out}｜标题：{title}｜小标题 {n} 个｜图片 {imgs} 张｜正文约 {words} 字"
          + (f"｜写作习惯问题 {len(probs)} 处（先跑 lint 看）" if probs else ""))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv)
