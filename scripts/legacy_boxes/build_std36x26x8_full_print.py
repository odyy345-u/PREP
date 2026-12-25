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
现货公版 36 × 26 × 8 cm 飞机盒（外径 360×260×80mm / 内径约 346×252×75mm）
1:1 六面完整展开印刷原稿生成器（免开刀模，直接套用包装厂现有 36×26×8cm 公版刀模印刷）

特点：
1. 六面完整设计：盒盖顶面、后背书架脊面、前开启立面、左外侧壁、右外侧壁、外底面（含纯矢量防潮/勿压/向上图标与 Code 39 条码）。
2. 公版容差安全边：所有面的印刷版心距公版折痕线均预留 ≥ 13~18mm 安全余量，兼容任意纸箱厂 36×26×8cm 现成公版刀模的微小折线差异，绝不压线。
3. 100% 克制脱敏工业风：单色纯黑 K100 矢量印刷，全外表面零“多意识体/危机/心理”敏感汉字。

统一输出至 dist/：
1. dist/prep_std36x26x8_full_print_dieline_1to1.pdf (& .svg)
   —— 1:1 原大（760×900mm 画布）六面完整展开印刷对位总图（含红切线 #E60012 + 绿压痕线 #009944 + 蓝尺寸标 + K100 黑版）
2. dist/prep_std36x26x8_full_print_plate_only_1to1.pdf (& .svg)
   —— 1:1 原大（760×900mm 画布）纯净 K100 印刷制版菲林原稿（已隐去全部刀模线与尺寸线，仅留纯黑图案与四角套准十字标）
3. dist/prep_std36x26x8_six_faces_1to1.pdf
   —— 1:1 原大各面独立分版印刷稿（共 5 页原大画布：P1 顶盖 360×260mm、P2 后书脊 360×80mm、P3 前立面 360×80mm、P4 左右侧壁 260×80mm、P5 外底面 360×260mm，方便丝印晒网版或工厂秒套自家刀模）
