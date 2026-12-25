#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "weasyprint>=62.0",
# ]
# ///
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。

"""
PREP (Plural Response & Emergency Protocol)
【永久通版母盒 + 模块化版本补丁贴】灵活量产方案生成器
适配现货公版 36 × 26 × 8 cm 飞机盒（外径 360×260×80mm / 内径约 346×252×75mm，0元刀模费）

核心解决痛点：
- 纸箱厂批量印刷（50~300个）单价最低，但若把 "REV 01"、"2026.12" 等版本信息印死在纸盒上，
  后续协议升级到 REV 02 / REV 03 时库存纸盒就会过时。
- 本方案采用【通用母盒底版 + 模块化版本补丁贴】工业架构：
  1. 盒体印刷版（100% 去版本号、去日期、去固定批次）：可一次性向工厂批量订购 100~300 个永久通版母盒；
     顶盖右侧与后背书脊右侧均预设精密虚线对位框（不贴贴纸时也可直接手写，贴上补丁贴即严丝合缝）。
  2. 版本补丁贴（自家 MP-2014 用 A4 浅色牛皮不干胶随用随打）：每张 A4 竖版拼 4 套完整补丁
     （顶盖 96×66mm 版本配额大铭牌贴 + 后背书脊 56×42mm 版本小贴 + 34×42mm 内托盘/活页本微型版本标）。
     未来升级版本时只需运行：
       uv run --offline build_evergreen_box.py --patches-only --rev "REV 02" --issued "2027.06" --count 20
     即可 5 秒生成新版补丁贴，库存母盒 100% 继续沿用，零报废！

默认输出至 dist/04_双本盒_公版36x26x8cm免开模方案/C_通版母盒_免改版永久通用/：
1. prep_evergreen36x26x8_full_print_dieline_1to1.pdf (& .svg)   —— 1:1 通版母盒完整展开对位总图（含公版参考刀线）
2. prep_evergreen36x26x8_full_print_plate_only_1to1.pdf (& .svg)—— 1:1 通版母盒纯黑 K100 制版菲林原稿
3. prep_evergreen36x26x8_six_faces_1to1.pdf                     —— 1:1 通版母盒六面独立分版稿（4页 380×280mm）
4. prep_evergreen_revision_patches_a4_4up.pdf                   —— 配套 A4 不干胶版本补丁贴（4套/张，默认 REV 01 / 12套 = 3张A4）
"""

import argparse
from html import escape
from pathlib import Path
from weasyprint import HTML

# 复用已验证的 36×26×8cm 公版几何与矢量工具，并按【5层特硬 E 瓦（EE双E瓦，实测厚 t=3.2mm）】精确修正折弯与内径补偿
from build_std36x26x8_full_print import (
    W_LID_WING, W_DUST_FLAP, W_LOCK_TAB, H_LOCK_TAB,
    COL_CUT, COL_CREASE, COL_DIM, COL_INK, F_SANS, F_MONO,
    svg_code39, svg_hazard_stripes, svg_target_emblem, svg_reg_mark,
    render_single_svg_pdf,
)

# 5 层 EE 瓦（t = 3.2mm）公版 360×260×80mm 物理结构参数
T = 3.2                         # 5层特硬 EE 双E瓦实测纸板厚度 (3.0~3.4mm)
L_IN = 342.0                    # 内净长 (360 - 2×双折侧壁 ≈ 342mm，可直插 310mm 活页本 + 左右 15mm 原厚珍珠棉)
W_IN = 250.0                    # 内净宽 (260 - 3×3.2 ≈ 250mm)
H_IN = 70.0                     # 内净高 (80 - 3×3.2 ≈ 70mm = 双本 55mm + 15mm 珍珠棉顶托盘自压紧防晃)

W_BASE = L_IN + 2 * T           # 348.4 mm
W_LID = L_IN + 3 * T            # 351.6 mm
H_TUCK = 68.0                   # 前插舌
H_BRIDGE_TUCK = 3.2             # 5层瓦楞插舌折弯厚度桥 (t = 3.2mm)
H_LID_FRONT = H_IN + 2.2 * T    # 77.0 mm (盒盖前立面)
H_TOP_LID = W_IN + 2 * T        # 256.4 mm (盒盖顶面)
H_BACK_SPINE = H_IN + 2.2 * T   # 77.0 mm (后背书脊面)
H_BOTTOM = W_IN + 1.3 * T       # 254.2 mm (外底面)
H_INNER_FRONT = H_IN - 0.5      # 69.5 mm (内前壁)

W_SIDE_OUTER = H_IN + 2.2 * T   # 77.0 mm (左右外侧壁)
W_SIDE_ROLL = 7.0               # 5层瓦楞双折包边顶桥 (2*t + 0.6 = 7.0mm)
W_SIDE_INNER = H_IN - 1.5       # 68.5 mm (内侧锁扣壁)
SLOT_W = 4.2                    # 5层瓦楞底板锁扣槽宽 (t + 1.0 = 4.2mm)


# ==================== 去版本号的永久通版六面矢量绘制 ====================

