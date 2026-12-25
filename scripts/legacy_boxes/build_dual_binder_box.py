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
双 A4 活页本 + 全附件专用重型飞机盒（FEFCO 0427）从零定制工程生成器
适用内容物：2 × A4 活页本（310×230×27.5mm）+ 15mm 黑色珍珠棉附件托盘（含 13张 PVC 图卡 + 2张 A6 硬卡）+ 230g A4 签名信

盒体规格：
- 盒型标准：FEFCO 0427（四壁刚性锁扣防尘飞机盒，适配 t = 2.2mm 高强三层特硬 E/B 瓦楞纸板）
- 盒内净尺寸（内径）：330.0 × 250.0 × 76.0 mm
- 成型外尺寸（外径）：344.0 × 258.0 × 82.5 mm
- 展开刀模毛坯尺寸：670.8 × 815.2 mm（1:1 印前画布 740 × 900 mm）
- 外观风格：瑞士国际主义克制脱敏工业风（单黑 K100 印刷，外表面零心理/危机敏感汉字，居家桌面/书架安全摆放）

一次性生成 3 份核心工程产物至 dist/：
1. dist/prep_dual_binder_box_dieline_1to1.svg  —— 1:1 物理毫米尺寸分层矢量刀模 + 印刷原稿（可直接进 Illustrator / 发纸箱厂拆版）
2. dist/prep_dual_binder_box_dieline_1to1.pdf  —— 1:1 物理毫米尺寸印前矢量 PDF（740×900mm 原大画布）
3. dist/prep_dual_binder_box_spec_sheet.pdf    —— A4 横版 3 页《双本装飞机盒 3D 外观、内舱剖面与工厂定制工程图册》
"""

import argparse
import math
from pathlib import Path
from weasyprint import HTML


# ==================== FEFCO 0427 核心结构参数（单位：mm） ====================
L_IN = 330.0
W_IN = 250.0
H_IN = 76.0
T = 2.2  # 三层特硬 E/B 瓦楞纸板厚度补偿基准

# 展开面板尺寸（外表面朝上视角）
W_BASE = L_IN + 2 * T           # 334.4 mm (底板、后背壁、内前壁、插舌主体宽度)
W_LID = L_IN + 3 * T            # 336.6 mm (盒盖顶面与盒盖前立面略宽以包覆双折侧壁)

H_TUCK = 72.0                   # Panel 1: 盒盖前内插舌高度
H_BRIDGE_TUCK = 2.2             # 插舌折弯厚度桥
H_LID_FRONT = H_IN + T          # Panel 2: 盒盖前立面 (78.2 mm)
H_TOP_LID = W_IN + 2 * T        # Panel 3: 盒盖顶面 (254.4 mm)
H_BACK_SPINE = H_IN + T         # Panel 4: 后背书脊立面 (78.2 mm)
H_BOTTOM = W_IN + T             # Panel 5: 盒底承重面 (252.2 mm)
H_INNER_FRONT = H_IN - 0.5      # Panel 6: 盒身内前立面 (75.5 mm)

# 左右侧组件尺寸
W_LID_WING = 112.0              # 盒盖前立面左右内折护翼深度
W_DUST_FLAP = 74.0              # 前后防尘折翼宽度
W_SIDE_OUTER = H_IN + T         # 盒身外侧壁 (78.2 mm)
W_SIDE_ROLL = 5.0               # 双折包边顶桥 (2*T + 0.6mm 容差 = 5.0 mm)
W_SIDE_INNER = H_IN - 1.2       # 盒身内侧锁扣壁 (74.8 mm)
W_LOCK_TAB = 10.0               # 底部插锁凸耳突出长度 (10.0 mm)
H_LOCK_TAB = 28.0               # 底部插锁凸耳宽度 (28.0 mm)

# 印前分色标准色值
COL_CUT = "#E60012"             # 刀模实切线（专色红）
COL_CREASE = "#009944"          # 刀模压痕线（专色绿虚线）
COL_DIM = "#0055B8"             # 工程尺寸标注线（专色蓝）
COL_INK = "#000000"             # 外表面印刷版（K100 纯黑）


def svg_hazard_stripes(x: float, y: float, w: float, h: float, stripe_w: float = 2.2, period: float = 5.2) -> str:
    """在指定矩形区域生成纯矢量多边形精确裁切 45° 斜纹带（不依赖 clipPath，兼容任意制版 RIP）。"""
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
                p1 = poly[i]
                p2 = poly[(i + 1) % len(poly)]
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


def svg_target_emblem(cx: float, cy: float, r: float = 13.0, sw: float = 0.7) -> str:
    """绘制与附录 C 图卡同源的几何同心准星徽标（无任何敏感文字，纯精密仪器符号）。"""
    r_mid = r * 0.58
    r_dot = r * 0.20
    a0 = r * 0.78
    a1 = r * 1.22
    return (
        f'<g class="emblem">'
        f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="none" stroke="{COL_INK}" stroke-width="{sw}"/>'
        f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r_mid:.2f}" fill="none" stroke="{COL_INK}" stroke-width="{sw * 0.85:.2f}" stroke-dasharray="2.4 1.8"/>'
        f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r_dot:.2f}" fill="{COL_INK}"/>'
        f'<line x1="{cx:.2f}" y1="{cy - a1:.2f}" x2="{cx:.2f}" y2="{cy - a0:.2f}" stroke="{COL_INK}" stroke-width="{sw}"/>'
        f'<line x1="{cx:.2f}" y1="{cy + a0:.2f}" x2="{cx:.2f}" y2="{cy + a1:.2f}" stroke="{COL_INK}" stroke-width="{sw}"/>'
        f'<line x1="{cx - a1:.2f}" y1="{cy:.2f}" x2="{cx - a0:.2f}" y2="{cy:.2f}" stroke="{COL_INK}" stroke-width="{sw}"/>'
        f'<line x1="{cx + a0:.2f}" y1="{cy:.2f}" x2="{cx + a1:.2f}" y2="{cy:.2f}" stroke="{COL_INK}" stroke-width="{sw}"/>'
        f'</g>'
    )


def svg_dim_h(x1: float, x2: float, y: float, label: str, ref_y1: float | None = None, ref_y2: float | None = None) -> str:
    """水平尺寸标注线。"""
    mid = (x1 + x2) / 2.0
    ext = []
    if ref_y1 is not None:
        ext.append(f'<line x1="{x1:.2f}" y1="{ref_y1:.2f}" x2="{x1:.2f}" y2="{y:.2f}" stroke="{COL_DIM}" stroke-width="0.28" stroke-dasharray="1.5 1.5"/>')
    if ref_y2 is not None:
        ext.append(f'<line x1="{x2:.2f}" y1="{ref_y2:.2f}" x2="{x2:.2f}" y2="{y:.2f}" stroke="{COL_DIM}" stroke-width="0.28" stroke-dasharray="1.5 1.5"/>')
    w_bg = max(54.0, len(label) * 3.4 + 10.0)
    return (
        f'<g class="dim">'
        f'{"".join(ext)}'
        f'<line x1="{x1:.2f}" y1="{y:.2f}" x2="{x2:.2f}" y2="{y:.2f}" stroke="{COL_DIM}" stroke-width="0.4"/>'
        f'<polygon points="{x1:.2f},{y:.2f} {x1+3.2:.2f},{y-1.1:.2f} {x1+3.2:.2f},{y+1.1:.2f}" fill="{COL_DIM}"/>'
        f'<polygon points="{x2:.2f},{y:.2f} {x2-3.2:.2f},{y-1.1:.2f} {x2-3.2:.2f},{y+1.1:.2f}" fill="{COL_DIM}"/>'
        f'<rect x="{mid - w_bg / 2:.2f}" y="{y - 3.4:.2f}" width="{w_bg:.2f}" height="6.8" fill="#FFFFFF"/>'
        f'<text x="{mid:.2f}" y="{y + 1.5:.2f}" font-family="Adwaita Mono, JetBrains Mono, monospace" font-size="4.3" font-weight="700" fill="{COL_DIM}" text-anchor="middle">{label}</text>'
        f'</g>'
    )


def svg_dim_v(x: float, y1: float, y2: float, label: str, ref_x: float | None = None) -> str:
    """垂直尺寸标注线。"""
    mid = (y1 + y2) / 2.0
    ext = []
    if ref_x is not None:
        ext.append(f'<line x1="{ref_x:.2f}" y1="{y1:.2f}" x2="{x:.2f}" y2="{y1:.2f}" stroke="{COL_DIM}" stroke-width="0.28" stroke-dasharray="1.5 1.5"/>')
        ext.append(f'<line x1="{ref_x:.2f}" y1="{y2:.2f}" x2="{x:.2f}" y2="{y2:.2f}" stroke="{COL_DIM}" stroke-width="0.28" stroke-dasharray="1.5 1.5"/>')
    return (
        f'<g class="dim">'
        f'{"".join(ext)}'
        f'<line x1="{x:.2f}" y1="{y1:.2f}" x2="{x:.2f}" y2="{y2:.2f}" stroke="{COL_DIM}" stroke-width="0.4"/>'
        f'<polygon points="{x:.2f},{y1:.2f} {x-1.1:.2f},{y1+3.2:.2f} {x+1.1:.2f},{y1+3.2:.2f}" fill="{COL_DIM}"/>'
        f'<polygon points="{x:.2f},{y2:.2f} {x-1.1:.2f},{y2-3.2:.2f} {x+1.1:.2f},{y2-3.2:.2f}" fill="{COL_DIM}"/>'
        f'<rect x="{x - 16:.2f}" y="{mid - 3.3:.2f}" width="32" height="6.6" fill="#FFFFFF"/>'
        f'<text x="{x:.2f}" y="{mid + 1.5:.2f}" font-family="Adwaita Mono, JetBrains Mono, monospace" font-size="4.1" font-weight="700" fill="{COL_DIM}" text-anchor="middle">{label}</text>'
        f'</g>'
    )


def build_dieline_svg(canvas_w: float = 740.0, canvas_h: float = 900.0, show_dims: bool = True, paper_bg: str = "#FBF8F3") -> str:
    """
    生成 1:1 物理毫米精度的 FEFCO 0427 展开刀模 + 克制脱敏工业风印刷版 SVG。
    注意外表面展开方向：
    - Panel 3 (盒盖顶面)：正立阅读（铰链在下方连接后背脊，开启口在上方连接盒盖前立面）
    - Panel 2 (盒盖前立面)：折叠 90° 朝下，故展开图上文字需旋转 180° 倒置，折起后正立！
    - Panel 4 (后背书脊面)：位于盒盖顶面与盒底之间，折叠 90° 后当盒子平放桌面（盒盖朝上）时，文字若正对后方需按书架朝向排布（采用正立横向书脊排布，平放/侧立均清晰可读）
    - Panel 5 (外底面)：翻转盒子查看底面时正立可读
    - 左右外侧壁：随底板向上折起 90°，左外壁文字顺时针旋转 90°（头朝盒盖）、右外壁文字逆时针旋转 90°（头朝盒盖），成型后两侧壁文字全部正立！
    """
    cx = canvas_w / 2.0
    x_base_l = cx - W_BASE / 2.0
    x_base_r = cx + W_BASE / 2.0
    x_lid_l = cx - W_LID / 2.0
    x_lid_r = cx + W_LID / 2.0

    # Y 轴关键折线坐标（自上而下）
    y0 = 46.0
    y1 = y0 + H_TUCK                  # 118.0: 插舌底边
    y1b = y1 + H_BRIDGE_TUCK          # 120.2: 插舌双折桥底边 / 盒盖前立面顶边
    y2 = y1b + H_LID_FRONT            # 198.4: 盒盖前立面底边 / 盒盖顶面前缘
    y3 = y2 + H_TOP_LID               # 452.8: 盒盖顶面后缘 / 后背书脊顶边
    y4 = y3 + H_BACK_SPINE            # 531.0: 后背书脊底边 / 盒底面后缘
    y5 = y4 + H_BOTTOM                # 783.2: 盒底面前缘 / 内前立面顶边
    y6 = y5 + H_INNER_FRONT           # 858.7: 内前立面底边

    # 盒身左右双折侧壁 X 轴坐标
    xl_out = x_base_l - W_SIDE_OUTER                  # 左外壁左缘
    xl_roll = xl_out - W_SIDE_ROLL                    # 左顶桥左缘
    xl_in = xl_roll - W_SIDE_INNER                    # 左内壁左缘
    xl_tab = xl_in - W_LOCK_TAB                       # 左锁耳最左缘

    xr_out = x_base_r + W_SIDE_OUTER                  # 右外壁右缘
    xr_roll = xr_out + W_SIDE_ROLL                    # 右顶桥右缘
    xr_in = xr_roll + W_SIDE_INNER                    # 右内壁右缘
    xr_tab = xr_in + W_LOCK_TAB                       # 右锁耳最右缘

    # 锁扣槽在底板 Y 坐标（上下对称分布 2 处）
    slot1_y0 = y4 + 48.0
    slot1_y1 = slot1_y0 + H_LOCK_TAB + 2.0            # 槽长 30mm 容纳 28mm 锁耳
    slot2_y1 = y5 - 48.0
    slot2_y0 = slot2_y1 - (H_LOCK_TAB + 2.0)

    cuts = []
    creases = []

    def add_cut_path(d: str):
        cuts.append(f'<path d="{d}" fill="none" stroke="{COL_CUT}" stroke-width="0.55" stroke-linejoin="round"/>')

    def add_crease(x1: float, yy1: float, x2: float, yy2: float):
        creases.append(
            f'<line x1="{x1:.2f}" y1="{yy1:.2f}" x2="{x2:.2f}" y2="{yy2:.2f}" '
            f'stroke="{COL_CREASE}" stroke-width="0.48" stroke-dasharray="3.2 2.0"/>'
        )

    # ---------- 1. 绘制压痕折线 (CREASE LAYER) ----------
    add_crease(x_base_l, y1, x_base_r, y1)
    add_crease(x_base_l, y1b, x_base_r, y1b)
    add_crease(x_lid_l, y2, x_lid_r, y2)
    add_crease(x_lid_l, y3, x_lid_r, y3)
    add_crease(x_base_l, y4, x_base_r, y4)
    add_crease(x_base_l, y5, x_base_r, y5)

    # 盒盖前立面左右内折翼压痕
    add_crease(x_lid_l, y1b + 2.0, x_lid_l, y2 - 1.0)
    add_crease(x_lid_r, y1b + 2.0, x_lid_r, y2 - 1.0)

    # 后背书脊左右防尘翼压痕
    add_crease(x_base_l, y3 + 1.5, x_base_l, y4 - 1.5)
    add_crease(x_base_r, y3 + 1.5, x_base_r, y4 - 1.5)

    # 内前壁左右防尘翼压痕
    add_crease(x_base_l, y5 + 1.5, x_base_l, y6 - 1.5)
    add_crease(x_base_r, y5 + 1.5, x_base_r, y6 - 1.5)

    # 底板左右三道双折侧壁竖向压痕（跳过锁扣槽区）
    for xb in (x_base_l, x_base_r):
        add_crease(xb, y4, xb, slot1_y0)
        add_crease(xb, slot1_y1, xb, slot2_y0)
        add_crease(xb, slot2_y1, xb, y5)

    for xv in (xl_out, xl_roll, xr_out, xr_roll):
        add_crease(xv, y4 + 1.5, xv, y5 - 1.5)

    # ---------- 2. 绘制模切裁切刀线 (CUT LAYER) ----------
    # 2.1 顶部前插舌（带左右 14mm 防弹开耳扣与圆润倒角）
    ear_w = 14.0
    add_cut_path(
        f"M {x_base_l:.2f},{y1b:.2f} "
        f"L {x_base_l - ear_w:.2f},{y1b - 3.0:.2f} "
        f"L {x_base_l - ear_w:.2f},{y0 + 14.0:.2f} "
        f"L {x_base_l + 6.0:.2f},{y0:.2f} "
        f"L {x_base_r - 6.0:.2f},{y0:.2f} "
        f"L {x_base_r + ear_w:.2f},{y0 + 14.0:.2f} "
        f"L {x_base_r + ear_w:.2f},{y1b - 3.0:.2f} "
        f"L {x_base_r:.2f},{y1b:.2f}"
    )

    # 2.2 盒盖前立面左右侧翼 (Panel 2 Side Wings)
    add_cut_path(
        f"M {x_base_l:.2f},{y1b:.2f} L {x_lid_l:.2f},{y1b:.2f} "
        f"L {x_lid_l - W_LID_WING:.2f},{y1b + 4.0:.2f} "
        f"L {x_lid_l - W_LID_WING:.2f},{y2 - 8.0:.2f} "
        f"L {x_lid_l - W_LID_WING + 10.0:.2f},{y2 - 1.5:.2f} "
        f"L {x_lid_l:.2f},{y2 - 1.5:.2f}"
    )
    add_cut_path(
        f"M {x_base_r:.2f},{y1b:.2f} L {x_lid_r:.2f},{y1b:.2f} "
        f"L {x_lid_r + W_LID_WING:.2f},{y1b + 4.0:.2f} "
        f"L {x_lid_r + W_LID_WING:.2f},{y2 - 8.0:.2f} "
        f"L {x_lid_r + W_LID_WING - 10.0:.2f},{y2 - 1.5:.2f} "
        f"L {x_lid_r:.2f},{y2 - 1.5:.2f}"
    )

    # 2.3 盒盖顶面左右外侧实切边 (Panel 3 Left & Right Edges)
    add_cut_path(f"M {x_lid_l:.2f},{y2 - 1.5:.2f} L {x_lid_l:.2f},{y3:.2f} L {x_base_l:.2f},{y3:.2f}")
    add_cut_path(f"M {x_lid_r:.2f},{y2 - 1.5:.2f} L {x_lid_r:.2f},{y3:.2f} L {x_base_r:.2f},{y3:.2f}")

    # 2.4 后背书脊左右防尘翼 (Panel 4 Rear Dust Flaps)
    add_cut_path(
        f"M {x_base_l:.2f},{y3 + 1.5:.2f} "
        f"L {x_base_l - W_DUST_FLAP + 8.0:.2f},{y3 + 1.5:.2f} "
        f"L {x_base_l - W_DUST_FLAP:.2f},{y3 + 9.5:.2f} "
        f"L {x_base_l - W_DUST_FLAP:.2f},{y4 - 8.0:.2f} "
        f"L {x_base_l - 4.0:.2f},{y4 - 1.5:.2f} L {x_base_l:.2f},{y4 - 1.5:.2f}"
    )
    add_cut_path(
        f"M {x_base_r:.2f},{y3 + 1.5:.2f} "
        f"L {x_base_r + W_DUST_FLAP - 8.0:.2f},{y3 + 1.5:.2f} "
        f"L {x_base_r + W_DUST_FLAP:.2f},{y3 + 9.5:.2f} "
        f"L {x_base_r + W_DUST_FLAP:.2f},{y4 - 8.0:.2f} "
        f"L {x_base_r + 4.0:.2f},{y4 - 1.5:.2f} L {x_base_r:.2f},{y4 - 1.5:.2f}"
    )

    # 2.5 底板左右双折锁扣侧壁 + 双插锁凸耳 (Panel 5 Double-Roll Side Walls + Locking Tabs)
    t1_y0 = slot1_y0 + 1.0
    t1_y1 = slot1_y1 - 1.0
    t2_y0 = slot2_y0 + 1.0
    t2_y1 = slot2_y1 - 1.0

    # 左侧壁外轮廓
    add_cut_path(
        f"M {x_base_l:.2f},{y4:.2f} L {xl_out:.2f},{y4:.2f} "
        f"L {xl_roll:.2f},{y4 + 1.5:.2f} L {xl_in:.2f},{y4 + 2.5:.2f} "
        f"L {xl_in:.2f},{t1_y0:.2f} L {xl_tab:.2f},{t1_y0 + 1.5:.2f} "
        f"L {xl_tab:.2f},{t1_y1 - 1.5:.2f} L {xl_in:.2f},{t1_y1:.2f} "
        f"L {xl_in:.2f},{t2_y0:.2f} L {xl_tab:.2f},{t2_y0 + 1.5:.2f} "
        f"L {xl_tab:.2f},{t2_y1 - 1.5:.2f} L {xl_in:.2f},{t2_y1:.2f} "
        f"L {xl_in:.2f},{y5 - 2.5:.2f} L {xl_roll:.2f},{y5 - 1.5:.2f} "
        f"L {xl_out:.2f},{y5:.2f} L {x_base_l:.2f},{y5:.2f}"
    )
    # 右侧壁外轮廓
    add_cut_path(
        f"M {x_base_r:.2f},{y4:.2f} L {xr_out:.2f},{y4:.2f} "
        f"L {xr_roll:.2f},{y4 + 1.5:.2f} L {xr_in:.2f},{y4 + 2.5:.2f} "
        f"L {xr_in:.2f},{t1_y0:.2f} L {xr_tab:.2f},{t1_y0 + 1.5:.2f} "
        f"L {xr_tab:.2f},{t1_y1 - 1.5:.2f} L {xr_in:.2f},{t1_y1:.2f} "
        f"L {xr_in:.2f},{t2_y0:.2f} L {xr_tab:.2f},{t2_y0 + 1.5:.2f} "
        f"L {xr_tab:.2f},{t2_y1 - 1.5:.2f} L {xr_in:.2f},{t2_y1:.2f} "
        f"L {xr_in:.2f},{y5 - 2.5:.2f} L {xr_roll:.2f},{y5 - 1.5:.2f} "
        f"L {xr_out:.2f},{y5:.2f} L {x_base_r:.2f},{y5:.2f}"
    )

    # 底板 4 个锁扣插槽孔 (3.2mm × 30.0mm)
    slot_w = 3.2
    for sy0, sy1 in ((slot1_y0, slot1_y1), (slot2_y0, slot2_y1)):
        add_cut_path(
            f"M {x_base_l:.2f},{sy0:.2f} L {x_base_l + slot_w:.2f},{sy0:.2f} "
            f"L {x_base_l + slot_w:.2f},{sy1:.2f} L {x_base_l:.2f},{sy1:.2f} Z"
        )
        add_cut_path(
            f"M {x_base_r:.2f},{sy0:.2f} L {x_base_r - slot_w:.2f},{sy0:.2f} "
            f"L {x_base_r - slot_w:.2f},{sy1:.2f} L {x_base_r:.2f},{sy1:.2f} Z"
        )

    # 2.6 底部内前立面 + 左右前防尘翼 + 中央 45° 机械倒角开盖指槽 (Panel 6)
    notch_w_top = 34.0
    notch_w_bot = 20.0
    notch_d = 9.0
    add_cut_path(
        f"M {x_base_l:.2f},{y5 + 1.5:.2f} "
        f"L {x_base_l - 4.0:.2f},{y5 + 1.5:.2f} "
        f"L {x_base_l - W_DUST_FLAP:.2f},{y5 + 8.0:.2f} "
        f"L {x_base_l - W_DUST_FLAP:.2f},{y6 - 9.5:.2f} "
        f"L {x_base_l - W_DUST_FLAP + 8.0:.2f},{y6 - 1.5:.2f} "
        f"L {x_base_l:.2f},{y6 - 1.5:.2f} L {x_base_l:.2f},{y6:.2f} "
        f"L {cx - notch_w_top / 2:.2f},{y6:.2f} "
        f"L {cx - notch_w_bot / 2:.2f},{y6 - notch_d:.2f} "
        f"L {cx + notch_w_bot / 2:.2f},{y6 - notch_d:.2f} "
        f"L {cx + notch_w_top / 2:.2f},{y6:.2f} "
        f"L {x_base_r:.2f},{y6:.2f} L {x_base_r:.2f},{y6 - 1.5:.2f} "
        f"L {x_base_r + W_DUST_FLAP - 8.0:.2f},{y6 - 1.5:.2f} "
        f"L {x_base_r + W_DUST_FLAP:.2f},{y6 - 9.5:.2f} "
        f"L {x_base_r + W_DUST_FLAP:.2f},{y5 + 8.0:.2f} "
        f"L {x_base_r + 4.0:.2f},{y5 + 1.5:.2f} "
        f"L {x_base_r:.2f},{y5 + 1.5:.2f}"
    )

    # ==================== 3. 外表面克制脱敏工业风印刷黑版 (PRINT ARTWORK K100) ====================
    art = []
    f_sans = "Inter, Adwaita Sans, Sarasa Gothic SC, Noto Sans CJK SC, sans-serif"
    f_mono = "Adwaita Mono, JetBrains Mono, Sarasa Mono SC, monospace"

    # ---------- 3.1 盒盖顶面主视觉 (Panel 3: x_lid_l..x_lid_r, y2..y3, 336.6 × 254.4 mm) ----------
    # 注意：顶面铰链在 y3 (后缘)，前开盖口在 y2 (前缘)！
    # 当人面对盒子正前方准备掀开盒盖时，y3 在远处（上方），y2 在近处（下方）！
    # 因此顶面图案必须以【y3 为顶部、y2 为底部】（即旋转 180° 围绕顶面中心），这样盒子正摆在桌面上（开口朝向使用者）时，顶面所有文字完全正立！！
    lid_cx = cx
    lid_cy = (y2 + y3) / 2.0
    tl_w = 300.0
    tl_h = 218.0
    lx0 = lid_cx - tl_w / 2.0
    ly0 = lid_cy - tl_h / 2.0
    lx1 = lid_cx + tl_w / 2.0
    ly1 = lid_cy + tl_h / 2.0

    # 顶面局部坐标系（左上 lx0,ly0 -> 右下 lx1,ly1），整体绕 (lid_cx, lid_cy) 旋转 180° 以匹配前开口朝向使用者！
    top_inner = []
    # 四角精密 L 型对位框角
    c_len = 8.0
    for (px, py, dx, dy) in ((lx0, ly0, 1, 1), (lx1, ly0, -1, 1), (lx0, ly1, 1, -1), (lx1, ly1, -1, -1)):
        top_inner.append(
            f'<path d="M {px:.2f},{py + dy * c_len:.2f} L {px:.2f},{py:.2f} L {px + dx * c_len:.2f},{py:.2f}" '
            f'fill="none" stroke="{COL_INK}" stroke-width="1.2"/>'
        )

    # 顶栏工程标尺与元数据条
    top_inner.append(f'<line x1="{lx0:.2f}" y1="{ly0 + 13.0:.2f}" x2="{lx1:.2f}" y2="{ly0 + 13.0:.2f}" stroke="{COL_INK}" stroke-width="1.1"/>')
    top_inner.append(
        f'<text x="{lx0 + 2:.2f}" y="{ly0 + 9.2:.2f}" font-family="{f_mono}" font-size="3.9" font-weight="700" letter-spacing="0.4" fill="{COL_INK}">'
        f'ARCHIVE.ID: PREP-REV01-DUAL // TECHNICAL DOCUMENTATION CASE</text>'
    )
    top_inner.append(
        f'<text x="{lx1 - 2:.2f}" y="{ly0 + 9.2:.2f}" font-family="{f_mono}" font-size="3.9" font-weight="700" letter-spacing="0.4" fill="{COL_INK}" text-anchor="end">'
        f'ISO-A4 × 2 + A6 MODULE TRAY</text>'
    )

    # 主视觉反白大色块 PREP + 右侧几何同心靶标（100% 零敏感词！）
    top_inner.append(f'<rect x="{lx0:.2f}" y="{ly0 + 20.0:.2f}" width="104.0" height="36.0" fill="{COL_INK}"/>')
    top_inner.append(
        f'<text x="{lx0 + 52.0:.2f}" y="{ly0 + 46.5:.2f}" font-family="{f_mono}" font-size="27.5" font-weight="800" letter-spacing="3.5" fill="#FFFFFF" text-anchor="middle">PREP</text>'
    )
    top_inner.append(
        f'<text x="{lx0 + 112.0:.2f}" y="{ly0 + 34.0:.2f}" font-family="{f_mono}" font-size="8.6" font-weight="800" letter-spacing="1.2" fill="{COL_INK}">REFERENCE ARCHIVE</text>'
    )
    top_inner.append(
        f'<text x="{lx0 + 112.0:.2f}" y="{ly0 + 44.5:.2f}" font-family="{f_mono}" font-size="5.2" font-weight="700" letter-spacing="0.9" fill="{COL_INK}">DUAL-VOLUME LOOSE-LEAF &amp; CARD SYSTEM</text>'
    )
    top_inner.append(
        f'<text x="{lx0 + 112.0:.2f}" y="{ly0 + 53.5:.2f}" font-family="{f_sans}" font-size="5.4" font-weight="700" letter-spacing="1.1" fill="{COL_INK}">模块化双卷活页资料与图卡收纳箱</text>'
    )
    top_inner.append(svg_target_emblem(lx1 - 20.0, ly0 + 38.0, r=15.5, sw=0.85))

    # 45° 精密斜纹带（高 4.5mm）
    top_inner.append(f'<rect x="{lx0:.2f}" y="{ly0 + 63.0:.2f}" width="{tl_w:.2f}" height="4.6" fill="none" stroke="{COL_INK}" stroke-width="0.5"/>')
    top_inner.append(svg_hazard_stripes(lx0, ly0 + 63.0, tl_w, 4.6, stripe_w=2.3, period=5.6))

    # 中部毫米几何坐标刻度轴（营造瑞士仪器箱秩序感）
    ruler_y = ly0 + 82.0
    top_inner.append(f'<line x1="{lx0:.2f}" y1="{ruler_y:.2f}" x2="{lx1:.2f}" y2="{ruler_y:.2f}" stroke="{COL_INK}" stroke-width="0.55"/>')
    for mm_step in range(0, 301, 10):
        rx = lx0 + mm_step
        tick_h = 4.2 if mm_step % 50 == 0 else 2.0
        top_inner.append(f'<line x1="{rx:.2f}" y1="{ruler_y:.2f}" x2="{rx:.2f}" y2="{ruler_y + tick_h:.2f}" stroke="{COL_INK}" stroke-width="0.45"/>')
        if mm_step % 50 == 0:
            anchor = "start" if mm_step == 0 else ("end" if mm_step == 300 else "middle")
            top_inner.append(
                f'<text x="{rx:.2f}" y="{ruler_y + 8.6:.2f}" font-family="{f_mono}" font-size="3.6" font-weight="700" fill="{COL_INK}" text-anchor="{anchor}">{mm_step:03d}</text>'
            )

    # 下半区瑞士非对称双栏规格矩阵（全部使用安全脱敏工程术语）
    grid_y = ly0 + 104.0
    grid_h = 84.0
    top_inner.append(f'<rect x="{lx0:.2f}" y="{grid_y:.2f}" width="{tl_w:.2f}" height="{grid_h:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.9"/>')
    split_x = lx0 + 196.0
    top_inner.append(f'<line x1="{split_x:.2f}" y1="{grid_y:.2f}" x2="{split_x:.2f}" y2="{grid_y + grid_h:.2f}" stroke="{COL_INK}" stroke-width="0.8"/>')

    # 左栏 3 行技术参数
    r1_y = grid_y + 28.0
    r2_y = grid_y + 56.0
    top_inner.append(f'<line x1="{lx0:.2f}" y1="{r1_y:.2f}" x2="{split_x:.2f}" y2="{r1_y:.2f}" stroke="{COL_INK}" stroke-width="0.5"/>')
    top_inner.append(f'<line x1="{lx0:.2f}" y1="{r2_y:.2f}" x2="{split_x:.2f}" y2="{r2_y:.2f}" stroke="{COL_INK}" stroke-width="0.5"/>')
    mid_col_x = lx0 + 98.0
    top_inner.append(f'<line x1="{mid_col_x:.2f}" y1="{grid_y:.2f}" x2="{mid_col_x:.2f}" y2="{r2_y:.2f}" stroke="{COL_INK}" stroke-width="0.5"/>')

    cells = [
        (lx0 + 5, grid_y + 8, "INTERNAL BAY SPEC", "330 × 250 × 76 MM"),
        (mid_col_x + 5, grid_y + 8, "PRIMARY CAPACITY", "2 × A4 30-RING (55MM)"),
        (lx0 + 5, r1_y + 8, "UPPER MODULE TRAY", "15MM EPE · DUAL A6/PVC"),
        (mid_col_x + 5, r1_y + 8, "OPEN LICENSE", "CC BY-NC-SA 4.0"),
    ]
    for cx_t, cy_t, k_txt, v_txt in cells:
        top_inner.append(f'<text x="{cx_t:.2f}" y="{cy_t:.2f}" font-family="{f_mono}" font-size="3.9" font-weight="700" letter-spacing="0.6" fill="{COL_INK}">{k_txt}</text>')
        top_inner.append(f'<text x="{cx_t:.2f}" y="{cy_t + 11.5:.2f}" font-family="{f_mono}" font-size="6.2" font-weight="800" fill="{COL_INK}">{v_txt}</text>')

    # 左栏第 3 行：配置勾选（仅用 VOL.A / VOL.B 脱敏代号）
    top_inner.append(f'<text x="{lx0 + 5:.2f}" y="{r2_y + 8:.2f}" font-family="{f_mono}" font-size="3.9" font-weight="700" letter-spacing="0.6" fill="{COL_INK}">CONFIGURATION // 卷册配置</text>')
    # 复选框
    for bx, btxt in ((lx0 + 5, "VOL.I + VOL.II 双卷合装"), (lx0 + 98, "CUSTOM ARCHIVE 自定义归档")):
        top_inner.append(f'<rect x="{bx:.2f}" y="{r2_y + 13.5:.2f}" width="5.2" height="5.2" fill="none" stroke="{COL_INK}" stroke-width="0.65"/>')
        top_inner.append(f'<text x="{bx + 8.0:.2f}" y="{r2_y + 18.0:.2f}" font-family="{f_sans}" font-size="5.2" font-weight="700" fill="{COL_INK}">{btxt}</text>')

    # 右栏：大号 REV 01 + 手写归档编号格
    top_inner.append(f'<rect x="{split_x:.2f}" y="{grid_y:.2f}" width="{lx1 - split_x:.2f}" height="38.0" fill="{COL_INK}"/>')
    top_inner.append(f'<text x="{split_x + 6:.2f}" y="{grid_y + 10.5:.2f}" font-family="{f_mono}" font-size="4.2" font-weight="700" letter-spacing="1.0" fill="#FFFFFF">REVISION EDITION</text>')
    top_inner.append(f'<text x="{split_x + 6:.2f}" y="{grid_y + 31.0:.2f}" font-family="{f_mono}" font-size="20.0" font-weight="800" letter-spacing="1.2" fill="#FFFFFF">REV 01</text>')

    top_inner.append(f'<text x="{split_x + 6:.2f}" y="{grid_y + 48.0:.2f}" font-family="{f_mono}" font-size="4.2" font-weight="700" letter-spacing="0.6" fill="{COL_INK}">ARCHIVE UNIT NO. // 归档编号</text>')
    top_inner.append(f'<rect x="{split_x + 6:.2f}" y="{grid_y + 53.0:.2f}" width="{lx1 - split_x - 12:.2f}" height="23.0" fill="none" stroke="{COL_INK}" stroke-width="0.7" stroke-dasharray="2.5 1.8"/>')
    top_inner.append(f'<text x="{(split_x + lx1) / 2:.2f}" y="{grid_y + 68.0:.2f}" font-family="{f_mono}" font-size="9.5" font-weight="800" fill="{COL_INK}" text-anchor="middle">NO. [     /     ]</text>')

    # 顶面底栏格言（与全套印品呼应，且纯英文中性安全）
    top_inner.append(f'<line x1="{lx0:.2f}" y1="{ly1 - 11.0:.2f}" x2="{lx1:.2f}" y2="{ly1 - 11.0:.2f}" stroke="{COL_INK}" stroke-width="0.9"/>')
    top_inner.append(f'<text x="{lx0 + 2:.2f}" y="{ly1 - 3.5:.2f}" font-family="{f_mono}" font-size="4.5" font-weight="800" letter-spacing="1.2" fill="{COL_INK}">KEEP CALM · STAY ANCHORED · STAY SAFE</text>')
    top_inner.append(f'<text x="{lx1 - 2:.2f}" y="{ly1 - 3.5:.2f}" font-family="{f_mono}" font-size="4.5" font-weight="700" letter-spacing="0.8" fill="{COL_INK}" text-anchor="end">▼ FRONT OPENING EDGE ▼</text>')

    art.append(f'<g transform="rotate(180 {lid_cx:.2f} {lid_cy:.2f})">{"".join(top_inner)}</g>')

    # ---------- 3.2 盒盖前开启立面 (Panel 2: y1b..y2, 336.6 × 78.2 mm) ----------
    # 折叠后头朝 y2 (连接顶面)、脚朝 y1b (连接插舌)，因此正立文字不旋转（顶部在 y2？不对：y2 在下方、y1b 在上方，折下 90° 后 y2 在上、y1b 在下 -> 展开图上需旋转 180°！）
    p2_cx = cx
    p2_cy = (y1b + y2) / 2.0
    p2_inner = []
    fw = 300.0
    fh = 56.0
    fx0, fy0 = p2_cx - fw / 2.0, p2_cy - fh / 2.0
    fx1, fy1 = p2_cx + fw / 2.0, p2_cy + fh / 2.0

    # 中央预留 93×56mm 封箱签对位准星区（贴签精准对齐，撕签或不贴签也是完整工业图案）
    sw_seal = 93.0
    sx0, sx1 = p2_cx - sw_seal / 2.0, p2_cx + sw_seal / 2.0
    p2_inner.append(f'<rect x="{sx0:.2f}" y="{fy0:.2f}" width="{sw_seal:.2f}" height="{fh:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.6" stroke-dasharray="3.0 2.0"/>')
    p2_inner.append(f'<text x="{p2_cx:.2f}" y="{p2_cy - 3.0:.2f}" font-family="{f_mono}" font-size="4.6" font-weight="800" letter-spacing="1.0" fill="{COL_INK}" text-anchor="middle">SEAL ALIGNMENT ZONE</text>')
    p2_inner.append(f'<text x="{p2_cx:.2f}" y="{p2_cy + 5.0:.2f}" font-family="{f_mono}" font-size="3.9" font-weight="700" fill="{COL_INK}" text-anchor="middle">91×196MM SECURITY SEAL</text>')

    # 左右两侧对称工业标识翼
    left_w = sx0 - fx0 - 8.0
    p2_inner.append(f'<rect x="{fx0:.2f}" y="{fy0 + 4.0:.2f}" width="{left_w:.2f}" height="4.0" fill="none" stroke="{COL_INK}" stroke-width="0.45"/>')
    p2_inner.append(svg_hazard_stripes(fx0, fy0 + 4.0, left_w, 4.0, stripe_w=2.0, period=4.8))
    p2_inner.append(f'<text x="{fx0:.2f}" y="{fy0 + 23.0:.2f}" font-family="{f_mono}" font-size="8.2" font-weight="800" letter-spacing="1.0" fill="{COL_INK}">PREP // REV 01</text>')
    p2_inner.append(f'<text x="{fx0:.2f}" y="{fy0 + 33.0:.2f}" font-family="{f_mono}" font-size="4.5" font-weight="700" letter-spacing="0.6" fill="{COL_INK}">DUAL A4 ARCHIVE CONTAINER</text>')
    p2_inner.append(f'<line x1="{fx0:.2f}" y1="{fy1 - 6.0:.2f}" x2="{fx0 + left_w:.2f}" y2="{fy1 - 6.0:.2f}" stroke="{COL_INK}" stroke-width="0.8"/>')

    rx0 = sx1 + 8.0
    p2_inner.append(f'<rect x="{rx0:.2f}" y="{fy0 + 4.0:.2f}" width="{left_w:.2f}" height="4.0" fill="none" stroke="{COL_INK}" stroke-width="0.45"/>')
    p2_inner.append(svg_hazard_stripes(rx0, fy0 + 4.0, left_w, 4.0, stripe_w=2.0, period=4.8))
    p2_inner.append(f'<text x="{fx1:.2f}" y="{fy0 + 23.0:.2f}" font-family="{f_sans}" font-size="7.2" font-weight="800" letter-spacing="1.0" fill="{COL_INK}" text-anchor="end">精密活页资料 · 防潮勿压</text>')
    p2_inner.append(f'<text x="{fx1:.2f}" y="{fy0 + 33.0:.2f}" font-family="{f_mono}" font-size="4.5" font-weight="700" letter-spacing="0.6" fill="{COL_INK}" text-anchor="end">KEEP FLAT &amp; DRY · DO NOT BEND</text>')
    p2_inner.append(f'<line x1="{rx0:.2f}" y1="{fy1 - 6.0:.2f}" x2="{fx1:.2f}" y2="{fy1 - 6.0:.2f}" stroke="{COL_INK}" stroke-width="0.8"/>')

    art.append(f'<g transform="rotate(180 {p2_cx:.2f} {p2_cy:.2f})">{"".join(p2_inner)}</g>')

    # ---------- 3.3 后背书脊面 (Panel 4: y3..y4, 334.4 × 78.2 mm —— 书架朝外黄金展示面) ----------
    # 当盒子平放桌面（盒盖朝上）时，y3 在顶部（连接盒盖）、y4 在底部（连接盒底），故展开图上无需旋转即完全正立！
    p4_cx = cx
    p4_cy = (y3 + y4) / 2.0
    sp_x0, sp_x1 = p4_cx - 150.0, p4_cx + 150.0
    sp_y0, sp_y1 = p4_cy - 26.0, p4_cy + 26.0

    art.append(f'<rect x="{sp_x0:.2f}" y="{sp_y0:.2f}" width="300.0" height="52.0" fill="none" stroke="{COL_INK}" stroke-width="0.9"/>')
    art.append(f'<rect x="{sp_x0:.2f}" y="{sp_y0:.2f}" width="64.0" height="52.0" fill="{COL_INK}"/>')
    art.append(f'<text x="{sp_x0 + 32.0:.2f}" y="{p4_cy + 6.5:.2f}" font-family="{f_mono}" font-size="18.0" font-weight="800" letter-spacing="2.2" fill="#FFFFFF" text-anchor="middle">PREP</text>')

    art.append(f'<text x="{sp_x0 + 72.0:.2f}" y="{p4_cy - 3.5:.2f}" font-family="{f_mono}" font-size="7.6" font-weight="800" letter-spacing="0.6" fill="{COL_INK}">REFERENCE ARCHIVE // DUAL A4</text>')
    art.append(f'<text x="{sp_x0 + 72.0:.2f}" y="{p4_cy + 9.5:.2f}" font-family="{f_mono}" font-size="4.6" font-weight="700" letter-spacing="0.5" fill="{COL_INK}">REV 01 · 2 × 30-RING VOLUMES + MODULE TRAY</text>')

    art.append(f'<line x1="{sp_x1 - 62.0:.2f}" y1="{sp_y0:.2f}" x2="{sp_x1 - 62.0:.2f}" y2="{sp_y1:.2f}" stroke="{COL_INK}" stroke-width="0.8"/>')
    art.append(f'<text x="{sp_x1 - 31.0:.2f}" y="{sp_y0 + 13.0:.2f}" font-family="{f_mono}" font-size="4.0" font-weight="700" letter-spacing="0.8" fill="{COL_INK}" text-anchor="middle">UNIT SERIAL</text>')
    art.append(f'<text x="{sp_x1 - 31.0:.2f}" y="{p4_cy + 10.0:.2f}" font-family="{f_mono}" font-size="9.2" font-weight="800" fill="{COL_INK}" text-anchor="middle">NO.[   ]</text>')

    # ---------- 3.4 左右双外侧壁 (Panel 5 Left & Right Outer Walls: 78.2 × 252.2 mm) ----------
    # 左外壁：xl_out 为顶桥（折起后在顶部 z=H），x_base_l 为底板折线（折起后在底部 z=0）-> 逆时针旋转 -90° 使文字顶部朝向 xl_out！
    # 右外壁：xr_out 为顶桥（折起后在顶部 z=H），x_base_r 为底板折线（折起后在底部 z=0）-> 顺时针旋转 +90° 使文字顶部朝向 xr_out！
    for side_cx, rot in (((xl_out + x_base_l) / 2.0, -90), ((x_base_r + xr_out) / 2.0, 90)):
        side_cy = (y4 + y5) / 2.0
        sw_in = []
        sx_a, sy_a = side_cx - 105.0, side_cy - 25.0
        sw_in.append(f'<rect x="{sx_a:.2f}" y="{sy_a:.2f}" width="210.0" height="50.0" fill="none" stroke="{COL_INK}" stroke-width="0.75"/>')
        sw_in.append(f'<text x="{sx_a + 8.0:.2f}" y="{side_cy - 4.0:.2f}" font-family="{f_mono}" font-size="7.8" font-weight="800" letter-spacing="1.0" fill="{COL_INK}">PREP // ARCHIVE</text>')
        sw_in.append(f'<text x="{sx_a + 8.0:.2f}" y="{side_cy + 8.5:.2f}" font-family="{f_mono}" font-size="4.6" font-weight="700" letter-spacing="0.6" fill="{COL_INK}">Z-STACK: 27.5 + 27.5 + 15.0 MM</text>')
        # 侧向三层高度可视化标尺
        bx = sx_a + 132.0
        sw_in.append(f'<line x1="{bx:.2f}" y1="{sy_a:.2f}" x2="{bx:.2f}" y2="{sy_a + 50.0:.2f}" stroke="{COL_INK}" stroke-width="0.65"/>')
        sw_in.append(f'<text x="{bx + 6.0:.2f}" y="{sy_a + 13.0:.2f}" font-family="{f_mono}" font-size="4.2" font-weight="800" fill="{COL_INK}">▲ TOP: 15MM TRAY</text>')
        sw_in.append(f'<line x1="{bx:.2f}" y1="{sy_a + 17.5:.2f}" x2="{sx_a + 210.0:.2f}" y2="{sy_a + 17.5:.2f}" stroke="{COL_INK}" stroke-width="0.45" stroke-dasharray="2 1.5"/>')
        sw_in.append(f'<text x="{bx + 6.0:.2f}" y="{sy_a + 31.0:.2f}" font-family="{f_mono}" font-size="4.2" font-weight="800" fill="{COL_INK}">■ MID: BINDER 02</text>')
        sw_in.append(f'<line x1="{bx:.2f}" y1="{sy_a + 34.0:.2f}" x2="{sx_a + 210.0:.2f}" y2="{sy_a + 34.0:.2f}" stroke="{COL_INK}" stroke-width="0.45" stroke-dasharray="2 1.5"/>')
        sw_in.append(f'<text x="{bx + 6.0:.2f}" y="{sy_a + 45.5:.2f}" font-family="{f_mono}" font-size="4.2" font-weight="800" fill="{COL_INK}">■ BOT: BINDER 01</text>')
        art.append(f'<g transform="rotate({rot} {side_cx:.2f} {side_cy:.2f})">{"".join(sw_in)}</g>')

    # ---------- 3.5 外底面角标铭牌 (Panel 5: y4..y5, 334.4 × 252.2 mm) ----------
    b_cx = cx
    b_y = y5 - 38.0
    art.append(f'<rect x="{b_cx - 124.0:.2f}" y="{b_y:.2f}" width="248.0" height="22.0" fill="none" stroke="{COL_INK}" stroke-width="0.6"/>')
    art.append(
        f'<text x="{b_cx:.2f}" y="{b_y + 9.0:.2f}" font-family="{f_mono}" font-size="4.4" font-weight="800" letter-spacing="0.8" fill="{COL_INK}" text-anchor="middle">'
        f'BOX.SPEC: FEFCO-0427 // 330×250×76MM (INT) · 3-PLY HEAVY CORRUGATED</text>'
    )
    art.append(
        f'<text x="{b_cx:.2f}" y="{b_y + 17.0:.2f}" font-family="{f_mono}" font-size="3.9" font-weight="700" letter-spacing="0.7" fill="{COL_INK}" text-anchor="middle">'
        f'PREP OPEN PROTOCOL · CC BY-NC-SA 4.0 · RECYCLABLE PAPERBOARD</text>'
    )

    # ==================== 4. 工程标注与图例层 (DIMENSIONS & LEGEND) ====================
    dims = []
    if show_dims:
        dims.append(svg_dim_h(xl_tab, xr_tab, 18.0, f"展开总宽 {xr_tab - xl_tab:.1f} mm", ref_y1=t1_y0, ref_y2=t1_y0))
        dims.append(svg_dim_h(x_base_l, x_base_r, 31.0, f"盒体内宽基准 {W_BASE:.1f} (净330)", ref_y1=y1b, ref_y2=y1b))
        dims.append(svg_dim_v(712.0, y0, y6, f"总高 {y6 - y0:.1f}", ref_x=x_base_r))
        dims.append(svg_dim_v(680.0, y2, y3, f"顶盖 {H_TOP_LID:.1f}", ref_x=x_lid_r))
        dims.append(svg_dim_v(680.0, y3, y4, f"书脊 {H_BACK_SPINE:.1f}", ref_x=x_base_r))
        dims.append(svg_dim_v(680.0, y4, y5, f"盒底 {H_BOTTOM:.1f}", ref_x=xr_out))

        # 左上角印前分色图例框
        dims.append(
            f'<g transform="translate(18, 56)">'
            f'<rect x="0" y="0" width="152" height="54" fill="#FFFFFF" stroke="#000000" stroke-width="0.6"/>'
            f'<rect x="0" y="0" width="152" height="11" fill="#000000"/>'
            f'<text x="6" y="7.6" font-family="{f_mono}" font-size="4.6" font-weight="800" fill="#FFFFFF">PREPRESS DIE-LINE SPECIFICATION (1:1)</text>'
            f'<line x1="6" y1="19" x2="24" y2="19" stroke="{COL_CUT}" stroke-width="0.9"/>'
            f'<text x="29" y="20.6" font-family="{f_sans}" font-size="4.3" font-weight="700" fill="#000000">实切刀线 CUT (#E60012)</text>'
            f'<line x1="6" y1="29" x2="24" y2="29" stroke="{COL_CREASE}" stroke-width="0.9" stroke-dasharray="3.2 2.0"/>'
            f'<text x="29" y="30.6" font-family="{f_sans}" font-size="4.3" font-weight="700" fill="#000000">压痕折线 CREASE (#009944)</text>'
            f'<rect x="6" y="36.5" width="18" height="3.2" fill="{COL_INK}"/>'
            f'<text x="29" y="39.8" font-family="{f_sans}" font-size="4.3" font-weight="700" fill="#000000">外表面单黑丝印/柔印 K100 (外视图)</text>'
            f'<text x="6" y="49.2" font-family="{f_mono}" font-size="3.9" font-weight="700" fill="{COL_DIM}">内径 330×250×76mm | 建议纸板: 2.2mm 特硬E/B瓦</text>'
            f'</g>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas_w}mm" height="{canvas_h}mm" '
        f'viewBox="0 0 {canvas_w} {canvas_h}">\n'
        f'  <rect x="0" y="0" width="{canvas_w}" height="{canvas_h}" fill="{paper_bg}"/>\n'
        f'  <g id="LAYER_PRINT_K100">{"".join(art)}</g>\n'
        f'  <g id="LAYER_CREASE">{"".join(creases)}</g>\n'
        f'  <g id="LAYER_CUT">{"".join(cuts)}</g>\n'
        f'  <g id="LAYER_DIMENSIONS">{"".join(dims)}</g>\n'
        f'</svg>\n'
    )


def build_isometric_box_svg() -> str:
    """绘制高精纯矢量 3D 等轴测双本装飞机盒外观图（闭合态 + 书脊面视角），直观展示克制脱敏工业风效果。"""
    # 等轴测投影辅助函数 (u: 右前长 344, v: 左后宽 258, z: 垂直高 82.5)
    ox, oy = 215.0, 228.0
    scale = 0.52
    ca, sa = math.cos(math.radians(28)), math.sin(math.radians(28))

    def pt(u: float, v: float, z: float) -> tuple[float, float]:
        x = ox + (u * ca - v * ca) * scale
        y = oy - (u * sa + v * sa + z) * scale
        return x, y

    def poly_pts(coords: list[tuple[float, float, float]]) -> str:
        return " ".join(f"{pt(*c)[0]:.2f},{pt(*c)[1]:.2f}" for c in coords)

    L, W, H = 344.0, 258.0, 82.5
    f_mono = "Adwaita Mono, JetBrains Mono, monospace"
    f_sans = "Inter, Adwaita Sans, Sarasa Gothic SC, Noto Sans CJK SC, sans-serif"

    top_face = poly_pts([(0, 0, H), (L, 0, H), (L, W, H), (0, W, H)])
    front_face = poly_pts([(0, 0, 0), (L, 0, 0), (L, 0, H), (0, 0, H)])
    left_face = poly_pts([(0, 0, 0), (0, W, 0), (0, W, H), (0, 0, H)])

    # 顶盖面仿射变换矩阵：将 2D (0..L, 0..W) 映射到等轴测顶面 (u: 0->L, v: W->0)
    # P(x, y) = pt(x, W - y, H) = pt(0, W, H) + x*(ca*s, -sa*s) + y*(ca*s, sa*s)
    tx0, ty0 = pt(0, W, H)
    a, b = ca * scale, -sa * scale
    c, d = ca * scale, sa * scale
    top_matrix = f"matrix({a:.4f},{b:.4f},{c:.4f},{d:.4f},{tx0:.2f},{ty0:.2f})"

    # 前立面仿射变换矩阵：P(x, y) = pt(x, 0, H - y) = pt(0, 0, H) + x*(ca*s, -sa*s) + y*(0, s)
    fx0, fy0 = pt(0, 0, H)
    front_matrix = f"matrix({ca * scale:.4f},{-sa * scale:.4f},0,{scale:.4f},{fx0:.2f},{fy0:.2f})"

    # 左立面仿射变换矩阵：P(x, y) = pt(0, W - x, H - y) = pt(0, W, H) + x*(ca*s, sa*s) + y*(0, s)
    lx0, ly0 = pt(0, W, H)
    left_matrix = f"matrix({ca * scale:.4f},{sa * scale:.4f},0,{scale:.4f},{lx0:.2f},{ly0:.2f})"

    return f"""
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="48 32 372 216" style="width:100%;height:auto;display:block;">
      <!-- 底部柔和投影 -->
      <polygon points="{poly_pts([(-8, -8, -5), (L+8, -8, -5), (L+8, W+8, -5), (-8, W+8, -5)])}" fill="#E5E2DC"/>

      <!-- 三个可见牛皮瓦楞面 -->
      <polygon points="{left_face}" fill="#D6C3A5" stroke="#000000" stroke-width="1.4" stroke-linejoin="round"/>
      <polygon points="{front_face}" fill="#E3D2B6" stroke="#000000" stroke-width="1.4" stroke-linejoin="round"/>
      <polygon points="{top_face}" fill="#EFE2CC" stroke="#000000" stroke-width="1.5" stroke-linejoin="round"/>

      <!-- 顶盖脱敏主视觉投影 -->
      <g transform="{top_matrix}">
        <rect x="22" y="20" width="300" height="218" fill="none" stroke="#000" stroke-width="1.0" stroke-opacity="0.35"/>
        <line x1="22" y1="34" x2="322" y2="34" stroke="#000" stroke-width="1.6"/>
        <text x="24" y="29" font-family="{f_mono}" font-size="6.2" font-weight="800">ARCHIVE.ID: PREP-REV01-DUAL</text>
        <rect x="22" y="42" width="104" height="36" fill="#000"/>
        <text x="74" y="69" font-family="{f_mono}" font-size="27" font-weight="800" fill="#FFF" text-anchor="middle" letter-spacing="3">PREP</text>
        <text x="135" y="57" font-family="{f_mono}" font-size="10.5" font-weight="800">REFERENCE ARCHIVE</text>
        <text x="135" y="71" font-family="{f_sans}" font-size="7.5" font-weight="700">模块化双卷活页资料与图卡收纳箱</text>
        {svg_target_emblem(300, 60, r=15, sw=1.2)}
        <rect x="22" y="86" width="300" height="5.5" fill="#000"/>
        <rect x="22" y="114" width="300" height="92" fill="none" stroke="#000" stroke-width="1.4"/>
        <line x1="216" y1="114" x2="216" y2="206" stroke="#000" stroke-width="1.3"/>
        <rect x="216" y="114" width="106" height="40" fill="#000"/>
        <text x="269" y="142" font-family="{f_mono}" font-size="20" font-weight="800" fill="#FFF" text-anchor="middle">REV 01</text>
        <text x="30" y="136" font-family="{f_mono}" font-size="8.5" font-weight="800">330 × 250 × 76 MM (INT)</text>
        <text x="30" y="164" font-family="{f_mono}" font-size="8.5" font-weight="800">2 × A4 30-RING + 15MM TRAY</text>
        <text x="30" y="193" font-family="{f_sans}" font-size="8.0" font-weight="800">□ VOL.I + VOL.II 双卷合装</text>
        <text x="269" y="186" font-family="{f_mono}" font-size="10.5" font-weight="800" text-anchor="middle">NO.[ 01/15 ]</text>
        <line x1="22" y1="222" x2="322" y2="222" stroke="#000" stroke-width="1.3"/>
        <text x="24" y="233" font-family="{f_mono}" font-size="6.2" font-weight="800">KEEP CALM · STAY ANCHORED · STAY SAFE</text>
      </g>

      <!-- 前开启立面投影 -->
      <g transform="{front_matrix}">
        <rect x="125" y="12" width="94" height="58" fill="none" stroke="#000" stroke-width="1.1" stroke-dasharray="4 3"/>
        <text x="172" y="40" font-family="{f_mono}" font-size="7.2" font-weight="800" text-anchor="middle">SEAL ZONE</text>
        <text x="172" y="52" font-family="{f_mono}" font-size="6.0" font-weight="700" text-anchor="middle">91×196MM</text>
        <text x="22" y="44" font-family="{f_mono}" font-size="11" font-weight="800">PREP // REV 01</text>
        <text x="322" y="44" font-family="{f_sans}" font-size="9.5" font-weight="800" text-anchor="end">精密活页资料 · 防潮勿压</text>
      </g>

      <!-- 左立面层高标尺投影 -->
      <g transform="{left_matrix}">
        <rect x="24" y="16" width="210" height="50" fill="none" stroke="#000" stroke-width="1.1"/>
        <text x="34" y="39" font-family="{f_mono}" font-size="10" font-weight="800">PREP // ARCHIVE</text>
        <text x="34" y="54" font-family="{f_mono}" font-size="6.8" font-weight="700">Z: 27.5 + 27.5 + 15 MM</text>
        <line x1="152" y1="16" x2="152" y2="66" stroke="#000" stroke-width="1.0"/>
        <text x="158" y="30" font-family="{f_mono}" font-size="6.2" font-weight="800">▲ 15MM TRAY</text>
        <text x="158" y="46" font-family="{f_mono}" font-size="6.2" font-weight="800">■ BINDER 02</text>
        <text x="158" y="61" font-family="{f_mono}" font-size="6.2" font-weight="800">■ BINDER 01</text>
      </g>
    </svg>
    """


def build_cross_section_and_tray_svg() -> str:
    """绘制 Page 2：左图 Z 轴双活页本正反错脊剖面图 + 右图 15mm 黑色珍珠棉双槽附件托盘刀模图。"""
    f_mono = "Adwaita Mono, JetBrains Mono, monospace"
    f_sans = "Inter, Adwaita Sans, Sarasa Gothic SC, Noto Sans CJK SC, sans-serif"
    return f"""
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 780 320" style="width:100%;height:auto;display:block;">
      <!-- ================= 左侧：Z 轴横向剖面结构图 (0..415) ================= -->
      <text x="12" y="20" font-family="{f_sans}" font-size="12" font-weight="800">A. 盒内 Z 轴立体分层剖面图（双活页本正反错脊水平叠放）</text>
      <text x="12" y="34" font-family="{f_mono}" font-size="7.5" font-weight="700" fill="#444">CROSS-SECTION // INTERNAL CLEARANCE: 330 (L) × 250 (W) × 76.0 (H) MM</text>

      <!-- 外瓦楞盒壁剖面 (2.2mm 双侧壁 + 顶底盖) -->
      <rect x="24" y="54" width="356" height="224" rx="2" fill="#E6D6BC" stroke="#000" stroke-width="1.8"/>
      <!-- 内部净空 330 × 76mm (横向放大 1.0x, 纵向放大 2.6x 以便清晰阅读每一层) -->
      <rect x="37" y="66" width="330" height="200" fill="#FFFFFF" stroke="#000" stroke-width="1.2"/>

      <!-- 盒盖内壁 A4 牛皮铭牌 -->
      <rect x="53" y="66" width="298" height="5" fill="#C9B290" stroke="#000" stroke-width="0.8"/>
      <text x="202" y="80" font-family="{f_sans}" font-size="7.5" font-weight="700" text-anchor="middle">▲ 上盖内壁贴：A4 浅色牛皮技术铭牌（仅掀盖后私密可见）</text>

      <!-- 第 1 层：230g A4 白卡致持有者签名信 -->
      <rect x="53" y="85" width="298" height="5" fill="#000"/>
      <text x="202" y="99" font-family="{f_sans}" font-size="7.5" font-weight="800" text-anchor="middle">顶层：230g A4 白卡《致持有者签名信》(297×210mm)</text>

      <!-- 第 2 层：15mm 黑色珍珠棉可提拉双槽托盘 -->
      <rect x="39" y="104" width="326" height="39" fill="#222222" stroke="#000" stroke-width="1.2"/>
      <!-- 左槽 PVC + A6-02 -->
      <rect x="72" y="104" width="106" height="29" fill="#FAF8F5" stroke="#000" stroke-width="0.9"/>
      <text x="125" y="117" font-family="{f_sans}" font-size="7.2" font-weight="800" text-anchor="middle">A6-02 顶盖卡 + 13张 PVC 卡</text>
      <text x="125" y="128" font-family="{f_mono}" font-size="6.5" font-weight="700" text-anchor="middle">106×149×11mm (左卡舱)</text>
      <!-- 右槽 A6-01 + 随身卡/书脊贴 -->
      <rect x="208" y="104" width="106" height="29" fill="#FAF8F5" stroke="#000" stroke-width="0.9"/>
      <text x="261" y="117" font-family="{f_sans}" font-size="7.2" font-weight="800" text-anchor="middle">A6-01 锚定立卡 + 书脊贴/笔</text>
      <text x="261" y="128" font-family="{f_mono}" font-size="6.5" font-weight="700" text-anchor="middle">106×149mm (右附件舱)</text>
      <text x="202" y="140" font-family="{f_mono}" font-size="6.5" font-weight="700" fill="#FFFFFF" text-anchor="middle">15.0 MM REMOVABLE BLACK EPE ORGANIZER TRAY (328×248×15MM)</text>

      <!-- 左右底部 10mm 黑色珍珠棉防撞护边条 -->
      <rect x="38" y="145" width="10" height="119" fill="#222222"/>
      <rect x="356" y="145" width="10" height="119" fill="#222222"/>

      <!-- 第 3 层：上册 A4 活页本 (310mm, 书脊 27.5mm 在右侧！) -->
      <polygon points="49,150 355,145 355,202 49,198" fill="#F2EFE9" stroke="#000" stroke-width="1.2"/>
      <rect x="331" y="145" width="24" height="57" fill="#D8D4CC" stroke="#000" stroke-width="1.0"/>
      <circle cx="343" cy="173" r="8" fill="none" stroke="#000" stroke-width="1.5"/>
      <text x="190" y="172" font-family="{f_sans}" font-size="9.0" font-weight="800" text-anchor="middle">第 2 册 A4 活页本（310 × 230 × 27.5 mm）</text>
      <text x="190" y="185" font-family="{f_mono}" font-size="7.0" font-weight="700" text-anchor="middle">SPINE ON RIGHT (环扣脊朝右 · 抵消斜度保持顶面绝对水平) →</text>

      <!-- 第 4 层：下册 A4 活页本 (310mm, 书脊 27.5mm 在左侧！) -->
      <polygon points="49,205 355,209 355,260 49,262" fill="#F2EFE9" stroke="#000" stroke-width="1.2"/>
      <rect x="49" y="205" width="24" height="57" fill="#D8D4CC" stroke="#000" stroke-width="1.0"/>
      <circle cx="61" cy="233" r="8" fill="none" stroke="#000" stroke-width="1.5"/>
      <text x="214" y="232" font-family="{f_sans}" font-size="9.0" font-weight="800" text-anchor="middle">第 1 册 A4 活页本（310 × 230 × 27.5 mm）</text>
      <text x="214" y="245" font-family="{f_mono}" font-size="7.0" font-weight="700" text-anchor="middle">← SPINE ON LEFT (环扣脊朝左 · 底部压贯通提书织带)</text>

      <!-- 底部黑色涤纶提书织带示意 -->
      <path d="M 44,155 L 44,264 L 360,264 L 360,148 L 374,142" fill="none" stroke="#000" stroke-width="2.2" stroke-dasharray="5 2"/>
      <text x="202" y="295" font-family="{f_sans}" font-size="8.0" font-weight="700" text-anchor="middle">底部贯通 25mm 宽黑色提拉织带（一提即可轻松取出底层重本，不伤指尖）</text>

      <!-- ================= 右侧：顶层 15mm 黑色珍珠棉托盘俯视刀模图 (445..770) ================= -->
      <text x="445" y="20" font-family="{f_sans}" font-size="12" font-weight="800">B. 顶层 15mm 黑色珍珠棉附件托盘俯视刀模图</text>
      <text x="445" y="34" font-family="{f_mono}" font-size="7.5" font-weight="700" fill="#444">TOP EPE ORGANIZER TRAY // OUTER: 328 × 248 × 15 MM</text>

      <!-- 托盘外框 328×248mm 按 0.92 缩放 = 301.8 × 228.2 mm -->
      <g transform="translate(454, 54)">
        <rect x="0" y="0" width="302" height="228" rx="3" fill="#222222" stroke="#000" stroke-width="1.5"/>

        <!-- 左卡槽 106×149mm -> 97.5 × 137.1 mm -->
        <rect x="30" y="45" width="98" height="137" fill="#FFFFFF" stroke="#000" stroke-width="1.2"/>
        <!-- 45° 机械倒角梯形指扣槽 -->
        <polygon points="64,182 94,182 88,193 70,193" fill="#FFFFFF"/>
        <text x="79" y="102" font-family="{f_sans}" font-size="8.5" font-weight="800" text-anchor="middle">左舱：图卡主舱</text>
        <text x="79" y="116" font-family="{f_mono}" font-size="7.5" font-weight="800" text-anchor="middle">106 × 149 mm</text>
        <text x="79" y="132" font-family="{f_sans}" font-size="6.8" font-weight="700" fill="#444" text-anchor="middle">直放 A6-02 速查顶盖卡</text>
        <text x="79" y="144" font-family="{f_sans}" font-size="6.8" font-weight="700" fill="#444" text-anchor="middle">+ 13 张 PVC 图卡(100×140)</text>

        <!-- 右卡槽 106×149mm -> 97.5 × 137.1 mm -->
        <rect x="154" y="45" width="98" height="137" fill="#FFFFFF" stroke="#000" stroke-width="1.2"/>
        <polygon points="188,182 218,182 212,193 194,193" fill="#FFFFFF"/>
        <text x="203" y="102" font-family="{f_sans}" font-size="8.5" font-weight="800" text-anchor="middle">右舱：立卡与备件舱</text>
        <text x="203" y="116" font-family="{f_mono}" font-size="7.5" font-weight="800" text-anchor="middle">106 × 149 mm</text>
        <text x="203" y="132" font-family="{f_sans}" font-size="6.8" font-weight="700" fill="#444" text-anchor="middle">放 A6-01 桌面锚定立卡</text>
        <text x="203" y="144" font-family="{f_sans}" font-size="6.8" font-weight="700" fill="#444" text-anchor="middle">+ 可选书脊贴 / 随身急救卡</text>

        <!-- 最右侧油性记号笔槽 16×149mm -> 15 × 137 mm -->
        <rect x="268" y="45" width="15" height="137" rx="2" fill="#FFFFFF" stroke="#000" stroke-width="1.0"/>
        <text x="275.5" y="114" font-family="{f_mono}" font-size="6.5" font-weight="800" text-anchor="middle" transform="rotate(-90 275.5 114)">PEN SLOT 16×149</text>

        <!-- 边框宽度标注 -->
        <text x="151" y="24" font-family="{f_mono}" font-size="7.2" font-weight="700" fill="#FFFFFF" text-anchor="middle">TOP BORDER: 49.5 MM · OUTER: 328 × 248 × 15 MM</text>
        <text x="151" y="216" font-family="{f_mono}" font-size="7.0" font-weight="700" fill="#FFFFFF" text-anchor="middle">45° CHAMFERED THUMB NOTCHES · ZERO-GLUE ONE-PIECE TRAY</text>
      </g>
      <text x="598" y="295" font-family="{f_sans}" font-size="8.0" font-weight="700" text-anchor="middle">挖出的 2 块 106×149mm 实心芯材正好切成 8 根 10×149mm 底层护边条！</text>
    </svg>
    """


SPEC_CSS = """
@page {
  size: A4 landscape;
  margin: 0;
}

* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}

body {
  font-family: "Inter", "Adwaita Sans", "Sarasa Gothic SC", "更纱黑体 SC", "方正黑体_GBK", "Noto Sans CJK SC", sans-serif;
  color: #000000;
  background: #FFFFFF;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}

.mono {
  font-family: "Adwaita Mono", "JetBrains Mono", "Sarasa Mono SC", monospace;
}

.sheet {
  width: 297mm;
  height: 210mm;
  padding: 9mm 11mm 8.5mm 11mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  page-break-after: always;
  overflow: hidden;
}

.sheet:last-child {
  page-break-after: auto;
}

.hdr {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  border-bottom: 0.9mm solid #000000;
  padding-bottom: 2.0mm;
}

.hdr-l {
  display: flex;
  align-items: center;
  gap: 3mm;
}

.prep-blk {
  background: #000000;
  color: #FFFFFF;
  font-size: 12pt;
  font-weight: 800;
  letter-spacing: 0.1em;
  padding: 0.8mm 2.8mm;
}

.hdr-title {
  font-size: 13pt;
  font-weight: 800;
  letter-spacing: 0.03em;
}

.hdr-sub {
  font-size: 7.2pt;
  font-weight: 700;
  color: #4D4D4D;
  letter-spacing: 0.05em;
}

.hdr-r {
  text-align: right;
  font-size: 7.5pt;
  font-weight: 800;
}

.p1-grid {
  display: flex;
  gap: 7mm;
  flex: 1;
  align-items: center;
  margin: 3mm 0;
}

.p1-iso {
  width: 56%;
  border: 0.35mm solid #000000;
  padding: 3mm;
  background: #FAF9F6;
}

.p1-specs {
  width: 44%;
  display: flex;
  flex-direction: column;
  gap: 2.8mm;
}

.box-card {
  border: 0.4mm solid #000000;
  padding: 2.4mm 3.2mm;
}

.box-card-head {
  font-size: 8.4pt;
  font-weight: 800;
  border-bottom: 0.35mm solid #000000;
  padding-bottom: 0.8mm;
  margin-bottom: 1.4mm;
  display: flex;
  justify-content: space-between;
}

.kv-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 7.5pt;
}