"""

import argparse
from pathlib import Path
from weasyprint import HTML


# ==================== 公版 36×26×8cm (外径 360×260×80mm / 内径 346×252×75mm) 基准参数 ====================
L_IN = 346.0
W_IN = 252.0
H_IN = 75.0
T = 2.2

W_BASE = L_IN + 2 * T           # 350.4 mm
W_LID = L_IN + 3 * T            # 352.6 mm

H_TUCK = 71.0                   # 前插舌
H_BRIDGE_TUCK = 2.2             # 插舌折弯桥
H_LID_FRONT = H_IN + T          # 77.2 mm (盒盖前立面)
H_TOP_LID = W_IN + 2 * T        # 256.4 mm (盒盖顶面)
H_BACK_SPINE = H_IN + T         # 77.2 mm (后背书脊面)
H_BOTTOM = W_IN + T             # 254.2 mm (外底面)
H_INNER_FRONT = H_IN - 0.5      # 74.5 mm (内前壁)

W_LID_WING = 114.0
W_DUST_FLAP = 73.0
W_SIDE_OUTER = H_IN + T         # 77.2 mm (左右外侧壁)
W_SIDE_ROLL = 5.0
W_SIDE_INNER = H_IN - 1.2       # 73.8 mm
W_LOCK_TAB = 10.0
H_LOCK_TAB = 28.0

COL_CUT = "#E60012"
COL_CREASE = "#009944"
COL_DIM = "#0055B8"
COL_INK = "#000000"

F_SANS = "Sarasa Gothic SC, 更纱黑体 SC, Sarasa UI SC, Source Han Sans SC, Noto Sans CJK SC, 方正黑体_GBK, sans-serif"
F_MONO = "JetBrainsMono Nerd Font, JetBrains Mono, Sarasa Mono SC, Sarasa Gothic SC, Source Han Sans SC, Noto Sans CJK SC, sans-serif"

CODE39_MAP = {
    "0": "nnnwwnwnn", "1": "wnnwnnnnw", "2": "nnwwnnnnw", "3": "wnwwnnnnn",
    "4": "nnnwwnnnw", "5": "wnnwwnnnn", "6": "nnwwwnnnn", "7": "nnnwnnwnw",
    "8": "wnnwnnwnn", "9": "nnwwnnwnn", "A": "wnnnnwnnw", "B": "nnwnnwnnw",
    "C": "wnwnnwnnn", "D": "nnnnwwnnw", "E": "wnnnwwnnn", "F": "nnwnwwnnn",
    "G": "nnnnnwwnw", "H": "wnnnnwwnn", "I": "nnwnnwwnn", "J": "nnnnwwwnn",
    "K": "wnnnnnnww", "L": "nnwnnnnww", "M": "wnwnnnnwn", "N": "nnnnwnnww",
    "O": "wnnnwnnwn", "P": "nnwnwnnwn", "Q": "nnnnnnwww", "R": "wnnnnnwwn",
    "S": "nnwnnnwwn", "T": "nnnnwnwwn", "U": "wwnnnnnnw", "V": "nwwnnnnnw",
    "W": "wwwnnnnnn", "X": "nwnnwnnnw", "Y": "wwnnwnnnn", "Z": "nwwnwnnnn",
    "-": "nwnnnnwnw", ".": "wwnnnnwnn", " ": "nwwnnnwnn", "/": "nwnwnnnwn",
    "*": "nwnnwnwnn",
}


def svg_code39(x: float, y: float, w: float, h: float, data: str) -> str:
    encoded = f"*{data.upper()}*"
    narrow, wide, gap = 1.0, 2.5, 1.0
    cur = 0.0
    raw_bars = []
    for ch in encoded:
        pat = CODE39_MAP.get(ch, CODE39_MAP["-"])
        for idx, el in enumerate(pat):
            bw = wide if el == "w" else narrow
            if idx % 2 == 0:
                raw_bars.append((cur, bw))
            cur += bw
        cur += gap
    total_raw = cur - gap
    sx = w / total_raw
    rects = [
        f'<rect x="{x + bx * sx:.2f}" y="{y:.2f}" width="{bw * sx:.2f}" height="{h:.2f}" fill="{COL_INK}"/>'
        for bx, bw in raw_bars
    ]
    return "".join(rects)


def svg_hazard_stripes(x: float, y: float, w: float, h: float, stripe_w: float = 2.3, period: float = 5.5) -> str:
    polys = []
    cur = -h
    while cur < w + h:
        x0, x1 = cur, cur + stripe_w
        pts = [(x0, h), (x1, h), (x1 + h, 0.0), (x0 + h, 0.0)]

        def clip_x(poly, bound, keep_ge):
            out = []
            if not poly:
                return out
            for i in range(len(poly)):
                p1, p2 = poly[i], poly[(i + 1) % len(poly)]
                in1 = (p1[0] >= bound) if keep_ge else (p1[0] <= bound)
                in2 = (p2[0] >= bound) if keep_ge else (p2[0] <= bound)
                if in1 and in2:
                    out.append(p2)
                elif in1 and not in2:
                    t = (bound - p1[0]) / (p2[0] - p1[0])
                    out.append((bound, p1[1] + t * (p2[1] - p1[1])))
                elif not in1 and in2:
                    t = (bound - p1[0]) / (p2[0] - p1[0])
                    out.append((bound, p1[1] + t * (p2[1] - p1[1])))
                    out.append(p2)
            return out

        pts = clip_x(pts, 0.0, True)
        pts = clip_x(pts, w, False)
        if len(pts) >= 3:
            pstr = " ".join(f"{x + px:.2f},{y + py:.2f}" for px, py in pts)
            polys.append(f'<polygon points="{pstr}" fill="{COL_INK}"/>')
        cur += period
    return "".join(polys)


def svg_target_emblem(cx: float, cy: float, r: float = 15.5, sw: float = 0.85) -> str:
    r_mid = r * 0.58
    r_dot = r * 0.20
    a0 = r * 0.78
    a1 = r * 1.22
    return (
        f'<g>'
        f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="none" stroke="{COL_INK}" stroke-width="{sw}"/>'
        f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r_mid:.2f}" fill="none" stroke="{COL_INK}" stroke-width="{sw * 0.85:.2f}" stroke-dasharray="2.6 1.9"/>'
        f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r_dot:.2f}" fill="{COL_INK}"/>'
        f'<line x1="{cx:.2f}" y1="{cy - a1:.2f}" x2="{cx:.2f}" y2="{cy - a0:.2f}" stroke="{COL_INK}" stroke-width="{sw}"/>'
        f'<line x1="{cx:.2f}" y1="{cy + a0:.2f}" x2="{cx:.2f}" y2="{cy + a1:.2f}" stroke="{COL_INK}" stroke-width="{sw}"/>'
        f'<line x1="{cx - a1:.2f}" y1="{cy:.2f}" x2="{cx - a0:.2f}" y2="{cy:.2f}" stroke="{COL_INK}" stroke-width="{sw}"/>'
        f'<line x1="{cx + a0:.2f}" y1="{cy:.2f}" x2="{cx + a1:.2f}" y2="{cy:.2f}" stroke="{COL_INK}" stroke-width="{sw}"/>'
        f'</g>'
    )


def svg_reg_mark(cx: float, cy: float) -> str:
    """印前四角套准十字标（K100 纯黑）。"""
    return (
        f'<g>'
        f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="3.5" fill="none" stroke="{COL_INK}" stroke-width="0.35"/>'
        f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="1.2" fill="{COL_INK}"/>'
        f'<line x1="{cx - 6.0:.2f}" y1="{cy:.2f}" x2="{cx + 6.0:.2f}" y2="{cy:.2f}" stroke="{COL_INK}" stroke-width="0.35"/>'
        f'<line x1="{cx:.2f}" y1="{cy - 6.0:.2f}" x2="{cx:.2f}" y2="{cy + 6.0:.2f}" stroke="{COL_INK}" stroke-width="0.35"/>'
        f'</g>'
    )


# ==================== 六个独立面的纯矢量印刷版心绘制函数（局部中心 cx, cy 为原点） ====================

def draw_face_top_lid(cx: float, cy: float) -> str:
    """
    FACE 01: 盒盖顶面版心 (314 × 218 mm，置于 352.6×256.4mm 顶盖面板内，四边留 >19mm 公版折线安全距)
    正立坐标系：cx, cy 为面板中心。
    """
    w, h = 314.0, 218.0
    x0, y0 = cx - w / 2.0, cy - h / 2.0
    x1, y1 = cx + w / 2.0, cy + h / 2.0
    el = []

    # 四角 L 型重黑框标
    cl = 8.5
    for (px, py, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        el.append(
            f'<path d="M {px:.2f},{py + dy * cl:.2f} L {px:.2f},{py:.2f} L {px + dx * cl:.2f},{py:.2f}" '
            f'fill="none" stroke="{COL_INK}" stroke-width="1.25"/>'
        )

    # 顶部工程编号栏
    el.append(f'<line x1="{x0:.2f}" y1="{y0 + 13.0:.2f}" x2="{x1:.2f}" y2="{y0 + 13.0:.2f}" stroke="{COL_INK}" stroke-width="1.1"/>')
    el.append(
        f'<text x="{x0 + 2:.2f}" y="{y0 + 9.0:.2f}" font-family="{F_MONO}" font-size="4.0" font-weight="800" letter-spacing="0.45" fill="{COL_INK}">'
        f'ARCHIVE.ID: PREP-REV01-DUAL // TECHNICAL DOCUMENTATION CONTAINER</text>'
    )
    el.append(
        f'<text x="{x1 - 2:.2f}" y="{y0 + 9.0:.2f}" font-family="{F_MONO}" font-size="4.0" font-weight="800" letter-spacing="0.45" fill="{COL_INK}" text-anchor="end">'
        f'STD 360×260×80MM · ISO-A4 × 2</text>'
    )

    # 主标志区：反白 PREP 块 + 中性档案标题 + 右侧准星靶标
    el.append(f'<rect x="{x0:.2f}" y="{y0 + 20.0:.2f}" width="108.0" height="36.5" fill="{COL_INK}"/>')
    el.append(
        f'<text x="{x0 + 54.0:.2f}" y="{y0 + 46.8:.2f}" font-family="{F_MONO}" font-size="28.0" font-weight="900" letter-spacing="3.8" fill="#FFFFFF" text-anchor="middle">PREP</text>'
    )
    el.append(
        f'<text x="{x0 + 117.0:.2f}" y="{y0 + 33.8:.2f}" font-family="{F_MONO}" font-size="9.2" font-weight="900" letter-spacing="1.2" fill="{COL_INK}">REFERENCE ARCHIVE</text>'
    )
    el.append(
        f'<text x="{x0 + 117.0:.2f}" y="{y0 + 44.5:.2f}" font-family="{F_MONO}" font-size="5.3" font-weight="800" letter-spacing="0.8" fill="{COL_INK}">DUAL-VOLUME LOOSE-LEAF &amp; CARD MODULE</text>'
    )
    el.append(
        f'<text x="{x0 + 117.0:.2f}" y="{y0 + 54.0:.2f}" font-family="{F_SANS}" font-size="5.6" font-weight="800" letter-spacing="1.2" fill="{COL_INK}">模块化双卷活页资料与图卡收纳箱</text>'
    )
    el.append(svg_target_emblem(x1 - 21.0, y0 + 38.2, r=15.8, sw=0.9))

    # 45° 斜纹带
    el.append(f'<rect x="{x0:.2f}" y="{y0 + 63.5:.2f}" width="{w:.2f}" height="4.8" fill="none" stroke="{COL_INK}" stroke-width="0.55"/>')
    el.append(svg_hazard_stripes(x0, y0 + 63.5, w, 4.8, stripe_w=2.3, period=5.6))

    # 000~300mm 精密刻度尺
    ry = y0 + 82.0
    el.append(f'<line x1="{x0:.2f}" y1="{ry:.2f}" x2="{x1:.2f}" y2="{ry:.2f}" stroke="{COL_INK}" stroke-width="0.6"/>')
    for step in range(0, 311, 10):
        rx = x0 + step * (w / 310.0)
        major = (step % 50 == 0)
        th = 4.2 if major else 2.1
        el.append(f'<line x1="{rx:.2f}" y1="{ry:.2f}" x2="{rx:.2f}" y2="{ry + th:.2f}" stroke="{COL_INK}" stroke-width="0.48"/>')
        if major:
            anc = "start" if step == 0 else ("end" if step >= 300 else "middle")
            el.append(
                f'<text x="{rx:.2f}" y="{ry + 8.8:.2f}" font-family="{F_MONO}" font-size="3.6" font-weight="800" fill="{COL_INK}" text-anchor="{anc}">{step:03d}MM</text>'
            )

    # 下半区非对称规格矩阵 (314 × 85 mm)
    gy = y0 + 103.5
    gh = 85.0
    el.append(f'<rect x="{x0:.2f}" y="{gy:.2f}" width="{w:.2f}" height="{gh:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.95"/>')
    sx = x0 + 206.0
    el.append(f'<line x1="{sx:.2f}" y1="{gy:.2f}" x2="{sx:.2f}" y2="{gy + gh:.2f}" stroke="{COL_INK}" stroke-width="0.85"/>')

    r1y, r2y = gy + 28.5, gy + 57.0
    mx = x0 + 103.0
    el.append(f'<line x1="{x0:.2f}" y1="{r1y:.2f}" x2="{sx:.2f}" y2="{r1y:.2f}" stroke="{COL_INK}" stroke-width="0.55"/>')
    el.append(f'<line x1="{x0:.2f}" y1="{r2y:.2f}" x2="{sx:.2f}" y2="{r2y:.2f}" stroke="{COL_INK}" stroke-width="0.55"/>')
    el.append(f'<line x1="{mx:.2f}" y1="{gy:.2f}" x2="{mx:.2f}" y2="{r2y:.2f}" stroke="{COL_INK}" stroke-width="0.55"/>')

    cells = [
        (x0 + 5.5, gy + 8.5, "CONTAINER SPEC // 舱体规格", "360 × 260 × 80 MM"),
        (mx + 5.5, gy + 8.5, "PRIMARY CAPACITY // 主容量", "2 × A4 30-RING (55MM)"),
        (x0 + 5.5, r1y + 8.5, "UPPER MODULE // 顶层托盘", "15MM EPE · DUAL A6/PVC"),
        (mx + 5.5, r1y + 8.5, "OPEN LICENSE // 发行协议", "CC BY-NC-SA 4.0"),
    ]
    for tx, ty, k_s, v_s in cells:
        el.append(f'<text x="{tx:.2f}" y="{ty:.2f}" font-family="{F_SANS}" font-size="3.9" font-weight="800" letter-spacing="0.4" fill="{COL_INK}">{k_s}</text>')
        el.append(f'<text x="{tx:.2f}" y="{ty + 12.0:.2f}" font-family="{F_MONO}" font-size="6.4" font-weight="900" fill="{COL_INK}">{v_s}</text>')

    el.append(f'<text x="{x0 + 5.5:.2f}" y="{r2y + 8.2:.2f}" font-family="{F_SANS}" font-size="3.9" font-weight="800" letter-spacing="0.4" fill="{COL_INK}">VOLUME CONFIGURATION // 归档卷册配置</text>')
    for bx, btxt in ((x0 + 5.5, "VOL.I + VOL.II 双卷合装"), (mx + 5.5, "CUSTOM ARCHIVE 自定义归档")):
        el.append(f'<rect x="{bx:.2f}" y="{r2y + 13.8:.2f}" width="5.4" height="5.4" fill="none" stroke="{COL_INK}" stroke-width="0.7"/>')
        el.append(f'<text x="{bx + 8.2:.2f}" y="{r2y + 18.4:.2f}" font-family="{F_SANS}" font-size="5.3" font-weight="800" fill="{COL_INK}">{btxt}</text>')

    # 右栏 REV 01 + 单元编号格
    el.append(f'<rect x="{sx:.2f}" y="{gy:.2f}" width="{x1 - sx:.2f}" height="38.5" fill="{COL_INK}"/>')
    el.append(f'<text x="{sx + 6.5:.2f}" y="{gy + 10.8:.2f}" font-family="{F_MONO}" font-size="4.2" font-weight="800" letter-spacing="1.0" fill="#FFFFFF">REVISION EDITION</text>')
    el.append(f'<text x="{sx + 6.5:.2f}" y="{gy + 31.5:.2f}" font-family="{F_MONO}" font-size="20.5" font-weight="900" letter-spacing="1.2" fill="#FFFFFF">REV 01</text>')

    el.append(f'<text x="{sx + 6.5:.2f}" y="{gy + 48.5:.2f}" font-family="{F_SANS}" font-size="4.1" font-weight="800" letter-spacing="0.4" fill="{COL_INK}">ARCHIVE UNIT SERIAL // 单元编号</text>')
    el.append(f'<rect x="{sx + 6.5:.2f}" y="{gy + 53.5:.2f}" width="{x1 - sx - 13.0:.2f}" height="24.0" fill="none" stroke="{COL_INK}" stroke-width="0.75" stroke-dasharray="2.6 1.8"/>')
    el.append(f'<text x="{(sx + x1) / 2:.2f}" y="{gy + 69.0:.2f}" font-family="{F_MONO}" font-size="9.8" font-weight="900" fill="{COL_INK}" text-anchor="middle">NO. [     /     ]</text>')

    # 底栏
    el.append(f'<line x1="{x0:.2f}" y1="{y1 - 11.0:.2f}" x2="{x1:.2f}" y2="{y1 - 11.0:.2f}" stroke="{COL_INK}" stroke-width="0.95"/>')
    el.append(f'<text x="{x0 + 2:.2f}" y="{y1 - 3.4:.2f}" font-family="{F_MONO}" font-size="4.5" font-weight="900" letter-spacing="1.2" fill="{COL_INK}">KEEP CALM · STAY ANCHORED · STAY SAFE</text>')
    el.append(f'<text x="{x1 - 2:.2f}" y="{y1 - 3.4:.2f}" font-family="{F_SANS}" font-size="4.5" font-weight="800" letter-spacing="0.8" fill="{COL_INK}" text-anchor="end">▼ FRONT OPENING EDGE // 前开启侧 ▼</text>')
    return "".join(el)


def draw_face_back_spine(cx: float, cy: float) -> str:
    """
    FACE 02: 后背书架脊面版心 (314 × 50 mm，置于 350.4×77.2mm 后立面内，上下留 13.6mm 安全边)
    """
    w, h = 314.0, 50.0
    x0, y0 = cx - w / 2.0, cy - h / 2.0
    x1, y1 = cx + w / 2.0, cy + h / 2.0
    el = [
        f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{w:.2f}" height="{h:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.95"/>',
        f'<rect x="{x0:.2f}" y="{y0:.2f}" width="68.0" height="{h:.2f}" fill="{COL_INK}"/>',
        f'<text x="{x0 + 34.0:.2f}" y="{cy + 2.0:.2f}" font-family="{F_MONO}" font-size="18.5" font-weight="900" letter-spacing="2.4" fill="#FFFFFF" text-anchor="middle">PREP</text>',
        f'<text x="{x0 + 34.0:.2f}" y="{y1 - 6.5:.2f}" font-family="{F_MONO}" font-size="4.6" font-weight="800" letter-spacing="1.2" fill="#FFFFFF" text-anchor="middle">REV 01</text>',
        f'<text x="{x0 + 78.0:.2f}" y="{cy - 3.0:.2f}" font-family="{F_MONO}" font-size="8.0" font-weight="900" letter-spacing="0.7" fill="{COL_INK}">REFERENCE ARCHIVE // DUAL A4</text>',
        f'<text x="{x0 + 78.0:.2f}" y="{cy + 9.5:.2f}" font-family="{F_MONO}" font-size="4.2" font-weight="800" letter-spacing="0.25" fill="{COL_INK}">2 × 30-RING VOLUMES + 15MM TRAY · CC BY-NC-SA 4.0</text>',
        f'<line x1="{x1 - 64.0:.2f}" y1="{y0:.2f}" x2="{x1 - 64.0:.2f}" y2="{y1:.2f}" stroke="{COL_INK}" stroke-width="0.85"/>',
        f'<text x="{x1 - 32.0:.2f}" y="{y0 + 12.5:.2f}" font-family="{F_MONO}" font-size="4.0" font-weight="800" letter-spacing="0.8" fill="{COL_INK}" text-anchor="middle">UNIT SERIAL</text>',
        f'<text x="{x1 - 32.0:.2f}" y="{cy + 10.0:.2f}" font-family="{F_MONO}" font-size="9.5" font-weight="900" fill="{COL_INK}" text-anchor="middle">NO.[    ]</text>',
    ]
    return "".join(el)


def draw_face_front_wall(cx: float, cy: float) -> str:
    """
    FACE 03: 盒盖前开启立面版心 (314 × 52 mm，置于 352.6×77.2mm 前立面内)
    """
    w, h = 314.0, 52.0
    x0, y0 = cx - w / 2.0, cy - h / 2.0
    x1, y1 = cx + w / 2.0, cy + h / 2.0
    sw = 93.0
    sx0, sx1 = cx - sw / 2.0, cx + sw / 2.0
    lw = sx0 - x0 - 8.5
    rx0 = sx1 + 8.5

    el = [
        # 中央封箱签准星对位框
        f'<rect x="{sx0:.2f}" y="{y0:.2f}" width="{sw:.2f}" height="{h:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.65" stroke-dasharray="3.0 2.0"/>',
        f'<text x="{cx:.2f}" y="{cy - 3.5:.2f}" font-family="{F_MONO}" font-size="4.8" font-weight="900" letter-spacing="0.9" fill="{COL_INK}" text-anchor="middle">SEAL ALIGNMENT ZONE</text>',
        f'<text x="{cx:.2f}" y="{cy + 5.5:.2f}" font-family="{F_SANS}" font-size="4.2" font-weight="800" letter-spacing="0.6" fill="{COL_INK}" text-anchor="middle">91MM 跨盖封箱签标准落位区</text>',

        # 左翼
        f'<rect x="{x0:.2f}" y="{y0 + 3.0:.2f}" width="{lw:.2f}" height="4.2" fill="none" stroke="{COL_INK}" stroke-width="0.45"/>',
        svg_hazard_stripes(x0, y0 + 3.0, lw, 4.2, stripe_w=2.0, period=4.8),
        f'<text x="{x0:.2f}" y="{y0 + 22.5:.2f}" font-family="{F_MONO}" font-size="8.5" font-weight="900" letter-spacing="0.9" fill="{COL_INK}">PREP // REV 01</text>',
        f'<text x="{x0:.2f}" y="{y0 + 33.0:.2f}" font-family="{F_MONO}" font-size="4.5" font-weight="800" letter-spacing="0.5" fill="{COL_INK}">DUAL A4 ARCHIVE CONTAINER</text>',
        f'<line x1="{x0:.2f}" y1="{y1 - 5.0:.2f}" x2="{x0 + lw:.2f}" y2="{y1 - 5.0:.2f}" stroke="{COL_INK}" stroke-width="0.85"/>',

        # 右翼
        f'<rect x="{rx0:.2f}" y="{y0 + 3.0:.2f}" width="{lw:.2f}" height="4.2" fill="none" stroke="{COL_INK}" stroke-width="0.45"/>',
        svg_hazard_stripes(rx0, y0 + 3.0, lw, 4.2, stripe_w=2.0, period=4.8),
        f'<text x="{x1:.2f}" y="{y0 + 22.5:.2f}" font-family="{F_SANS}" font-size="7.5" font-weight="900" letter-spacing="1.0" fill="{COL_INK}" text-anchor="end">精密活页资料 · 防潮勿压</text>',
        f'<text x="{x1:.2f}" y="{y0 + 33.0:.2f}" font-family="{F_MONO}" font-size="4.5" font-weight="800" letter-spacing="0.5" fill="{COL_INK}" text-anchor="end">KEEP FLAT &amp; DRY · DO NOT BEND</text>',
        f'<line x1="{rx0:.2f}" y1="{y1 - 5.0:.2f}" x2="{x1:.2f}" y2="{y1 - 5.0:.2f}" stroke="{COL_INK}" stroke-width="0.85"/>',
    ]
    return "".join(el)


def draw_face_side_wall(cx: float, cy: float) -> str:
    """
    FACE 04 / 05: 左右外侧壁版心 (216 × 48 mm，置于 254.2×77.2mm 侧壁内，四边留 >14mm 安全边)
    """
    w, h = 216.0, 48.0
    x0, y0 = cx - w / 2.0, cy - h / 2.0
    x1, y1 = cx + w / 2.0, cy + h / 2.0
    bx = x0 + 134.0
    return (
        f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{w:.2f}" height="{h:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.85"/>'
        f'<rect x="{x0 + 6.0:.2f}" y="{y0 + 7.0:.2f}" width="32.0" height="11.0" fill="{COL_INK}"/>'
        f'<text x="{x0 + 22.0:.2f}" y="{y0 + 14.8:.2f}" font-family="{F_MONO}" font-size="6.8" font-weight="900" letter-spacing="1.0" fill="#FFFFFF" text-anchor="middle">PREP</text>'
        f'<text x="{x0 + 43.0:.2f}" y="{y0 + 14.8:.2f}" font-family="{F_MONO}" font-size="6.8" font-weight="900" letter-spacing="0.8" fill="{COL_INK}">ARCHIVE UNIT</text>'
        f'<text x="{x0 + 6.0:.2f}" y="{y0 + 28.5:.2f}" font-family="{F_MONO}" font-size="4.8" font-weight="800" letter-spacing="0.5" fill="{COL_INK}">STD 360 × 260 × 80 MM</text>'
        f'<text x="{x0 + 6.0:.2f}" y="{y0 + 38.5:.2f}" font-family="{F_MONO}" font-size="4.6" font-weight="800" letter-spacing="0.5" fill="{COL_INK}">INTERNAL Z-STACK: 75.0 MM  ▲ UP</text>'
        f'<line x1="{bx:.2f}" y1="{y0:.2f}" x2="{bx:.2f}" y2="{y1:.2f}" stroke="{COL_INK}" stroke-width="0.75"/>'
        f'<text x="{bx + 6.0:.2f}" y="{y0 + 11.5:.2f}" font-family="{F_MONO}" font-size="4.3" font-weight="900" fill="{COL_INK}">▲ TOP: 15.0MM TRAY</text>'
        f'<line x1="{bx:.2f}" y1="{y0 + 16.0:.2f}" x2="{x1:.2f}" y2="{y0 + 16.0:.2f}" stroke="{COL_INK}" stroke-width="0.45" stroke-dasharray="2.2 1.6"/>'
        f'<text x="{bx + 6.0:.2f}" y="{y0 + 28.0:.2f}" font-family="{F_MONO}" font-size="4.3" font-weight="900" fill="{COL_INK}">■ MID: 27.5MM VOL.02</text>'
        f'<line x1="{bx:.2f}" y1="{y0 + 32.0:.2f}" x2="{x1:.2f}" y2="{y0 + 32.0:.2f}" stroke="{COL_INK}" stroke-width="0.45" stroke-dasharray="2.2 1.6"/>'
        f'<text x="{bx + 6.0:.2f}" y="{y0 + 43.5:.2f}" font-family="{F_MONO}" font-size="4.3" font-weight="900" fill="{COL_INK}">■ BOT: 27.5MM VOL.01</text>'
    )


def draw_face_bottom_base(cx: float, cy: float) -> str:
    """
    FACE 06: 外底面完整工业铭牌与储运图标组 (270 × 176 mm，置于 350.4×254.2mm 底板正中)
    """
    w, h = 270.0, 176.0
    x0, y0 = cx - w / 2.0, cy - h / 2.0
    x1, y1 = cx + w / 2.0, cy + h / 2.0

    # 3 枚极简瑞士工业矢量图标框（向上 / 防潮 / 勿折弯）
    icons = []
    labels = [("THIS SIDE UP", "正放勿倒置"), ("KEEP DRY", "防雨防潮湿"), ("DO NOT BEND", "精密纸品勿折")]
    for idx, (en_l, cn_l) in enumerate(labels):
        ix = x0 + idx * 32.0
        iy = y0
        icons.append(f'<rect x="{ix:.2f}" y="{iy:.2f}" width="26.0" height="26.0" fill="none" stroke="{COL_INK}" stroke-width="0.75"/>')
        if idx == 0:
            # 双向上箭头 + 底横线
            icons.append(
                f'<path d="M {ix+8:.2f},{iy+18:.2f} L {ix+8:.2f},{iy+7:.2f} M {ix+5:.2f},{iy+10.5:.2f} L {ix+8:.2f},{iy+7:.2f} L {ix+11:.2f},{iy+10.5:.2f} '
                f'M {ix+18:.2f},{iy+18:.2f} L {ix+18:.2f},{iy+7:.2f} M {ix+15:.2f},{iy+10.5:.2f} L {ix+18:.2f},{iy+7:.2f} L {ix+21:.2f},{iy+10.5:.2f} '
                f'M {ix+4.5:.2f},{iy+21:.2f} L {ix+21.5:.2f},{iy+21:.2f}" fill="none" stroke="{COL_INK}" stroke-width="1.0" stroke-linecap="square"/>'
            )
        elif idx == 1:
            # 工业防雨伞顶与水滴阻隔线
            icons.append(
                f'<path d="M {ix+4.5:.2f},{iy+14:.2f} A 8.5,8.5 0 0,1 {ix+21.5:.2f},{iy+14:.2f} Z '
                f'M {ix+13:.2f},{iy+14:.2f} L {ix+13:.2f},{iy+20:.2f} A 2.0,2.0 0 0,1 {ix+9:.2f},{iy+20:.2f}" '
                f'fill="none" stroke="{COL_INK}" stroke-width="0.95"/>'
            )
        else:
            # 平直层叠纸页 + 禁止折弯横杠
            icons.append(
                f'<rect x="{ix+5:.2f}" y="{iy+9:.2f}" width="16.0" height="4.0" fill="none" stroke="{COL_INK}" stroke-width="0.85"/>'
                f'<rect x="{ix+5:.2f}" y="{iy+15:.2f}" width="16.0" height="4.0" fill="none" stroke="{COL_INK}" stroke-width="0.85"/>'
                f'<line x1="{ix+3.5:.2f}" y1="{iy+6:.2f}" x2="{ix+22.5:.2f}" y2="{iy+6:.2f}" stroke="{COL_INK}" stroke-width="1.0"/>'
            )
        icons.append(f'<text x="{ix+13:.2f}" y="{iy+31.0:.2f}" font-family="{F_MONO}" font-size="3.4" font-weight="800" text-anchor="middle" fill="{COL_INK}">{en_l}</text>')
        icons.append(f'<text x="{ix+13:.2f}" y="{iy+35.8:.2f}" font-family="{F_SANS}" font-size="3.5" font-weight="800" text-anchor="middle" fill="{COL_INK}">{cn_l}</text>')

    # 底部技术版权与条码总铭牌 (270 × 48 mm)
    by = y1 - 48.0
    bc_svg = svg_code39(x1 - 82.0, by + 11.0, 74.0, 16.0, "PREP-362608-R1")

    return (
        f'{"".join(icons)}'
        f'<rect x="{x0:.2f}" y="{by:.2f}" width="{w:.2f}" height="48.0" fill="none" stroke="{COL_INK}" stroke-width="0.85"/>'
        f'<line x1="{x1 - 90.0:.2f}" y1="{by:.2f}" x2="{x1 - 90.0:.2f}" y2="{by + 48.0:.2f}" stroke="{COL_INK}" stroke-width="0.75"/>'
        f'<text x="{x0 + 7.0:.2f}" y="{by + 11.5:.2f}" font-family="{F_MONO}" font-size="5.2" font-weight="900" letter-spacing="0.8" fill="{COL_INK}">PREP // CONTAINER ENGINEERING SPECIFICATION</text>'
        f'<line x1="{x0 + 7.0:.2f}" y1="{by + 15.5:.2f}" x2="{x1 - 97.0:.2f}" y2="{by + 15.5:.2f}" stroke="{COL_INK}" stroke-width="0.45"/>'
        f'<text x="{x0 + 7.0:.2f}" y="{by + 24.0:.2f}" font-family="{F_MONO}" font-size="4.1" font-weight="800" fill="{COL_INK}">STANDARD MOLD: FEFCO-0427 // 360 × 260 × 80 MM (OUTER)</text>'
        f'<text x="{x0 + 7.0:.2f}" y="{by + 32.0:.2f}" font-family="{F_MONO}" font-size="4.1" font-weight="800" fill="{COL_INK}">BOARD SPEC: 3-PLY HEAVY E/B-FLUTE · K100 SINGLE-INK PRINT</text>'
        f'<text x="{x0 + 7.0:.2f}" y="{by + 40.5:.2f}" font-family="{F_MONO}" font-size="4.0" font-weight="800" fill="{COL_INK}">OPEN PROTOCOL LICENSE: CC BY-NC-SA 4.0 · 100% RECYCLABLE</text>'
        f'{bc_svg}'
        f'<text x="{x1 - 45.0:.2f}" y="{by + 34.0:.2f}" font-family="{F_MONO}" font-size="4.1" font-weight="900" text-anchor="middle" fill="{COL_INK}">*PREP-362608-R1*</text>'
        f'<text x="{x1 - 45.0:.2f}" y="{by + 41.5:.2f}" font-family="{F_SANS}" font-size="3.9" font-weight="800" text-anchor="middle" fill="{COL_INK}">公版免模 · 单黑印刷版</text>'
    )


# ==================== 组装 1:1 全幅展开印刷总图 (760 × 900 mm 画布) ====================

def build_full_unfolded_svg(canvas_w: float = 760.0, canvas_h: float = 900.0, with_dieline: bool = True) -> str:
    cx = canvas_w / 2.0
    x_base_l = cx - W_BASE / 2.0
    x_base_r = cx + W_BASE / 2.0
    x_lid_l = cx - W_LID / 2.0
    x_lid_r = cx + W_LID / 2.0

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

    # 1. 六面纯黑印刷版层（按折盒后物理正立朝向精准排布）
    lid_cy = (y2 + y3) / 2.0
    front_cy = (y1b + y2) / 2.0
    spine_cy = (y3 + y4) / 2.0
    bot_cy = (y4 + y5) / 2.0
    l_side_cx = (xl_out + x_base_l) / 2.0
    r_side_cx = (x_base_r + xr_out) / 2.0

    art_nodes = [
        # 四角制版套准十字线
        svg_reg_mark(22.0, 22.0),
        svg_reg_mark(canvas_w - 22.0, 22.0),
        svg_reg_mark(22.0, canvas_h - 22.0),
        svg_reg_mark(canvas_w - 22.0, canvas_h - 22.0),
        # 顶盖面 (绕面板中心旋转 180°，使前开启侧朝向 y2)
        f'<g id="FACE_TOP_LID" transform="rotate(180 {cx:.2f} {lid_cy:.2f})">{draw_face_top_lid(cx, lid_cy)}</g>',
        # 前开启立面 (绕面板中心旋转 180°，折下后正立)
        f'<g id="FACE_FRONT_WALL" transform="rotate(180 {cx:.2f} {front_cy:.2f})">{draw_face_front_wall(cx, front_cy)}</g>',
        # 后背书架脊面 (0° 正立)
        f'<g id="FACE_BACK_SPINE">{draw_face_back_spine(cx, spine_cy)}</g>',
        # 左外侧壁 (-90° 逆时针，使 TOP 层高标朝向左侧顶桥 xl_out)
        f'<g id="FACE_LEFT_WALL" transform="rotate(-90 {l_side_cx:.2f} {bot_cy:.2f})">{draw_face_side_wall(l_side_cx, bot_cy)}</g>',
        # 右外侧壁 (+90° 顺时针，使 TOP 层高标朝向右侧顶桥 xr_out)
        f'<g id="FACE_RIGHT_WALL" transform="rotate(90 {r_side_cx:.2f} {bot_cy:.2f})">{draw_face_side_wall(r_side_cx, bot_cy)}</g>',
        # 外底面 (0° 正立)
        f'<g id="FACE_BOTTOM_BASE">{draw_face_bottom_base(cx, bot_cy)}</g>',
    ]

    cuts, creases, dims = [], [], []
    if with_dieline:
        def add_cut(d: str):
            cuts.append(f'<path d="{d}" fill="none" stroke="{COL_CUT}" stroke-width="0.55" stroke-linejoin="round"/>')

        def add_cr(x1: float, yy1: float, x2: float, yy2: float):
            creases.append(
                f'<line x1="{x1:.2f}" y1="{yy1:.2f}" x2="{x2:.2f}" y2="{yy2:.2f}" '
                f'stroke="{COL_CREASE}" stroke-width="0.48" stroke-dasharray="3.2 2.0"/>'
            )

        add_cr(x_base_l, y1, x_base_r, y1)
        add_cr(x_base_l, y1b, x_base_r, y1b)
        add_cr(x_lid_l, y2, x_lid_r, y2)
        add_cr(x_lid_l, y3, x_lid_r, y3)
        add_cr(x_base_l, y4, x_base_r, y4)
        add_cr(x_base_l, y5, x_base_r, y5)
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
            f"M {x_base_l:.2f},{y1b:.2f} L {x_base_l - ear_w:.2f},{y1b - 3.0:.2f} "
            f"L {x_base_l - ear_w:.2f},{y0 + 14.0:.2f} L {x_base_l + 6.0:.2f},{y0:.2f} "
            f"L {x_base_r - 6.0:.2f},{y0:.2f} L {x_base_r + ear_w:.2f},{y0 + 14.0:.2f} "
            f"L {x_base_r + ear_w:.2f},{y1b - 3.0:.2f} L {x_base_r:.2f},{y1b:.2f}"
        )
        add_cut(
            f"M {x_base_l:.2f},{y1b:.2f} L {x_lid_l:.2f},{y1b:.2f} "
            f"L {x_lid_l - W_LID_WING:.2f},{y1b + 4.0:.2f} L {x_lid_l - W_LID_WING:.2f},{y2 - 8.0:.2f} "
            f"L {x_lid_l - W_LID_WING + 10.0:.2f},{y2 - 1.5:.2f} L {x_lid_l:.2f},{y2 - 1.5:.2f}"
        )
        add_cut(
            f"M {x_base_r:.2f},{y1b:.2f} L {x_lid_r:.2f},{y1b:.2f} "
            f"L {x_lid_r + W_LID_WING:.2f},{y1b + 4.0:.2f} L {x_lid_r + W_LID_WING:.2f},{y2 - 8.0:.2f} "
            f"L {x_lid_r + W_LID_WING - 10.0:.2f},{y2 - 1.5:.2f} L {x_lid_r:.2f},{y2 - 1.5:.2f}"
        )
        add_cut(f"M {x_lid_l:.2f},{y2 - 1.5:.2f} L {x_lid_l:.2f},{y3:.2f} L {x_base_l:.2f},{y3:.2f}")
        add_cut(f"M {x_lid_r:.2f},{y2 - 1.5:.2f} L {x_lid_r:.2f},{y3:.2f} L {x_base_r:.2f},{y3:.2f}")

        add_cut(
            f"M {x_base_l:.2f},{y3 + 1.5:.2f} L {x_base_l - W_DUST_FLAP + 8.0:.2f},{y3 + 1.5:.2f} "
            f"L {x_base_l - W_DUST_FLAP:.2f},{y3 + 9.5:.2f} L {x_base_l - W_DUST_FLAP:.2f},{y4 - 8.0:.2f} "
            f"L {x_base_l - 4.0:.2f},{y4 - 1.5:.2f} L {x_base_l:.2f},{y4 - 1.5:.2f}"
        )
        add_cut(
            f"M {x_base_r:.2f},{y3 + 1.5:.2f} L {x_base_r + W_DUST_FLAP - 8.0:.2f},{y3 + 1.5:.2f} "
            f"L {x_base_r + W_DUST_FLAP:.2f},{y3 + 9.5:.2f} L {x_base_r + W_DUST_FLAP:.2f},{y4 - 8.0:.2f} "
            f"L {x_base_r + 4.0:.2f},{y4 - 1.5:.2f} L {x_base_r:.2f},{y4 - 1.5:.2f}"
        )

        t1_y0, t1_y1 = slot1_y0 + 1.0, slot1_y1 - 1.0
        t2_y0, t2_y1 = slot2_y0 + 1.0, slot2_y1 - 1.0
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
            add_cut(f"M {x_base_l:.2f},{sy0:.2f} L {x_base_l + 3.2:.2f},{sy0:.2f} L {x_base_l + 3.2:.2f},{sy1:.2f} L {x_base_l:.2f},{sy1:.2f} Z")
            add_cut(f"M {x_base_r:.2f},{sy0:.2f} L {x_base_r - 3.2:.2f},{sy0:.2f} L {x_base_r - 3.2:.2f},{sy1:.2f} L {x_base_r:.2f},{sy1:.2f} Z")

        add_cut(
            f"M {x_base_l:.2f},{y5 + 1.5:.2f} L {x_base_l - 4.0:.2f},{y5 + 1.5:.2f} L {x_base_l - W_DUST_FLAP:.2f},{y5 + 8.0:.2f} "
            f"L {x_base_l - W_DUST_FLAP:.2f},{y6 - 9.5:.2f} L {x_base_l - W_DUST_FLAP + 8.0:.2f},{y6 - 1.5:.2f} "
            f"L {x_base_l:.2f},{y6 - 1.5:.2f} L {x_base_l:.2f},{y6:.2f} "
            f"L {cx - 17.0:.2f},{y6:.2f} L {cx - 10.0:.2f},{y6 - 8.5:.2f} L {cx + 10.0:.2f},{y6 - 8.5:.2f} L {cx + 17.0:.2f},{y6:.2f} "
            f"L {x_base_r:.2f},{y6:.2f} L {x_base_r:.2f},{y6 - 1.5:.2f} "
            f"L {x_base_r + W_DUST_FLAP - 8.0:.2f},{y6 - 1.5:.2f} L {x_base_r + W_DUST_FLAP:.2f},{y6 - 9.5:.2f} "
            f"L {x_base_r + W_DUST_FLAP:.2f},{y5 + 8.0:.2f} L {x_base_r + 4.0:.2f},{y5 + 1.5:.2f} L {x_base_r:.2f},{y5 + 1.5:.2f}"
        )

        # 左上角公版套印说明框
        dims.append(
            f'<g transform="translate(32, 46)">'
            f'<rect x="0" y="0" width="166" height="58" fill="#FFFFFF" stroke="#000000" stroke-width="0.65"/>'
            f'<rect x="0" y="0" width="166" height="11.5" fill="#000000"/>'
            f'<text x="6" y="7.8" font-family="{F_MONO}" font-size="4.6" font-weight="800" fill="#FFFFFF">STD 36×26×8CM PUBLIC-MOLD PRINT (1:1)</text>'
            f'<line x1="6" y1="19.5" x2="24" y2="19.5" stroke="{COL_CUT}" stroke-width="0.9"/>'
            f'<text x="29" y="21.0" font-family="{F_SANS}" font-size="4.3" font-weight="700" fill="#000">公版参考刀线 CUT (套厂方现有36×26×8刀模)</text>'
            f'<line x1="6" y1="29.5" x2="24" y2="29.5" stroke="{COL_CREASE}" stroke-width="0.9" stroke-dasharray="3.2 2.0"/>'
            f'<text x="29" y="31.0" font-family="{F_SANS}" font-size="4.3" font-weight="700" fill="#000">公版参考压痕线 CREASE (四边已留&gt;14mm安全距)</text>'
            f'<rect x="6" y="37.5" width="18" height="3.2" fill="{COL_INK}"/>'
            f'<text x="29" y="40.8" font-family="{F_SANS}" font-size="4.3" font-weight="700" fill="#000">外表面单黑印刷版 K100 (共6面完整排布)</text>'
            f'<text x="6" y="51.5" font-family="{F_MONO}" font-size="3.9" font-weight="800" fill="{COL_DIM}">外径 360×260×80mm | 内径≈346×252×75mm (免开模)</text>'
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


def render_single_svg_pdf(svg_str: str, out_pdf: Path, w_mm: float, h_mm: float) -> None:
    html = (
        f"<!DOCTYPE html><html><head><meta charset='utf-8'/>"
        f"<style>@page {{ size: {w_mm}mm {h_mm}mm; margin: 0; }} "
        f"* {{ margin:0; padding:0; }} body {{ width:{w_mm}mm; height:{h_mm}mm; overflow:hidden; }} "
        f"svg {{ display:block; width:{w_mm}mm; height:{h_mm}mm; }}</style></head>"
        f"<body>{svg_str}</body></html>"
    )
    doc = HTML(string=html).render()
    if len(doc.pages) != 1:
        raise RuntimeError(f"Expected 1 page, got {len(doc.pages)}")
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    doc.write_pdf(str(out_pdf))
    print(f"Generated {out_pdf} (1:1 scale {w_mm}×{h_mm}mm)")


def build_six_faces_1to1_pdf(out_pdf: Path) -> None:
    """
    生成 1:1 各面独立原大印刷菲林分版 PDF（共 5 页，每页均为 360×260mm 标准原大画布，方便丝印晒版或包装厂单独套位）：
    - Page 1: 盒盖顶面 (360×260mm 原大面板)
    - Page 2: 后背书架脊面 (360×80mm 原大面板居中) + 前开启立面 (360×80mm 原大面板居中)
    - Page 3: 左外侧立面 (260×80mm 原大面板) + 右外侧立面 (260×80mm 原大面板)
    - Page 4: 外底面 (360×260mm 原大面板)
    """
    pw, ph = 380.0, 280.0  # 360×260 外扩 10mm 制版出血与角线标记区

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

    # P1: 顶盖面 360×260mm
    p1_svg = (
        f'<rect x="10" y="10" width="360" height="260" fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>'
        f'{draw_face_top_lid(190.0, 140.0)}'
    )

    # P2: 后背书脊面 (360×80mm) + 前开启立面 (360×80mm) 同页 1:1 排布
    p2_svg = (
        f'<text x="12" y="25" font-family="{F_MONO}" font-size="3.8" font-weight="800" fill="{COL_CREASE}">FACE 02 // BACK SPINE (360 × 80 MM PANEL · 1:1)</text>'
        f'<rect x="10" y="28" width="360" height="80" fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>'
        f'{draw_face_back_spine(190.0, 68.0)}'
        f'<text x="12" y="149" font-family="{F_MONO}" font-size="3.8" font-weight="800" fill="{COL_CREASE}">FACE 03 // FRONT OPENING WALL (360 × 80 MM PANEL · 1:1)</text>'
        f'<rect x="10" y="152" width="360" height="80" fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>'
        f'{draw_face_front_wall(190.0, 192.0)}'
    )

    # P3: 左右双外侧立面 (260×80mm × 2) 同页 1:1 排布
    p3_svg = (
        f'<text x="60" y="25" font-family="{F_MONO}" font-size="3.8" font-weight="800" fill="{COL_CREASE}">FACE 04 // LEFT OUTER SIDE WALL (260 × 80 MM PANEL · 1:1)</text>'
        f'<rect x="60" y="28" width="260" height="80" fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>'
        f'{draw_face_side_wall(190.0, 68.0)}'
        f'<text x="60" y="149" font-family="{F_MONO}" font-size="3.8" font-weight="800" fill="{COL_CREASE}">FACE 05 // RIGHT OUTER SIDE WALL (260 × 80 MM PANEL · 1:1)</text>'
        f'<rect x="60" y="152" width="260" height="80" fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>'
        f'{draw_face_side_wall(190.0, 192.0)}'
    )

    # P4: 外底面 360×260mm
    p4_svg = (
        f'<rect x="10" y="10" width="360" height="260" fill="none" stroke="{COL_CREASE}" stroke-width="0.4" stroke-dasharray="3 2"/>'
        f'{draw_face_bottom_base(190.0, 140.0)}'
    )

    sheets = [
        wrap_sheet("SHEET 01/04 · FACE 01: TOP LID (360×260MM · 1:1 TRUE SCALE · K100)", p1_svg),
        wrap_sheet("SHEET 02/04 · FACE 02 (BACK SPINE 360×80) & FACE 03 (FRONT WALL 360×80) · 1:1 TRUE SCALE", p2_svg),
        wrap_sheet("SHEET 03/04 · FACE 04 & 05: LEFT & RIGHT SIDE WALLS (260×80MM × 2) · 1:1 TRUE SCALE", p3_svg),
        wrap_sheet("SHEET 04/04 · FACE 06: BOTTOM BASE (360×260MM · 1:1 TRUE SCALE · K100)", p4_svg),
    ]

    html = (
        f"<!DOCTYPE html><html><head><meta charset='utf-8'/>"
        f"<style>@page {{ size: {pw}mm {ph}mm; margin: 0; }} "
        f"* {{ margin:0; padding:0; }} "
        f".p {{ width:{pw}mm; height:{ph}mm; overflow:hidden; page-break-after:always; }} "
        f".p:last-child {{ page-break-after:auto; }} "
        f"svg {{ display:block; width:{pw}mm; height:{ph}mm; }}</style></head>"
        f"<body>{''.join(sheets)}</body></html>"
    )
    doc = HTML(string=html).render()
    if len(doc.pages) != 4:
        raise RuntimeError(f"Expected 4 pages, got {len(doc.pages)}")
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    doc.write_pdf(str(out_pdf))
    print(f"Generated {out_pdf} (4 pages · 1:1 six-face separated plates on 380×280mm sheets)")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="生成公版 36×26×8cm 飞机盒 1:1 六面完整展开印刷总图、纯黑菲林版与六面独立 1:1 分版图"
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("dist/04_历史与备选包装方案/B_双本盒_公版36x26x8cm免开模方案/B_纸箱厂公版1比1直印原稿"),
        help="输出目录",
    )
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    # 1. 带公版刀模参考线的 1:1 全幅展开对位印刷总图 (760×900mm)
    svg_with_die = build_full_unfolded_svg(canvas_w=760.0, canvas_h=900.0, with_dieline=True)
    p_svg_die = args.out_dir / "prep_std36x26x8_full_print_dieline_1to1.svg"
    p_pdf_die = args.out_dir / "prep_std36x26x8_full_print_dieline_1to1.pdf"
    p_svg_die.write_text(svg_with_die, encoding="utf-8")
    print(f"Generated {p_svg_die}")
    render_single_svg_pdf(svg_with_die, p_pdf_die, 760.0, 900.0)

    # 2. 无刀模线的 1:1 纯黑 K100 制版菲林原稿 (760×900mm)
    svg_plate_only = build_full_unfolded_svg(canvas_w=760.0, canvas_h=900.0, with_dieline=False)
    p_svg_plate = args.out_dir / "prep_std36x26x8_full_print_plate_only_1to1.svg"
    p_pdf_plate = args.out_dir / "prep_std36x26x8_full_print_plate_only_1to1.pdf"
    p_svg_plate.write_text(svg_plate_only, encoding="utf-8")
    print(f"Generated {p_svg_plate}")
    render_single_svg_pdf(svg_plate_only, p_pdf_plate, 760.0, 900.0)

    # 3. 1:1 六面独立原大分版印刷稿 (4页 380×280mm 画布，供丝印厂或秒套任意公版刀模)
    build_six_faces_1to1_pdf(args.out_dir / "prep_std36x26x8_six_faces_1to1.pdf")


if __name__ == "__main__":
    main()
