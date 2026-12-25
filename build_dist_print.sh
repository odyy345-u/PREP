#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。
# ==============================================================================
# PREP (Plural Response & Emergency Protocol)
# 一键生成 dist 印刷厂成稿、协议手册正文、PVC 引导卡与自家打印套件自动化总入口
# （在主工程根目录与 dist/99_发布版工程 独立目录内具有完全一致的目录结构，均可零外部依赖运行）
#
# 常用用法：
#   ./build_dist_print.sh                            # 默认：生成 03 定制双本档案箱量产总包（纸箱厂原稿 + 贴纸/周边贴 + 白卡/A6卡 + 工程指引）
#   ./build_dist_print.sh --with-manual              # 完整量产：重新编译 01 协议手册正文（完整版+精简版）+ 03 定制档案箱量产总包
#   ./build_dist_print.sh --manual-only              # 仅重编手册：仅重新编译 01_协议手册正文（完整版+精简版 印刷版/屏读版 PDF 与 DOCX）
#   ./build_dist_print.sh --pvc-cards                # 仅重编图卡：从 assets/appendix_c 原始 SVG 编译 02_附录C_PVC防水引导卡
#   ./build_dist_print.sh --box-only                 # 仅纸箱原稿：仅重生成纸箱厂 1:1 印前原稿 + 工程图指引（约 6 秒）
#   ./build_dist_print.sh --all                      # 全量模式：01 协议手册 + 02 附录C图卡 + 03 定制档案箱总包 + 04 历史与备选包装方案
#
# 可选参数：
#   --out-root DIR           指定产物输出根目录（默认：./dist；在 99_发布版工程 中也可传 .. 直接刷新上级 dist）
#   --source-docx PATH       指定母版 Word 源文件路径（默认：assets/manual/多意识体危机状态安全协议_修订版_已校订.docx）
#   --vendor-pdf PATH        指定纸箱厂原始矢量刀图 PDF（默认：assets/packaging/飞机盒 内径 330×250×78mm 双E坑 5层.pdf）
#   --ref-pdf PATH           可选：传给 format_manual.py 的 WPS 参考 PDF（用于 .docx 像素级留空补页）
#   --use-libreoffice        可选：让 format_manual.py 调用 LibreOffice 自动测算 .docx 留空补页
#   --count N                指定套数/连号总数（默认 15）
#   --rev "REV 01"           指定版本号（默认 "REV 01"，一键升版时非常有用）
#   --date "2026.12.24"      可选覆盖协议手册封面/页脚修订日期
#   --pvc-year "2027"        附录 C 现实锚定卡（C-04）与 A6-01 锚定卡显示的年份（默认 2027）
#   --manual-mode MODE       手册导出模式：both（默认，印刷+屏读）| print | screen
#   --skip-streamlined-docx  保留现有精简版 .docx，不从完整版母版重新派生精简版 .docx
#   --offline                离线模式（跳过 uv 联网检查，直接使用本地缓存）
# ==============================================================================

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

MODE="production"        # production | box-only | manual-only | pvc-cards | with-manual | all
OUT_ROOT="dist"
SOURCE_DOCX="assets/manual/多意识体危机状态安全协议_修订版_已校订.docx"
VENDOR_PDF="assets/packaging/飞机盒 内径 330×250×78mm 双E坑 5层.pdf"
LID_TEMPLATE="assets/packaging/lid_label.html"
SIG_IMAGE="assets/packaging/16601.jpeg"
APPC_FRONTS="assets/appendix_c/fronts_svg"
APPC_BACKS="assets/appendix_c/backs_svg"

REF_PDF=""
USE_LIBREOFFICE=0
COUNT=15
REV="REV 01"
MANUAL_DATE=""
PVC_YEAR="2027"
MANUAL_MODE="both"
SKIP_STREAMLINED_DOCX=0
UV_OFFLINE=""