.kv-table td {
  padding: 0.7mm 0;
  border-bottom: 0.18mm solid #E0E0E0;
}

.kv-table tr:last-child td {
  border-bottom: none;
}

.kv-k {
  font-weight: 700;
  color: #333333;
  width: 38%;
}

.kv-v {
  font-weight: 800;
}

.privacy-callout {
  background: #F2F2F2;
  border-left: 1.2mm solid #000000;
  padding: 2.0mm 2.8mm;
  font-size: 7.4pt;
  line-height: 1.45;
}

.p2-notes {
  display: flex;
  justify-content: space-between;
  gap: 5mm;
}

.p2-note-col {
  flex: 1;
  border: 0.35mm solid #000000;
  padding: 2.0mm 2.8mm;
  font-size: 7.3pt;
  line-height: 1.42;
}

.p3-body {
  display: flex;
  gap: 6mm;
  flex: 1;
  align-items: stretch;
  margin: 2.5mm 0;
}

.p3-dieline-preview {
  width: 55%;
  border: 0.4mm solid #000000;
  padding: 2mm;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #FAF8F4;
}

.p3-dieline-preview svg {
  width: 130mm;
  height: 158mm;
  display: block;
}

.p3-quote-col {
  width: 45%;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.ftr {
  border-top: 0.5mm solid #000000;
  padding-top: 1.5mm;
  display: flex;
  justify-content: space-between;
  font-size: 6.8pt;
  font-weight: 700;
  color: #333333;
}
"""


def build_spec_sheet_pdf(dieline_svg_preview: str, out_pdf: Path) -> None:
    iso_svg = build_isometric_box_svg()
    sec_svg = build_cross_section_and_tray_svg()
    # 让缩略刀模自适应容器
    scaled_dieline = dieline_svg_preview.replace('width="740.0mm" height="900.0mm"', '')

    html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <style>{SPEC_CSS}</style>
</head>
<body>
  <!-- PAGE 1: 3D 轴测外观与脱敏工业视觉总览 -->
  <div class="sheet">
    <div class="hdr">
      <div class="hdr-l">
        <span class="prep-blk mono">PREP</span>
        <div>
          <div class="hdr-title">双活页本专用重型飞机盒 · 外观与结构设计总图</div>
          <div class="hdr-sub mono">DUAL-BINDER ARCHIVE CONTAINER (FEFCO 0427) // EXTERIOR &amp; PRIVACY SPECIFICATION</div>
        </div>
      </div>
      <div class="hdr-r mono">
        <div>BOX.ID: PREP-0427-DUAL-R1</div>
        <div>SHEET 01 / 03</div>
      </div>
    </div>

    <div class="p1-grid">
      <div class="p1-iso">
        {iso_svg}
      </div>
      <div class="p1-specs">
        <div class="box-card">
          <div class="box-card-head">
            <span>01 / 核心物理尺寸链</span>
            <span class="mono">DIMENSIONS</span>
          </div>
          <table class="kv-table">
            <tr><td class="kv-k">适配主内容物</td><td class="kv-v">2 × A4 30孔活页本 (310×230×27.5mm)</td></tr>
            <tr><td class="kv-k">适配顶层附件</td><td class="kv-v">15mm 珍珠棉双槽托盘 + 13张PVC卡 + A6双卡 + A4信</td></tr>
            <tr><td class="kv-k">盒内净空间（内径）</td><td class="kv-v mono">330.0 × 250.0 × 76.0 mm</td></tr>
            <tr><td class="kv-k">成型外尺寸（外径）</td><td class="kv-v mono">344.0 × 258.0 × 82.5 mm</td></tr>
            <tr><td class="kv-k">展开刀模毛坯尺寸</td><td class="kv-v mono">670.8 × 815.2 mm</td></tr>
            <tr><td class="kv-k">推荐瓦楞材质</td><td class="kv-v">三层特硬 E/B 瓦 (200g美卡面 / 厚 2.2mm)</td></tr>
          </table>
        </div>

        <div class="privacy-callout">
          <strong>02 / 居家与桌面“克制脱敏工业风”原则：</strong><br/>
          全盒外表面（顶面、书脊、四壁、底面）<strong>100% 剔除“多意识体 / 危机 / 心理 / 急救”等敏感字样</strong>，对外仅呈现 <span class="mono"><strong>PREP // REFERENCE ARCHIVE</strong></span>（模块化双卷技术资料归档箱）、毫米标尺与中性容量参数；无论竖插在书架还是平放于宿舍/家庭书桌均安全自然。完整协议名称仅在翻开盒盖后的内壁铭牌可见。
        </div>

        <div class="box-card">
          <div class="box-card-head">
            <span>03 / 六面功能分区亮点</span>
            <span class="mono">6-FACE SYSTEM</span>
          </div>
          <div style="font-size:7.3pt;line-height:1.48;">
            • <strong>书架脊面（后立面）：</strong>印有精装档案盒式横向书脊标与 <span class="mono">NO.[  ]</span> 编号框。<br/>
            • <strong>前开启立面：</strong>预留 <span class="mono">91mm</span> 封箱签准星框，贴签防拆、揭签后底纹依然完整。<br/>
            • <strong>左右双侧壁：</strong>印有盒内三层 Z 轴真实层高标尺（<span class="mono">27.5 + 27.5 + 15.0 mm</span>）。
          </div>
        </div>
      </div>
    </div>

    <div class="ftr mono">
      <span>PREP OPEN PACKAGING SPECIFICATION · CC BY-NC-SA 4.0</span>
      <span>KEEP CALM · STAY ANCHORED · STAY SAFE</span>
    </div>
  </div>

  <!-- PAGE 2: Z 轴错脊叠放剖面与 15mm 黑色珍珠棉顶托盘刀模 -->
  <div class="sheet">
    <div class="hdr">
      <div class="hdr-l">
        <span class="prep-blk mono">PREP</span>
        <div>
          <div class="hdr-title">内部三层分舱剖面与 15mm 珍珠棉顶托盘工程图</div>
          <div class="hdr-sub mono">INTERNAL Z-STACK ARCHITECTURE &amp; REMOVABLE 15MM BLACK EPE TRAY BLUEPRINT</div>
        </div>
      </div>
      <div class="hdr-r mono">
        <div>BOX.ID: PREP-0427-DUAL-R1</div>
        <div>SHEET 02 / 03</div>
      </div>
    </div>

    <div style="margin:2mm 0;">
      {sec_svg}
    </div>

    <div class="p2-notes">
      <div class="p2-note-col">
        <strong>① 双本正反错脊水平叠放（解决活页夹斜坡痛点）：</strong><br/>
        A4 活页夹环扣脊厚 <span class="mono">27.5mm</span>、前口较薄；同向叠放会导致单侧高耸倾斜。采用<strong>下本环扣朝左、上本旋转 180° 环扣朝右</strong>对扣叠放，总高恒定 <span class="mono">55.0mm</span> 且顶面绝对水平，完美承托上方珍珠棉托盘。
      </div>
      <div class="p2-note-col">
        <strong>② 贯通式提书织带（重本无损快取）：</strong><br/>
        四周仅留 <span class="mono">10mm</span> 防晃间隙，为方便取出底层重本，盒底铺设一条 <span class="mono">25×620mm</span> 黑色涤纶罗纹织带（一端压于底板下，另一端留 <span class="mono">35mm</span> 提手于右侧），向上轻提即可托起双本。
      </div>
      <div class="p2-note-col">
        <strong>③ 顶层一体式黑色珍珠棉托盘（芯材 100% 复用）：</strong><br/>
        整块 <span class="mono">328×248×15mm</span> 黑色珍珠棉开设左右双 <span class="mono">106×149mm</span> 舱 + 右侧 <span class="mono">16×149mm</span> 记号笔槽；挖出的两块芯材切条后恰好作为底层四边 <span class="mono">10×15mm</span> 防撞护轨，零废料。
      </div>
    </div>

    <div class="ftr mono">
      <span>Z-AXIS BUDGET: 2.0(RIBBON) + 27.5(VOL.1) + 1.0(PAD) + 27.5(VOL.2) + 15.0(TRAY) + 3.0(LETTER &amp; CLEARANCE) = 76.0 MM</span>
      <span>SHEET 02 / 03</span>
    </div>
  </div>

  <!-- PAGE 3: FEFCO 0427 展开刀模总图与工厂定制报价参数单 -->
  <div class="sheet">
    <div class="hdr">
      <div class="hdr-l">
        <span class="prep-blk mono">PREP</span>
        <div>
          <div class="hdr-title">FEFCO 0427 展开刀模总图与工厂定制参数单</div>
          <div class="hdr-sub mono">1:1 FACTORY DIE-LINE PREVIEW &amp; MANUFACTURING PROCUREMENT CHECKLIST</div>
        </div>
      </div>
      <div class="hdr-r mono">
        <div>1:1 FILE: prep_dual_binder_box_dieline_1to1.pdf</div>
        <div>SHEET 03 / 03</div>
      </div>
    </div>

    <div class="p3-body">
      <div class="p3-dieline-preview">
        {scaled_dieline}
      </div>

      <div class="p3-quote-col">
        <div class="box-card">
          <div class="box-card-head">
            <span>01 / 发给包装厂/1688客服的标准询价参数</span>
            <span class="mono">RFQ SPEC</span>
          </div>
          <table class="kv-table">
            <tr><td class="kv-k">盒型结构</td><td class="kv-v">FEFCO 0427 带防尘翼双插扣重型飞机盒</td></tr>
            <tr><td class="kv-k">内径净尺寸</td><td class="kv-v mono">长 330 × 宽 250 × 高 76 mm</td></tr>
            <tr><td class="kv-k">展开最大外廓</td><td class="kv-v mono">670.8 × 815.2 mm (建议上机纸幅 700×840mm)</td></tr>
            <tr><td class="kv-k">纸板配材要求</td><td class="kv-v">三层特硬加厚 E 瓦 或 细密 B 瓦 (纸厚 2.0~2.2mm)<br/>面纸 175–200g 浅棕美卡牛皮 + 140g 高强芯 + 160g 里纸</td></tr>
            <tr><td class="kv-k">印刷工艺</td><td class="kv-v">外表面【单色纯黑 K100】丝网印刷（20–100个小批免柔印高额版费，线条锐利）或高清柔印（200个以上）</td></tr>
            <tr><td class="kv-k">模切公差</td><td class="kv-v">激光刀模冲压，压痕线深透不爆线，锁扣槽宽 3.2mm</td></tr>
          </table>
        </div>

        <div class="box-card">
          <div class="box-card-head">
            <span>02 / 印前 1:1 矢量文件图层说明</span>
            <span class="mono">LAYERS</span>
          </div>
          <div style="font-size:7.3pt;line-height:1.52;">
            同目录已生成 <strong>1:1 原大物理尺寸（740×900mm 画布）</strong> 印前矢量文件：<br/>
            • <span class="mono">dist/prep_dual_binder_box_dieline_1to1.pdf</span> &amp; <span class="mono">.svg</span><br/>
            • <span style="color:#E60012;font-weight:800;">■ LAYER_CUT (#E60012 红实线)：</span>模切裁切刀线<br/>
            • <span style="color:#009944;font-weight:800;">■ LAYER_CREASE (#009944 绿虚线)：</span>模切压痕折线（侧双折顶桥已预留 5.0mm 双线折弯补偿）<br/>
            • <strong>■ LAYER_PRINT_K100 (#000000 纯黑)：</strong>外表面单黑印刷版（已按折盒后各面真实朝向完成 180°/±90° 预旋转）<br/>
            • <span style="color:#0055B8;font-weight:800;">■ LAYER_DIMENSIONS (#0055B8 蓝线)：</span>尺寸校核层（制版时关闭）
          </div>
        </div>
      </div>
    </div>

    <div class="ftr mono">
      <span>NOTE: REQUEST 1 WHITE/KRAFT SAMPLE FROM FACTORY TO VERIFY 2.2MM BOARD FOLD FIT BEFORE MASS RUN</span>
      <span>SHEET 03 / 03</span>
    </div>
  </div>
</body>
</html>
"""
    doc = HTML(string=html_doc).render()
    if len(doc.pages) != 3:
        raise RuntimeError(f"Expected 3 pages for spec sheet, got {len(doc.pages)}")
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    doc.write_pdf(str(out_pdf))
    print(f"Generated {out_pdf} (3 A4 landscape pages)")


def build_1to1_dieline_pdf(svg_content: str, out_pdf: Path, canvas_w: float = 740.0, canvas_h: float = 900.0) -> None:
    html_1to1 = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  @page {{ size: {canvas_w}mm {canvas_h}mm; margin: 0; }}
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ width: {canvas_w}mm; height: {canvas_h}mm; overflow: hidden; }}
  svg {{ display: block; width: {canvas_w}mm; height: {canvas_h}mm; }}
