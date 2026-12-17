#!/usr/bin/env python3
"""一句话记账：本地 CSV 账本。用法见同目录 SKILL.md。

  python jizhang.py add "昨天 午饭 35 微信"            # 一句话记一笔（可一次多句，用分号隔开）
  python jizhang.py add --date 2026-12-09 --amount 35 --kind 支出 --cat 餐饮 --acct 微信 --note 午饭 --src 截图
  python jizhang.py list [--month 2026-12] [--last 20]
  python jizhang.py sum  [--month 2026-12]            # 按收支、分类汇总
  python jizhang.py undo                               # 撤销最后一笔（先打印出来再删）

账本位置：环境变量 JIZHANG_FILE；默认 ~/Documents/记账/账本.csv（不在任何 Git 仓库里）。
"""
import argparse, csv, datetime as dt, os, re, sys, tempfile, time
from collections import defaultdict

FIELDS = ["编号", "日期", "收支", "金额", "分类", "账户", "备注", "来源", "记录时间"]
LEDGER = os.environ.get("JIZHANG_FILE") or os.path.join(os.path.expanduser("~"), "Documents", "记账", "账本.csv")

CATS = {
    "餐饮": "饭 餐 早饭 午饭 晚饭 外卖 咖啡 奶茶 水果 零食 聚餐 请客",
    "交通": "打车 滴滴 地铁 公交 高铁 火车 机票 飞机 加油 停车 过路 油费",
    "购物": "买 衣服 鞋 淘宝 京东 拼多多 日用",
    "住房": "房租 物业 水电 电费 水费 燃气 宽带",
    "通讯": "话费 流量 手机费",
    "学习": "书 课 学费 培训 会员 订阅",
    "医疗": "药 医院 看病 体检",
    "人情": "红包 礼物 份子",
    "工作": "办公 打印 快递 样品 差旅",
    "工资": "工资 薪水",
    "其他收入": "收入 收到 进账 回款 分红 报销 退款 利息",
}
INCOME_WORDS = ("收入", "收到", "进账", "工资", "薪水", "回款", "报销", "退款", "利息", "分红")
ACCTS = ("微信", "支付宝", "现金", "信用卡", "银行卡", "花呗", "公司卡")


def lock():
    """简单文件锁：同一时间只有一个进程写账本（防两个程序同时写一个账本）。"""
    path = LEDGER + ".lock"
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)  # 第一次用时账本文件夹还不存在
    for _ in range(50):
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            return path
        except FileExistsError:
            if time.time() - os.path.getmtime(path) > 60:  # 60 秒前的锁视为残留
                os.remove(path)
            time.sleep(0.2)
    raise SystemExit("账本被别的程序占用，稍后再试。")


def read_all():
    if not os.path.exists(LEDGER):
        return []
    with open(LEDGER, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_all(rows):
    """先写临时文件再整体替换，写到一半断电也不会坏账本。"""
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(LEDGER), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, LEDGER)


def parse_date(s, today):
    if "前天" in s:
        return today - dt.timedelta(days=2)
    if "昨天" in s:
        return today - dt.timedelta(days=1)
    m = re.search(r"(?:(\d{4})[-/年])?(\d{1,2})[-/月](\d{1,2})日?", s)
    if m:
        y = int(m.group(1) or today.year)
        return dt.date(y, int(m.group(2)), int(m.group(3)))
    return today


def parse(sentence, today):
    s = sentence.strip()
    nums = re.findall(r"(\d+(?:\.\d{1,2})?)\s*(?:元|块|rmb|RMB)?", re.sub(r"(\d{4}[-/年])?\d{1,2}[-/月]\d{1,2}日?", "", s))
    if not nums:
        raise ValueError(f"没找到金额：{s}")
    amount = float(nums[-1])
    kind = "收入" if any(w in s for w in INCOME_WORDS) else "支出"
    cat = next((c for c, words in CATS.items() if any(w in s for w in words.split())), "其他收入" if kind == "收入" else "其他")
    acct = next((a for a in ACCTS if a in s), "")
    note = re.sub(r"今天|昨天|前天|(\d{4}[-/年])?\d{1,2}[-/月]\d{1,2}日?|\d+(\.\d+)?\s*(元|块)?|" + "|".join(ACCTS), " ", s)
    note = re.sub(r"\s+", " ", note).strip()
    return {"日期": parse_date(s, today).isoformat(), "收支": kind, "金额": f"{amount:.2f}", "分类": cat, "账户": acct, "备注": note}


def add(entries, src):
    lk = lock()
    try:
        rows = read_all()
        nxt = max([int(r["编号"]) for r in rows] or [0]) + 1
        now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
        for e in entries:
            e.update({"编号": str(nxt), "来源": src, "记录时间": now})
            rows.append(e)
            nxt += 1
        write_all(rows)
    finally:
        os.remove(lk)
    back = {r["编号"] for r in read_all()}
    for e in entries:
        flag = "已记" if e["编号"] in back else "没写进去，请检查"
        print(f"{flag}｜#{e['编号']}｜{e['日期']}｜{e['收支']} {e['金额']} 元｜{e['分类']}｜{e['账户'] or '账户未说'}｜{e['备注']}")


def show(rows):
    for r in rows:
        print(f"#{r['编号']}｜{r['日期']}｜{r['收支']} {r['金额']}｜{r['分类']}｜{r['账户']}｜{r['备注']}｜{r['来源']}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("text", nargs="?")
    for k in ("date", "amount", "kind", "cat", "acct", "note"):
        a.add_argument("--" + k)
    a.add_argument("--src", default="文字")
    l = sub.add_parser("list"); l.add_argument("--month"); l.add_argument("--last", type=int, default=20)
    s = sub.add_parser("sum"); s.add_argument("--month")
    sub.add_parser("undo")
    o = ap.parse_args()
    today = dt.date.today()
    if o.cmd == "add":
        if o.amount:
            e = {"日期": (o.date or today.isoformat()), "收支": o.kind or "支出", "金额": f"{float(o.amount):.2f}",
                 "分类": o.cat or "其他", "账户": o.acct or "", "备注": o.note or ""}
            entries = [e]
        elif o.text:
            entries = [parse(x, today) for x in re.split(r"[；;\n]+", o.text) if x.strip()]
        else:
            raise SystemExit("要么给一句话，要么给 --amount")
        add(entries, o.src)
    elif o.cmd == "list":
        rows = [r for r in read_all() if not o.month or r["日期"].startswith(o.month)]
        show(rows[-o.last:])
        print(f"共 {len(rows)} 笔（显示最后 {min(o.last, len(rows))} 笔）｜账本：{LEDGER}")
    elif o.cmd == "sum":
        rows = [r for r in read_all() if not o.month or r["日期"].startswith(o.month)]
        tot = defaultdict(float); bycat = defaultdict(float)
        for r in rows:
            tot[r["收支"]] += float(r["金额"]); bycat[(r["收支"], r["分类"])] += float(r["金额"])
        print(f"{o.month or '全部'}：{len(rows)} 笔｜收入 {tot['收入']:.2f}｜支出 {tot['支出']:.2f}｜结余 {tot['收入'] - tot['支出']:.2f}")
        for (k, c), v in sorted(bycat.items(), key=lambda x: (-x[1])):
            print(f"  {k}·{c}：{v:.2f}")
    elif o.cmd == "undo":
        lk = lock()
        try:
            rows = read_all()
            if not rows:
                print("账本是空的。"); return
            last = rows.pop()
            write_all(rows)
        finally:
            os.remove(lk)
        print("已撤销："); show([last])


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