usage() {
  sed -n '4,30p' "$0" | sed 's/^# \{0,1\}//'
  exit 0
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --box-only)              MODE="box-only"; shift ;;
    --manual-only)           MODE="manual-only"; shift ;;
    --pvc-cards)             MODE="pvc-cards"; shift ;;
    --with-manual)           MODE="with-manual"; shift ;;
    --all)                   MODE="all"; shift ;;
    --out-root)              OUT_ROOT="$2"; shift 2 ;;
    --source-docx)           SOURCE_DOCX="$2"; shift 2 ;;
    --vendor-pdf)            VENDOR_PDF="$2"; shift 2 ;;
    --ref-pdf)               REF_PDF="$2"; shift 2 ;;
    --use-libreoffice)       USE_LIBREOFFICE=1; shift ;;
    --count)                 COUNT="$2"; shift 2 ;;
    --rev)                   REV="$2"; shift 2 ;;
    --date)                  MANUAL_DATE="$2"; shift 2 ;;
    --pvc-year)              PVC_YEAR="$2"; shift 2 ;;
    --manual-mode)           MANUAL_MODE="$2"; shift 2 ;;
    --skip-streamlined-docx) SKIP_STREAMLINED_DOCX=1; shift ;;
    --offline)               UV_OFFLINE="--offline"; shift ;;
    -h|--help)               usage ;;
    *)
      echo "[错误] 未知参数: $1" >&2
      usage
      ;;
  esac
done

run_py() {
  local script="$1"
  shift
  if [[ -n "$UV_OFFLINE" ]]; then
    uv run --offline "$script" "$@"
  else
    uv run "$script" "$@"
  fi
}

DIR_01="$OUT_ROOT/01_协议手册正文"
FULL_DOCX="$DIR_01/多意识体危机状态安全协议_完整版_排版完成.docx"
STREAM_DOCX="$DIR_01/多意识体危机状态安全协议_精简版_排版完成.docx"

DIR_02_PVC="$OUT_ROOT/02_附录C_PVC防水引导卡_100x140mm"

DIR_03_KIT="$OUT_ROOT/03_定制双本档案箱量产总包_360x257x85_5层E瓦"
DIR_03_BOX="$DIR_03_KIT/01_发给纸箱厂_1比1印前原稿"
DIR_03_BOX_K100="$DIR_03_KIT/01_发给纸箱厂_1比1印前原稿_纯黑K100"
DIR_03_STICKERS="$DIR_03_KIT/02_自家打印_不干胶贴纸与周边贴"
DIR_03_CARDS="$DIR_03_KIT/03_自家打印_盒内白卡与A6硬卡"
DIR_03_GUIDE="$DIR_03_KIT/04_工程图与装箱指引"

DIR_04_ALT="$OUT_ROOT/04_历史与备选包装方案"
DIR_04_A="$DIR_04_ALT/A_单本盒不干胶套件_34x26x6cm"
DIR_04_B="$DIR_04_ALT/B_双本盒_公版36x26x8cm免开模方案"
DIR_04_C="$DIR_04_ALT/C_双本盒_非标定制开模备选_33x25x7.6cm"

build_manual() {
  if [[ ! -f "$SOURCE_DOCX" ]]; then
    echo "[错误] 未找到源母版 Word 文档: $SOURCE_DOCX" >&2
    exit 1
  fi
  mkdir -p "$DIR_01"

  local date_args=()
  if [[ -n "$MANUAL_DATE" ]]; then
    date_args=(--date "$MANUAL_DATE")
  fi

  echo ""
  echo "[M0] 从源母版（$SOURCE_DOCX）执行全书校订与排版（scripts/manual/format_manual.py）..."
  if [[ -n "$REF_PDF" ]]; then
    run_py scripts/manual/format_manual.py "$SOURCE_DOCX" "$FULL_DOCX" --ref-pdf "$REF_PDF"
  elif [[ "$USE_LIBREOFFICE" -eq 1 ]]; then
    run_py scripts/manual/format_manual.py "$SOURCE_DOCX" "$FULL_DOCX" --use-libreoffice
  else
    run_py scripts/manual/format_manual.py "$SOURCE_DOCX" "$FULL_DOCX" --prepare-only
  fi

  if [[ "$SKIP_STREAMLINED_DOCX" -eq 0 ]]; then
    echo ""
    echo "[M1] 从完整版派生精简版 Word 文档（scripts/manual/make_streamlined.py）..."
    run_py scripts/manual/make_streamlined.py "$FULL_DOCX" "$STREAM_DOCX" "${date_args[@]}"
  else
    echo ""
    echo "[M1] 已跳过精简版 .docx 派生，直接使用现有: $STREAM_DOCX"
  fi

  echo ""
  echo "[M2] 编译完整版协议手册 PDF（模式: $MANUAL_MODE · 版本: $REV）..."
  run_py scripts/manual/docx_to_qrh_pdf.py "$FULL_DOCX" \
    --mode "$MANUAL_MODE" --rev "$REV" "${date_args[@]}" --output-dir "$DIR_01"

  echo ""
  echo "[M3] 编译精简版协议手册 PDF（模式: $MANUAL_MODE · 版本: $REV）..."
  run_py scripts/manual/docx_to_qrh_pdf.py "$STREAM_DOCX" \
    --mode "$MANUAL_MODE" --rev "$REV" "${date_args[@]}" --output-dir "$DIR_01"
}

