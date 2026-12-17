#!/usr/bin/env python3
"""省额度预检：先用普通脚本免费查一遍，有变化才叫醒 AI。用法见同目录 SKILL.md。

  python yujian.py 清单.json            # 查一遍；有变化退出码 10，没变化 0，出错 2
  python yujian.py 清单.json --reset    # 清掉上次记录（下次当首次）

清单写法照同目录 清单示例.json。字段：
  状态文件        上次各项的指纹存在哪
  有变化时写入    有变化时追加写的待处理清单
  叫醒命令        留空 = 只写清单不叫醒；填了，有变化时才执行
  检查项          每项：名字、类型（网址/文件/文件夹/命令）、目标；网址可加「只看」正则
"""
import datetime as dt, hashlib, json, os, re, subprocess, sys, urllib.request


def fp_url(item):
    req = urllib.request.Request(item["目标"], headers={"User-Agent": "Mozilla/5.0 yujian"})
    with urllib.request.urlopen(req, timeout=30) as r:
        text = r.read().decode("utf-8", "replace")
    if item.get("只看"):
        parts = re.findall(item["只看"], text, re.S)
        text = "\n".join(p if isinstance(p, str) else " ".join(p) for p in parts)
    # 抓回来太短（空页、拦截页、只看的部分没匹配上）按「源不可用」算出错，不当成变化，免得白叫醒 AI
    if len(text.strip()) < int(item.get("最少字数", 50)):
        raise RuntimeError(f"源不可用：只拿到 {len(text.strip())} 字")
    return hashlib.sha256(text.encode()).hexdigest(), f"{len(text)} 字"


def fp_file(item):
    p = item["目标"]
    if not os.path.exists(p):
        return "不存在", "不存在"
    st = os.stat(p)
    with open(p, "rb") as f:
        h = hashlib.sha256(f.read()).hexdigest()
    return h, f"{st.st_size} 字节"


def fp_folder(item):
    p = item["目标"]
    if not os.path.isdir(p):
        return "不存在", "不存在"
    rows = []
    for root, _, files in os.walk(p):
        for f in files:
            full = os.path.join(root, f)
            st = os.stat(full)
            rows.append(f"{os.path.relpath(full, p)}|{st.st_size}|{int(st.st_mtime)}")
    rows.sort()
    return hashlib.sha256("\n".join(rows).encode()).hexdigest(), f"{len(rows)} 个文件"


def fp_cmd(item):
    r = subprocess.run(item["目标"], shell=True, capture_output=True, timeout=120)
    if r.returncode:
        raise RuntimeError(f"命令失败（{r.returncode}）：{r.stderr.decode('utf-8', 'replace').strip()[:200]}")
    out = r.stdout.decode("utf-8", "replace").strip()
    return hashlib.sha256(out.encode()).hexdigest(), out[:60].replace("\n", " ")


KINDS = {"网址": fp_url, "文件": fp_file, "文件夹": fp_folder, "命令": fp_cmd}


def main():
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(2)
    cfg_path = sys.argv[1]
    cfg = json.load(open(cfg_path, encoding="utf-8-sig"))  # 兼容记事本、PowerShell 存的带 BOM 文件
    state_path = cfg.get("状态文件", os.path.splitext(cfg_path)[0] + "_状态.json")
    if "--reset" in sys.argv:
        if os.path.exists(state_path):
            os.remove(state_path)
        print("已清掉上次记录。"); return
    old = json.load(open(state_path, encoding="utf-8")) if os.path.exists(state_path) else {}
    new, changed, errors, first = {}, [], [], not old
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    for it in cfg["检查项"]:
        name = it["名字"]
        try:
            h, desc = KINDS[it["类型"]](it)
        except Exception as e:
            errors.append(f"{name}：{e}")
            if name in old:
                new[name] = old[name]  # 出错不覆盖上次记录
            continue
        new[name] = {"指纹": h, "概况": desc, "时间": now}
        if name in old and old[name]["指纹"] != h:
            changed.append(f"{name}：{old[name]['概况']} → {desc}（上次 {old[name]['时间']}）")
        elif name not in old and not first:
            changed.append(f"{name}：新加的检查项，{desc}")
    os.makedirs(os.path.dirname(os.path.abspath(state_path)), exist_ok=True)
    tmp = state_path + ".tmp"
    json.dump(new, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    os.replace(tmp, state_path)
    for e in errors:
        print("出错｜" + e)
    if first:
        print(f"首次运行，记下 {len(new)} 项的当前状态，下次开始比对。")
        sys.exit(2 if errors else 0)
    if not changed:
        print(f"{now}｜{len(new)} 项都没变化，不叫醒 AI。" + (f"（{len(errors)} 项出错）" if errors else ""))
        sys.exit(2 if errors else 0)
    print(f"{now}｜{len(changed)} 项有变化：")
    for c in changed:
        print("  · " + c)
    note = cfg.get("有变化时写入")
    if note:
        os.makedirs(os.path.dirname(os.path.abspath(note)), exist_ok=True)
        with open(note, "a", encoding="utf-8") as f:
            f.write(f"\n## {now} 有变化\n" + "".join(f"- {c}\n" for c in changed))
        print(f"已写入 {note}")
    wake = cfg.get("叫醒命令")
    if wake:
        print("执行叫醒命令…")
        r = subprocess.run(wake, shell=True)
        print(f"叫醒命令退出码 {r.returncode}")
    sys.exit(10)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
