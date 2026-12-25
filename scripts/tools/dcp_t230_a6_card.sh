#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。

# ================= 默认配置 =================
PRINTER="Brother_DCP-T230"
PAGE_SIZE="A6"          # 可通过 -b 切换为 BrA6_B (无边距)
MEDIA_TYPE="Plain"      # 默认普通纸(颜料黑/正常墨量，防洇墨)
RESOLUTION="Normal"     # 默认标准精度
INPUT_SLOT="AutoSelect"
MODE="both"             # both | odd | even
START_CARD=1            # 断点续打起始卡片编号（从 1 开始）
FIT_TO_PAGE=0           # 是否启用 fit-to-page（应对 100x150mm 窄边裁切）
# ===========================================

usage() {
    echo "用法: $0 [选项] <PDF文件>"
    echo "选项:"
    echo "  -s <编号>  断点续打：从第 N 张卡片开始打印 (默认: 1)"
    echo "  -o         仅打印奇数页 (正面)"
    echo "  -e         仅打印偶数页 (反面，适合等正面干透后单独执行)"
    echo "  -f         开启 fit-to-page 缩放 (适合 100x150mm 纸防右侧裁切)"
    echo "  -b         开启无边距打印 (PageSize=BrA6_B)"
    echo "  -i         切回喷墨专用纸+精细模式 (Inkjet + Fine，仅限有涂层纸)"
    echo "  -g         纸张类型改为光面纸 (Glossy + Fine)"
    echo "  -h         显示帮助信息"
    echo ""
    echo "示例:"
    echo "  $0 -o -f cards.pdf           # 只打正面，开启缩放防裁切"
    echo "  $0 -o -s 5 cards.pdf         # 从第 5 张卡片的正面开始续打"
    echo "  $0 -e -s 3 cards.pdf         # 从第 3 张卡片的反面开始续打"
    exit 1
}

while getopts "s:oefbig h" opt; do
    case $opt in
        s) START_CARD="$OPTARG" ;;
        o) MODE="odd" ;;
        e) MODE="even" ;;
        f) FIT_TO_PAGE=1 ;;
        b) PAGE_SIZE="BrA6_B" ;;
        i) MEDIA_TYPE="Inkjet"; RESOLUTION="Fine" ;;
        g) MEDIA_TYPE="Glossy"; RESOLUTION="Fine" ;;
        h) usage ;;
        *) usage ;;
    esac
done
shift $((OPTIND - 1))

PDF_FILE="$1"

if [ -z "$PDF_FILE" ] || [ ! -f "$PDF_FILE" ]; then
    echo "错误: 请指定有效的 PDF 文件。"
    usage
fi

if ! [[ "$START_CARD" =~ ^[0-9]+$ ]] || [ "$START_CARD" -lt 1 ]; then
    echo "错误: -s 起始卡片编号必须是大于等于 1 的整数。"
    exit 1
fi

# 检查打印机状态
if ! lpstat -p "$PRINTER" >/dev/null 2>&1; then
    echo "错误: 找不到打印机 '$PRINTER'。"
    exit 1
fi

# 获取 PDF 总页数（优先 qpdf，其次 pdfinfo）
if command -v qpdf >/dev/null 2>&1; then
    TOTAL_PAGES=$(qpdf --show-npages "$PDF_FILE" 2>/dev/null)
elif command -v pdfinfo >/dev/null 2>&1; then
    TOTAL_PAGES=$(pdfinfo "$PDF_FILE" 2>/dev/null | awk '/^Pages:/ {print $2}')
else
    echo "错误: 请先安装 qpdf 或 poppler (pdfinfo) 以读取 PDF 总页数。"
    exit 1
fi

if ! [[ "$TOTAL_PAGES" =~ ^[0-9]+$ ]] || [ "$TOTAL_PAGES" -le 0 ]; then
    echo "错误: 无法读取 '$PDF_FILE' 的有效页数。"
    exit 1
fi

TOTAL_CARDS=$(( (TOTAL_PAGES + 1) / 2 ))
if [ "$START_CARD" -gt "$TOTAL_CARDS" ]; then
    echo "错误: 起始卡片编号 ($START_CARD) 超过了总卡片数 ($TOTAL_CARDS)。"
    exit 1
fi

# 单页发送函数
print_single_page() {
    local page_num="$1"
    local side_label="$2"
    local extra_opts=()

    if [ "$FIT_TO_PAGE" -eq 1 ]; then
        extra_opts+=(-o fit-to-page)
    fi

    echo ">>> 正在发送第 ${page_num} 页 (${side_label})..."
    lp -d "$PRINTER" \
       -o PageSize="$PAGE_SIZE" \
       -o BRInputSlot="$INPUT_SLOT" \
       -o BRMediaType="$MEDIA_TYPE" \
       -o BRResolution="$RESOLUTION" \
       -o page-ranges="$page_num" \
       "${extra_opts[@]}" \
       "$PDF_FILE"
}