build_pvc_cards() {
  mkdir -p "$DIR_02_PVC"
  echo ""
  echo "[P1] 生成附录 C 100×140mm 防水 PVC 引导卡 InDesign 印前 CMYK 稿（含 2mm 出血与正反拆分稿）..."
  run_py scripts/pvc_cards/build_pvc_cards_pdf.py -i "$APPC_FRONTS" --year "$PVC_YEAR" --split \
    -o "$DIR_02_PVC/appendix_c_pvc_104x144_indesign.pdf"

  echo ""
  echo "[P2] 生成附录 C 图卡 A4 四拼家用双面打印塑封版..."
  run_py scripts/pvc_cards/make_4up_a4.py \
    --front-dir "$APPC_FRONTS" --back-dir "$APPC_BACKS" \
    --out-html "$DIR_02_PVC/appendix_c_4up_a4_duplex.html" \
    -o "$DIR_02_PVC/appendix_c_4up_a4_duplex.pdf"
}

START_TS=$(date +%s)
echo "========================================================================"
echo "  PREP 印刷厂成稿一键构建 | 模式: $MODE | 输出根: $OUT_ROOT | 套数: $COUNT | 版本: $REV"
echo "========================================================================"

if [[ "$MODE" == "manual-only" || "$MODE" == "with-manual" || "$MODE" == "all" ]]; then
  build_manual
fi

if [[ "$MODE" == "pvc-cards" ]]; then
  build_pvc_cards
fi

if [[ "$MODE" != "manual-only" && "$MODE" != "pvc-cards" ]]; then
  mkdir -p "$DIR_03_BOX" "$DIR_03_BOX_K100" "$DIR_03_STICKERS" "$DIR_03_CARDS" "$DIR_03_GUIDE"

  echo ""
  echo "[1A] 生成发给纸箱厂的 1:1 印前原稿（双黑CMYK优化版：大徽标 C40M20Y0K100 + 文字线条 K100）..."
  run_py scripts/packaging/build_vendor_769x724_box.py --vendor-pdf "$VENDOR_PDF" --out-dir "$DIR_03_BOX"

  echo ""
  echo "[1B] 生成发给纸箱厂的 1:1 印前原稿（100% 纯单通道黑 K100 版：全幅 C0 M0 Y0 K100）..."
  run_py scripts/packaging/build_vendor_769x724_box.py --pure-k100 --vendor-pdf "$VENDOR_PDF" --out-dir "$DIR_03_BOX_K100"

  echo ""
  echo "[2] 生成 3 页工程总装、珍珠棉排样与装箱 SOP 指引 + 3D 展开贴图..."
  run_py scripts/packaging/build_vendor_engineering_guide.py \
    -o "$DIR_03_GUIDE/prep_vendor_360x257x85_engineering_guide.pdf"
  gs -q -dNOPAUSE -dBATCH -sDEVICE=png16m -r180 \
    -sOutputFile="$DIR_03_GUIDE/prep_vendor_360x257x85_3d_preview_texture.png" \
    "$DIR_03_BOX/prep_vendor_360x257x85_full_print_dieline_1to1.pdf"

  if [[ "$MODE" != "box-only" ]]; then
    echo ""
    echo "[3] 生成 20cm C 型三面跨底缝封箱贴（55+85+60mm · ${COUNT} 枚）..."
    run_py scripts/packaging/build_vendor_cwrap_seal.py --count "$COUNT" --rev "$REV" \
      -o "$DIR_03_STICKERS/prep_vendor_cwrap_seal_55_85_60_a4_3up.pdf"

    echo ""
    echo "[4] 生成模块化版本与配额补丁贴（96×66 / 80×42mm · ${REV} · ${COUNT} 套）..."
    run_py scripts/legacy_boxes/build_evergreen_box.py --patches-only --rev "$REV" --count "$COUNT" \
      --out-dir "$DIR_03_STICKERS"

    echo ""
    echo "[5] 生成盒盖内侧满幅 A4 技术铭牌（${COUNT} 页）..."
    run_py scripts/packaging/make_lid_label.py -t "$LID_TEMPLATE" --total "$COUNT" \
      -o "$DIR_03_STICKERS/prep_lid_labels_a4.pdf"

    echo ""
    echo "[6] 生成盒内子件封签与独立裁切双卷书脊贴（${COUNT} 套）及独立整页周边特典贴纸包（${COUNT} 页）..."
    run_py scripts/packaging/build_vendor_sub_labels.py --count "$COUNT" \
      -o "$DIR_03_STICKERS/prep_sub_labels_kraft_a4_2up.pdf"
    run_py scripts/packaging/build_merch_stickers.py --count "$COUNT" \
      -o "$DIR_03_STICKERS/prep_merch_stickers_a4.pdf"

    echo ""
    echo "[7] 生成 230g A4 白卡致持有者签名信 v6（${COUNT} 页）与实体设计意图说明（1 页通用）..."
    run_py scripts/packaging/build_first_batch_letter.py --sig-image "$SIG_IMAGE" --count "$COUNT" --rev "$REV" \
      -o "$DIR_03_CARDS/prep_first_batch_letter_signed_v6_a4.pdf"
    run_py scripts/packaging/build_design_notes.py \
      -o "$DIR_03_CARDS/prep_design_notes_rev01_a4.pdf"

    echo ""
    echo "[8] 生成 350g A6 双面硬卡（A6-01 装订立卡 & A6-02 随身钱包卡 · ${COUNT} 套）..."
    run_py scripts/packaging/build_a6_cards.py --count "$COUNT" --year "$PVC_YEAR" \
      --out-card1 "$DIR_03_CARDS/prep_a6_01_assembly_anchor_duplex.pdf" \
      --out-card2 "$DIR_03_CARDS/prep_a6_02_tactical_wallet_duplex.pdf" \
      --out-card2-single "$DIR_03_CARDS/prep_a6_02_tactical_wallet_single.pdf"
  fi