def draw_evergreen_top_lid(cx: float, cy: float) -> str:
    """
    FACE 01 (通版顶盖): 314 × 226 mm（置于 352.6×256.4mm 顶盖面板内，完全去版本号！）
    针对 20cm(196~200mm) 跨盖封箱贴与 80mm 盒高的真实 C 型三面封口物理路径精确设计：
    - 顶盖前缘留位 55.0mm + 完整前立面 80.0mm + 跨底缝折贴盒底 65.0mm = 200.0mm (196mm 封箱贴可贴盒底 61mm 牢牢锁死箱口！)
    - 上半与中段（距前折线 62~240mm）100% 避开封箱贴，完整排布主标志、规格表与超大 156×95mm 手写/版本补丁区！
    """
    w, h = 314.0, 224.0
    x0, y0 = cx - w / 2.0, cy - h / 2.0
    x1, y1 = cx + w / 2.0, cy + h / 2.0
    y_crease = cy + H_TOP_LID / 2.0  # cy + 128.2 mm（物理盒盖前折线）
    y_seal_top = y_crease - 55.0     # cy + 73.2 mm（距物理前折线严格 55.0 mm！）
    el = []

    # 顶角 L 型重黑框标
    cl = 8.5
    for (px, py, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        el.append(
            f'<path d="M {px:.2f},{py + dy * cl:.2f} L {px:.2f},{py:.2f} L {px + dx * cl:.2f},{py:.2f}" '
            f'fill="none" stroke="{COL_INK}" stroke-width="1.25"/>'
        )

    # 顶栏：纯永恒型号
    el.append(f'<line x1="{x0:.2f}" y1="{y0 + 12.5:.2f}" x2="{x1:.2f}" y2="{y0 + 12.5:.2f}" stroke="{COL_INK}" stroke-width="1.1"/>')
    el.append(
        f'<text x="{x0 + 2:.2f}" y="{y0 + 8.6:.2f}" font-family="{F_MONO}" font-size="4.0" font-weight="800" letter-spacing="0.45" fill="{COL_INK}">'
        f'CHASSIS.ID: PREP-ARCHIVE-STD // UNIVERSAL DOCUMENTATION CONTAINER</text>'
    )
    el.append(
        f'<text x="{x1 - 2:.2f}" y="{y0 + 8.6:.2f}" font-family="{F_MONO}" font-size="4.0" font-weight="800" letter-spacing="0.45" fill="{COL_INK}" text-anchor="end">'
        f'STD 360×260×80MM · ISO-A4 × 2</text>'
    )

    # 主标志区
    el.append(f'<rect x="{x0:.2f}" y="{y0 + 18.5:.2f}" width="106.0" height="34.0" fill="{COL_INK}"/>')
    el.append(
        f'<text x="{x0 + 53.0:.2f}" y="{y0 + 44.0:.2f}" font-family="{F_MONO}" font-size="27.0" font-weight="900" letter-spacing="3.8" fill="#FFFFFF" text-anchor="middle">PREP</text>'
    )
    el.append(
        f'<text x="{x0 + 115.0:.2f}" y="{y0 + 31.8:.2f}" font-family="{F_MONO}" font-size="9.2" font-weight="900" letter-spacing="1.2" fill="{COL_INK}">REFERENCE ARCHIVE</text>'
    )
    el.append(
        f'<text x="{x0 + 115.0:.2f}" y="{y0 + 42.0:.2f}" font-family="{F_MONO}" font-size="5.3" font-weight="800" letter-spacing="0.8" fill="{COL_INK}">DUAL-VOLUME LOOSE-LEAF &amp; CARD MODULE</text>'
    )
    el.append(
        f'<text x="{x0 + 115.0:.2f}" y="{y0 + 51.0:.2f}" font-family="{F_SANS}" font-size="5.6" font-weight="800" letter-spacing="1.2" fill="{COL_INK}">模块化双卷活页资料与图卡收纳箱</text>'
    )
    el.append(svg_target_emblem(x1 - 20.0, y0 + 35.5, r=14.8, sw=0.9))

    # 45° 矢量斜纹带 + 精密刻度尺
    el.append(f'<rect x="{x0:.2f}" y="{y0 + 58.0:.2f}" width="{w:.2f}" height="4.2" fill="none" stroke="{COL_INK}" stroke-width="0.55"/>')
    el.append(svg_hazard_stripes(x0, y0 + 58.0, w, 4.2, stripe_w=2.2, period=5.4))

    ry = y0 + 67.5
    el.append(f'<line x1="{x0:.2f}" y1="{ry:.2f}" x2="{x1:.2f}" y2="{ry:.2f}" stroke="{COL_INK}" stroke-width="0.55"/>')
    for step in range(0, 311, 10):
        rx = x0 + step * (w / 310.0)
        major = (step % 50 == 0)
        th = 3.6 if major else 1.7
        el.append(f'<line x1="{rx:.2f}" y1="{ry:.2f}" x2="{rx:.2f}" y2="{ry + th:.2f}" stroke="{COL_INK}" stroke-width="0.45"/>')
        if major:
            anc = "start" if step == 0 else ("end" if step >= 300 else "middle")
            el.append(
                f'<text x="{rx:.2f}" y="{ry + 7.4:.2f}" font-family="{F_MONO}" font-size="3.4" font-weight="800" fill="{COL_INK}" text-anchor="{anc}">{step:03d}MM</text>'
            )

    # ==================== 中段双栏宽幅区（位于 y0+80 .. y_seal_top-8，高 97mm，100% 不被封箱贴触碰！） ====================
    gy = y0 + 80.0
    gh = y_seal_top - gy - 7.5  # 约 97.7 mm 高！
    col_l_w = 152.0
    col_gap = 6.0
    col_r_x0 = x0 + col_l_w + col_gap
    col_r_w = x1 - col_r_x0     # 156.0 mm 超宽手写/补丁区！

    # ---------- 左栏 (152 × 97.7 mm)：永久容器规格与卷册配置 ----------
    el.append(f'<rect x="{x0:.2f}" y="{gy:.2f}" width="{col_l_w:.2f}" height="{gh:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.9"/>')
    el.append(f'<rect x="{x0:.2f}" y="{gy:.2f}" width="{col_l_w:.2f}" height="10.0" fill="{COL_INK}"/>')
    el.append(f'<text x="{x0 + 4.5:.2f}" y="{gy + 6.9:.2f}" font-family="{F_MONO}" font-size="4.0" font-weight="800" letter-spacing="0.7" fill="#FFFFFF">01 // CONTAINER SPECIFICATIONS</text>')

    mid_x = x0 + col_l_w / 2.0
    r1_y = gy + 10.0 + 28.0
    r2_y = r1_y + 28.0
    el.append(f'<line x1="{x0:.2f}" y1="{r1_y:.2f}" x2="{x0 + col_l_w:.2f}" y2="{r1_y:.2f}" stroke="{COL_INK}" stroke-width="0.5"/>')
    el.append(f'<line x1="{x0:.2f}" y1="{r2_y:.2f}" x2="{x0 + col_l_w:.2f}" y2="{r2_y:.2f}" stroke="{COL_INK}" stroke-width="0.5"/>')
    el.append(f'<line x1="{mid_x:.2f}" y1="{gy + 10.0:.2f}" x2="{mid_x:.2f}" y2="{r2_y:.2f}" stroke="{COL_INK}" stroke-width="0.5"/>')

    cells = [
        (x0 + 4.5, gy + 18.0, "CONTAINER SPEC // 规格", "360×260×80 (5-PLY)"),
        (mid_x + 4.5, gy + 18.0, "PRIMARY BAY // 主容量", "2 × A4 30-RING"),
        (x0 + 4.5, r1_y + 8.0, "UPPER TRAY // 顶层托盘", "15MM EPE · A6/PVC"),
        (mid_x + 4.5, r1_y + 8.0, "BOARD // 瓦楞材质", "5-PLY EE-FLUTE"),
    ]
    for tx, ty, k_s, v_s in cells:
        el.append(f'<text x="{tx:.2f}" y="{ty:.2f}" font-family="{F_SANS}" font-size="3.6" font-weight="800" fill="{COL_INK}">{k_s}</text>')
        el.append(f'<text x="{tx:.2f}" y="{ty + 11.5:.2f}" font-family="{F_MONO}" font-size="5.6" font-weight="900" fill="{COL_INK}">{v_s}</text>')

    el.append(f'<text x="{x0 + 4.5:.2f}" y="{r2_y + 7.5:.2f}" font-family="{F_SANS}" font-size="3.6" font-weight="800" fill="{COL_INK}">VOLUME CONFIGURATION // 归档卷册配置</text>')
    for bx, btxt in ((x0 + 4.5, "VOL.I + VOL.II 双卷合装"), (mid_x + 4.5, "CUSTOM 自定义归档")):
        el.append(f'<rect x="{bx:.2f}" y="{r2_y + 13.0:.2f}" width="4.8" height="4.8" fill="none" stroke="{COL_INK}" stroke-width="0.65"/>')
        el.append(f'<text x="{bx + 7.2:.2f}" y="{r2_y + 17.2:.2f}" font-family="{F_SANS}" font-size="4.7" font-weight="800" fill="{COL_INK}">{btxt}</text>')

    # ---------- 右栏 (156 × 97.7 mm)：超大板书级【版本/编号/手写备注区】（兼容 96×66 补丁贴 + 右侧自由备注） ----------
    el.append(f'<rect x="{col_r_x0:.2f}" y="{gy:.2f}" width="{col_r_w:.2f}" height="{gh:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.9"/>')
    el.append(f'<rect x="{col_r_x0:.2f}" y="{gy:.2f}" width="{col_r_w:.2f}" height="10.0" fill="{COL_INK}"/>')
    el.append(f'<text x="{col_r_x0 + 4.5:.2f}" y="{gy + 6.9:.2f}" font-family="{F_MONO}" font-size="4.0" font-weight="800" letter-spacing="0.6" fill="#FFFFFF">02 // LARGE HANDWRITING &amp; REVISION PATCH</text>')

    # 左侧预留 96×66mm 标准补丁贴虚线框（不贴贴纸时直接大字手写版本+编号；右侧 52mm 为发行日期/备注栏）
    px0, py0, pw_p, ph_p = col_r_x0 + 4.0, gy + 13.0, 96.0, 66.0
    el.append(f'<rect x="{px0:.2f}" y="{py0:.2f}" width="{pw_p:.2f}" height="{ph_p:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.55" stroke-dasharray="2.8 1.8"/>')
    pl = 4.0
    for (ax, ay, dx, dy) in ((px0, py0, 1, 1), (px0 + pw_p, py0, -1, 1), (px0, py0 + ph_p, 1, -1), (px0 + pw_p, py0 + ph_p, -1, -1)):
        el.append(f'<path d="M {ax:.2f},{ay + dy*pl:.2f} L {ax:.2f},{ay:.2f} L {ax + dx*pl:.2f},{ay:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.85"/>')

    el.append(f'<text x="{px0 + 4.0:.2f}" y="{py0 + 7.5:.2f}" font-family="{F_SANS}" font-size="3.8" font-weight="800" fill="{COL_INK}">REVISION / 版本号 <tspan font-family="{F_MONO}" font-size="3.1">(可贴96×66补丁)</tspan></text>')
    el.append(f'<line x1="{px0 + 4.0:.2f}" y1="{py0 + 29.5:.2f}" x2="{px0 + pw_p - 4.0:.2f}" y2="{py0 + 29.5:.2f}" stroke="{COL_INK}" stroke-width="0.55"/>')

    el.append(f'<text x="{px0 + 4.0:.2f}" y="{py0 + 38.5:.2f}" font-family="{F_SANS}" font-size="3.8" font-weight="800" fill="{COL_INK}">ARCHIVE UNIT NO. / 归档配额编号</text>')
    el.append(f'<line x1="{px0 + 4.0:.2f}" y1="{py0 + 60.5:.2f}" x2="{px0 + pw_p - 4.0:.2f}" y2="{py0 + 60.5:.2f}" stroke="{COL_INK}" stroke-width="0.55"/>')

    # 右侧独立自由手写栏 (52 × 66 mm：日期/经手人/卷册标注)
    rx_note = px0 + pw_p + 4.0
    el.append(f'<text x="{rx_note:.2f}" y="{py0 + 7.5:.2f}" font-family="{F_SANS}" font-size="3.6" font-weight="800" fill="{COL_INK}">DATE &amp; NOTES // 备注</text>')
    for li in range(4):
        ly_n = py0 + 19.0 + li * 14.0
        el.append(f'<line x1="{rx_note:.2f}" y1="{ly_n:.2f}" x2="{x1 - 4.0:.2f}" y2="{ly_n:.2f}" stroke="{COL_INK}" stroke-width="0.45" stroke-dasharray="1.8 1.4"/>')

    # 右栏最底一条通栏手写签注行 (148 × 14 mm)
    el.append(f'<text x="{col_r_x0 + 4.5:.2f}" y="{gy + gh - 5.0:.2f}" font-family="{F_SANS}" font-size="3.6" font-weight="800" fill="{COL_INK}">OWNER / 归属备注：</text>')
    el.append(f'<line x1="{col_r_x0 + 36.0:.2f}" y1="{gy + gh - 4.2:.2f}" x2="{x1 - 4.5:.2f}" y2="{gy + gh - 4.2:.2f}" stroke="{COL_INK}" stroke-width="0.5"/>')

    # ==================== 底部前缘封箱区（严格距物理前折线 55.0mm！与前立面 80mm + 盒底 65mm = 200mm！） ====================
    sw = 94.0
    sx0, sx1 = cx - sw / 2.0, cx + sw / 2.0
    y_guide_bot = y_crease - 2.5

    # 开放式底口虚线导轨：顶边严格锁定在 y_seal_top = y_crease - 55.0mm，直通物理前折线！
    el.append(
        f'<path d="M {sx0:.2f},{y_guide_bot:.2f} L {sx0:.2f},{y_seal_top:.2f} '
        f'L {sx1:.2f},{y_seal_top:.2f} L {sx1:.2f},{y_guide_bot:.2f}" '
        f'fill="none" stroke="{COL_INK}" stroke-width="0.7" stroke-dasharray="3.2 2.0"/>'
    )
    sl = 5.0
    for (ax, ay, dx, dy) in ((sx0, y_seal_top, 1, 1), (sx1, y_seal_top, -1, 1)):
        el.append(f'<path d="M {ax:.2f},{ay + dy*sl:.2f} L {ax:.2f},{ay:.2f} L {ax + dx*sl:.2f},{ay:.2f}" fill="none" stroke="{COL_INK}" stroke-width="1.1"/>')

    el.append(f'<text x="{cx:.2f}" y="{y_seal_top - 2.0:.2f}" font-family="{F_MONO}" font-size="3.4" font-weight="800" fill="{COL_INK}" text-anchor="middle">▼ ALIGN 20CM SEAL TOP HERE (55MM TO FRONT CREASE) ▼</text>')
    el.append(f'<text x="{cx:.2f}" y="{y_seal_top + 16.0:.2f}" font-family="{F_MONO}" font-size="3.9" font-weight="900" letter-spacing="0.4" fill="{COL_INK}" text-anchor="middle">C-WRAP SEAL ZONE (TOP 55MM)</text>')
    el.append(f'<text x="{cx:.2f}" y="{y_seal_top + 26.0:.2f}" font-family="{F_SANS}" font-size="4.4" font-weight="800" fill="{COL_INK}" text-anchor="middle">跨前立面(80mm)折贴至盒底(65mm)锁口</text>')
    el.append(f'<text x="{cx:.2f}" y="{y_guide_bot - 4.5:.2f}" font-family="{F_MONO}" font-size="3.6" font-weight="800" fill="{COL_INK}" text-anchor="middle">▼ FOLD DOWN OVER FRONT WALL ▼</text>')

    # 左右侧翼底栏格言（避开中央 94mm 封箱通道）
    el.append(f'<line x1="{x0:.2f}" y1="{y1 - 9.0:.2f}" x2="{sx0 - 7.0:.2f}" y2="{y1 - 9.0:.2f}" stroke="{COL_INK}" stroke-width="0.85"/>')
    el.append(f'<text x="{x0 + 1:.2f}" y="{y1 - 2.2:.2f}" font-family="{F_MONO}" font-size="4.0" font-weight="900" letter-spacing="0.6" fill="{COL_INK}">KEEP CALM · STAY ANCHORED</text>')

    el.append(f'<line x1="{sx1 + 7.0:.2f}" y1="{y1 - 9.0:.2f}" x2="{x1:.2f}" y2="{y1 - 9.0:.2f}" stroke="{COL_INK}" stroke-width="0.85"/>')
    el.append(f'<text x="{x1 - 1:.2f}" y="{y1 - 2.2:.2f}" font-family="{F_MONO}" font-size="4.0" font-weight="900" letter-spacing="0.6" fill="{COL_INK}" text-anchor="end">STAY SAFE · OPEN PROTOCOL</text>')
    return "".join(el)


def draw_evergreen_back_spine(cx: float, cy: float) -> str:
    """
    FACE 02 (通版后背书脊面): 314 × 50 mm，完全去版本号！
    右端手写/补丁框拓宽至 88 × 50 mm（内补丁槽 80 × 42 mm），无论直接用记号笔手写还是贴补丁贴都宽敞大气！
    """
    w, h = 314.0, 50.0
    x0, y0 = cx - w / 2.0, cy - h / 2.0
    x1, y1 = cx + w / 2.0, cy + h / 2.0
    div_x = x1 - 88.0
    slot_x0 = div_x + 4.0
    return (
        f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{w:.2f}" height="{h:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.95"/>'
        f'<rect x="{x0:.2f}" y="{y0:.2f}" width="64.0" height="{h:.2f}" fill="{COL_INK}"/>'
        f'<text x="{x0 + 32.0:.2f}" y="{cy + 6.5:.2f}" font-family="{F_MONO}" font-size="19.0" font-weight="900" letter-spacing="2.4" fill="#FFFFFF" text-anchor="middle">PREP</text>'
        f'<text x="{x0 + 73.0:.2f}" y="{cy - 3.0:.2f}" font-family="{F_MONO}" font-size="7.2" font-weight="900" letter-spacing="0.4" fill="{COL_INK}">REFERENCE ARCHIVE // DUAL A4</text>'
        f'<text x="{x0 + 73.0:.2f}" y="{cy + 9.5:.2f}" font-family="{F_MONO}" font-size="3.9" font-weight="800" letter-spacing="0.15" fill="{COL_INK}">2 × 30-RING VOLUMES + 15MM TRAY · 5-PLY EE-FLUTE</text>'
        f'<line x1="{div_x:.2f}" y1="{y0:.2f}" x2="{div_x:.2f}" y2="{y1:.2f}" stroke="{COL_INK}" stroke-width="0.85"/>'
        # 80 × 42 mm 加宽书脊手写/版本补丁对位框
        f'<rect x="{slot_x0:.2f}" y="{y0 + 4.0:.2f}" width="80.0" height="42.0" fill="none" stroke="{COL_INK}" stroke-width="0.55" stroke-dasharray="2.6 1.8"/>'
        f'<text x="{slot_x0 + 4.0:.2f}" y="{y0 + 11.5:.2f}" font-family="{F_MONO}" font-size="3.6" font-weight="800" fill="{COL_INK}">REV:</text>'
        f'<line x1="{slot_x0 + 16.0:.2f}" y1="{y0 + 21.0:.2f}" x2="{slot_x0 + 76.0:.2f}" y2="{y0 + 21.0:.2f}" stroke="{COL_INK}" stroke-width="0.5"/>'
        f'<text x="{slot_x0 + 4.0:.2f}" y="{y0 + 31.0:.2f}" font-family="{F_MONO}" font-size="3.6" font-weight="800" fill="{COL_INK}">NO.:</text>'
        f'<line x1="{slot_x0 + 16.0:.2f}" y1="{y0 + 40.5:.2f}" x2="{slot_x0 + 76.0:.2f}" y2="{y0 + 40.5:.2f}" stroke="{COL_INK}" stroke-width="0.5"/>'
    )


def draw_evergreen_front_wall(cx: float, cy: float) -> str:
    """
    FACE 03 (通版前开启立面): 314 × 52 mm，去掉 REV 01，改为 PREP // ARCHIVE。
    中央 94mm 封箱签直通通道【上下全贯通】，从顶部前折线直穿底部真正开盖缝 (80mm全高) 折贴至盒底锁口！
    """
    w, h = 314.0, 52.0
    x0, y0 = cx - w / 2.0, cy - h / 2.0
    x1, y1 = cx + w / 2.0, cy + h / 2.0
    sw = 94.0
    sx0, sx1 = cx - sw / 2.0, cx + sw / 2.0
    lw = sx0 - x0 - 8.5
    rx0 = sx1 + 8.5

    y_top = cy - H_LID_FRONT / 2.0 + 2.5
    y_bot = cy + H_LID_FRONT / 2.0 - 2.5

    return (
        # 上下贯通的双竖向虚线导轨（封箱签完整覆盖 80mm 前立面并跨过底部开盖缝！）
        f'<line x1="{sx0:.2f}" y1="{y_top:.2f}" x2="{sx0:.2f}" y2="{y_bot:.2f}" stroke="{COL_INK}" stroke-width="0.65" stroke-dasharray="3.0 2.0"/>'
        f'<line x1="{sx1:.2f}" y1="{y_top:.2f}" x2="{sx1:.2f}" y2="{y_bot:.2f}" stroke="{COL_INK}" stroke-width="0.65" stroke-dasharray="3.0 2.0"/>'
        f'<text x="{cx:.2f}" y="{cy - 6.0:.2f}" font-family="{F_MONO}" font-size="4.6" font-weight="900" letter-spacing="0.8" fill="{COL_INK}" text-anchor="middle">SEAL PASS-THROUGH (80MM)</text>'
        f'<text x="{cx:.2f}" y="{cy + 3.5:.2f}" font-family="{F_SANS}" font-size="4.1" font-weight="800" letter-spacing="0.5" fill="{COL_INK}" text-anchor="middle">封箱签贯通前立面直抵底部开盖缝</text>'
        f'<text x="{cx:.2f}" y="{y_bot - 3.0:.2f}" font-family="{F_MONO}" font-size="3.4" font-weight="800" fill="{COL_INK}" text-anchor="middle">▼ CROSS OPENING SEAM TO BOTTOM BASE ▼</text>'
        f'<rect x="{x0:.2f}" y="{y0 + 3.0:.2f}" width="{lw:.2f}" height="4.2" fill="none" stroke="{COL_INK}" stroke-width="0.45"/>'
        f'{svg_hazard_stripes(x0, y0 + 3.0, lw, 4.2, stripe_w=2.0, period=4.8)}'
        f'<text x="{x0:.2f}" y="{y0 + 22.5:.2f}" font-family="{F_MONO}" font-size="8.5" font-weight="900" letter-spacing="0.9" fill="{COL_INK}">PREP // ARCHIVE</text>'
        f'<text x="{x0:.2f}" y="{y0 + 33.0:.2f}" font-family="{F_MONO}" font-size="4.5" font-weight="800" letter-spacing="0.5" fill="{COL_INK}">5-PLY EE-FLUTE HEAVY CHASSIS</text>'
        f'<line x1="{x0:.2f}" y1="{y1 - 5.0:.2f}" x2="{x0 + lw:.2f}" y2="{y1 - 5.0:.2f}" stroke="{COL_INK}" stroke-width="0.85"/>'
        f'<rect x="{rx0:.2f}" y="{y0 + 3.0:.2f}" width="{lw:.2f}" height="4.2" fill="none" stroke="{COL_INK}" stroke-width="0.45"/>'
        f'{svg_hazard_stripes(rx0, y0 + 3.0, lw, 4.2, stripe_w=2.0, period=4.8)}'
        f'<text x="{x1:.2f}" y="{y0 + 22.5:.2f}" font-family="{F_SANS}" font-size="7.5" font-weight="900" letter-spacing="1.0" fill="{COL_INK}" text-anchor="end">精密活页资料 · 防潮勿压</text>'
        f'<text x="{x1:.2f}" y="{y0 + 33.0:.2f}" font-family="{F_MONO}" font-size="4.5" font-weight="800" letter-spacing="0.5" fill="{COL_INK}" text-anchor="end">KEEP FLAT &amp; DRY · DO NOT BEND</text>'
        f'<line x1="{rx0:.2f}" y1="{y1 - 5.0:.2f}" x2="{x1:.2f}" y2="{y1 - 5.0:.2f}" stroke="{COL_INK}" stroke-width="0.85"/>'
    )


def draw_evergreen_side_wall(cx: float, cy: float) -> str:
    """
    FACE 04 / 05 (5层 EE 瓦左右外侧壁): 214 × 48 mm，标示 5-PLY EE-FLUTE 与实测 70.0mm 三层 Z 轴层高。
    """
    w, h = 214.0, 48.0
    x0, y0 = cx - w / 2.0, cy - h / 2.0
    x1, y1 = cx + w / 2.0, cy + h / 2.0
    bx = x0 + 132.0
    return (
        f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{w:.2f}" height="{h:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.9"/>'
        f'<rect x="{x0 + 6.0:.2f}" y="{y0 + 7.0:.2f}" width="32.0" height="11.0" fill="{COL_INK}"/>'
        f'<text x="{x0 + 22.0:.2f}" y="{y0 + 14.8:.2f}" font-family="{F_MONO}" font-size="6.8" font-weight="900" letter-spacing="1.0" fill="#FFFFFF" text-anchor="middle">PREP</text>'
        f'<text x="{x0 + 43.0:.2f}" y="{y0 + 14.8:.2f}" font-family="{F_MONO}" font-size="6.6" font-weight="900" letter-spacing="0.7" fill="{COL_INK}">ARCHIVE UNIT</text>'
        f'<text x="{x0 + 6.0:.2f}" y="{y0 + 28.5:.2f}" font-family="{F_MONO}" font-size="4.7" font-weight="800" letter-spacing="0.4" fill="{COL_INK}">360×260×80MM · 5-PLY EE</text>'
        f'<text x="{x0 + 6.0:.2f}" y="{y0 + 38.5:.2f}" font-family="{F_MONO}" font-size="4.6" font-weight="800" letter-spacing="0.4" fill="{COL_INK}">INTERNAL Z-STACK: 70.0MM ▲ UP</text>'
        f'<line x1="{bx:.2f}" y1="{y0:.2f}" x2="{bx:.2f}" y2="{y1:.2f}" stroke="{COL_INK}" stroke-width="0.8"/>'
        f'<text x="{bx + 6.0:.2f}" y="{y0 + 11.5:.2f}" font-family="{F_MONO}" font-size="4.3" font-weight="900" fill="{COL_INK}">▲ TOP: 15.0MM TRAY</text>'
        f'<line x1="{bx:.2f}" y1="{y0 + 16.0:.2f}" x2="{x1:.2f}" y2="{y0 + 16.0:.2f}" stroke="{COL_INK}" stroke-width="0.55" stroke-dasharray="2.4 1.6"/>'
        f'<text x="{bx + 6.0:.2f}" y="{y0 + 28.0:.2f}" font-family="{F_MONO}" font-size="4.3" font-weight="900" fill="{COL_INK}">■ MID: 27.5MM VOL.02</text>'
        f'<line x1="{bx:.2f}" y1="{y0 + 32.0:.2f}" x2="{x1:.2f}" y2="{y0 + 32.0:.2f}" stroke="{COL_INK}" stroke-width="0.55" stroke-dasharray="2.4 1.6"/>'
        f'<text x="{bx + 6.0:.2f}" y="{y0 + 43.5:.2f}" font-family="{F_MONO}" font-size="4.3" font-weight="900" fill="{COL_INK}">■ BOT: 27.5MM VOL.01</text>'
    )


def draw_evergreen_bottom_base(cx: float, cy: float) -> str:
    """
    FACE 06 (通版外底面): 270 × 176 mm，条码改为永恒通版盒型码 *PREP-BOX-362608*。
    """
    w, h = 270.0, 176.0
    x0, y0 = cx - w / 2.0, cy - h / 2.0
    x1, y1 = cx + w / 2.0, cy + h / 2.0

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
        icons.append(f'<text x="{ix+13:.2f}" y="{iy+31.0:.2f}" font-family="{F_MONO}" font-size="3.4" font-weight="800" text-anchor="middle" fill="{COL_INK}">{en_l}</text>')
        icons.append(f'<text x="{ix+13:.2f}" y="{iy+35.8:.2f}" font-family="{F_SANS}" font-size="3.5" font-weight="800" text-anchor="middle" fill="{COL_INK}">{cn_l}</text>')

    # 版权与条码铭牌上移至中段，彻底让出底板前缘 (y5 处) 94×65mm 封箱锁口贴附区！
    by = cy - 18.0
    bc_svg = svg_code39(x1 - 82.0, by + 11.0, 74.0, 16.0, "PREP-BOX-362608")

    # 底部前缘跨缝锁口封箱区 (距底板前开盖缝 y5 = cy + H_BOTTOM/2 = cy + 127.1mm 向内 65.0mm！)
    y_bot_seam = cy + H_BOTTOM / 2.0  # 物理前底开盖缝
    y_lock_top = y_bot_seam - 65.0    # 距开盖缝向内 65.0mm (55顶 + 80前 + 65底 = 200mm！)
    sx0, sx1 = cx - 47.0, cx + 47.0
    bottom_seal_zone = (
        f'<path d="M {sx0:.2f},{y_bot_seam - 2.5:.2f} L {sx0:.2f},{y_lock_top:.2f} '
        f'L {sx1:.2f},{y_lock_top:.2f} L {sx1:.2f},{y_bot_seam - 2.5:.2f}" '
        f'fill="none" stroke="{COL_INK}" stroke-width="0.65" stroke-dasharray="3.0 2.0"/>'
        f'<path d="M {sx0:.2f},{y_lock_top + 5.0:.2f} L {sx0:.2f},{y_lock_top:.2f} L {sx0 + 5.0:.2f},{y_lock_top:.2f}" fill="none" stroke="{COL_INK}" stroke-width="1.0"/>'
        f'<path d="M {sx1:.2f},{y_lock_top + 5.0:.2f} L {sx1:.2f},{y_lock_top:.2f} L {sx1 - 5.0:.2f},{y_lock_top:.2f}" fill="none" stroke="{COL_INK}" stroke-width="1.0"/>'
        f'<text x="{cx:.2f}" y="{y_lock_top + 18.0:.2f}" font-family="{F_MONO}" font-size="3.8" font-weight="900" letter-spacing="0.35" fill="{COL_INK}" text-anchor="middle">BOTTOM SEAL LOCK ZONE (65MM)</text>'
        f'<text x="{cx:.2f}" y="{y_lock_top + 29.0:.2f}" font-family="{F_SANS}" font-size="4.3" font-weight="800" fill="{COL_INK}" text-anchor="middle">20cm 封箱贴跨底缝锁口区（贴牢防开启）</text>'
        f'<text x="{cx:.2f}" y="{y_bot_seam - 6.0:.2f}" font-family="{F_MONO}" font-size="3.5" font-weight="800" fill="{COL_INK}" text-anchor="middle">▲ FRONT-BOTTOM OPENING SEAM (0MM) ▲</text>'
    )

    return (
        f'{"".join(icons)}'
        f'<rect x="{x0:.2f}" y="{by:.2f}" width="{w:.2f}" height="48.0" fill="none" stroke="{COL_INK}" stroke-width="0.85"/>'
        f'<line x1="{x1 - 90.0:.2f}" y1="{by:.2f}" x2="{x1 - 90.0:.2f}" y2="{by + 48.0:.2f}" stroke="{COL_INK}" stroke-width="0.75"/>'
        f'<text x="{x0 + 7.0:.2f}" y="{by + 11.5:.2f}" font-family="{F_MONO}" font-size="5.2" font-weight="900" letter-spacing="0.8" fill="{COL_INK}">PREP // EVERGREEN UNIVERSAL CHASSIS SPEC</text>'
        f'<line x1="{x0 + 7.0:.2f}" y1="{by + 15.5:.2f}" x2="{x1 - 97.0:.2f}" y2="{by + 15.5:.2f}" stroke="{COL_INK}" stroke-width="0.45"/>'
        f'<text x="{x0 + 7.0:.2f}" y="{by + 24.0:.2f}" font-family="{F_MONO}" font-size="4.1" font-weight="800" fill="{COL_INK}">STANDARD MOLD: FEFCO-0427 // 360 × 260 × 80 MM (5-PLY EE)</text>'
        f'<text x="{x0 + 7.0:.2f}" y="{by + 32.0:.2f}" font-family="{F_MONO}" font-size="4.1" font-weight="800" fill="{COL_INK}">BOARD: 5-PLY HEAVY EE-FLUTE (3.2MM) · ALL PREP REVISIONS</text>'
        f'<text x="{x0 + 7.0:.2f}" y="{by + 40.5:.2f}" font-family="{F_MONO}" font-size="4.0" font-weight="800" fill="{COL_INK}">OPEN PROTOCOL LICENSE: CC BY-NC-SA 4.0 · 100% RECYCLABLE</text>'
        f'{bc_svg}'
        f'<text x="{x1 - 45.0:.2f}" y="{by + 34.0:.2f}" font-family="{F_MONO}" font-size="4.0" font-weight="900" text-anchor="middle" fill="{COL_INK}">*PREP-BOX-362608*</text>'
        f'<text x="{x1 - 45.0:.2f}" y="{by + 41.5:.2f}" font-family="{F_SANS}" font-size="3.8" font-weight="800" text-anchor="middle" fill="{COL_INK}">永久通版母盒 · 免改版印刷</text>'
        f'{bottom_seal_zone}'
    )


def build_evergreen_unfolded_svg(canvas_w: float = 760.0, canvas_h: float = 900.0, with_dieline: bool = True) -> str:
    cx = canvas_w / 2.0
    x_base_l, x_base_r = cx - W_BASE / 2.0, cx + W_BASE / 2.0
    x_lid_l, x_lid_r = cx - W_LID / 2.0, cx + W_LID / 2.0

    y0 = 48.0
    y1 = y0 + H_TUCK
    y1b = y1 + H_BRIDGE_TUCK
    y2 = y1b + H_LID_FRONT
    y3 = y2 + H_TOP_LID
    y4 = y3 + H_BACK_SPINE
    y5 = y4 + H_BOTTOM
    y6 = y5 + H_INNER_FRONT

    xl_out = x_base_l - W_SIDE_OUTER
    xl_roll = xl_out - W_SIDE_ROLL
    xl_in = xl_roll - W_SIDE_INNER
    xl_tab = xl_in - W_LOCK_TAB

    xr_out = x_base_r + W_SIDE_OUTER
    xr_roll = xr_out + W_SIDE_ROLL
    xr_in = xr_roll + W_SIDE_INNER
    xr_tab = xr_in + W_LOCK_TAB

    slot1_y0 = y4 + 48.0
    slot1_y1 = slot1_y0 + H_LOCK_TAB + 2.0
    slot2_y1 = y5 - 48.0
    slot2_y0 = slot2_y1 - (H_LOCK_TAB + 2.0)

    lid_cy = (y2 + y3) / 2.0
    front_cy = (y1b + y2) / 2.0
    spine_cy = (y3 + y4) / 2.0
    bot_cy = (y4 + y5) / 2.0
    l_side_cx = (xl_out + x_base_l) / 2.0
    r_side_cx = (x_base_r + xr_out) / 2.0

    art_nodes = [
        svg_reg_mark(22.0, 22.0), svg_reg_mark(canvas_w - 22.0, 22.0),
        svg_reg_mark(22.0, canvas_h - 22.0), svg_reg_mark(canvas_w - 22.0, canvas_h - 22.0),
        f'<g id="FACE_TOP_LID" transform="rotate(180 {cx:.2f} {lid_cy:.2f})">{draw_evergreen_top_lid(cx, lid_cy)}</g>',
        f'<g id="FACE_FRONT_WALL" transform="rotate(180 {cx:.2f} {front_cy:.2f})">{draw_evergreen_front_wall(cx, front_cy)}</g>',
        f'<g id="FACE_BACK_SPINE">{draw_evergreen_back_spine(cx, spine_cy)}</g>',
        f'<g id="FACE_LEFT_WALL" transform="rotate(-90 {l_side_cx:.2f} {bot_cy:.2f})">{draw_evergreen_side_wall(l_side_cx, bot_cy)}</g>',
        f'<g id="FACE_RIGHT_WALL" transform="rotate(90 {r_side_cx:.2f} {bot_cy:.2f})">{draw_evergreen_side_wall(r_side_cx, bot_cy)}</g>',
        f'<g id="FACE_BOTTOM_BASE">{draw_evergreen_bottom_base(cx, bot_cy)}</g>',
    ]

    cuts, creases, dims = [], [], []
    if with_dieline:
        def add_cut(d: str):
            cuts.append(f'<path d="{d}" fill="none" stroke="{COL_CUT}" stroke-width="0.55" stroke-linejoin="round"/>')

        def add_cr(x1_: float, y1_: float, x2_: float, y2_: float):
            creases.append(
                f'<line x1="{x1_:.2f}" y1="{y1_:.2f}" x2="{x2_:.2f}" y2="{y2_:.2f}" '
                f'stroke="{COL_CREASE}" stroke-width="0.48" stroke-dasharray="3.2 2.0"/>'
            )

        for y_c, xl_, xr_ in ((y1, x_base_l, x_base_r), (y1b, x_base_l, x_base_r), (y2, x_lid_l, x_lid_r), (y3, x_lid_l, x_lid_r), (y4, x_base_l, x_base_r), (y5, x_base_l, x_base_r)):
            add_cr(xl_, y_c, xr_, y_c)
        add_cr(x_lid_l, y1b + 2.0, x_lid_l, y2 - 1.0)
        add_cr(x_lid_r, y1b + 2.0, x_lid_r, y2 - 1.0)
        add_cr(x_base_l, y3 + 1.5, x_base_l, y4 - 1.5)
        add_cr(x_base_r, y3 + 1.5, x_base_r, y4 - 1.5)
        add_cr(x_base_l, y5 + 1.5, x_base_l, y6 - 1.5)
        add_cr(x_base_r, y5 + 1.5, x_base_r, y6 - 1.5)

        for xb in (x_base_l, x_base_r):
            add_cr(xb, y4, xb, slot1_y0)
            add_cr(xb, slot1_y1, xb, slot2_y0)
            add_cr(xb, slot2_y1, xb, y5)
        for xv in (xl_out, xl_roll, xr_out, xr_roll):
            add_cr(xv, y4 + 1.5, xv, y5 - 1.5)

        ear_w = 14.0
        add_cut(
            f"M {x_base_l:.2f},{y1b:.2f} L {x_base_l - ear_w:.2f},{y1b - 3.0:.2f} L {x_base_l - ear_w:.2f},{y0 + 14.0:.2f} "
            f"L {x_base_l + 6.0:.2f},{y0:.2f} L {x_base_r - 6.0:.2f},{y0:.2f} L {x_base_r + ear_w:.2f},{y0 + 14.0:.2f} "
            f"L {x_base_r + ear_w:.2f},{y1b - 3.0:.2f} L {x_base_r:.2f},{y1b:.2f}"
        )
        add_cut(
            f"M {x_base_l:.2f},{y1b:.2f} L {x_lid_l:.2f},{y1b:.2f} L {x_lid_l - W_LID_WING:.2f},{y1b + 4.0:.2f} "
            f"L {x_lid_l - W_LID_WING:.2f},{y2 - 8.0:.2f} L {x_lid_l - W_LID_WING + 10.0:.2f},{y2 - 1.5:.2f} L {x_lid_l:.2f},{y2 - 1.5:.2f}"
        )
        add_cut(
            f"M {x_base_r:.2f},{y1b:.2f} L {x_lid_r:.2f},{y1b:.2f} L {x_lid_r + W_LID_WING:.2f},{y1b + 4.0:.2f} "
            f"L {x_lid_r + W_LID_WING:.2f},{y2 - 8.0:.2f} L {x_lid_r + W_LID_WING - 10.0:.2f},{y2 - 1.5:.2f} L {x_lid_r:.2f},{y2 - 1.5:.2f}"
        )
        add_cut(f"M {x_lid_l:.2f},{y2 - 1.5:.2f} L {x_lid_l:.2f},{y3:.2f} L {x_base_l:.2f},{y3:.2f}")
        add_cut(f"M {x_lid_r:.2f},{y2 - 1.5:.2f} L {x_lid_r:.2f},{y3:.2f} L {x_base_r:.2f},{y3:.2f}")
        add_cut(
            f"M {x_base_l:.2f},{y3 + 1.5:.2f} L {x_base_l - W_DUST_FLAP + 8.0:.2f},{y3 + 1.5:.2f} L {x_base_l - W_DUST_FLAP:.2f},{y3 + 9.5:.2f} "
            f"L {x_base_l - W_DUST_FLAP:.2f},{y4 - 8.0:.2f} L {x_base_l - 4.0:.2f},{y4 - 1.5:.2f} L {x_base_l:.2f},{y4 - 1.5:.2f}"
        )
        add_cut(
            f"M {x_base_r:.2f},{y3 + 1.5:.2f} L {x_base_r + W_DUST_FLAP - 8.0:.2f},{y3 + 1.5:.2f} L {x_base_r + W_DUST_FLAP:.2f},{y3 + 9.5:.2f} "
            f"L {x_base_r + W_DUST_FLAP:.2f},{y4 - 8.0:.2f} L {x_base_r + 4.0:.2f},{y4 - 1.5:.2f} L {x_base_r:.2f},{y4 - 1.5:.2f}"
        )
        t1_y0, t1_y1, t2_y0, t2_y1 = slot1_y0 + 1.0, slot1_y1 - 1.0, slot2_y0 + 1.0, slot2_y1 - 1.0
        add_cut(
            f"M {x_base_l:.2f},{y4:.2f} L {xl_out:.2f},{y4:.2f} L {xl_roll:.2f},{y4 + 1.5:.2f} L {xl_in:.2f},{y4 + 2.5:.2f} "
            f"L {xl_in:.2f},{t1_y0:.2f} L {xl_tab:.2f},{t1_y0 + 1.5:.2f} L {xl_tab:.2f},{t1_y1 - 1.5:.2f} L {xl_in:.2f},{t1_y1:.2f} "
            f"L {xl_in:.2f},{t2_y0:.2f} L {xl_tab:.2f},{t2_y0 + 1.5:.2f} L {xl_tab:.2f},{t2_y1 - 1.5:.2f} L {xl_in:.2f},{t2_y1:.2f} "
            f"L {xl_in:.2f},{y5 - 2.5:.2f} L {xl_roll:.2f},{y5 - 1.5:.2f} L {xl_out:.2f},{y5:.2f} L {x_base_l:.2f},{y5:.2f}"
        )
        add_cut(
            f"M {x_base_r:.2f},{y4:.2f} L {xr_out:.2f},{y4:.2f} L {xr_roll:.2f},{y4 + 1.5:.2f} L {xr_in:.2f},{y4 + 2.5:.2f} "
            f"L {xr_in:.2f},{t1_y0:.2f} L {xr_tab:.2f},{t1_y0 + 1.5:.2f} L {xr_tab:.2f},{t1_y1 - 1.5:.2f} L {xr_in:.2f},{t1_y1:.2f} "
            f"L {xr_in:.2f},{t2_y0:.2f} L {xr_tab:.2f},{t2_y0 + 1.5:.2f} L {xr_tab:.2f},{t2_y1 - 1.5:.2f} L {xr_in:.2f},{t2_y1:.2f} "
            f"L {xr_in:.2f},{y5 - 2.5:.2f} L {xr_roll:.2f},{y5 - 1.5:.2f} L {xr_out:.2f},{y5:.2f} L {x_base_r:.2f},{y5:.2f}"
        )
        for sy0, sy1 in ((slot1_y0, slot1_y1), (slot2_y0, slot2_y1)):
            add_cut(f"M {x_base_l:.2f},{sy0:.2f} L {x_base_l + SLOT_W:.2f},{sy0:.2f} L {x_base_l + SLOT_W:.2f},{sy1:.2f} L {x_base_l:.2f},{sy1:.2f} Z")
            add_cut(f"M {x_base_r:.2f},{sy0:.2f} L {x_base_r - SLOT_W:.2f},{sy0:.2f} L {x_base_r - SLOT_W:.2f},{sy1:.2f} L {x_base_r:.2f},{sy1:.2f} Z")
        add_cut(
            f"M {x_base_l:.2f},{y5 + 1.5:.2f} L {x_base_l - 4.0:.2f},{y5 + 1.5:.2f} L {x_base_l - W_DUST_FLAP:.2f},{y5 + 8.0:.2f} "
            f"L {x_base_l - W_DUST_FLAP:.2f},{y6 - 9.5:.2f} L {x_base_l - W_DUST_FLAP + 8.0:.2f},{y6 - 1.5:.2f} L {x_base_l:.2f},{y6 - 1.5:.2f} "
            f"L {x_base_l:.2f},{y6:.2f} L {cx - 17.0:.2f},{y6:.2f} L {cx - 10.0:.2f},{y6 - 8.5:.2f} L {cx + 10.0:.2f},{y6 - 8.5:.2f} "
            f"L {cx + 17.0:.2f},{y6:.2f} L {x_base_r:.2f},{y6:.2f} L {x_base_r:.2f},{y6 - 1.5:.2f} "
            f"L {x_base_r + W_DUST_FLAP - 8.0:.2f},{y6 - 1.5:.2f} L {x_base_r + W_DUST_FLAP:.2f},{y6 - 9.5:.2f} "
            f"L {x_base_r + W_DUST_FLAP:.2f},{y5 + 8.0:.2f} L {x_base_r + 4.0:.2f},{y5 + 1.5:.2f} L {x_base_r:.2f},{y5 + 1.5:.2f}"
        )

        dims.append(
            f'<g transform="translate(32, 46)">'
            f'<rect x="0" y="0" width="170" height="58" fill="#FFFFFF" stroke="#000000" stroke-width="0.65"/>'
            f'<rect x="0" y="0" width="170" height="11.5" fill="#000000"/>'
            f'<text x="6" y="7.8" font-family="{F_MONO}" font-size="4.4" font-weight="800" fill="#FFFFFF">EVERGREEN 5-PLY EE-FLUTE 36×26×8CM (1:1)</text>'
            f'<line x1="6" y1="19.5" x2="24" y2="19.5" stroke="{COL_CUT}" stroke-width="0.9"/>'
            f'<text x="29" y="21.0" font-family="{F_SANS}" font-size="4.3" font-weight="700" fill="#000">公版参考刀线 CUT (5层EE瓦 · 槽宽4.2mm)</text>'
            f'<line x1="6" y1="29.5" x2="24" y2="29.5" stroke="{COL_CREASE}" stroke-width="0.9" stroke-dasharray="3.2 2.0"/>'
            f'<text x="29" y="31.0" font-family="{F_SANS}" font-size="4.3" font-weight="700" fill="#000">压痕线 CREASE (侧双折桥7.0mm · 适配3.2mm厚板)</text>'
            f'<rect x="6" y="37.5" width="18" height="3.2" fill="{COL_INK}"/>'
            f'<text x="29" y="40.8" font-family="{F_SANS}" font-size="4.3" font-weight="700" fill="#000">单黑印刷版 K100 (55+80+65mm三面锁口+大字手写)</text>'
            f'<text x="6" y="51.5" font-family="{F_MONO}" font-size="3.9" font-weight="800" fill="{COL_DIM}">外径360×260×80 | 5层内径≈342×250×70mm (免改版)</text>'
            f'</g>'
        )

    bg = "#FAF8F4" if with_dieline else "#FFFFFF"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas_w}mm" height="{canvas_h}mm" '
        f'viewBox="0 0 {canvas_w} {canvas_h}">\n'
        f'  <rect x="0" y="0" width="{canvas_w}" height="{canvas_h}" fill="{bg}"/>\n'
        f'  <g id="LAYER_PRINT_K100">{"".join(art_nodes)}</g>\n'
        f'  <g id="LAYER_CREASE">{"".join(creases)}</g>\n'
        f'  <g id="LAYER_CUT">{"".join(cuts)}</g>\n'
        f'  <g id="LAYER_LEGEND">{"".join(dims)}</g>\n'
        f'</svg>\n'
    )


def build_evergreen_six_faces_pdf(out_pdf: Path) -> None:
    pw, ph = 380.0, 280.0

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

    p1 = f'<rect x="10" y="10" width="360" height="260" fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>{draw_evergreen_top_lid(190.0, 140.0)}'
    p2 = (
        f'<text x="12" y="25" font-family="{F_MONO}" font-size="3.8" font-weight="800" fill="{COL_CREASE}">FACE 02 // EVERGREEN BACK SPINE (360 × 80 MM · 1:1)</text>'
        f'<rect x="10" y="28" width="360" height="80" fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>'
        f'{draw_evergreen_back_spine(190.0, 68.0)}'
        f'<text x="12" y="149" font-family="{F_MONO}" font-size="3.8" font-weight="800" fill="{COL_CREASE}">FACE 03 // EVERGREEN FRONT WALL (360 × 80 MM · 1:1)</text>'
        f'<rect x="10" y="152" width="360" height="80" fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>'
        f'{draw_evergreen_front_wall(190.0, 192.0)}'
    )
    p3 = (
        f'<text x="60" y="25" font-family="{F_MONO}" font-size="3.8" font-weight="800" fill="{COL_CREASE}">FACE 04 // LEFT OUTER SIDE WALL (260 × 80 MM · 5-PLY EE · 1:1)</text>'
        f'<rect x="60" y="28" width="260" height="80" fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>'
        f'{draw_evergreen_side_wall(190.0, 68.0)}'
        f'<text x="60" y="149" font-family="{F_MONO}" font-size="3.8" font-weight="800" fill="{COL_CREASE}">FACE 05 // RIGHT OUTER SIDE WALL (260 × 80 MM · 5-PLY EE · 1:1)</text>'
        f'<rect x="60" y="152" width="260" height="80" fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>'
        f'{draw_evergreen_side_wall(190.0, 192.0)}'
    )
    p4 = f'<rect x="10" y="10" width="360" height="260" fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>{draw_evergreen_bottom_base(190.0, 140.0)}'

    sheets = [
        wrap_sheet("EVERGREEN SHEET 01/04 · FACE 01: TOP LID (360×260MM · VERSION-AGNOSTIC · 1:1)", p1),
        wrap_sheet("EVERGREEN SHEET 02/04 · FACE 02 (BACK SPINE) & FACE 03 (FRONT WALL) · 1:1", p2),
        wrap_sheet("EVERGREEN SHEET 03/04 · FACE 04 & 05: LEFT & RIGHT SIDE WALLS · 1:1", p3),
        wrap_sheet("EVERGREEN SHEET 04/04 · FACE 06: BOTTOM BASE (360×260MM · 1:1)", p4),
    ]
    html = (
        f"<!DOCTYPE html><html><head><meta charset='utf-8'/>"
        f"<style>@page {{ size: {pw}mm {ph}mm; margin: 0; }} * {{ margin:0; padding:0; }} "
        f".p {{ width:{pw}mm; height:{ph}mm; overflow:hidden; page-break-after:always; }} "
        f".p:last-child {{ page-break-after:auto; }} svg {{ display:block; width:{pw}mm; height:{ph}mm; }}</style></head>"
        f"<body>{''.join(sheets)}</body></html>"
    )
    doc = HTML(string=html).render()
    if len(doc.pages) != 4:
        raise RuntimeError(f"Expected 4 pages, got {len(doc.pages)}")
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    doc.write_pdf(str(out_pdf))
    print(f"Generated {out_pdf} (4 pages · evergreen 1:1 six-face plates)")


# ==================== 配套 A4 不干胶《模块化版本与配额补丁贴》（每张 A4 拼 4 套！） ====================

PATCH_CSS = """
@page { size: A4 portrait; margin: 0; }
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: "Sarasa Gothic SC", "更纱黑体 SC", "Sarasa UI SC", "Source Han Sans SC", "思源黑体", "Noto Sans CJK SC", "方正黑体_GBK", sans-serif;
  color: #000;
  background: transparent;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}
.mono { font-family: "JetBrainsMono Nerd Font", "JetBrains Mono", "Sarasa Mono SC", "Sarasa Gothic SC", "Source Han Sans SC", "Noto Sans CJK SC", sans-serif; }

.page {
  width: 210mm; height: 297mm;
  padding: 7.5mm 8mm;
  display: flex; flex-direction: column; justify-content: space-between;
  page-break-after: always; overflow: hidden;
}
.page:last-child { page-break-after: auto; }

.pg-hdr {
  display: flex; justify-content: space-between; align-items: baseline;
  border-bottom: 0.45mm solid #000; padding-bottom: 1.0mm;
  font-size: 6.8pt; font-weight: 800;
}

.patch-row {
  width: 194mm; height: 66mm;
  display: flex; justify-content: space-between; align-items: center;
}
.patch-row.empty { visibility: hidden; }

.cut {
  border: 0.25mm dashed #444;
  position: relative;
  overflow: hidden;
}
.crop { position: absolute; width: 2.2mm; height: 2.2mm; border-color: #000; border-style: solid; z-index: 5; }
.crop.tl { top: 0; left: 0; border-width: 0.42mm 0 0 0.42mm; }
.crop.tr { top: 0; right: 0; border-width: 0.42mm 0.42mm 0 0; }
.crop.bl { bottom: 0; left: 0; border-width: 0 0 0.42mm 0.42mm; }
.crop.br { bottom: 0; right: 0; border-width: 0 0.42mm 0.42mm 0; }

/* 1. 顶盖版本补丁贴 (严格 96 × 66 mm，严丝合缝盖住通版母盒顶盖补丁槽) */
.p-lid {
  width: 96mm; height: 66mm;
  padding: 2.2mm 2.8mm;
  display: flex; flex-direction: column; justify-content: space-between;
}
.pl-blk {
  background: #000; color: #FFF;
  padding: 2.2mm 3.2mm;
  display: flex; justify-content: space-between; align-items: flex-end;
}
.pl-rev-k { font-size: 6.4pt; font-weight: 800; letter-spacing: 0.1em; }
.pl-rev-v { font-size: 24pt; font-weight: 900; line-height: 1.0; letter-spacing: 0.05em; }
.pl-date { text-align: right; font-size: 6.8pt; font-weight: 800; line-height: 1.35; }
.pl-date-slot { background: #FFF; width: 21mm; height: 4.8mm; margin-top: 0.7mm; }
.pl-mid {
  border: 0.45mm solid #000;
  padding: 1.6mm 2.5mm;
  display: flex; justify-content: space-between; align-items: center;
}
.pl-serial { font-size: 14pt; font-weight: 900; letter-spacing: 0.05em; }
.pl-ftr {
  display: flex; justify-content: space-between; font-size: 6.2pt; font-weight: 800;
  border-top: 0.35mm solid #000; padding-top: 1.0mm;
}

/* 2. 后背书脊版本补丁贴 (严格 80 × 42 mm，严丝合缝盖住加宽后的书脊手写/补丁槽) */
.p-spine {
  width: 80mm; height: 42mm;
  padding: 2.0mm 2.8mm;
  display: flex; flex-direction: column; justify-content: space-between;
}
.ps-blk {
  background: #000; color: #FFF;
  padding: 1.6mm 2.0mm; text-align: center;
}
.ps-rev { font-size: 14pt; font-weight: 900; letter-spacing: 0.06em; line-height: 1.05; }
.ps-sub { font-size: 5.8pt; font-weight: 800; letter-spacing: 0.08em; margin-top: 0.5mm; }
.ps-date-slot { background: #FFF; display: inline-block; width: 16.5mm; height: 3.9mm; vertical-align: -1.0mm; margin-left: 1.0mm; }
.pm-date-line { display: inline-block; width: 14mm; height: 3.2mm; border-bottom: 0.35mm solid #000; }
.ps-serial {
  border: 0.45mm solid #000;
  padding: 1.4mm; text-align: center;
  font-size: 11pt; font-weight: 900;
}
.ps-ftr { text-align: center; font-size: 5.5pt; font-weight: 800; }

/* 3. 微型版本辅贴 (12 × 42 mm? 改为 96 + 80 = 176mm，右侧剩余 14mm 留空或改为独立 80×20mm 辅贴放书脊下方！) */
.p-right-col {
  width: 92mm; height: 66mm;
  display: flex; flex-direction: column; justify-content: space-between; align-items: flex-end;
}
.p-mini {
  width: 80mm; height: 20mm;
  padding: 1.5mm 2.8mm;
  display: flex; justify-content: space-between; align-items: center;
}
.pm-tag {
  background: #000; color: #FFF;
  padding: 0.8mm 2.2mm; font-size: 7.5pt; font-weight: 900; letter-spacing: 0.08em;
}
.pm-rev { font-size: 10.5pt; font-weight: 900; }
.pm-num { font-size: 8.5pt; font-weight: 900; border: 0.35mm solid #000; padding: 0.6mm 1.8mm; }
"""


def build_revision_patches_pdf(rev: str, issued: str, count: int, blank: bool, out_pdf: Path) -> None:
    """生成 A4 竖版 4 拼《模块化版本补丁贴》（每张 A4 产出 4 套完整补丁，12 套仅需 3 张 A4 不干胶）。"""
    rows = []
    indices = [0, 0, 0, 0] if blank else list(range(1, count + 1))

    for idx in indices:
        s_lid = f"NO. [   / {count:02d}]" if blank else f"NO. {idx:02d} / {count:02d}"
        s_sp = f"NO.[  /{count:02d}]" if blank else f"NO.{idx:02d}/{count:02d}"
        lid_issued_html = f"<div>{escape(issued)}</div>" if issued.strip() else '<div class="pl-date-slot"></div>'
        sp_issued_html = f"ISSUED {escape(issued)}" if issued.strip() else 'ISSUED<span class="ps-date-slot"></span>'
        mini_issued_html = (
            f'<span class="mono" style="font-size:5.6pt;font-weight:800;">{escape(issued)}</span>'
            if issued.strip()
            else '<span class="pm-date-line"></span>'
        )
        rows.append(f"""
        <div class="patch-row">
          <!-- 1. 顶盖版本补丁贴 (96×66mm) -->
          <div class="cut p-lid">
            <div class="crop tl"></div><div class="crop tr"></div><div class="crop bl"></div><div class="crop br"></div>
            <div class="pl-blk">
              <div>
                <div class="pl-rev-k mono">REVISION EDITION</div>
                <div class="pl-rev-v mono">{escape(rev)}</div>
              </div>
              <div class="pl-date mono">
                <div>ISSUED</div>
                {lid_issued_html}
              </div>
            </div>
            <div class="pl-mid">
              <div style="font-size:6.6pt;font-weight:800;line-height:1.25;">ARCHIVE UNIT<br/>归档单元号</div>
              <div class="pl-serial mono">{escape(s_lid)}</div>
            </div>
            <div class="pl-ftr mono">
              <span>TOP LID PATCH (96×66MM)</span>
              <span>PREP // MODULAR</span>
            </div>
          </div>

          <!-- 2 & 3. 右列：加宽书脊版本补丁贴 (80×42mm) + 内件微型辅贴 (80×20mm) -->
          <div class="p-right-col">
            <div class="cut p-spine">
              <div class="crop tl"></div><div class="crop tr"></div><div class="crop bl"></div><div class="crop br"></div>
              <div class="ps-blk mono" style="display:flex;justify-content:space-between;align-items:center;padding:1.8mm 2.8mm;">
                <span class="ps-rev">{escape(rev)}</span>
                <span class="ps-sub" style="margin-top:0;">{sp_issued_html}</span>
              </div>
              <div class="ps-serial mono">{escape(s_lid)}</div>
              <div class="ps-ftr mono">BACK SPINE PATCH · 80×42MM</div>
            </div>

            <div class="cut p-mini">
              <div class="crop tl"></div><div class="crop tr"></div><div class="crop bl"></div><div class="crop br"></div>
              <span class="pm-tag mono">PREP</span>
              <span class="pm-rev mono">{escape(rev)}</span>
              <span class="pm-num mono">{escape(s_sp)}</span>
              {mini_issued_html}
            </div>
          </div>
        </div>
        """)

    hdr_right = f"{escape(rev)} · {escape(issued)}" if issued.strip() else f"{escape(rev)} · ISSUED DATE BLANK"
    pages = []
    for i in range(0, len(rows), 4):
        chunk = rows[i : i + 4]
        while len(chunk) < 4:
            chunk.append('<div class="patch-row empty"></div>')
        pages.append(f"""
        <div class="page">
          <div class="pg-hdr mono">
            <span>PREP // MODULAR REVISION PATCH SHEET (4 SETS/SHEET · 适配永久通版母盒版本槽)</span>
            <span>{hdr_right}</span>
          </div>
          {''.join(chunk)}
        </div>
        """)

    html = f"<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'/><style>{PATCH_CSS}</style></head><body>{''.join(pages)}</body></html>"
    doc = HTML(string=html).render()
    if len(doc.pages) != len(pages):
        raise RuntimeError(f"Expected {len(pages)} pages, got {len(doc.pages)}")
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    doc.write_pdf(str(out_pdf))
    print(f"Generated {out_pdf} ({len(doc.pages)} A4 portrait page(s), {len(indices)} patch set(s) for {rev})")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="生成 PREP 36×26×8cm【永久通版母盒（去版本号）】1:1 印前稿与【模块化版本补丁贴】PDF"
    )
    parser.add_argument("--rev", type=str, default="REV 01", help="补丁贴版本号（如 'REV 01' / 'REV 02'）")
    parser.add_argument("--issued", type=str, default="2026.12.24", help="补丁贴版本发行日期（默认 2026.12.24；传空字符串 '' 可改为露底手写白框）")
    parser.add_argument("--count", type=int, default=12, help="补丁贴套数（默认 12 套 = 3 张 A4，4 套/张）")
    parser.add_argument("--blank", action="store_true", help="生成 1 张编号留空手写版补丁贴（4 套）")
    parser.add_argument("--patches-only", action="store_true", help="仅重新生成版本补丁贴（升级版本号时 2 秒出稿，不重跑母盒）")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("dist/04_历史与备选包装方案/B_双本盒_公版36x26x8cm免开模方案/C_通版母盒_免改版永久通用"),
        help="输出目录",
    )
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    if not args.patches_only:
        svg_die = build_evergreen_unfolded_svg(760.0, 900.0, with_dieline=True)
        (args.out_dir / "prep_evergreen36x26x8_full_print_dieline_1to1.svg").write_text(svg_die, encoding="utf-8")
        render_single_svg_pdf(svg_die, args.out_dir / "prep_evergreen36x26x8_full_print_dieline_1to1.pdf", 760.0, 900.0)

        svg_plate = build_evergreen_unfolded_svg(760.0, 900.0, with_dieline=False)
        (args.out_dir / "prep_evergreen36x26x8_full_print_plate_only_1to1.svg").write_text(svg_plate, encoding="utf-8")
        render_single_svg_pdf(svg_plate, args.out_dir / "prep_evergreen36x26x8_full_print_plate_only_1to1.pdf", 760.0, 900.0)

        build_evergreen_six_faces_pdf(args.out_dir / "prep_evergreen36x26x8_six_faces_1to1.pdf")

    rev_slug = args.rev.lower().replace(" ", "")
    build_revision_patches_pdf(
        args.rev,
        args.issued,
        args.count,
        args.blank,
        args.out_dir / f"prep_evergreen_revision_patches_{rev_slug}_a4_4up.pdf",
    )


if __name__ == "__main__":
    main()