# 带重打与退出提示的交互打印循环
run_phase() {
    local phase_type="$1"   # odd | even
    local start_page=$(( (START_CARD - 1) * 2 + 1 ))
    local mode_flag="-o"
    local side_name="正面"

    if [ "$phase_type" = "even" ]; then
        start_page=$(( START_CARD * 2 ))
        mode_flag="-e"
        side_name="反面"
    fi

    local p="$start_page"
    while [ "$p" -le "$TOTAL_PAGES" ]; do
        local card_idx=$(( (p + 1) / 2 ))

        if [ "$phase_type" = "odd" ]; then
            read -rp "请放入第 ${card_idx}/${TOTAL_CARDS} 张空白卡片（将印第 ${p} 页），触发预咬纸后按 [回车] 打印（输入 q 退出）: " action
        else
            read -rp "请放入第 ${card_idx}/${TOTAL_CARDS} 张卡片的反面（对应第 $((p-1)) 页背面，将印第 ${p} 页），按 [回车] 打印（输入 q 退出）: " action
        fi

        if [[ "${action,,}" == "q" ]]; then
            echo ""
            echo "已暂停退出。下次续打请运行："
            echo "  $0 ${mode_flag} -s ${card_idx}$([ "$FIT_TO_PAGE" -eq 1 ] && echo ' -f') \"$PDF_FILE\""
            exit 0
        fi

        print_single_page "$p" "第 ${card_idx} 张-${side_name}"

        # 打完一张后确认是否需要重打或继续
        read -rp "出纸后检查效果：[回车] 继续下一张 | 输入 [r] 重打当前这张 | 输入 [q] 退出: " post_action
        case "${post_action,,}" in
            r)
                echo ">>> 准备重打第 ${card_idx} 张 (${side_name}，第 ${p} 页)..."
                echo ""
                continue
                ;;
            q)
                next_card=$(( card_idx + 1 ))
                echo ""
                if [ "$next_card" -le "$TOTAL_CARDS" ]; then
                    echo "已退出。下次从下一张续打请运行："
                    echo "  $0 ${mode_flag} -s ${next_card}$([ "$FIT_TO_PAGE" -eq 1 ] && echo ' -f') \"$PDF_FILE\""
                else
                    echo "当前阶段已全部打印完毕。"
                fi
                exit 0
                ;;
            *)
                echo ""
                p=$(( p + 2 ))
                ;;
        esac
    done
}

echo "=========================================="
echo "文件: $PDF_FILE (共 $TOTAL_PAGES 页 / $TOTAL_CARDS 张卡片)"
echo "参数: $PAGE_SIZE | $MEDIA_TYPE | $RESOLUTION | 缩放: $([ "$FIT_TO_PAGE" -eq 1 ] && echo '开启' || echo '关闭')"
echo "起点: 第 ${START_CARD} 张卡片"
echo "=========================================="

# ---------- 第一阶段：打印奇数页（正面） ----------
if [ "$MODE" = "both" ] || [ "$MODE" = "odd" ]; then
    echo ""
    echo "【阶段 1：打印奇数页（正面）】"
    echo "放纸提示：拉出底部纸盒，将卡片【短边朝下、打印面朝向你】插进后部槽直至触发预咬纸。"
    echo ""
    run_phase "odd"
    echo ">>> 所有奇数页（正面）已打印完毕！"
fi

# ---------- 翻面过渡提示 ----------
if [ "$MODE" = "both" ] && [ "$TOTAL_PAGES" -ge 2 ]; then
    echo ""
    echo "=========================================="
    echo "【准备翻面打印偶数页（反面）】"
    echo "1. 务必等正面墨水【完全干透】后再进纸。"
    if (( TOTAL_PAGES % 2 == 1 )); then
        echo "2. 本文件共 ${TOTAL_PAGES} 页（奇数），最后一张（第 ${TOTAL_PAGES} 页）无反面，请抽出！"
    fi
    echo "3. 常规左右翻页：将卡片左右翻面，【空白面朝向你、原顶部依然朝下】插入后部槽。"
    echo "=========================================="
    read -rp "确认干透后按 [回车] 继续（或按 Ctrl+C 退出，稍后用 -e 续打）..."
    # 如果是 both 模式，反面阶段默认也从 START_CARD 开始
fi

# ---------- 第二阶段：打印偶数页（反面） ----------
if [ "$MODE" = "both" ] || [ "$MODE" = "even" ]; then
    if [ "$TOTAL_PAGES" -lt 2 ]; then
        echo "文件只有 1 页，无需打印偶数页。"
        exit 0
    fi

    echo ""
    echo "【阶段 2：打印偶数页（反面）】"
    run_phase "even"
    echo ">>> 全部打印任务已完成！"
fi
