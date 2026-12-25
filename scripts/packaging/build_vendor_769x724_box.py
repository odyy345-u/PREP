#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "weasyprint>=62.0",
#   "pypdf>=4.0",
# ]
# ///
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。

"""
PREP (Plural Response & Emergency Protocol)
【厂家原版矢量刀图 1:1 零误差套准版】5 层双 E 瓦（EE 瓦）双活页本永久通版母盒印前生成器

硬性工程规范：
1. 严禁手算画布或自绘近似刀线：直接解析厂家原版 PDF《飞机盒 内径 330×250×78mm 双E坑 5层.pdf》第 1 页的
   原始横向 MediaBox (3140.72 × 2752.00 pt = 1107.976 × 970.844 mm) 及 /MC1 红色压痕线、/MC0 黑色裁切线，
   动态提取 6 个外表面印刷面板的真实模切退让边界框（含顶盖 341×260mm、背脊 355×85mm、前壁 355×84.5mm、
   盒底 360×257mm、紧邻盒底的第一截上下侧壁 257×85mm，以及盒底 4 个 50×9mm 锁扣插槽坐标）。
2. 最外端带凸起锁舌的上下内折面板与最左端 82.5mm 内前折边 100% 留空不印。
3. 刀口与压痕安全退让：盒底图文距上下水平折线 45.0mm（距 9mm 锁扣插槽刀口 36.0mm >> 5mm）；全版外框距压痕线 12.5~45.0mm (>> 6mm)。
4. 牛皮纸数码单黑 K100 防糊字加固：全稿最小黑底反白字号提升至 3.8mm (10.8pt >= 8.5pt，大写字高 ~2.77mm >= 2.3mm)，ExtraBold + 放宽字距。
5. 像素级 (0, 0) 套准输出：
   - prep_vendor_360x257x85_full_print_plate_only_1to1.pdf：与厂家原版 MediaBox 精确到小数点后三位一致，纯 K100 无刀线无标注净版。
   - prep_vendor_360x257x85_full_print_dieline_1to1.pdf：底层原封不动保留厂家原版 PDF 矢量页，顶层 (0,0) 原点叠合 K100 净版图层。
   - prep_vendor_360x257x85_six_faces_1to1.pdf：6 面独立正视图 1:1 审阅稿（4 页）。
"""

import argparse
from dataclasses import dataclass
import re
import subprocess
import sys
import tempfile
from pathlib import Path
import pypdf
from weasyprint import HTML

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "legacy_boxes"))
from build_std36x26x8_full_print import (
    COL_CREASE, COL_DIM, COL_INK, F_SANS, F_MONO,
    svg_code39, svg_hazard_stripes, svg_target_emblem, svg_reg_mark,
)

PT_TO_MM = 25.4 / 72.0
MM_TO_PT = 72.0 / 25.4

# 印前分色哨兵色：在 SVG 中标记两块大面积 PREP 主徽标底色 (#336699 -> RGB 0.2,0.4,0.6)，
# 导出 PDF 时在底层流中精确重写为冷四色黑 DeviceCMYK (0.4, 0.2, 0.0, 1.0) = C40 M20 Y0 K100；
# 其余所有文字与线条均严格锁定为纯单黑 DeviceCMYK (0, 0, 0, 1) = C0 M0 Y0 K100。
COL_RICH_BLACK_SENTINEL = "#336699"

DEFAULT_VENDOR_PDF = Path(__file__).resolve().parents[2] / "assets/packaging/飞机盒 内径 330×250×78mm 双E坑 5层.pdf"


@dataclass(frozen=True)
class PanelBox:
    """SVG 毫米坐标系下的真实面板边界框（原点在页面左上角，+X 向右，+Y 向下）。"""
    name: str
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def w(self) -> float:
        return self.x1 - self.x0

    @property
    def h(self) -> float:
        return self.y1 - self.y0

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2.0

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2.0


@dataclass(frozen=True)
class VendorCadGeometry:
    page_w_pt: float
    page_h_pt: float
    page_w_mm: float
    page_h_mm: float
    face01_top_lid: PanelBox
    face02_back_spine: PanelBox
    face03_front_wall: PanelBox
    face04_upper_side: PanelBox
    face05_lower_side: PanelBox
    face06_bottom_base: PanelBox
    bottom_cut_slots: list[PanelBox]


def parse_vendor_cad_geometry(vendor_pdf: Path) -> VendorCadGeometry:
    """直接解析厂家原始矢量刀图 PDF 的 MediaBox、/MC1 红色压痕线与 /MC0 黑色裁切线。"""
    if not vendor_pdf.exists():
        raise FileNotFoundError(f"未找到厂家原始刀图 PDF: {vendor_pdf}")

    reader = pypdf.PdfReader(str(vendor_pdf))
    page = reader.pages[0]
    mb = page.mediabox
    if float(mb.left) != 0.0 or float(mb.bottom) != 0.0:
        raise RuntimeError(f"厂家 PDF 原点非 (0,0): {mb}")

    w_pt = float(mb.width)
    h_pt = float(mb.height)
    w_mm = w_pt * PT_TO_MM
    h_mm = h_pt * PT_TO_MM

    stream = page.get_contents().get_data().decode("latin1")
    layers = dict(re.findall(r"/Layer\s+(/MC\d+)\s+BDC(.*?)EMC", stream, re.S))
    if "/MC0" not in layers or "/MC1" not in layers:
        raise RuntimeError("厂家 PDF 未包含预期的 /MC0 (裁切) 与 /MC1 (压痕) 矢量图层！")

    def extract_lines(body: str):
        segs = re.findall(
            r"q\s+1\s+0\s+0\s+1\s+([-0-9.]+)\s+([-0-9.]+)\s+cm\s+0\s+0\s+m\s+([-0-9.]+)\s+([-0-9.]+)\s+l",
            body,
        )
        v_segs, h_segs = [], []
        for tx, ty, dx, dy in segs:
            xa, ya = float(tx), float(ty)
            xb, yb = xa + float(dx), ya + float(dy)
            if abs(xb - xa) < 0.05:
                v_segs.append((xa, min(ya, yb), max(ya, yb)))
            elif abs(yb - ya) < 0.05:
                h_segs.append((ya, min(xa, xb), max(xa, xb)))
        return v_segs, h_segs

    cut_v, cut_h = extract_lines(layers["/MC0"])
    cr_v, cr_h = extract_lines(layers["/MC1"])

    # 1. 提取 4 条主竖向压痕线 (长度 > 300mm = 850pt): x_c1 (前底缝), x_c2 (底-脊), x_c3 (脊-盖), x_c4 (盖-前壁)
    main_v_pt = sorted(round(x, 4) for (x, y0, y1) in cr_v if (y1 - y0) > 850.0)
    if len(main_v_pt) != 4:
        raise RuntimeError(f"预期 4 条主竖向压痕线，实际解析到: {main_v_pt}")
    x_c1_pt, x_c2_pt, x_c3_pt, x_c4_pt = main_v_pt

    # 提取最右侧前开合立面外裁切竖线 (x > x_c4 且长度 > 340mm = 960pt，且属于盒体非底部尺寸引线)
    right_cuts_pt = [
        round(x, 4) for (x, y0, y1) in cut_v
        if x > x_c4_pt + 100.0 and (y1 - y0) > 960.0 and y0 > 900.0
    ]
    if len(right_cuts_pt) != 1:
        raise RuntimeError(f"预期 1 条前立面右外裁切线，实际解析到: {right_cuts_pt}")
    x_front_r_pt = right_cuts_pt[0]

    # 2. 按各列的 X 区间提取真实水平压痕线 (Y_pdf)
    def col_h_creases(xa_pt: float, xb_pt: float) -> list[float]:
        cx_mid = (xa_pt + xb_pt) / 2.0
        ys = set()
        for (y, x0, x1) in cr_h:
            # 覆盖该列中点或位于该列内部的水平压痕段
            if (x0 <= cx_mid <= x1) or (x0 >= xa_pt - 2.0 and x1 <= xb_pt + 2.0 and (x1 - x0) > 80.0):
                ys.add(round(y, 4))
        return sorted(ys)

    # Column 2 (盒底 + 上下双折侧壁): 共有 6 条水平压痕线
    # 从下到上 (Y_pdf 递增): [下卷边内折线, 下卷边外折线, 盒底下折线, 盒底上折线, 上卷边外折线, 上卷边内折线]
    col2_ys = col_h_creases(x_c1_pt, x_c2_pt)
    if len(col2_ys) != 6:
        raise RuntimeError(f"预期盒底列 6 条水平压痕线，实际解析到: {col2_ys}")
    y_lo_roll_in, y_lo_roll_out, y_bot_lo, y_bot_hi, y_up_roll_out, y_up_roll_in = col2_ys

    # Column 3 (背脊): 2 条水平压痕线
    col3_ys = col_h_creases(x_c2_pt, x_c3_pt)
    # Column 4 (顶盖): 2 条水平压痕线 (带厂家双折壁退让差，间距 341mm)
    col4_ys = col_h_creases(x_c3_pt, x_c4_pt)
    # Column 5 (前开合立面): 2 条水平压痕线
    col5_ys = col_h_creases(x_c4_pt, x_front_r_pt)
    for cname, cys in (("背脊", col3_ys), ("顶盖", col4_ys), ("前立面", col5_ys)):
        if len(cys) != 2:
            raise RuntimeError(f"预期{cname}列 2 条水平压痕线，实际解析到: {cys}")

    def to_svg_box(name: str, xa_pt: float, xb_pt: float, ya_pdf_pt: float, yb_pdf_pt: float) -> PanelBox:
        y_lo_pt, y_hi_pt = min(ya_pdf_pt, yb_pdf_pt), max(ya_pdf_pt, yb_pdf_pt)
        return PanelBox(
            name=name,
            x0=xa_pt * PT_TO_MM,
            y0=(h_pt - y_hi_pt) * PT_TO_MM,
            x1=xb_pt * PT_TO_MM,
            y1=(h_pt - y_lo_pt) * PT_TO_MM,
        )

    face06 = to_svg_box("FACE_06_BOTTOM_BASE", x_c1_pt, x_c2_pt, y_bot_lo, y_bot_hi)
    # 紧贴盒底的第一截矩形面板 = 外露可见侧壁！（最外侧 y_up_roll_in / y_lo_roll_in 之外带锁舌的内壁彻底留空）
    face04 = to_svg_box("FACE_04_UPPER_SIDE", x_c1_pt, x_c2_pt, y_bot_hi, y_up_roll_out)
    face05 = to_svg_box("FACE_05_LOWER_SIDE", x_c1_pt, x_c2_pt, y_lo_roll_out, y_bot_lo)
    face02 = to_svg_box("FACE_02_BACK_SPINE", x_c2_pt, x_c3_pt, col3_ys[0], col3_ys[1])
    face01 = to_svg_box("FACE_01_TOP_LID", x_c3_pt, x_c4_pt, col4_ys[0], col4_ys[1])
    face03 = to_svg_box("FACE_03_FRONT_WALL", x_c4_pt, x_front_r_pt, col5_ys[0], col5_ys[1])

    # 3. 提取盒底上下边缘向内突入的 4 个矩形锁扣插槽 (Cut Slots)
    slot_boxes: list[PanelBox] = []
    for (y_pt, xa_pt, xb_pt) in cut_h:
        seg_w_mm = (xb_pt - xa_pt) * PT_TO_MM
        if x_c1_pt < xa_pt and xb_pt < x_c2_pt and 45.0 <= seg_w_mm <= 55.0:
            if y_bot_lo + 5.0 < y_pt < y_bot_lo + 45.0:
                slot_boxes.append(to_svg_box("SLOT_LOWER", xa_pt, xb_pt, y_bot_lo, y_pt))
            elif y_bot_hi - 45.0 < y_pt < y_bot_hi - 5.0:
                slot_boxes.append(to_svg_box("SLOT_UPPER", xa_pt, xb_pt, y_pt, y_bot_hi))

    if len(slot_boxes) != 4:
        raise RuntimeError(f"预期解析到盒底 4 个锁扣插槽，实际解析到 {len(slot_boxes)} 个")

    return VendorCadGeometry(
        page_w_pt=w_pt,
        page_h_pt=h_pt,
        page_w_mm=w_mm,
        page_h_mm=h_mm,
        face01_top_lid=face01,
        face02_back_spine=face02,
        face03_front_wall=face03,
        face04_upper_side=face04,
        face05_lower_side=face05,
        face06_bottom_base=face06,
        bottom_cut_slots=slot_boxes,
    )


