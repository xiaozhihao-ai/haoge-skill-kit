#!/bin/bash
# 浩哥 Skill 安装包：一键安装 / 更新脚本（macOS）
#
# 把本目录 skills/ 下的每个 Skill 装到：
#   ~/.claude/skills/   （Claude Code 读这里）
#   ~/.agents/skills/   （Codex、DSH 等读这里）
#
# 可以反复运行，规则：
#   - 目标没有这个文件：装上。
#   - 目标文件和安装包一样：跳过。
#   - 目标文件是上次本脚本装的、你没改过：换成安装包里的新版本。
#   - 目标文件你改过（或不是本脚本装的）：不动它，新版本放到
#     ~/.haoge-skill-kit/待合并/ 下，最后列出来让你自己比对。
#   - 从不删除任何文件。
#
# 用法：
#   bash install.sh             装到两个位置
#   bash install.sh --dry-run   只显示会做什么，不写任何文件
#   bash install.sh --only claude   只装到 ~/.claude/skills
#   bash install.sh --only agents   只装到 ~/.agents/skills

set -u

KIT_DIR="$(cd "$(dirname "$0")" && pwd)"
SRC="$KIT_DIR/skills"
STATE="$HOME/.haoge-skill-kit"
DRY=0
ONLY=""

while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1 ;;
    --only) shift; ONLY="${1:-}" ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) echo "不认识的参数：$1（用 --help 看用法）"; exit 2 ;;
  esac
  shift
done

if [ ! -d "$SRC" ]; then
  echo "找不到 $SRC，请在安装包目录里运行：bash install.sh"; exit 1
fi

TARGETS=""
case "$ONLY" in
  "") TARGETS="claude agents" ;;
  claude|agents) TARGETS="$ONLY" ;;
  *) echo "--only 只能是 claude 或 agents"; exit 2 ;;
esac

hash_of() { shasum -a 256 "$1" | awk '{print $1}'; }

N_NEW=0; N_SAME=0; N_UPD=0; N_KEEP=0
KEPT_LIST=""
STAMP="$(date +%Y%m%d-%H%M%S)"

for t in $TARGETS; do
  case "$t" in
    claude) DEST="$HOME/.claude/skills" ;;
    agents) DEST="$HOME/.agents/skills" ;;
  esac
  MANIFEST="$STATE/已装清单-$t.txt"      # 每行：哈希<TAB>相对路径
  NEW_MANIFEST="$STATE/.已装清单-$t.tmp"
  echo "== 安装到 $DEST"
  if [ "$DRY" -eq 0 ]; then
    mkdir -p "$DEST" "$STATE"
    [ -f "$MANIFEST" ] && cp "$MANIFEST" "$NEW_MANIFEST" || : > "$NEW_MANIFEST"
  fi

  while IFS= read -r -d '' f; do
    rel="${f#$SRC/}"
    dst="$DEST/$rel"
    new_h="$(hash_of "$f")"
    action=""
    if [ -L "$dst" ] || { [ -e "$dst" ] && [ ! -f "$dst" ]; }; then
      action="keep"   # 目标是链接或目录，不碰
    elif [ ! -e "$dst" ]; then
      action="new"
    else
      cur_h="$(hash_of "$dst")"
      if [ "$cur_h" = "$new_h" ]; then
        action="same"
      else
        old_h=""
        [ -f "$MANIFEST" ] && old_h="$(awk -F'\t' -v p="$rel" '$2==p{h=$1} END{print h}' "$MANIFEST")"
        if [ -n "$old_h" ] && [ "$old_h" = "$cur_h" ]; then
          action="update"
        else
          action="keep"
        fi
      fi
    fi

    case "$action" in
      new)    N_NEW=$((N_NEW+1));   echo "  新装  $rel" ;;
      same)   N_SAME=$((N_SAME+1)) ;;
      update) N_UPD=$((N_UPD+1));   echo "  更新  $rel" ;;
      keep)   N_KEEP=$((N_KEEP+1)); echo "  保留你的版本  $rel"
              KEPT_LIST="$KEPT_LIST
  $DEST/$rel
    新版本：$STATE/待合并/$STAMP/$t/$rel" ;;
    esac

    [ "$DRY" -eq 1 ] && continue
    case "$action" in
      new|update)
        mkdir -p "$(dirname "$dst")"
        cp -p "$f" "$dst"
        case "$dst" in *.py|*.sh|*.mjs) chmod u+x "$dst" ;; esac
        # 更新清单：去掉旧行再写新行
        awk -F'\t' -v p="$rel" '$2!=p' "$NEW_MANIFEST" > "$NEW_MANIFEST.x" && mv "$NEW_MANIFEST.x" "$NEW_MANIFEST"
        printf '%s\t%s\n' "$new_h" "$rel" >> "$NEW_MANIFEST"
        ;;
      same)
        awk -F'\t' -v p="$rel" '$2!=p' "$NEW_MANIFEST" > "$NEW_MANIFEST.x" && mv "$NEW_MANIFEST.x" "$NEW_MANIFEST"
        printf '%s\t%s\n' "$new_h" "$rel" >> "$NEW_MANIFEST"
        ;;
      keep)
        p="$STATE/待合并/$STAMP/$t/$rel"
        mkdir -p "$(dirname "$p")"
        cp -p "$f" "$p"
        ;;
    esac
  done < <(find "$SRC" -type f ! -name '.DS_Store' ! -path '*/__pycache__/*' -print0 | sort -z)

  if [ "$DRY" -eq 0 ]; then
    mv "$NEW_MANIFEST" "$MANIFEST"
  fi
done

echo
[ "$DRY" -eq 1 ] && echo "（演练模式，没有写入任何文件）"
echo "完成：新装 $N_NEW 个文件，更新 $N_UPD 个，已是最新 $N_SAME 个，保留你改过的 $N_KEEP 个。"
if [ "$N_KEEP" -gt 0 ]; then
  echo "下面这些文件你改过，脚本没有覆盖；新版本放在旁边，需要时自己比对合并："
  echo "$KEPT_LIST"
  echo "比对示例：diff -u <你的文件> <新版本>"
fi
echo "装好后请重开 Claude Code / Codex，让它重新读取技能。"
