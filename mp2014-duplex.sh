#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。
set -euo pipefail

# ================= 默认配置 =================
PRINTER="${PRINTER:-MP-2014}"
BATCH_SHEETS=25          # 每批纸张数（25张 = 50页）
TRAY=""                  # 留空跟随 CUPS 默认（Tray1）；可设为 Manual 走手送台
EVEN_ORDER="reverse"     # 偶数页倒序；若页码首尾颠倒可加 -n 改为正序
WAIT_QUEUE=1             # 默认开启队列完成检测（1=开启，0=关闭）
# ============================================

usage() {
  cat <<EOF
用法: $(basename "$0") [选项] <PDF文件>

常规分批双面选项:
  -b <张数>     每批纸张数（默认: 25 张，即 50 页；试打可设 -b 2）
  -s <页码>     起始页码（默认: 1，用于断点续打，建议填奇数）
  -e <页码>     结束页码（默认: 文档末页）
  -n            偶数页使用正序（关闭 outputorder=reverse）

补打选项（与常规分批互斥）:
  -r <页码>     补打该页所在的【整张纸】（自动计算奇偶页对，先正面后背面）
  -o <页码>     仅补打指定【单面】（奇数页正常打，偶数页自动按180°硬旋转打）

通用选项:
  -p <打印机>   CUPS 打印机名（默认: MP-2014）
  -t <纸盘>     指定进纸口，如 Tray1 或 Manual
  -W            关闭队列清空检测（提交后立即提示翻面）
  -h            显示帮助
EOF
  exit 1
}

START_PAGE=1
END_PAGE=0
REPRINT_SHEET=0
REPRINT_SINGLE=0

while getopts "b:p:t:s:e:r:o:nWh" opt; do
  case "$opt" in
    b) BATCH_SHEETS="$OPTARG" ;;
    p) PRINTER="$OPTARG" ;;
    t) TRAY="$OPTARG" ;;
    s) START_PAGE="$OPTARG" ;;
    e) END_PAGE="$OPTARG" ;;
    r) REPRINT_SHEET="$OPTARG" ;;
    o) REPRINT_SINGLE="$OPTARG" ;;
    n) EVEN_ORDER="normal" ;;
    W) WAIT_QUEUE=0 ;;
    h|*) usage ;;
  esac
done
shift $((OPTIND - 1))