fi

if [[ "$MODE" == "all" ]]; then
  build_pvc_cards
  mkdir -p "$DIR_04_A" "$DIR_04_B" "$DIR_04_C"
  echo ""
  echo "[9] 全量归档：重建 04_历史与备选包装方案（单本盒 / 公版36x26x8免开模 / 非标33x25x7.6）..."
  cp -f "$DIR_03_STICKERS/prep_lid_labels_a4.pdf" "$DIR_04_A/prep_lid_labels_a4.pdf"
  run_py scripts/legacy_boxes/build_seal_labels_vertical.py --count "$COUNT" -o "$DIR_04_A/prep_seal_labels_vertical_v2_a4.pdf"
  run_py scripts/legacy_boxes/build_sub_labels.py --count "$COUNT" -o "$DIR_04_A/prep_sub_labels_kraft_a4_2up.pdf"
  run_py scripts/legacy_boxes/build_std_dual_box_36x26x8.py --out-dir "$DIR_04_B"
  run_py scripts/legacy_boxes/build_std36x26x8_full_print.py --out-dir "$DIR_04_B/B_纸箱厂公版1比1直印原稿"
  run_py scripts/legacy_boxes/build_evergreen_box.py --rev "$REV" --count "$COUNT" --out-dir "$DIR_04_B/C_通版母盒_免改版永久通用"
  run_py scripts/legacy_boxes/build_dual_binder_box.py --out-dir "$DIR_04_C"
fi

END_TS=$(date +%s)
ELAPSED=$((END_TS - START_TS))

echo ""
echo "========================================================================"
echo "  构建完成！耗时 ${ELAPSED}s"
echo "========================================================================"
if [[ "$MODE" == "manual-only" || "$MODE" == "with-manual" || "$MODE" == "all" ]]; then
  echo "--- 01 协议手册正文 ---"
  find "$DIR_01" -maxdepth 1 -type f \( -name "*.pdf" -o -name "*.docx" \) | sort
fi
if [[ "$MODE" == "pvc-cards" || "$MODE" == "all" ]]; then
  echo "--- 02 附录 C 防水 PVC 引导卡 ---"
  find "$DIR_02_PVC" -maxdepth 1 -type f -name "*.pdf" | sort
fi
if [[ "$MODE" != "manual-only" && "$MODE" != "pvc-cards" ]]; then
  echo "--- 03 定制双本档案箱量产总包 ---"
  find "$DIR_03_KIT" -type f \( -name "*.pdf" -o -name "*.png" \) | sort
fi