</style>
</head>
<body>
{svg_content}
</body>
</html>
"""
    doc = HTML(string=html_1to1).render()
    if len(doc.pages) != 1:
        raise RuntimeError(f"Expected 1 page for 1:1 dieline, got {len(doc.pages)}")
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    doc.write_pdf(str(out_pdf))
    print(f"Generated {out_pdf} (1:1 scale {canvas_w}×{canvas_h}mm)")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="生成 PREP 双 A4 活页本专用飞机盒（FEFCO 0427）1:1 印前刀模 SVG/PDF 与 3D 工程设计图册"
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("dist/04_历史与备选包装方案/C_双本盒_非标定制开模备选_33x25x7.6cm"),
        help="输出目录",
    )
    parser.add_argument(
        "--no-dims",
        action="store_true",
        help="在 1:1 刀模文件中隐藏蓝色尺寸标注层（纯净制版模式）",
    )
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    svg_1to1 = build_dieline_svg(canvas_w=740.0, canvas_h=900.0, show_dims=not args.no_dims, paper_bg="#FFFFFF")
    svg_preview = build_dieline_svg(canvas_w=740.0, canvas_h=900.0, show_dims=True, paper_bg="#FAF8F4")

    svg_path = args.out_dir / "prep_dual_binder_box_dieline_1to1.svg"
    pdf_1to1_path = args.out_dir / "prep_dual_binder_box_dieline_1to1.pdf"
    spec_pdf_path = args.out_dir / "prep_dual_binder_box_spec_sheet.pdf"

    svg_path.write_text(svg_1to1, encoding="utf-8")
    print(f"Generated {svg_path} (1:1 layered vector SVG)")

    build_1to1_dieline_pdf(svg_1to1, pdf_1to1_path, canvas_w=740.0, canvas_h=900.0)
    build_spec_sheet_pdf(svg_preview, spec_pdf_path)


if __name__ == "__main__":
    main()