# ==================== 六面正立印刷版心（满足 >=6mm 压痕退让、盒底 >=15mm 插槽避让、反白字 >=8.5pt/2.3mm） ====================

def draw_vendor_top_lid(cx: float, cy: float, panel_h_mm: float = 260.0, rich_black_fill: str = COL_INK) -> str:
    """
    FACE 01 (顶盖面): 厂家真实压痕面板 341.0 × 260.0 mm，版心 316.0 × 226.0 mm。
    - 左右距防尘翼压痕退让: (341 - 316) / 2 = 12.50 mm (>= 6mm)
    - 顶部距背脊压痕退让: (260 - 226) / 2 = 17.00 mm (>= 6mm)
    - 封签底部短定位刻线距前折线严格退让 3.00 mm (>= 2.5~3.0mm)
    - 01 / 02 标题栏改为「顶部 1.98pt 加粗黑线 + 透明露牛皮纸底 + K100 粗黑字」，彻底防渗墨糊字。
    """
    w, h = 316.0, 226.0
    x0, y0 = cx - w / 2.0, cy - h / 2.0
    x1, y1 = cx + w / 2.0, cy + h / 2.0
    y_crease = cy + panel_h_mm / 2.0  # 真实物理前开启压痕线
    y_seal_top = y_crease - 55.0      # 严格距真实前折线 55.0mm
    el = []

    cl = 8.5
    for (px, py, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        el.append(
            f'<path d="M {px:.2f},{py + dy * cl:.2f} L {px:.2f},{py:.2f} L {px + dx * cl:.2f},{py:.2f}" '
            f'fill="none" stroke="{COL_INK}" stroke-width="1.25"/>'
        )

    # 顶栏
    el.append(f'<line x1="{x0:.2f}" y1="{y0 + 12.5:.2f}" x2="{x1:.2f}" y2="{y0 + 12.5:.2f}" stroke="{COL_INK}" stroke-width="1.1"/>')
    el.append(
        f'<text x="{x0 + 2:.2f}" y="{y0 + 8.6:.2f}" font-family="{F_MONO}" font-size="4.0" font-weight="600" letter-spacing="0.45" fill="{COL_INK}">'
        f'CHASSIS.ID: PREP-ARCHIVE-5EE // UNIVERSAL DOCUMENTATION CONTAINER</text>'
    )
    el.append(
        f'<text x="{x1 - 2:.2f}" y="{y0 + 8.6:.2f}" font-family="{F_MONO}" font-size="3.8" font-weight="600" letter-spacing="0.35" fill="{COL_INK}" text-anchor="end">'
        f'EXT 360×257×85MM · INT 330×250×78MM · 5-PLY EE</text>'
    )

    # 主标志区（大面积 PREP 黑底采用冷四色黑 C40 M20 Y0 K100，反白字号 27.0mm ≈ 76.5pt）
    el.append(f'<rect x="{x0:.2f}" y="{y0 + 18.5:.2f}" width="106.0" height="34.0" fill="{rich_black_fill}"/>')
    el.append(
        f'<text x="{x0 + 53.0:.2f}" y="{y0 + 44.0:.2f}" font-family="{F_MONO}" font-size="27.0" font-weight="800" letter-spacing="3.8" fill="#FFFFFF" text-anchor="middle">PREP</text>'
    )
    el.append(
        f'<text x="{x0 + 115.0:.2f}" y="{y0 + 28.8:.2f}" font-family="{F_MONO}" font-size="9.0" font-weight="800" letter-spacing="1.2" fill="{COL_INK}">REFERENCE ARCHIVE</text>'
    )
    el.append(
        f'<text x="{x0 + 115.0:.2f}" y="{y0 + 37.5:.2f}" font-family="{F_MONO}" font-size="5.0" font-weight="600" letter-spacing="0.7" fill="{COL_INK}">DUAL-VOLUME LOOSE-LEAF &amp; CARD MODULE</text>'
    )
    el.append(
        f'<text x="{x0 + 115.0:.2f}" y="{y0 + 45.2:.2f}" font-family="{F_SANS}" font-size="5.2" font-weight="600" letter-spacing="1.0" fill="{COL_INK}">模块化双卷活页资料与图卡收纳箱</text>'
    )
    el.append(
        f'<text x="{x0 + 115.0:.2f}" y="{y0 + 52.0:.2f}" font-family="{F_MONO}" font-size="3.4" font-weight="600" letter-spacing="0.35" fill="{COL_INK}">OPEN SPEC // openlist.odyy345.com/PREP · CC BY-NC-SA 4.0</text>'
    )
    el.append(svg_target_emblem(x1 - 20.0, y0 + 35.5, r=14.8, sw=0.9))

    # 45° 斜纹带 + 精密刻度尺（线宽全面 >= 0.50mm ≈ 1.42pt）
    el.append(f'<rect x="{x0:.2f}" y="{y0 + 58.0:.2f}" width="{w:.2f}" height="4.2" fill="none" stroke="{COL_INK}" stroke-width="0.60"/>')
    el.append(svg_hazard_stripes(x0, y0 + 58.0, w, 4.2, stripe_w=2.2, period=5.4))

    ry = y0 + 67.5
    el.append(f'<line x1="{x0:.2f}" y1="{ry:.2f}" x2="{x1:.2f}" y2="{ry:.2f}" stroke="{COL_INK}" stroke-width="0.60"/>')
    for step in range(0, 311, 10):
        rx = x0 + step * (w / 310.0)
        major = (step % 50 == 0)
        th = 3.6 if major else 1.8
        el.append(f'<line x1="{rx:.2f}" y1="{ry:.2f}" x2="{rx:.2f}" y2="{ry + th:.2f}" stroke="{COL_INK}" stroke-width="0.50"/>')
        if major:
            anc = "start" if step == 0 else ("end" if step >= 300 else "middle")
            el.append(
                f'<text x="{rx:.2f}" y="{ry + 7.5:.2f}" font-family="{F_MONO}" font-size="3.4" font-weight="600" fill="{COL_INK}" text-anchor="{anc}">{step:03d}MM</text>'
            )

    # 中段双栏宽幅区
    gy = y0 + 80.0
    gh = y_seal_top - gy - 7.5
    col_l_w = 152.0
    col_gap = 6.0
    col_r_x0 = x0 + col_l_w + col_gap
    col_r_w = x1 - col_r_x0  # 158.0 mm
    hdr_h = 11.4

    # 左栏：11.4mm 纯单黑 K100 实心反白标题栏（反白字号放大至 5.0mm ≈ 14.2pt，宽字距防渗墨）
    el.append(f'<rect x="{x0:.2f}" y="{gy:.2f}" width="{col_l_w:.2f}" height="{gh:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.65"/>')
    el.append(f'<rect x="{x0:.2f}" y="{gy:.2f}" width="{col_l_w:.2f}" height="{hdr_h:.2f}" fill="{COL_INK}"/>')
    el.append(f'<text x="{x0 + 4.8:.2f}" y="{gy + 7.7:.2f}" font-family="{F_MONO}" font-size="5.0" font-weight="800" letter-spacing="0.70" fill="#FFFFFF">01 // CONTAINER SPECIFICATIONS</text>')

    mid_x = x0 + col_l_w / 2.0
    r1_y = gy + hdr_h + 29.4
    r2_y = r1_y + 29.4
    el.append(f'<line x1="{x0:.2f}" y1="{r1_y:.2f}" x2="{x0 + col_l_w:.2f}" y2="{r1_y:.2f}" stroke="{COL_INK}" stroke-width="0.55"/>')
    el.append(f'<line x1="{x0:.2f}" y1="{r2_y:.2f}" x2="{x0 + col_l_w:.2f}" y2="{r2_y:.2f}" stroke="{COL_INK}" stroke-width="0.55"/>')
    el.append(f'<line x1="{mid_x:.2f}" y1="{gy + hdr_h:.2f}" x2="{mid_x:.2f}" y2="{r2_y:.2f}" stroke="{COL_INK}" stroke-width="0.55"/>')

    cells = [
        (x0 + 4.0, gy + hdr_h + 7.0, "CONTAINER SPEC // 外径与净空", "360 × 257 × 85 MM", "内净 330×250×78 · 刀图 769×724"),
        (mid_x + 4.0, gy + hdr_h + 7.0, "PRIMARY BAY // 主仓双卷", "2 × A4 30-RING", "双本 52MM 错脊叠放 · 230G 信函"),
        (x0 + 4.0, r1_y + 7.0, "UPPER TRAY // 顶层定型托盘", "15MM BLACK EPE", "双槽内衬 · 13×PVC + 2×A6 硬卡"),
        (mid_x + 4.0, r1_y + 7.0, "BOARD & LICENSE // 材质与协议", "5-PLY HEAVY EE", "双E瓦 t=3.2MM · CC BY-NC-SA 4.0"),
    ]
    for tx, ty, k_s, v_s, sub_s in cells:
        el.append(f'<text x="{tx:.2f}" y="{ty:.2f}" font-family="{F_SANS}" font-size="3.4" font-weight="600" fill="{COL_INK}">{k_s}</text>')
        el.append(f'<text x="{tx:.2f}" y="{ty + 10.1:.2f}" font-family="{F_MONO}" font-size="5.3" font-weight="800" fill="{COL_INK}">{v_s}</text>')
        el.append(f'<text x="{tx:.2f}" y="{ty + 18.2:.2f}" font-family="{F_SANS}" font-size="3.25" font-weight="600" fill="{COL_INK}">{sub_s}</text>')

    el.append(f'<text x="{x0 + 4.0:.2f}" y="{r2_y + 6.9:.2f}" font-family="{F_SANS}" font-size="3.4" font-weight="600" fill="{COL_INK}">VOLUME CONFIGURATION // 归档卷册配置与附件核检</text>')
    cb_rows = [
        (r2_y + 11.2, "VOL.I + VOL.II 双卷合装", "CUSTOM 自定义归档"),
        (r2_y + 20.1, "15MM 珍珠棉顶层托盘", "配套 PVC/A6 卡与签名信"),
    ]
    for cby, left_txt, right_txt in cb_rows:
        for bx, btxt in ((x0 + 4.0, left_txt), (mid_x + 4.0, right_txt)):
            el.append(f'<rect x="{bx:.2f}" y="{cby:.2f}" width="4.4" height="4.4" fill="none" stroke="{COL_INK}" stroke-width="0.65"/>')
            el.append(f'<text x="{bx + 6.5:.2f}" y="{cby + 3.8:.2f}" font-family="{F_SANS}" font-size="4.1" font-weight="600" fill="{COL_INK}">{btxt}</text>')

    # 右栏：11.4mm 纯单黑 K100 实心反白标题栏（反白字号放大至 4.9mm ≈ 13.9pt，宽字距防渗墨）
    el.append(f'<rect x="{col_r_x0:.2f}" y="{gy:.2f}" width="{col_r_w:.2f}" height="{gh:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.65"/>')
    el.append(f'<rect x="{col_r_x0:.2f}" y="{gy:.2f}" width="{col_r_w:.2f}" height="{hdr_h:.2f}" fill="{COL_INK}"/>')
    el.append(f'<text x="{col_r_x0 + 4.8:.2f}" y="{gy + 7.7:.2f}" font-family="{F_MONO}" font-size="4.9" font-weight="800" letter-spacing="0.58" fill="#FFFFFF">02 // HANDWRITING &amp; REVISION PATCH</text>')

    px0, py0, pw_p, ph_p = col_r_x0 + 4.5, gy + 15.2, 96.0, 66.0
    tol_p = 2.0
    bx0, by0, bx1, by1 = px0 - tol_p, py0 - tol_p, px0 + pw_p + tol_p, py0 + ph_p + tol_p
    pl = 6.0
    for (ax, ay, dx, dy) in ((bx0, by0, 1, 1), (bx1, by0, -1, 1), (bx0, by1, 1, -1), (bx1, by1, -1, -1)):
        el.append(f'<path d="M {ax:.2f},{ay + dy*pl:.2f} L {ax:.2f},{ay:.2f} L {ax + dx*pl:.2f},{ay:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.95"/>')

    el.append(f'<text x="{px0 + 3.5:.2f}" y="{py0 + 7.5:.2f}" font-family="{F_SANS}" font-size="3.8" font-weight="600" fill="{COL_INK}">REVISION / 版本号 <tspan font-family="{F_SANS}" font-size="3.25">(可贴96×66补丁)</tspan></text>')
    el.append(f'<line x1="{px0 + 3.5:.2f}" y1="{py0 + 29.0:.2f}" x2="{px0 + pw_p - 3.5:.2f}" y2="{py0 + 29.0:.2f}" stroke="{COL_INK}" stroke-width="0.60"/>')

    el.append(f'<text x="{px0 + 3.5:.2f}" y="{py0 + 38.0:.2f}" font-family="{F_SANS}" font-size="3.8" font-weight="600" fill="{COL_INK}">ARCHIVE UNIT NO. / 归档配额编号</text>')
    el.append(f'<line x1="{px0 + 3.5:.2f}" y1="{py0 + 56.6:.2f}" x2="{px0 + pw_p - 3.5:.2f}" y2="{py0 + 56.6:.2f}" stroke="{COL_INK}" stroke-width="0.60"/>')
    el.append(f'<text x="{px0 + pw_p - 3.5:.2f}" y="{py0 + 62.6:.2f}" font-family="{F_MONO}" font-size="2.95" font-weight="600" fill="{COL_INK}" text-anchor="end">PATCH TARGET · 96×66MM (±2MM)</text>')

    rx_note = bx1 + 3.8
    el.append(f'<text x="{rx_note:.2f}" y="{py0 + 7.5:.2f}" font-family="{F_SANS}" font-size="3.5" font-weight="600" fill="{COL_INK}">LOG &amp; NOTES // 封装记录</text>')
    note_fields = ["DATE / 日期", "PACKER / 经办", "BATCH / 批次", "REMARK / 备注"]
    for li, nf in enumerate(note_fields):
        ly_lbl = py0 + 14.8 + li * 13.4
        ly_n = ly_lbl + 6.7
        el.append(f'<text x="{rx_note:.2f}" y="{ly_lbl:.2f}" font-family="{F_SANS}" font-size="3.05" font-weight="600" fill="{COL_INK}">{nf}</text>')
        el.append(f'<line x1="{rx_note:.2f}" y1="{ly_n:.2f}" x2="{x1 - 4.0:.2f}" y2="{ly_n:.2f}" stroke="{COL_INK}" stroke-width="0.50" stroke-dasharray="2.8 2.2"/>')

    el.append(f'<text x="{col_r_x0 + 4.5:.2f}" y="{gy + gh - 5.0:.2f}" font-family="{F_SANS}" font-size="3.5" font-weight="600" fill="{COL_INK}">OWNER &amp; SHELF / 归属与存放位：</text>')
    el.append(f'<line x1="{col_r_x0 + 53.0:.2f}" y1="{gy + gh - 4.3:.2f}" x2="{x1 - 4.5:.2f}" y2="{gy + gh - 4.3:.2f}" stroke="{COL_INK}" stroke-width="0.60"/>')

    # 底部前缘 55.0mm 封箱区（底部短定位刻线严格距压痕折线 3.00mm 净空！）
    sw = 94.0
    sx0, sx1 = cx - sw / 2.0, cx + sw / 2.0
    y_guide_top = y_seal_top - 2.0
    y_guide_bot = y_crease - 3.0

    sl = 6.5
    for (ax, ay, dx, dy) in ((sx0, y_guide_top, 1, 1), (sx1, y_guide_top, -1, 1)):
        el.append(f'<path d="M {ax:.2f},{ay + dy*sl:.2f} L {ax:.2f},{ay:.2f} L {ax + dx*sl:.2f},{ay:.2f}" fill="none" stroke="{COL_INK}" stroke-width="1.05"/>')
    for ax in (sx0, sx1):
        el.append(f'<line x1="{ax:.2f}" y1="{y_guide_bot - 4.5:.2f}" x2="{ax:.2f}" y2="{y_guide_bot:.2f}" stroke="{COL_INK}" stroke-width="0.9"/>')

    el.append(f'<text x="{cx:.2f}" y="{y_guide_top - 1.5:.2f}" font-family="{F_MONO}" font-size="3.4" font-weight="600" fill="{COL_INK}" text-anchor="middle">▼ ALIGN 20CM SEAL TOP HERE (55MM TO FRONT CREASE) ▼</text>')
    el.append(f'<text x="{cx:.2f}" y="{y_seal_top + 16.0:.2f}" font-family="{F_MONO}" font-size="3.9" font-weight="800" letter-spacing="0.4" fill="{COL_INK}" text-anchor="middle">C-WRAP SEAL ZONE (TOP 55MM)</text>')
    el.append(f'<text x="{cx:.2f}" y="{y_seal_top + 26.0:.2f}" font-family="{F_SANS}" font-size="4.4" font-weight="600" fill="{COL_INK}" text-anchor="middle">跨前立面(85mm)折贴至盒底(60mm)锁口</text>')
    el.append(f'<text x="{cx:.2f}" y="{y_guide_bot - 4.8:.2f}" font-family="{F_MONO}" font-size="3.6" font-weight="600" fill="{COL_INK}" text-anchor="middle">▼ FOLD DOWN OVER FRONT WALL ▼</text>')

    # 左右底栏格言（字号均 >= 3.20mm ≈ 9.07pt）
    el.append(f'<text x="{x0 + 1:.2f}" y="{y1 - 12.2:.2f}" font-family="{F_MONO}" font-size="3.2" font-weight="600" letter-spacing="0.25" fill="{COL_INK}">EVERGREEN CHASSIS · MAINTAINER @odyy345</text>')
    el.append(f'<line x1="{x0:.2f}" y1="{y1 - 9.0:.2f}" x2="{sx0 - 7.0:.2f}" y2="{y1 - 9.0:.2f}" stroke="{COL_INK}" stroke-width="0.85"/>')
    el.append(f'<text x="{x0 + 1:.2f}" y="{y1 - 2.2:.2f}" font-family="{F_MONO}" font-size="4.0" font-weight="800" letter-spacing="0.6" fill="{COL_INK}">KEEP CALM · STAY ANCHORED</text>')

    el.append(f'<text x="{x1 - 1:.2f}" y="{y1 - 12.2:.2f}" font-family="{F_SANS}" font-size="3.3" font-weight="600" letter-spacing="0.3" fill="{COL_INK}" text-anchor="end">完整清点单与内盖规程位于盒盖内侧</text>')
    el.append(f'<line x1="{sx1 + 7.0:.2f}" y1="{y1 - 9.0:.2f}" x2="{x1:.2f}" y2="{y1 - 9.0:.2f}" stroke="{COL_INK}" stroke-width="0.85"/>')
    el.append(f'<text x="{x1 - 1:.2f}" y="{y1 - 2.2:.2f}" font-family="{F_MONO}" font-size="4.0" font-weight="800" letter-spacing="0.6" fill="{COL_INK}" text-anchor="end">STAY SAFE · OPEN PROTOCOL</text>')
    return "".join(el)


def draw_vendor_back_spine(cx: float, cy: float, rich_black_fill: str = COL_INK) -> str:
    """
    FACE 02 (背脊面): 厂家真实压痕面板 355.0 × 85.0 mm，版心 316.0 × 54.0 mm。
    左侧 64×54mm 大面积 PREP 黑底徽标采用冷四色黑 C40 M20 Y0 K100，其余正文线条采用 SemiBold 600 + 纯单黑 K100。
    """
    w, h = 316.0, 54.0
    x0, y0 = cx - w / 2.0, cy - h / 2.0
    x1, y1 = cx + w / 2.0, cy + h / 2.0
    div_x = x1 - 88.0
    slot_x0 = div_x + 4.0
    bx0, by0 = slot_x0 - 1.5, y0 + 4.5
    bx1, by1 = slot_x0 + 81.5, y0 + 49.5
    cl = 5.0
    corners = "".join(
        f'<path d="M {ax:.2f},{ay + dy*cl:.2f} L {ax:.2f},{ay:.2f} L {ax + dx*cl:.2f},{ay:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.9"/>'
        for (ax, ay, dx, dy) in ((bx0, by0, 1, 1), (bx1, by0, -1, 1), (bx0, by1, 1, -1), (bx1, by1, -1, -1))
    )
    return (
        f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{w:.2f}" height="{h:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.95"/>'
        f'<rect x="{x0:.2f}" y="{y0:.2f}" width="64.0" height="{h:.2f}" fill="{rich_black_fill}"/>'
        f'<text x="{x0 + 32.0:.2f}" y="{cy + 6.5:.2f}" font-family="{F_MONO}" font-size="19.0" font-weight="800" letter-spacing="2.6" fill="#FFFFFF" text-anchor="middle">PREP</text>'
        f'<text x="{x0 + 73.0:.2f}" y="{y0 + 16.5:.2f}" font-family="{F_MONO}" font-size="7.2" font-weight="800" letter-spacing="0.4" fill="{COL_INK}">REFERENCE ARCHIVE // DUAL A4</text>'
        f'<text x="{x0 + 73.0:.2f}" y="{y0 + 26.0:.2f}" font-family="{F_MONO}" font-size="3.9" font-weight="600" letter-spacing="0.15" fill="{COL_INK}">2 × 30-RING VOLUMES (52MM) + 15MM EPE TRAY</text>'
        f'<line x1="{x0 + 73.0:.2f}" y1="{y0 + 31.0:.2f}" x2="{div_x - 8.0:.2f}" y2="{y0 + 31.0:.2f}" stroke="{COL_INK}" stroke-width="0.50"/>'
        f'<text x="{x0 + 73.0:.2f}" y="{y0 + 39.0:.2f}" font-family="{F_MONO}" font-size="3.4" font-weight="600" fill="{COL_INK}">EXT 360×257×85MM · INT 330×250×78MM · 5-PLY HEAVY EE</text>'
        f'<text x="{x0 + 73.0:.2f}" y="{y0 + 46.8:.2f}" font-family="{F_MONO}" font-size="3.2" font-weight="600" fill="{COL_INK}">https://openlist.odyy345.com/PREP · CC BY-NC-SA 4.0</text>'
        f'<line x1="{div_x:.2f}" y1="{y0:.2f}" x2="{div_x:.2f}" y2="{y1:.2f}" stroke="{COL_INK}" stroke-width="0.85"/>'
        f'{corners}'
        f'<text x="{slot_x0 + 4.0:.2f}" y="{y0 + 13.5:.2f}" font-family="{F_MONO}" font-size="3.6" font-weight="600" fill="{COL_INK}">REV:</text>'
        f'<line x1="{slot_x0 + 16.0:.2f}" y1="{y0 + 21.8:.2f}" x2="{slot_x0 + 76.0:.2f}" y2="{y0 + 21.8:.2f}" stroke="{COL_INK}" stroke-width="0.60"/>'
        f'<text x="{slot_x0 + 4.0:.2f}" y="{y0 + 31.8:.2f}" font-family="{F_MONO}" font-size="3.6" font-weight="600" fill="{COL_INK}">NO.:</text>'
        f'<line x1="{slot_x0 + 16.0:.2f}" y1="{y0 + 39.8:.2f}" x2="{slot_x0 + 76.0:.2f}" y2="{y0 + 39.8:.2f}" stroke="{COL_INK}" stroke-width="0.60"/>'
        f'<text x="{slot_x0 + 76.0:.2f}" y="{y0 + 46.2:.2f}" font-family="{F_MONO}" font-size="2.85" font-weight="600" fill="{COL_INK}" text-anchor="end">PATCH 80×42MM (±1.5MM)</text>'
    )


def draw_vendor_front_wall(cx: float, cy: float, panel_h_mm: float = 84.5) -> str:
    """
    FACE 03 (前开合立面): 厂家真实面板 355.0 × 84.5 mm，两翼版心 316.0 × 56.0 mm。
    中央封签上下短定位刻线严格退让压痕线与裁切边 3.00 mm (>= 2.5~3.0mm)。
    """
    w, h = 316.0, 56.0
    x0, y0 = cx - w / 2.0, cy - h / 2.0
    x1, y1 = cx + w / 2.0, cy + h / 2.0
    sw = 94.0
    sx0, sx1 = cx - sw / 2.0, cx + sw / 2.0
    lw = sx0 - x0 - 8.5
    rx0 = sx1 + 8.5
    y_top = cy - panel_h_mm / 2.0 + 3.0
    y_bot = cy + panel_h_mm / 2.0 - 3.0

    edge_ticks = "".join(
        f'<line x1="{ax:.2f}" y1="{ya:.2f}" x2="{ax:.2f}" y2="{yb:.2f}" stroke="{COL_INK}" stroke-width="0.9"/>'
        for ax in (sx0, sx1)
        for (ya, yb) in ((y_top, y_top + 4.8), (y_bot - 4.8, y_bot))
    )
    return (
        f'{edge_ticks}'
        f'<text x="{cx:.2f}" y="{cy - 6.0:.2f}" font-family="{F_MONO}" font-size="4.4" font-weight="800" letter-spacing="0.7" fill="{COL_INK}" text-anchor="middle">SEAL PASS-THROUGH (85MM)</text>'
        f'<text x="{cx:.2f}" y="{cy + 4.0:.2f}" font-family="{F_SANS}" font-size="4.1" font-weight="600" letter-spacing="0.5" fill="{COL_INK}" text-anchor="middle">封箱签贯通 85mm 前立面直抵底缝</text>'
        f'<text x="{cx:.2f}" y="{y_bot - 3.5:.2f}" font-family="{F_MONO}" font-size="3.4" font-weight="600" fill="{COL_INK}" text-anchor="middle">▼ CROSS OPENING SEAM TO BOTTOM BASE ▼</text>'
        f'<rect x="{x0:.2f}" y="{y0 + 2.5:.2f}" width="{lw:.2f}" height="4.2" fill="none" stroke="{COL_INK}" stroke-width="0.55"/>'
        f'{svg_hazard_stripes(x0, y0 + 2.5, lw, 4.2, stripe_w=2.0, period=4.8)}'
        f'<rect x="{x0:.2f}" y="{y0 + 11.4:.2f}" width="39.5" height="12.0" fill="{COL_INK}"/>'
        f'<text x="{x0 + 19.75:.2f}" y="{y0 + 20.1:.2f}" font-family="{F_MONO}" font-size="7.6" font-weight="800" letter-spacing="1.2" fill="#FFFFFF" text-anchor="middle">PREP</text>'
        f'<text x="{x0 + 44.0:.2f}" y="{y0 + 20.1:.2f}" font-family="{F_MONO}" font-size="7.6" font-weight="800" letter-spacing="0.9" fill="{COL_INK}">ARCHIVE</text>'
        f'<text x="{x0:.2f}" y="{y0 + 33.2:.2f}" font-family="{F_MONO}" font-size="4.4" font-weight="600" letter-spacing="0.45" fill="{COL_INK}">5-PLY HEAVY EE-FLUTE CHASSIS</text>'
        f'<text x="{x0:.2f}" y="{y0 + 42.6:.2f}" font-family="{F_MONO}" font-size="3.3" font-weight="600" letter-spacing="0.2" fill="{COL_INK}">EXT 360×257×85MM · DUAL A4 + 15MM EPE</text>'
        f'<line x1="{x0:.2f}" y1="{y1 - 4.5:.2f}" x2="{x0 + lw:.2f}" y2="{y1 - 4.5:.2f}" stroke="{COL_INK}" stroke-width="0.85"/>'
        f'<rect x="{rx0:.2f}" y="{y0 + 2.5:.2f}" width="{lw:.2f}" height="4.2" fill="none" stroke="{COL_INK}" stroke-width="0.55"/>'
        f'{svg_hazard_stripes(rx0, y0 + 2.5, lw, 4.2, stripe_w=2.0, period=4.8)}'
        f'<text x="{x1 - 46.5:.2f}" y="{y0 + 19.8:.2f}" font-family="{F_SANS}" font-size="6.4" font-weight="800" letter-spacing="0.7" fill="{COL_INK}" text-anchor="end">精密活页资料</text>'
        f'<rect x="{x1 - 43.0:.2f}" y="{y0 + 11.4:.2f}" width="43.0" height="12.0" fill="{COL_INK}"/>'
        f'<text x="{x1 - 21.5:.2f}" y="{y0 + 19.7:.2f}" font-family="{F_SANS}" font-size="5.8" font-weight="800" letter-spacing="1.0" fill="#FFFFFF" text-anchor="middle">防潮勿压</text>'
        f'<text x="{x1:.2f}" y="{y0 + 33.2:.2f}" font-family="{F_MONO}" font-size="4.4" font-weight="600" letter-spacing="0.45" fill="{COL_INK}" text-anchor="end">KEEP FLAT &amp; DRY · DO NOT BEND</text>'
        f'<text x="{x1:.2f}" y="{y0 + 42.6:.2f}" font-family="{F_SANS}" font-size="3.4" font-weight="600" letter-spacing="0.3" fill="{COL_INK}" text-anchor="end">沿前底缝划开封签 · 完整清单见盒盖内侧</text>'
        f'<line x1="{rx0:.2f}" y1="{y1 - 4.5:.2f}" x2="{x1:.2f}" y2="{y1 - 4.5:.2f}" stroke="{COL_INK}" stroke-width="0.85"/>'
    )


def draw_vendor_side_wall(cx: float, cy: float) -> str:
    """
    FACE 04 / 05 (上下外露侧壁): 厂家真实压痕面板 257.0 × 85.0 mm，版心 216.0 × 52.0 mm。
    正文与参数统一采用 SemiBold 600 兼顾防断墨与防洇墨，标题保持 Bold/ExtraBold 800。
    """
    w, h = 216.0, 52.0
    x0, y0 = cx - w / 2.0, cy - h / 2.0
    x1, y1 = cx + w / 2.0, cy + h / 2.0
    bx = x0 + 126.0
    return (
        f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{w:.2f}" height="{h:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.9"/>'
        f'<rect x="{x0 + 6.0:.2f}" y="{y0 + 5.8:.2f}" width="34.5" height="11.8" fill="{COL_INK}"/>'
        f'<text x="{x0 + 23.25:.2f}" y="{y0 + 14.3:.2f}" font-family="{F_MONO}" font-size="7.3" font-weight="800" letter-spacing="1.2" fill="#FFFFFF" text-anchor="middle">PREP</text>'
        f'<text x="{x0 + 45.0:.2f}" y="{y0 + 14.3:.2f}" font-family="{F_MONO}" font-size="6.6" font-weight="800" letter-spacing="0.65" fill="{COL_INK}">ARCHIVE UNIT</text>'
        f'<text x="{x0 + 6.0:.2f}" y="{y0 + 26.8:.2f}" font-family="{F_MONO}" font-size="4.4" font-weight="600" letter-spacing="0.3" fill="{COL_INK}">EXT 360×257×85MM · 5-PLY EE</text>'
        f'<text x="{x0 + 6.0:.2f}" y="{y0 + 36.2:.2f}" font-family="{F_MONO}" font-size="4.3" font-weight="600" letter-spacing="0.3" fill="{COL_INK}">INT 330×250×78MM · Z-STACK ▲ UP</text>'
        f'<text x="{x0 + 6.0:.2f}" y="{y0 + 45.2:.2f}" font-family="{F_MONO}" font-size="3.2" font-weight="600" letter-spacing="0.2" fill="{COL_INK}">DOUBLE-ROLL SIDE WALL · STACK FLAT</text>'
        f'<line x1="{bx:.2f}" y1="{y0:.2f}" x2="{bx:.2f}" y2="{y1:.2f}" stroke="{COL_INK}" stroke-width="0.8"/>'
        f'<rect x="{bx + 4.0:.2f}" y="{y0 + 2.5:.2f}" width="18.0" height="6.8" fill="{COL_INK}"/>'
        f'<text x="{bx + 13.0:.2f}" y="{y0 + 7.5:.2f}" font-family="{F_MONO}" font-size="4.35" font-weight="800" letter-spacing="0.45" fill="#FFFFFF" text-anchor="middle">TOP</text>'
        f'<text x="{bx + 24.8:.2f}" y="{y0 + 7.6:.2f}" font-family="{F_MONO}" font-size="4.1" font-weight="800" fill="{COL_INK}">15.0MM TRAY</text>'
        f'<text x="{bx + 4.0:.2f}" y="{y0 + 14.8:.2f}" font-family="{F_MONO}" font-size="3.15" font-weight="600" fill="{COL_INK}">▲ EPE · 13×PVC + 2×A6</text>'
        f'<line x1="{bx:.2f}" y1="{y0 + 17.5:.2f}" x2="{x1:.2f}" y2="{y0 + 17.5:.2f}" stroke="{COL_INK}" stroke-width="0.55" stroke-dasharray="3.0 2.2"/>'
        f'<rect x="{bx + 4.0:.2f}" y="{y0 + 19.8:.2f}" width="18.0" height="6.8" fill="{COL_INK}"/>'
        f'<text x="{bx + 13.0:.2f}" y="{y0 + 24.8:.2f}" font-family="{F_MONO}" font-size="4.35" font-weight="800" letter-spacing="0.45" fill="#FFFFFF" text-anchor="middle">MID</text>'
        f'<text x="{bx + 24.8:.2f}" y="{y0 + 24.9:.2f}" font-family="{F_MONO}" font-size="4.1" font-weight="800" fill="{COL_INK}">26.0MM VOL.02</text>'
        f'<text x="{bx + 4.0:.2f}" y="{y0 + 32.1:.2f}" font-family="{F_MONO}" font-size="3.15" font-weight="600" fill="{COL_INK}">■ A4 30-RING · SPINE R</text>'
        f'<line x1="{bx:.2f}" y1="{y0 + 34.8:.2f}" x2="{x1:.2f}" y2="{y0 + 34.8:.2f}" stroke="{COL_INK}" stroke-width="0.55" stroke-dasharray="3.0 2.2"/>'
        f'<rect x="{bx + 4.0:.2f}" y="{y0 + 37.0:.2f}" width="18.0" height="6.8" fill="{COL_INK}"/>'
        f'<text x="{bx + 13.0:.2f}" y="{y0 + 42.0:.2f}" font-family="{F_MONO}" font-size="4.35" font-weight="800" letter-spacing="0.45" fill="#FFFFFF" text-anchor="middle">BOT</text>'
        f'<text x="{bx + 24.8:.2f}" y="{y0 + 42.1:.2f}" font-family="{F_MONO}" font-size="4.1" font-weight="800" fill="{COL_INK}">26.0MM VOL.01</text>'
        f'<text x="{bx + 4.0:.2f}" y="{y0 + 49.2:.2f}" font-family="{F_MONO}" font-size="3.15" font-weight="600" fill="{COL_INK}">■ A4 30-RING · SPINE L</text>'
    )


def draw_vendor_bottom_base(cx: float, cy: float, panel_h_mm: float = 257.0) -> str:
    """
    FACE 06 (盒底面): 厂家真实压痕面板 360.0 × 257.0 mm，版心宽 270.0 mm。
    正文与参数行全部改为 SemiBold 600 兼顾防断墨与防洇墨，栏目标题保持 Bold/ExtraBold 800。
    """
    w, h = 270.0, 176.0
    x0, y0 = cx - w / 2.0, cy - h / 2.0
    x1 = cx + w / 2.0

    icons = []
    labels = [("THIS SIDE UP", "正放勿倒置"), ("KEEP DRY", "防雨防潮湿"), ("DO NOT BEND", "精密纸品勿折")]
    for idx, (en_l, cn_l) in enumerate(labels):
        ix = x0 + idx * 32.0
        iy = y0
        icons.append(f'<rect x="{ix:.2f}" y="{iy:.2f}" width="26.0" height="26.0" fill="none" stroke="{COL_INK}" stroke-width="0.75"/>')
        if idx == 0:
            icons.append(
                f'<path d="M {ix+8:.2f},{iy+18:.2f} L {ix+8:.2f},{iy+7:.2f} M {ix+5:.2f},{iy+10.5:.2f} L {ix+8:.2f},{iy+7:.2f} L {ix+11:.2f},{iy+10.5:.2f} '
                f'M {ix+18:.2f},{iy+18:.2f} L {ix+18:.2f},{iy+7:.2f} M {ix+15:.2f},{iy+10.5:.2f} L {ix+18:.2f},{iy+7:.2f} L {ix+21:.2f},{iy+10.5:.2f} '
                f'M {ix+4.5:.2f},{iy+21:.2f} L {ix+21.5:.2f},{iy+21:.2f}" fill="none" stroke="{COL_INK}" stroke-width="1.0" stroke-linecap="square"/>'
            )
        elif idx == 1:
            icons.append(
                f'<path d="M {ix+4.5:.2f},{iy+14:.2f} A 8.5,8.5 0 0,1 {ix+21.5:.2f},{iy+14:.2f} Z '
                f'M {ix+13:.2f},{iy+14:.2f} L {ix+13:.2f},{iy+20:.2f} A 2.0,2.0 0 0,1 {ix+9:.2f},{iy+20:.2f}" '
                f'fill="none" stroke="{COL_INK}" stroke-width="0.95"/>'
            )
        else:
            icons.append(
                f'<rect x="{ix+5:.2f}" y="{iy+9:.2f}" width="16.0" height="4.0" fill="none" stroke="{COL_INK}" stroke-width="0.85"/>'
                f'<rect x="{ix+5:.2f}" y="{iy+15:.2f}" width="16.0" height="4.0" fill="none" stroke="{COL_INK}" stroke-width="0.85"/>'
                f'<line x1="{ix+3.5:.2f}" y1="{iy+6:.2f}" x2="{ix+22.5:.2f}" y2="{iy+6:.2f}" stroke="{COL_INK}" stroke-width="1.0"/>'
            )
        icons.append(f'<text x="{ix+13:.2f}" y="{iy+31.0:.2f}" font-family="{F_MONO}" font-size="3.4" font-weight="600" text-anchor="middle" fill="{COL_INK}">{en_l}</text>')
        icons.append(f'<text x="{ix+13:.2f}" y="{iy+35.8:.2f}" font-family="{F_SANS}" font-size="3.5" font-weight="600" text-anchor="middle" fill="{COL_INK}">{cn_l}</text>')

    mx0 = x0 + 98.0
    mw = x1 - mx0  # 172.0 mm
    manifest_box = (
        f'<rect x="{mx0:.2f}" y="{y0:.2f}" width="{mw:.2f}" height="40.0" fill="none" stroke="{COL_INK}" stroke-width="0.65"/>'
        f'<rect x="{mx0:.2f}" y="{y0:.2f}" width="{mw:.2f}" height="10.6" fill="{COL_INK}"/>'
        f'<text x="{mx0 + 4.5:.2f}" y="{y0 + 7.2:.2f}" font-family="{F_MONO}" font-size="4.85" font-weight="800" letter-spacing="0.65" fill="#FFFFFF">INTERNAL ARCHITECTURE // Z-STACK</text>'
        f'<text x="{mx0 + 4.5:.2f}" y="{y0 + 17.0:.2f}" font-family="{F_MONO}" font-size="3.3" font-weight="600" fill="{COL_INK}">L3 TOP : 15MM BLACK EPE TRAY · 13×PVC (100×140) + 2×A6 (350G)</text>'
        f'<text x="{mx0 + 4.5:.2f}" y="{y0 + 23.7:.2f}" font-family="{F_MONO}" font-size="3.3" font-weight="600" fill="{COL_INK}">L2 MID : 230G A4 SIGNED LETTER + VOL.02 BINDER (26.0MM · SPINE R)</text>'
        f'<text x="{mx0 + 4.5:.2f}" y="{y0 + 30.4:.2f}" font-family="{F_MONO}" font-size="3.3" font-weight="600" fill="{COL_INK}">L1 BOT : VOL.01 BINDER (26.0MM · SPINE L) · ALT-SPINE BALANCE</text>'
        f'<text x="{mx0 + 4.5:.2f}" y="{y0 + 37.1:.2f}" font-family="{F_MONO}" font-size="3.3" font-weight="600" fill="{COL_INK}">CHASSIS: 5-PLY HEAVY EE-FLUTE (t=3.2MM) · PAP 20 CORRUGATED</text>'
    )

    by = cy - 18.0
    bh = 52.0
    bc_svg = svg_code39(x1 - 89.0, by + 15.2, 82.0, 16.0, "PREP-BOX-362585")

    y_bot_seam = cy + panel_h_mm / 2.0  # 真实物理前底开盖折线
    y_lock_top = y_bot_seam - 60.0      # 严格距开盖缝向内 60.0 mm
    y_lock_guide = y_lock_top - 2.0
    sx0, sx1 = cx - 47.0, cx + 47.0
    bottom_seal_zone = (
        f'<path d="M {sx0:.2f},{y_lock_guide + 6.5:.2f} L {sx0:.2f},{y_lock_guide:.2f} L {sx0 + 6.5:.2f},{y_lock_guide:.2f}" fill="none" stroke="{COL_INK}" stroke-width="1.05"/>'
        f'<path d="M {sx1:.2f},{y_lock_guide + 6.5:.2f} L {sx1:.2f},{y_lock_guide:.2f} L {sx1 - 6.5:.2f},{y_lock_guide:.2f}" fill="none" stroke="{COL_INK}" stroke-width="1.05"/>'
        f'<line x1="{sx0:.2f}" y1="{y_bot_seam - 7.5:.2f}" x2="{sx0:.2f}" y2="{y_bot_seam - 3.0:.2f}" stroke="{COL_INK}" stroke-width="0.9"/>'
        f'<line x1="{sx1:.2f}" y1="{y_bot_seam - 7.5:.2f}" x2="{sx1:.2f}" y2="{y_bot_seam - 3.0:.2f}" stroke="{COL_INK}" stroke-width="0.9"/>'
        f'<text x="{cx:.2f}" y="{y_lock_top + 17.0:.2f}" font-family="{F_MONO}" font-size="3.8" font-weight="800" letter-spacing="0.35" fill="{COL_INK}" text-anchor="middle">BOTTOM SEAL LOCK ZONE (60MM)</text>'
        f'<text x="{cx:.2f}" y="{y_lock_top + 28.0:.2f}" font-family="{F_SANS}" font-size="4.3" font-weight="600" fill="{COL_INK}" text-anchor="middle">20cm 封箱贴跨底缝锁口区（贴牢防开启）</text>'
        f'<text x="{cx:.2f}" y="{y_bot_seam - 6.0:.2f}" font-family="{F_MONO}" font-size="3.5" font-weight="600" fill="{COL_INK}" text-anchor="middle">▲ FRONT-BOTTOM OPENING SEAM (0MM) ▲</text>'
    )

    return (
        f'{"".join(icons)}'
        f'{manifest_box}'
        f'<rect x="{x0:.2f}" y="{by:.2f}" width="{w:.2f}" height="{bh:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.85"/>'
        f'<rect x="{x0:.2f}" y="{by:.2f}" width="{w:.2f}" height="11.2" fill="{COL_INK}"/>'
        f'<text x="{x0 + 5.5:.2f}" y="{by + 7.6:.2f}" font-family="{F_MONO}" font-size="4.85" font-weight="800" letter-spacing="0.65" fill="#FFFFFF">PREP // EVERGREEN UNIVERSAL CHASSIS</text>'
        f'<text x="{x1 - 48.0:.2f}" y="{by + 7.5:.2f}" font-family="{F_MONO}" font-size="4.55" font-weight="800" letter-spacing="0.60" fill="#FFFFFF" text-anchor="middle">PAP 20 · KRAFT</text>'
        f'<line x1="{x1 - 96.0:.2f}" y1="{by + 11.2:.2f}" x2="{x1 - 96.0:.2f}" y2="{by + bh:.2f}" stroke="{COL_INK}" stroke-width="0.75"/>'
        f'<text x="{x0 + 6.0:.2f}" y="{by + 19.8:.2f}" font-family="{F_MONO}" font-size="3.75" font-weight="600" fill="{COL_INK}">CUSTOM DIE: 769×724MM // EXT 360×257×85 · INT 330×250×78MM</text>'
        f'<text x="{x0 + 6.0:.2f}" y="{by + 28.0:.2f}" font-family="{F_MONO}" font-size="3.75" font-weight="600" fill="{COL_INK}">BOARD: 5-PLY HEAVY EE-FLUTE (t=3.2MM) · ALL PREP REVISIONS</text>'
        f'<text x="{x0 + 6.0:.2f}" y="{by + 36.2:.2f}" font-family="{F_MONO}" font-size="3.7" font-weight="600" fill="{COL_INK}">REPOSITORY: https://openlist.odyy345.com/PREP · @odyy345</text>'
        f'<text x="{x0 + 6.0:.2f}" y="{by + 44.4:.2f}" font-family="{F_MONO}" font-size="3.7" font-weight="600" fill="{COL_INK}">LICENSE: CC BY-NC-SA 4.0 · 100% RECYCLABLE CORRUGATED</text>'
        f'{bc_svg}'
        f'<text x="{x1 - 48.0:.2f}" y="{by + 38.6:.2f}" font-family="{F_MONO}" font-size="4.0" font-weight="800" text-anchor="middle" fill="{COL_INK}">*PREP-BOX-362585*</text>'
        f'<text x="{x1 - 48.0:.2f}" y="{by + 46.8:.2f}" font-family="{F_SANS}" font-size="3.8" font-weight="600" text-anchor="middle" fill="{COL_INK}">永久通版母盒 · 5层E瓦</text>'
        f'{bottom_seal_zone}'
    )


# ==================== 基于厂家原版 PDF 真实坐标的 1:1 透明印刷层构建 ====================

def build_plate_svg_on_vendor_canvas(
    geom: VendorCadGeometry,
    include_proof_note: bool = False,
    use_cmyk_sentinel: bool = False,
    pure_k100_note: bool = False,
) -> str:
    """
    在厂家原版 PDF 的精确 MediaBox (3140.72 × 2752.00 pt) 坐标系上生成印刷图文 SVG。
    use_cmyk_sentinel=True 时，盒盖与背脊两块大面积 PREP 黑底使用哨兵色以便在 PDF 流中精确转写为 C40 M20 Y0 K100。
    """
    f1 = geom.face01_top_lid
    f2 = geom.face02_back_spine
    f3 = geom.face03_front_wall
    f4 = geom.face04_upper_side
    f5 = geom.face05_lower_side
    f6 = geom.face06_bottom_base
    rb = COL_RICH_BLACK_SENTINEL if use_cmyk_sentinel else COL_INK

    nodes = [
        # 1. FACE 01 顶盖 (260 × 341): rotate(-90) -> CHASSIS.ID 靠左(背脊折线)，C-WRAP SEAL 靠右(前立面折线)
        f'<g id="FACE_01_TOP_LID" transform="rotate(-90 {f1.cx:.4f} {f1.cy:.4f})">'
        f'{draw_vendor_top_lid(f1.cx, f1.cy, panel_h_mm=f1.w, rich_black_fill=rb)}</g>',

        # 2. FACE 03 前开合立面 (84.5 × 355): rotate(-90) -> 与顶盖同朝向顺延，CROSS OPENING SEAM 箭头指向最右外裁切边
        f'<g id="FACE_03_FRONT_WALL" transform="rotate(-90 {f3.cx:.4f} {f3.cy:.4f})">'
        f'{draw_vendor_front_wall(f3.cx, f3.cy, panel_h_mm=f3.w)}</g>',

        # 3. FACE 02 背脊 (85 × 355): rotate(+90) -> 顶边贴右(顶盖折线)，底边贴左(盒底折线)
        f'<g id="FACE_02_BACK_SPINE" transform="rotate(90 {f2.cx:.4f} {f2.cy:.4f})">'
        f'{draw_vendor_back_spine(f2.cx, f2.cy, rich_black_fill=rb)}</g>',

        # 4. FACE 06 盒底 (257 × 360): rotate(+90) -> FRONT-BOTTOM OPENING SEAM 紧靠左折线，INTERNAL ARCHITECTURE 靠右
        f'<g id="FACE_06_BOTTOM_BASE" transform="rotate(90 {f6.cx:.4f} {f6.cy:.4f})">'
        f'{draw_vendor_bottom_base(f6.cx, f6.cy, panel_h_mm=f6.w)}</g>',

        # 5. FACE 04 上侧壁 (紧贴盒底上方的第一截 257×85 面板): 0° -> ▲ TOP 朝上(指向上卷边桥)，■ BOT 贴下(盒底上折线)
        f'<g id="FACE_04_UPPER_SIDE">{draw_vendor_side_wall(f4.cx, f4.cy)}</g>',

        # 6. FACE 05 下侧壁 (紧贴盒底下方的第一截 257×85 面板): rotate(180) -> ■ BOT 贴上(盒底下折线)，▲ TOP 朝下(指向下卷边桥)
        f'<g id="FACE_05_LOWER_SIDE" transform="rotate(180 {f5.cx:.4f} {f5.cy:.4f})">'
        f'{draw_vendor_side_wall(f5.cx, f5.cy)}</g>',
    ]

    if include_proof_note:
        color_tag = "100% PURE SINGLE-BLACK K100 (C0 M0 Y0 K100)" if pure_k100_note else "HERO BLOCKS C40M20Y0K100 + TEXT/LINES K100"
        nodes.append(
            f'<text x="{geom.page_w_mm - 28.0:.2f}" y="26.0" font-family="{F_MONO}" font-size="4.2" '
            f'font-weight="800" fill="{COL_DIM}" text-anchor="end">'
            f'PROOF OVERLAY // VENDOR CAD ({geom.page_w_pt:.2f}×{geom.page_h_pt:.2f}PT) · {color_tag}</text>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{geom.page_w_pt}pt" height="{geom.page_h_pt}pt" '
        f'viewBox="0 0 {geom.page_w_mm:.6f} {geom.page_h_mm:.6f}">\n'
        f'  <g id="LAYER_PRINT_K100">{"".join(nodes)}</g>\n'
        f'</svg>\n'
    )


def rewrite_pdf_stream_dual_cmyk(raw_bytes: bytes) -> bytes:
    """
    将 PDF 底层绘图流中的颜色精确重映射至 DeviceCMYK 双黑印前规范：
    1. 哨兵色 #336699 (~0.2, ~0.4, ~0.6 rg) -> 冷四色黑 C40 M20 Y0 K100 (0.4 0.2 0 1 k)，仅用于顶盖与背脊两块大 PREP 黑底；
    2. 纯黑 RGB/Gray (0 0 0 rg/RG, 0 g/G)    -> 纯单黑 C0 M0 Y0 K100 (0 0 0 1 k/K)，用于全部文字、细线、图标与条码防重影；
    3. 纯白 RGB/Gray (1 1 1 rg/RG, 1 g/G)    -> 露底镂空 C0 M0 Y0 K0 (0 0 0 0 k/K)。
    """
    s = raw_bytes.decode("latin1")
    s = re.sub(r"0\.19\d*\s+0\.39\d*\s+0\.59\d*\s+rg\b", "0.4 0.2 0 1 k", s)
    s = re.sub(r"0\.2\d*\s+0\.4\d*\s+0\.6\d*\s+rg\b", "0.4 0.2 0 1 k", s)
    s = re.sub(r"(?<![0-9.])0\s+0\s+0\s+rg\b", "0 0 0 1 k", s)
    s = re.sub(r"(?<![0-9.])0\s+0\s+0\s+RG\b", "0 0 0 1 K", s)
    s = re.sub(r"(?<![0-9.])0\s+g\b", "0 0 0 1 k", s)
    s = re.sub(r"(?<![0-9.])0\s+G\b", "0 0 0 1 K", s)
    s = re.sub(r"(?<![0-9.])1\s+1\s+1\s+rg\b", "0 0 0 0 k", s)
    s = re.sub(r"(?<![0-9.])1\s+1\s+1\s+RG\b", "0 0 0 0 K", s)
    s = re.sub(r"(?<![0-9.])1\s+g\b", "0 0 0 0 k", s)
    s = re.sub(r"(?<![0-9.])1\s+G\b", "0 0 0 0 K", s)
    return s.encode("latin1")


def apply_dual_cmyk_to_page(page: pypdf.PageObject, writer: pypdf.PdfWriter) -> None:
    def fix_obj(obj):
        obj = obj.get_object()
        if isinstance(obj, pypdf.generic.DictionaryObject):
            if "/Group" in obj:
                grp = obj["/Group"].get_object()
                if "/CS" in grp:
                    grp[pypdf.generic.NameObject("/CS")] = pypdf.generic.NameObject("/DeviceCMYK")
            if "/Resources" in obj:
                res = obj["/Resources"].get_object()
                if "/XObject" in res:
                    xobjs = res["/XObject"].get_object()
                    for k in list(xobjs.keys()):
                        xo = xobjs[k].get_object()
                        if isinstance(xo, pypdf.generic.StreamObject):
                            xo.set_data(rewrite_pdf_stream_dual_cmyk(xo.get_data()))
                        fix_obj(xo)

    cs = pypdf.generic.DecodedStreamObject()
    cs.set_data(rewrite_pdf_stream_dual_cmyk(page.get_contents().get_data()))
    page[pypdf.generic.NameObject("/Contents")] = writer._add_object(cs)
    fix_obj(page)


def render_svg_to_exact_pt_pdf(svg_str: str, out_pdf: Path, w_pt: float, h_pt: float, dual_cmyk: bool) -> None:
    """按精确 PDF pt 尺寸渲染透明底矢量转曲 PDF，并按需执行 C40M20Y0K100 + K100 双黑分色。"""
    html = (
        f"<!DOCTYPE html><html><head><meta charset='utf-8'/>"
        f"<style>@page {{ size: {w_pt}pt {h_pt}pt; margin: 0; }} "
        f"html, body {{ margin: 0; padding: 0; background: transparent; }} "
        f"svg {{ display: block; width: {w_pt}pt; height: {h_pt}pt; }}</style></head>"
        f"<body>{svg_str}</body></html>"
    )
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        raw_pdf = tmp / "raw.pdf"
        outlined_pdf = tmp / "outlined.pdf"
        HTML(string=html).write_pdf(str(raw_pdf))
        subprocess.run(
            [
                "gs", "-q", "-dNOPAUSE", "-dBATCH", "-sDEVICE=pdfwrite",
                "-dNoOutputFonts", f"-sOutputFile={outlined_pdf}", str(raw_pdf),
            ],
            check=True,
        )

        reader = pypdf.PdfReader(str(outlined_pdf))
        writer = pypdf.PdfWriter()
        p = writer.add_page(reader.pages[0])
        if dual_cmyk:
            apply_dual_cmyk_to_page(p, writer)
        exact_box = pypdf.generic.RectangleObject([0.0, 0.0, w_pt, h_pt])
        p.mediabox = exact_box
        p.cropbox = exact_box
        p.trimbox = exact_box
        with open(out_pdf, "wb") as f:
            writer.write(f)


def strip_vendor_cad_dimensions(stream_latin1: str) -> bytes:
    """
    从厂家原版 PDF 的 /MC0 图层中无损剥离 CAD 尺寸标注（360 / 257 / 85 / 769 / 724 文字、引线与实心箭头），
    100% 完整保留所有物理裁切刀线（含 4 个锁扣插槽）与 /MC1 红色压痕线，彻底消除校对稿中的标注与图文重合。
    """
    # 1. 移除所有尺寸数字文本块 BT ... ET
    cleaned = re.sub(r"\bBT\b.*?\bET\b\s*", "", stream_latin1, flags=re.S)

    # 2. 移除独立的尺寸引线+箭头裁剪块 (257 / 85 / 769 / 724 均位于独立的 q 0 2752 ... re W n ... f Q 块中)
    def drop_dim_clip_group(m: re.Match) -> str:
        grp = m.group(0)
        # 仅包含实心箭头填充 (h f) 且不含曲线 (c) 的短块即为纯尺寸标注组
        if "\nf\n" in grp and " c\n" not in grp and len(grp) < 900:
            return ""
        return grp

    cleaned = re.sub(
        r"q\s+0\s+2752\s+3140\.722\s+-2752\s+re\s+W\s+n.*?\nQ\nQ\s*",
        drop_dim_clip_group,
        cleaned,
        flags=re.S,
    )

    # 3. 移除主刀线裁剪块末尾附带的 "360" 内部尺寸引线与实心箭头 (x=782.8932 / 794.9836 / 793.8025)，保留末尾闭合 Q
    cleaned = re.sub(
        r"q\s+1\s+0\s+0\s+1\s+782\.8932\s+956\.3193\s+cm.*?/CS0\s+cs\s+0\s+0\s+0\s+scn.*?\nf\nQ\n(?=Q)",
        "",
        cleaned,
        flags=re.S,
    )
    return cleaned.encode("latin1")


def build_dieline_overlay_pdf(vendor_pdf: Path, overlay_pdf: Path, out_pdf: Path) -> None:
    """
    以厂家原版 PDF 第 1 页为底层（保留 100% 原始物理矢量刀线、压痕线与原始 MediaBox，剥离压在版面上的 CAD 尺寸标注），
    在 (0, 0) 原点直接叠合顶层 K100 印刷图层。
    """
    v_reader = pypdf.PdfReader(str(vendor_pdf))
    o_reader = pypdf.PdfReader(str(overlay_pdf))
    base_page = v_reader.pages[0]
    over_page = o_reader.pages[0]

    for idx in range(4):
        if abs(float(base_page.mediabox[idx]) - float(over_page.mediabox[idx])) > 1e-3:
            raise RuntimeError(f"套准校验失败：MediaBox 不一致 {base_page.mediabox} vs {over_page.mediabox}")

    raw_stream = base_page.get_contents().get_data().decode("latin1")
    clean_bytes = strip_vendor_cad_dimensions(raw_stream)

    writer = pypdf.PdfWriter()
    added_page = writer.add_page(base_page)
    new_stream = pypdf.generic.DecodedStreamObject()
    new_stream.set_data(clean_bytes)
    added_page[pypdf.generic.NameObject("/Contents")] = writer._add_object(new_stream)
    added_page.merge_page(over_page)
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    with open(out_pdf, "wb") as f:
        writer.write(f)


def build_vendor_six_faces_pdf(geom: VendorCadGeometry, out_pdf: Path) -> None:
    """输出更新退让边距与反白字重后的 6 面独立正视图 1:1 审阅稿（4 页 380×280mm）。"""
    pw, ph = 380.0, 280.0
    f1 = geom.face01_top_lid
    f2 = geom.face02_back_spine
    f3 = geom.face03_front_wall
    f4 = geom.face04_upper_side
    f6 = geom.face06_bottom_base

    def wrap_sheet(title: str, inner_svg: str) -> str:
        return (
            f'<div class="p">'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{pw}mm" height="{ph}mm" viewBox="0 0 {pw} {ph}">'
            f'<rect x="0" y="0" width="{pw}" height="{ph}" fill="#FFFFFF"/>'
            f'<text x="10" y="7" font-family="{F_MONO}" font-size="3.6" font-weight="800" fill="{COL_DIM}">{title}</text>'
            f'{svg_reg_mark(6, 6)}{svg_reg_mark(pw-6, 6)}{svg_reg_mark(6, ph-6)}{svg_reg_mark(pw-6, ph-6)}'
            f'{inner_svg}'
            f'</svg></div>'
        )

    p1 = (
        f'<rect x="{190 - f1.h/2:.2f}" y="{140 - f1.w/2:.2f}" width="{f1.h:.2f}" height="{f1.w:.2f}" '
        f'fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>'
        f'{draw_vendor_top_lid(190.0, 140.0, panel_h_mm=f1.w)}'
    )
    p2 = (
        f'<text x="12.5" y="23" font-family="{F_MONO}" font-size="3.8" font-weight="800" fill="{COL_CREASE}">'
        f'FACE 02 // BACK SPINE ({f2.h:.1f} × {f2.w:.1f} MM REAL CAD CREASE · 1:1)</text>'
        f'<rect x="{190 - f2.h/2:.2f}" y="{68.5 - f2.w/2:.2f}" width="{f2.h:.2f}" height="{f2.w:.2f}" '
        f'fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>'
        f'{draw_vendor_back_spine(190.0, 68.5)}'
        f'<text x="12.5" y="147" font-family="{F_MONO}" font-size="3.8" font-weight="800" fill="{COL_CREASE}">'
        f'FACE 03 // FRONT OPENING WALL ({f3.h:.1f} × {f3.w:.1f} MM REAL CAD · 1:1)</text>'
        f'<rect x="{190 - f3.h/2:.2f}" y="{192.5 - f3.w/2:.2f}" width="{f3.h:.2f}" height="{f3.w:.2f}" '
        f'fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>'
        f'{draw_vendor_front_wall(190.0, 192.5, panel_h_mm=f3.w)}'
    )
    p3 = (
        f'<text x="61.5" y="23" font-family="{F_MONO}" font-size="3.8" font-weight="800" fill="{COL_CREASE}">'
        f'FACE 04 // UPPER SIDE WALL A ({f4.w:.1f} × {f4.h:.1f} MM · 1:1)</text>'
        f'<rect x="{190 - f4.w/2:.2f}" y="{68.5 - f4.h/2:.2f}" width="{f4.w:.2f}" height="{f4.h:.2f}" '
        f'fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>'
        f'{draw_vendor_side_wall(190.0, 68.5)}'
        f'<text x="61.5" y="147" font-family="{F_MONO}" font-size="3.8" font-weight="800" fill="{COL_CREASE}">'
        f'FACE 05 // LOWER SIDE WALL B ({f4.w:.1f} × {f4.h:.1f} MM · 1:1)</text>'
        f'<rect x="{190 - f4.w/2:.2f}" y="{192.5 - f4.h/2:.2f}" width="{f4.w:.2f}" height="{f4.h:.2f}" '
        f'fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>'
        f'{draw_vendor_side_wall(190.0, 192.5)}'
    )
    # 在 Page 4 正视图上也标出 4 个 50×9mm 锁扣插槽参考位置，直观展示 36mm 超大避让净空
    slot_refs = (
        f'<rect x="{190 - 180:.2f}" y="{140 - 128.5 + 39.25:.2f}" width="9.0" height="50.0" fill="none" stroke="#D92B2B" stroke-width="0.4" stroke-dasharray="2 1.2"/>'
        f'<rect x="{190 - 180:.2f}" y="{140 - 128.5 + 167.75:.2f}" width="9.0" height="50.0" fill="none" stroke="#D92B2B" stroke-width="0.4" stroke-dasharray="2 1.2"/>'
        f'<rect x="{190 + 180 - 9.0:.2f}" y="{140 - 128.5 + 39.25:.2f}" width="9.0" height="50.0" fill="none" stroke="#D92B2B" stroke-width="0.4" stroke-dasharray="2 1.2"/>'
        f'<rect x="{190 + 180 - 9.0:.2f}" y="{140 - 128.5 + 167.75:.2f}" width="9.0" height="50.0" fill="none" stroke="#D92B2B" stroke-width="0.4" stroke-dasharray="2 1.2"/>'
    )
    p4 = (
        f'<rect x="{190 - f6.h/2:.2f}" y="{140 - f6.w/2:.2f}" width="{f6.h:.2f}" height="{f6.w:.2f}" '
        f'fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>'
        f'{slot_refs}'
        f'{draw_vendor_bottom_base(190.0, 140.0, panel_h_mm=f6.w)}'
    )

    sheets = [
        wrap_sheet(f"VENDOR CAD 1:1 · SHEET 01/04 · FACE 01: TOP LID ({f1.h:.0f}×{f1.w:.0f}MM REAL CREASE)", p1),
        wrap_sheet("VENDOR CAD 1:1 · SHEET 02/04 · FACE 02 (BACK SPINE) & FACE 03 (FRONT WALL)", p2),
        wrap_sheet("VENDOR CAD 1:1 · SHEET 03/04 · FACE 04 & 05: OUTER SIDE WALLS (257×85MM × 2)", p3),
        wrap_sheet("VENDOR CAD 1:1 · SHEET 04/04 · FACE 06: BOTTOM BASE (360×257MM · RED = 4 CUT SLOTS)", p4),
    ]
    html = (
        f"<!DOCTYPE html><html><head><meta charset='utf-8'/>"
        f"<style>@page {{ size: {pw}mm {ph}mm; margin: 0; }} * {{ margin:0; padding:0; }} "
        f".p {{ width:{pw}mm; height:{ph}mm; overflow:hidden; page-break-after:always; }} "
        f".p:last-child {{ page-break-after:auto; }} svg {{ display:block; width:{pw}mm; height:{ph}mm; }}</style></head>"
        f"<body>{''.join(sheets)}</body></html>"
    )
    with tempfile.TemporaryDirectory() as tmpdir:
        raw_pdf = Path(tmpdir) / "six_raw.pdf"
        HTML(string=html).write_pdf(str(raw_pdf))
        out_pdf.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "gs", "-q", "-dNOPAUSE", "-dBATCH", "-sDEVICE=pdfwrite",
                "-dNoOutputFonts", f"-sOutputFile={out_pdf}", str(raw_pdf),
            ],
            check=True,
        )
    print(f"Generated {out_pdf} (4 pages · 1:1 six-face upright review plates)")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="基于厂家原版矢量刀图 PDF (3140.72×2752.00pt) 生成 (0,0) 零误差套准 K100 印刷原稿"
    )
    parser.add_argument(
        "--vendor-pdf",
        type=Path,
        default=DEFAULT_VENDOR_PDF,
        help="厂家原版矢量刀图 PDF 路径",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="输出目录（默认：双黑版输出至 01_发给纸箱厂_1比1印前原稿，--pure-k100 版输出至 01_发给纸箱厂_1比1印前原稿_纯黑K100）",
    )
    parser.add_argument(
        "--pure-k100",
        action="store_true",
        help="输出全幅 100%% 纯单黑 C0 M0 Y0 K100 版本（大面积 PREP 黑底亦锁定单通道 K100，适合单色柔印/丝印或纯单黑直喷）",
    )
    args = parser.parse_args()
    if args.out_dir is None:
        args.out_dir = Path(
            "dist/03_定制双本档案箱量产总包_360x257x85_5层E瓦/01_发给纸箱厂_1比1印前原稿_纯黑K100"
            if args.pure_k100
            else "dist/03_定制双本档案箱量产总包_360x257x85_5层E瓦/01_发给纸箱厂_1比1印前原稿"
        )
    args.out_dir.mkdir(parents=True, exist_ok=True)

    geom = parse_vendor_cad_geometry(args.vendor_pdf)
    print(
        f"Parsed vendor CAD MediaBox: {geom.page_w_pt:.3f} × {geom.page_h_pt:.3f} pt "
        f"({geom.page_w_mm:.3f} × {geom.page_h_mm:.3f} mm)"
    )
    for pb in (
        geom.face06_bottom_base,
        geom.face02_back_spine,
        geom.face01_top_lid,
        geom.face03_front_wall,
        geom.face04_upper_side,
        geom.face05_lower_side,
    ):
        print(f"  {pb.name:20s}: [{pb.x0:7.3f}, {pb.x1:7.3f}] × [{pb.y0:7.3f}, {pb.y1:7.3f}] mm  ({pb.w:.2f} × {pb.h:.2f} mm)")

    use_sentinel = not args.pure_k100
    mode_desc = "100% PURE K100 (C0M0Y0K100)" if args.pure_k100 else "C40M20Y0K100 + K100"

    # 1. 下厂净版印刷稿 (plate_only): 全矢量转曲 + 0.001pt MediaBox
    svg_plate_view = build_plate_svg_on_vendor_canvas(
        geom, include_proof_note=False, use_cmyk_sentinel=False, pure_k100_note=args.pure_k100
    )
    (args.out_dir / "prep_vendor_360x257x85_full_print_plate_only_1to1.svg").write_text(svg_plate_view, encoding="utf-8")
    svg_plate_cmyk = build_plate_svg_on_vendor_canvas(
        geom, include_proof_note=False, use_cmyk_sentinel=use_sentinel, pure_k100_note=args.pure_k100
    )
    plate_pdf = args.out_dir / "prep_vendor_360x257x85_full_print_plate_only_1to1.pdf"
    render_svg_to_exact_pt_pdf(svg_plate_cmyk, plate_pdf, geom.page_w_pt, geom.page_h_pt, dual_cmyk=True)
    print(f"Generated {plate_pdf} (exact MediaBox {geom.page_w_pt:.3f}×{geom.page_h_pt:.3f}pt · {mode_desc})")

    # 2. 带刀线校对稿 (dieline): 底层 = 剥离尺寸标注的厂家原版 PDF 物理刀线，顶层 = (0,0) 叠合印刷层
    svg_proof_view = build_plate_svg_on_vendor_canvas(
        geom, include_proof_note=True, use_cmyk_sentinel=False, pure_k100_note=args.pure_k100
    )
    (args.out_dir / "prep_vendor_360x257x85_full_print_dieline_1to1.svg").write_text(svg_proof_view, encoding="utf-8")
    svg_proof_cmyk = build_plate_svg_on_vendor_canvas(
        geom, include_proof_note=True, use_cmyk_sentinel=use_sentinel, pure_k100_note=args.pure_k100
    )
    with tempfile.TemporaryDirectory() as tmpdir:
        proof_over_pdf = Path(tmpdir) / "proof_overlay.pdf"
        render_svg_to_exact_pt_pdf(svg_proof_cmyk, proof_over_pdf, geom.page_w_pt, geom.page_h_pt, dual_cmyk=True)
        die_pdf = args.out_dir / "prep_vendor_360x257x85_full_print_dieline_1to1.pdf"
        build_dieline_overlay_pdf(args.vendor_pdf, proof_over_pdf, die_pdf)
    print(f"Generated {die_pdf} (original vendor CAD bottom + {mode_desc} print layer merged at (0,0))")

    # 3. 六面独立正立审阅稿 (six_faces)
    six_pdf = args.out_dir / "prep_vendor_360x257x85_six_faces_1to1.pdf"
    build_vendor_six_faces_pdf(geom, six_pdf)


if __name__ == "__main__":
    main()