[[ $# -eq 1 ]] || usage
PDF_FILE="$1"

for cmd in qpdf pdfinfo lp lpstat; do
  command -v "$cmd" >/dev/null 2>&1 || { echo "错误: 未找到命令 '$cmd'，请先安装。"; exit 1; }
done
[[ -f "$PDF_FILE" ]] || { echo "错误: 找不到文件 '$PDF_FILE'"; exit 1; }

TOTAL_PAGES=$(pdfinfo "$PDF_FILE" | awk '/^Pages:/ {print $2}')

# 组装公共 lp 参数
LP_COMMON=(-d "$PRINTER")
[[ -n "$TRAY" ]] && LP_COMMON+=(-o "InputSlot=$TRAY")

# 临时硬旋转文件（按需生成，退出自动清理）
TMP_ROTATED=""
trap '[[ -n "$TMP_ROTATED" ]] && rm -f "$TMP_ROTATED"' EXIT

prepare_rotated() {
  if [[ -z "$TMP_ROTATED" ]]; then
    TMP_ROTATED=$(mktemp --suffix=.pdf)
    echo "正在生成硬旋转 180° 临时文件..."
    qpdf --rotate=180:1-z --flatten-rotation "$PDF_FILE" "$TMP_ROTATED"
  fi
}

wait_for_queue() {
  (( WAIT_QUEUE == 1 )) || return 0
  echo -n "等待 $PRINTER 打印队列清空"
  while [[ -n "$(lpstat -o "$PRINTER" 2>/dev/null || true)" ]]; do
    echo -n "."
    sleep 2
  done
  echo " 队列已空（请确认最后一张纸已完全出纸）。"
}

# ================= 模式 1：仅补打单面 (-o) =================
if (( REPRINT_SINGLE > 0 )); then
  if (( REPRINT_SINGLE < 1 || REPRINT_SINGLE > TOTAL_PAGES )); then
    echo "错误: 页码 $REPRINT_SINGLE 超出范围 (1-$TOTAL_PAGES)"; exit 1
  fi
  if (( REPRINT_SINGLE % 2 == 1 )); then
    echo ">>> [单面补打] 第 $REPRINT_SINGLE 页（奇数页/正面，正常方向）"
    read -r -p "请放好纸张（无孔长边朝右侧进纸口），按 Enter 开始打印: "
    lp "${LP_COMMON[@]}" -P "$REPRINT_SINGLE" "$PDF_FILE"
  else
    prepare_rotated
    echo ">>> [单面补打] 第 $REPRINT_SINGLE 页（偶数页/背面，已硬旋转 180°）"
    read -r -p "请将对应正面纸张【上下翻面】放回纸盘（无孔长边朝右侧进纸口），按 Enter 开始打印: "
    lp "${LP_COMMON[@]}" -P "$REPRINT_SINGLE" "$TMP_ROTATED"
  fi
  wait_for_queue
  echo "单面补打完成。"
  exit 0
fi

# ================= 模式 2：补打整张纸 (-r) =================
if (( REPRINT_SHEET > 0 )); then
  if (( REPRINT_SHEET < 1 || REPRINT_SHEET > TOTAL_PAGES )); then
    echo "错误: 页码 $REPRINT_SHEET 超出范围 (1-$TOTAL_PAGES)"; exit 1
  fi
  ODD_P=$(( REPRINT_SHEET % 2 == 1 ? REPRINT_SHEET : REPRINT_SHEET - 1 ))
  EVEN_P=$(( ODD_P + 1 ))
  prepare_rotated

  echo ">>> [整张补打] 正面: 第 $ODD_P 页 | 背面: $( (( EVEN_P <= TOTAL_PAGES )) && echo "第 $EVEN_P 页" || echo "无（末页为奇数）" )"
  read -r -p "请放入 1 张空白纸（无孔长边朝右侧进纸口），按 Enter 打正面: "
  lp "${LP_COMMON[@]}" -P "$ODD_P" "$PDF_FILE"
  wait_for_queue

  if (( EVEN_P <= TOTAL_PAGES )); then
    read -r -p "请将该张纸放凉后【上下翻面】放回（无孔长边朝右侧进纸口），按 Enter 打背面: "
    lp "${LP_COMMON[@]}" -P "$EVEN_P" "$TMP_ROTATED"
    wait_for_queue
  fi
  echo "整张补打完成。"
  exit 0
fi

# ================= 模式 3：常规分批手动双面 =================
[[ "$END_PAGE" -eq 0 || "$END_PAGE" -gt "$TOTAL_PAGES" ]] && END_PAGE="$TOTAL_PAGES"
if (( START_PAGE < 1 || START_PAGE > END_PAGE )); then
  echo "错误: 页码范围无效 ($START_PAGE-$END_PAGE，总页数 $TOTAL_PAGES)"; exit 1
fi

prepare_rotated
BATCH_PAGES=$((BATCH_SHEETS * 2))
CUR="$START_PAGE"
BATCH_NUM=1

echo "=========================================="
echo "文件: $PDF_FILE (共 $TOTAL_PAGES 页)"
echo "打印范围: 第 $START_PAGE - $END_PAGE 页 | 每批: $BATCH_SHEETS 张 ($BATCH_PAGES 页)"
echo "打印机: $PRINTER | 偶数页顺序: $EVEN_ORDER | 队列检测: $( ((WAIT_QUEUE)) && echo "开" || echo "关" )"
echo "=========================================="

while (( CUR <= END_PAGE )); do
  BATCH_END=$((CUR + BATCH_PAGES - 1))
  (( BATCH_END > END_PAGE )) && BATCH_END="$END_PAGE"
  COUNT=$((BATCH_END - CUR + 1))

  echo
  echo ">>> [第 $BATCH_NUM 批] 页码范围: $CUR - $BATCH_END (共 $COUNT 页)"
  read -r -p "请确认纸盘已放入足够纸张（无孔长边朝右侧进纸口），按 Enter 开始打【奇数页】，输入 q 退出: " ans
  [[ "${ans,,}" == "q" ]] && exit 0

  lp "${LP_COMMON[@]}" -P "${CUR}-${BATCH_END}" -o page-set=odd "$PDF_FILE"
  wait_for_queue

  if (( COUNT == 1 )); then
    echo "本批仅含 1 个奇数页，无需打印背面。"
    break
  fi

  echo
  echo "请按以下步骤翻面："
  echo "  1. 放凉几秒并轻轻搓散纸张，消除静电；"
  if (( COUNT % 2 == 1 )); then
    echo "  2. 【注意】本批总页数为奇数，请务必先抽走最后一张（第 $BATCH_END 页）不要放回！"
    echo "  3. 将其余纸张【上下翻面】，保持无孔长边朝右侧进纸口放回纸盘。"
  else
    echo "  2. 将整叠纸【上下翻面】，保持无孔长边朝右侧进纸口放回纸盘。"
  fi

  read -r -p "放好后按 Enter 开始打【偶数页】，输入 s 跳过本批背面，输入 q 退出: " ans
  [[ "${ans,,}" == "q" ]] && exit 0
  if [[ "${ans,,}" != "s" ]]; then
    lp "${LP_COMMON[@]}" -P "${CUR}-${BATCH_END}" -o page-set=even -o "outputorder=$EVEN_ORDER" "$TMP_ROTATED"
    wait_for_queue
  fi

  CUR=$((BATCH_END + 1))
  BATCH_NUM=$((BATCH_NUM + 1))
done

echo
echo "全部批次已完成，临时文件已自动清理。"
