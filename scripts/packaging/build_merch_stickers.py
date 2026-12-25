#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "weasyprint>=62.0",
#   "segno>=1.6.1",
# ]
# ///
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。

"""
PREP (Plural Response & Emergency Protocol)
【独立整页特典】A4 周边 / Logo / 日常现实锚定贴纸包生成器（`prep_merch_stickers_a4.pdf`）
- 页面：A4 竖版（210 × 297 mm），无需预先裁剪半页，整张 A4 可直接平铺放入 330×250mm 档案箱内随盒附赠
- 介质双兼容：纯单黑 K100 矢量 + 透明底色（反白文字通过留空露底纸实现），同一份 PDF 同时适配：
  1) 哑光白防水激光合成纸 / PET 不干胶（推荐用于贴笔记本电脑、水杯、手机壳、充电宝，高对比度且防水耐刮）
  2) 浅色牛皮纸不干胶（复古工业军品风，与原色瓦楞档案箱同色系）
- 整页共 5 排 17 枚独立裁切贴纸（全部采用无敏感医学词的瑞士国际网格 × 航空 QRH 低敏工业视觉）：
  - 第 1 排（旗舰大贴 × 3，高 52mm）：76mm 主徽标铭牌 + 64mm 5-4-3-2-1 现实着陆罗盘 + 46mm 三环共轨第一批纪念章
  - 第 2 排（日常状态与收纳贴 × 3，高 48mm）：58mm 低电量免打扰护盾贴 + 80mm 随身安心物资包/药盒贴 + 48mm [PR/EP] 2×2 棋盘几何大 Logo 章
  - 第 3 排（极客与锚定功能贴 × 3，高 48mm）：64mm 4-1-6 呼吸生理刹车波形贴 + 62mm OFFLINE 离线无弹窗兜底徽章 + 60mm QRH 个人物品校准铭牌贴
  - 第 4 排（窄条战术封条贴 × 4，2×2 排列，单枚 95×19.5mm）：T+15M 延迟法则条 / KEEP CALM 标语条 / 开源仓库条码条 / 全黑反白设备铭牌条
  - 第 5 排（迷你方章贴 × 4，高 32mm，单枚 45.5×32mm）：全黑反白 PREP 微章 / 感官急救盒微贴 / 做完一步再看下一步 / 矢量二维码速查微贴
"""

import argparse
import io
import math
import sys
from html import escape
from pathlib import Path

import segno
from weasyprint import HTML

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "legacy_boxes"))
from build_std36x26x8_full_print import (
    COL_INK,
    svg_code39,
    svg_hazard_stripes,
    svg_target_emblem,
)


DEFAULT_URL = "https://openlist.odyy345.com/PREP"


def make_qr_svg(url: str, size_mm: float = 19.5) -> str:
    """生成纯黑透明底内联矢量 SVG 二维码（注入 viewBox 使其 100% 填满物理毫米外框）。"""
    import re
    qr = segno.make(url, error="m")
    w_mod, h_mod = qr.symbol_size(border=0)
    buf = io.BytesIO()
    qr.save(buf, kind="svg", xmldecl=False, border=0, dark="#000000", light=None, nl=False)
    raw = buf.getvalue().decode("utf-8")
    raw = re.sub(r'\s(?:width|height|viewBox)="[^"]*"', "", raw)
    return raw.replace(
        "<svg",
        f'<svg width="{size_mm:.2f}mm" height="{size_mm:.2f}mm" viewBox="0 0 {w_mod} {h_mod}" style="display:block;"',
        1,
    )


def make_hazard_ruler_svg(width_mm: float = 70.0, hazard_h: float = 2.0, with_ruler: bool = True) -> str:
    hz = svg_hazard_stripes(0.0, 0.0, width_mm, hazard_h, stripe_w=1.35, period=3.5)
    border = f'<rect x="0" y="0" width="{width_mm:.2f}" height="{hazard_h:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.3"/>'
    if not with_ruler:
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_mm:.2f}mm" height="{hazard_h:.2f}mm" '
            f'viewBox="0 0 {width_mm:.2f} {hazard_h:.2f}">{hz}{border}</svg>'
        )
    ry = hazard_h + 0.9
    total_h = ry + 1.8
    ticks = [f'<line x1="0" y1="{ry:.2f}" x2="{width_mm:.2f}" y2="{ry:.2f}" stroke="{COL_INK}" stroke-width="0.32"/>']
    steps = int(width_mm // 5)
    for i in range(steps + 1):
        tx = i * 5.0
        if tx > width_mm + 0.01:
            break
        th = 1.5 if (i % 5 == 0) else 0.8
        ticks.append(f'<line x1="{tx:.2f}" y1="{ry:.2f}" x2="{tx:.2f}" y2="{ry + th:.2f}" stroke="{COL_INK}" stroke-width="0.28"/>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_mm:.2f}mm" height="{total_h:.2f}mm" '
        f'viewBox="0 0 {width_mm:.2f} {total_h:.2f}">{hz}{border}{"".join(ticks)}</svg>'
    )


def make_target_svg(size_mm: float = 11.0, invert: bool = False) -> str:
    c = size_mm / 2.0
    if not invert:
        emblem = svg_target_emblem(c, c, r=size_mm * 0.42, sw=0.45)
    else:
        r1 = size_mm * 0.42
        r2 = size_mm * 0.24
        r3 = size_mm * 0.08
        ext = size_mm * 0.48
        emblem = (
            f'<circle cx="{c:.2f}" cy="{c:.2f}" r="{r1:.2f}" fill="none" stroke="#FFFFFF" stroke-width="0.48"/>'
            f'<circle cx="{c:.2f}" cy="{c:.2f}" r="{r2:.2f}" fill="none" stroke="#FFFFFF" stroke-width="0.38"/>'
            f'<circle cx="{c:.2f}" cy="{c:.2f}" r="{r3:.2f}" fill="#FFFFFF"/>'
            f'<line x1="{c - ext:.2f}" y1="{c:.2f}" x2="{c - r2 * 0.55:.2f}" y2="{c:.2f}" stroke="#FFFFFF" stroke-width="0.42"/>'
            f'<line x1="{c + r2 * 0.55:.2f}" y1="{c:.2f}" x2="{c + ext:.2f}" y2="{c:.2f}" stroke="#FFFFFF" stroke-width="0.42"/>'
            f'<line x1="{c:.2f}" y1="{c - ext:.2f}" x2="{c:.2f}" y2="{c - r2 * 0.55:.2f}" stroke="#FFFFFF" stroke-width="0.42"/>'
            f'<line x1="{c:.2f}" y1="{c + r2 * 0.55:.2f}" x2="{c:.2f}" y2="{c + ext:.2f}" stroke="#FFFFFF" stroke-width="0.42"/>'
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size_mm:.2f}mm" height="{size_mm:.2f}mm" '
        f'viewBox="0 0 {size_mm:.2f} {size_mm:.2f}">{emblem}</svg>'
    )


def make_barcode_svg(data: str, width_mm: float = 36.0, height_mm: float = 5.0) -> str:
    bc = svg_code39(0.0, 0.0, width_mm, height_mm, data)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_mm:.2f}mm" height="{height_mm:.2f}mm" '
        f'viewBox="0 0 {width_mm:.2f} {height_mm:.2f}">{bc}</svg>'
    )


def make_vbar_svg(width_mm: float = 2.6, height_mm: float = 15.6) -> str:
    hz = svg_hazard_stripes(0.0, 0.0, width_mm, height_mm, stripe_w=1.05, period=2.7)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_mm:.2f}mm" height="{height_mm:.2f}mm" '
        f'viewBox="0 0 {width_mm:.2f} {height_mm:.2f}">'
        f'{hz}<rect x="0" y="0" width="{width_mm:.2f}" height="{height_mm:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.28"/>'
        f'</svg>'
    )


def make_plural_orbit_svg(size_mm: float = 20.0) -> str:
    """三环共轨几何矢量图腾（象征多意识体协同共处与稳定锚定，纯几何无敏感词）。"""
    c = size_mm / 2.0
    rx = size_mm * 0.43
    ry = size_mm * 0.19
    parts = [
        f'<circle cx="{c:.2f}" cy="{c:.2f}" r="{size_mm * 0.46:.2f}" fill="none" stroke="#000000" stroke-width="0.34" stroke-dasharray="1.2 0.85"/>'
    ]
    for deg in (0, 60, 120):
        parts.append(
            f'<ellipse cx="{c:.2f}" cy="{c:.2f}" rx="{rx:.2f}" ry="{ry:.2f}" '
            f'transform="rotate({deg} {c:.2f} {c:.2f})" fill="none" stroke="#000000" stroke-width="0.52"/>'
        )
        rad = math.radians(deg)
        px = c + rx * math.cos(rad)
        py = c + rx * math.sin(rad)
        parts.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="0.95" fill="#000000"/>')
    parts.append(f'<circle cx="{c:.2f}" cy="{c:.2f}" r="1.45" fill="#000000"/>')
    parts.append(f'<circle cx="{c:.2f}" cy="{c:.2f}" r="0.6" fill="#FFFFFF"/>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size_mm:.2f}mm" height="{size_mm:.2f}mm" '
        f'viewBox="0 0 {size_mm:.2f} {size_mm:.2f}">{"".join(parts)}</svg>'
    )


def make_compass_horizon_svg(size_mm: float = 16.5) -> str:
    """航空姿态仪 / 现实着陆水平线罗盘图标。"""
    c = size_mm / 2.0
    r = size_mm * 0.44
    parts = [
        f'<circle cx="{c:.2f}" cy="{c:.2f}" r="{r:.2f}" fill="none" stroke="#000000" stroke-width="0.52"/>',
        f'<circle cx="{c:.2f}" cy="{c:.2f}" r="{r * 0.68:.2f}" fill="none" stroke="#000000" stroke-width="0.32" stroke-dasharray="1.0 0.75"/>',
        f'<line x1="{c - r * 0.85:.2f}" y1="{c:.2f}" x2="{c - r * 0.28:.2f}" y2="{c:.2f}" stroke="#000000" stroke-width="0.7"/>',
        f'<line x1="{c + r * 0.28:.2f}" y1="{c:.2f}" x2="{c + r * 0.85:.2f}" y2="{c:.2f}" stroke="#000000" stroke-width="0.7"/>',
        f'<polygon points="{c:.2f},{c - r + 0.3:.2f} {c - 1.1:.2f},{c - r + 2.2:.2f} {c + 1.1:.2f},{c - r + 2.2:.2f}" fill="#000000"/>',
        f'<polygon points="{c:.2f},{c - 1.0:.2f} {c - 1.35:.2f},{c + 1.2:.2f} {c + 1.35:.2f},{c + 1.2:.2f}" fill="#000000"/>',
    ]
    for deg in range(0, 360, 30):
        rad = math.radians(deg)
        r_in = r * (0.81 if deg % 90 == 0 else 0.89)
        x1, y1 = c + r_in * math.cos(rad), c + r_in * math.sin(rad)
        x2, y2 = c + r * math.cos(rad), c + r * math.sin(rad)
        parts.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="#000000" stroke-width="0.38"/>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size_mm:.2f}mm" height="{size_mm:.2f}mm" '
        f'viewBox="0 0 {size_mm:.2f} {size_mm:.2f}">{"".join(parts)}</svg>'
    )


def make_battery_standby_svg(width_mm: float = 52.8, height_mm: float = 8.2) -> str:
    """工业风低电量格栅指示器（1格实心 + 1格斜纹缓冲 + 3格空心 + 电极帽）。"""
    bw = width_mm - 2.6
    bh = height_mm - 0.8
    x0, y0 = 0.4, 0.4
    parts = [
        f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{bw:.2f}" height="{bh:.2f}" fill="none" stroke="#000000" stroke-width="0.58"/>',
        f'<rect x="{x0 + bw:.2f}" y="{y0 + bh * 0.26:.2f}" width="1.8" height="{bh * 0.48:.2f}" fill="#000000"/>',
    ]
    gap = 1.05
    pad = 1.15
    seg_w = (bw - 2 * pad - 4 * gap) / 5.0
    seg_h = bh - 2 * pad
    for i in range(5):
        sx = x0 + pad + i * (seg_w + gap)
        sy = y0 + pad
        if i == 0:
            parts.append(f'<rect x="{sx:.2f}" y="{sy:.2f}" width="{seg_w:.2f}" height="{seg_h:.2f}" fill="#000000"/>')
        elif i == 1:
            parts.append(svg_hazard_stripes(sx, sy, seg_w, seg_h, stripe_w=0.95, period=2.3))
            parts.append(f'<rect x="{sx:.2f}" y="{sy:.2f}" width="{seg_w:.2f}" height="{seg_h:.2f}" fill="none" stroke="#000000" stroke-width="0.34"/>')
        else:
            parts.append(f'<rect x="{sx:.2f}" y="{sy:.2f}" width="{seg_w:.2f}" height="{seg_h:.2f}" fill="none" stroke="#000000" stroke-width="0.34" stroke-dasharray="1.0 0.7"/>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_mm:.2f}mm" height="{height_mm:.2f}mm" '
        f'viewBox="0 0 {width_mm:.2f} {height_mm:.2f}">{"".join(parts)}</svg>'
    )


def make_breath_wave_svg(width_mm: float = 58.6, height_mm: float = 13.8) -> str:
    """4-1-6 呼吸生理刹车曲线矢量图（4秒上升吸气 -> 1秒平顶屏息 -> 6秒缓慢呼气下降）。"""
    # 比例：总 11 秒；左留 2mm，右留 2mm -> 54.6mm / 11s ≈ 4.96mm/s
    x_start = 2.2
    x_inhale_end = x_start + 4.0 * 4.95   # 22.0
    x_hold_end = x_inhale_end + 1.0 * 4.95  # 26.95
    x_exhale_end = x_hold_end + 6.0 * 4.95  # 56.65
    y_bot = 10.2
    y_top = 2.4

    parts = [
        # 背景基准网格线
        f'<line x1="1.0" y1="{y_bot:.2f}" x2="{width_mm - 1.0:.2f}" y2="{y_bot:.2f}" stroke="#000000" stroke-width="0.35"/>',
        f'<line x1="1.0" y1="{y_top:.2f}" x2="{width_mm - 1.0:.2f}" y2="{y_top:.2f}" stroke="#000000" stroke-width="0.25" stroke-dasharray="1.0 0.8"/>',
        f'<line x1="{x_inhale_end:.2f}" y1="{y_top:.2f}" x2="{x_inhale_end:.2f}" y2="{y_bot:.2f}" stroke="#000000" stroke-width="0.28" stroke-dasharray="0.9 0.7"/>',
        f'<line x1="{x_hold_end:.2f}" y1="{y_top:.2f}" x2="{x_hold_end:.2f}" y2="{y_bot:.2f}" stroke="#000000" stroke-width="0.28" stroke-dasharray="0.9 0.7"/>',
        # 主呼吸轨迹粗曲线
        f'<path d="M {x_start:.2f},{y_bot:.2f} L {x_inhale_end:.2f},{y_top:.2f} L {x_hold_end:.2f},{y_top:.2f} '
        f'C {x_hold_end + 9.0:.2f},{y_top:.2f} {x_exhale_end - 9.0:.2f},{y_bot:.2f} {x_exhale_end:.2f},{y_bot:.2f}" '
        f'fill="none" stroke="#000000" stroke-width="0.85"/>',
        # 四个关键节拍实心锚点
        f'<circle cx="{x_start:.2f}" cy="{y_bot:.2f}" r="0.9" fill="#000000"/>',
        f'<circle cx="{x_inhale_end:.2f}" cy="{y_top:.2f}" r="0.9" fill="#000000"/>',
        f'<circle cx="{x_hold_end:.2f}" cy="{y_top:.2f}" r="0.9" fill="#000000"/>',
        f'<circle cx="{x_exhale_end:.2f}" cy="{y_bot:.2f}" r="0.9" fill="#000000"/>',
        # 分段秒数微标
        f'<text x="{(x_start + x_inhale_end) / 2:.2f}" y="13.1" font-family="JetBrainsMono Nerd Font, JetBrains Mono, monospace" font-size="2.35" font-weight="800" text-anchor="middle">IN 4S</text>',
        f'<text x="{(x_inhale_end + x_hold_end) / 2:.2f}" y="13.1" font-family="JetBrainsMono Nerd Font, JetBrains Mono, monospace" font-size="2.2" font-weight="800" text-anchor="middle">1S</text>',
        f'<text x="{(x_hold_end + x_exhale_end) / 2:.2f}" y="13.1" font-family="JetBrainsMono Nerd Font, JetBrains Mono, monospace" font-size="2.35" font-weight="800" text-anchor="middle">OUT 6S (SLOW)</text>',
    ]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_mm:.2f}mm" height="{height_mm:.2f}mm" '
        f'viewBox="0 0 {width_mm:.2f} {height_mm:.2f}">{"".join(parts)}</svg>'
    )


def make_offline_shield_svg(size_mm: float = 14.5) -> str:
    """离线硬拷贝护盾 + 断网斜杠信号波矢量图标。"""
    c = size_mm / 2.0
    parts = [
        # 六角工业护盾框
        f'<polygon points="{c:.2f},0.8 {size_mm - 1.1:.2f},3.5 {size_mm - 1.1:.2f},9.4 {c:.2f},{size_mm - 0.8:.2f} 1.1,9.4 1.1,3.5" '
        f'fill="none" stroke="#000000" stroke-width="0.62"/>',
        # 书页/卡片叠层图标
        f'<rect x="{c - 2.9:.2f}" y="4.2" width="5.8" height="6.2" fill="none" stroke="#000000" stroke-width="0.52"/>',
        f'<line x1="{c - 1.8:.2f}" y1="6.0" x2="{c + 1.8:.2f}" y2="6.0" stroke="#000000" stroke-width="0.45"/>',
        f'<line x1="{c - 1.8:.2f}" y1="7.5" x2="{c + 1.8:.2f}" y2="7.5" stroke="#000000" stroke-width="0.45"/>',
        f'<line x1="{c - 1.8:.2f}" y1="9.0" x2="{c + 0.8:.2f}" y2="9.0" stroke="#000000" stroke-width="0.45"/>',
    ]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size_mm:.2f}mm" height="{size_mm:.2f}mm" '
        f'viewBox="0 0 {size_mm:.2f} {size_mm:.2f}">{"".join(parts)}</svg>'
    )


CSS = """
@page {
  size: A4 portrait;
  margin: 0;
}

* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}

body {
  font-family: "Sarasa Gothic SC", "更纱黑体 SC", "Sarasa UI SC", "Source Han Sans SC", "思源黑体", "Noto Sans CJK SC", "方正黑体_GBK", sans-serif;
  color: #000000;
  background: transparent;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}

.mono {
  font-family: "JetBrainsMono Nerd Font", "JetBrains Mono", "Sarasa Mono SC", "Sarasa Gothic SC", "Source Han Sans SC", "Noto Sans CJK SC", sans-serif;
}

.page {
  width: 210mm;
  height: 297mm;
  padding: 6.5mm 8mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  page-break-after: always;
}

.page:last-child {
  page-break-after: auto;
}

/* ==================== 顶部整页收藏铭牌眉栏 (194 × 15.5 mm) ==================== */
.sheet-masthead {
  width: 194mm;
  height: 15.5mm;
  border-top: 0.75mm solid #000000;
  border-bottom: 0.5mm solid #000000;
  padding: 1.2mm 0;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.sm-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.sm-brand {
  display: flex;
  align-items: center;
  gap: 2.0mm;
  white-space: nowrap;
}

.sm-pill {
  background: #000000;
  color: #FFFFFF;
  font-size: 8.2pt;
  font-weight: 900;
  letter-spacing: 0.12em;
  padding: 0.38mm 2.0mm;
  line-height: 1.05;
}

.sm-title-cn {
  font-size: 8.0pt;
  font-weight: 900;
  letter-spacing: 0.02em;
  white-space: nowrap;
}

.sm-title-en {
  font-size: 5.9pt;
  font-weight: 800;
  letter-spacing: 0.04em;
  white-space: nowrap;
}

.sm-quota {
  border: 0.48mm solid #000000;
  padding: 0.32mm 1.8mm;
  font-size: 7.0pt;
  font-weight: 900;
  letter-spacing: 0.05em;
  white-space: nowrap;
}

.sm-sub {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 5.9pt;
  font-weight: 800;
}

/* ==================== 通用独立裁切外框 + 四角 L 型准星 ==================== */
.sticker {
  border: 0.25mm dashed #444444;
  position: relative;
  overflow: hidden;
}

.crop {
  position: absolute;
  width: 2.2mm;
  height: 2.2mm;
  border-color: #000000;
  border-style: solid;
  z-index: 5;
}
.crop.tl { top: 0; left: 0; border-width: 0.46mm 0 0 0.46mm; }
.crop.tr { top: 0; right: 0; border-width: 0.46mm 0.46mm 0 0; }
.crop.bl { bottom: 0; left: 0; border-width: 0 0 0.46mm 0.46mm; }
.crop.br { bottom: 0; right: 0; border-width: 0 0.46mm 0.46mm 0; }

.chk-inline {
  display: inline-block;
  width: 2.6mm;
  height: 2.6mm;
  border: 0.42mm solid #000000;
  vertical-align: -0.38mm;
  margin-right: 1.0mm;
}

.svg-line {
  width: 100%;
  line-height: 0;
}
.svg-line svg {
  display: block;
  width: 100%;
  height: auto;
}

/* ==================== 五排瑞士网格行容器 ==================== */
.row-1 { width: 194mm; height: 52.0mm; display: flex; justify-content: space-between; }
.row-2 { width: 194mm; height: 48.0mm; display: flex; justify-content: space-between; }
.row-3 { width: 194mm; height: 48.0mm; display: flex; justify-content: space-between; }
.row-4 { width: 194mm; height: 42.6mm; display: flex; flex-direction: column; justify-content: space-between; }
.strip-pair { width: 194mm; height: 19.5mm; display: flex; justify-content: space-between; }
.row-5 { width: 194mm; height: 32.0mm; display: flex; justify-content: space-between; }

/* ==================== ROW 1 (52.0 mm): 76 + 64 + 46 mm ==================== */
.d01 {
  width: 76mm; height: 52.0mm;
  padding: 2.2mm 2.6mm;
  display: flex; flex-direction: column; justify-content: space-between;
}
.d01-hero {
  background: #000000; color: #FFFFFF;
  padding: 2.2mm 2.8mm;
  display: flex; justify-content: space-between; align-items: center;
}
.d01-logo { font-size: 24.0pt; font-weight: 900; letter-spacing: 0.12em; line-height: 0.95; }
.d01-pill {
  display: inline-block; border: 0.35mm solid #FFFFFF;
  font-size: 6.0pt; font-weight: 800; letter-spacing: 0.08em;
  padding: 0.25mm 1.4mm; margin-top: 1.2mm;
}
.d01-en { font-size: 6.5pt; font-weight: 900; letter-spacing: 0.04em; line-height: 1.25; }
.d01-cn { font-size: 7.2pt; font-weight: 800; letter-spacing: 0.03em; margin-top: 0.5mm; }
.d01-meta {
  border: 0.38mm solid #000000;
  padding: 0.7mm 1.6mm;
  display: flex; justify-content: space-between;
  font-size: 5.7pt; font-weight: 800;
}
.d01-ftr {
  border-top: 0.42mm solid #000000; padding-top: 0.65mm;
  display: flex; justify-content: space-between;
  font-size: 5.8pt; font-weight: 800;
}

.d02 {
  width: 64mm; height: 52.0mm;
  padding: 2.2mm 2.6mm;
  display: flex; flex-direction: column; justify-content: space-between;
}
.d02-top {
  border-bottom: 0.45mm solid #000000; padding-bottom: 0.7mm;
  display: flex; justify-content: space-between; align-items: center;
  font-size: 6.1pt; font-weight: 900; letter-spacing: 0.05em;
}
.d02-mid { display: flex; align-items: center; gap: 2.4mm; }
.d02-en { font-size: 7.8pt; font-weight: 900; letter-spacing: 0.04em; line-height: 1.18; }
.d02-cn { font-size: 7.4pt; font-weight: 900; line-height: 1.34; margin-top: 0.8mm; }
.d02-54321 {
  display: flex; justify-content: space-between;
  border: 0.42mm solid #000000; padding: 0.85mm 1.4mm;
  font-size: 6.0pt; font-weight: 800;
}
.d02-54321 b {
  background: #000000; color: #FFFFFF;
  padding: 0.1mm 0.9mm; margin-right: 0.45mm; font-weight: 900;
}
.d02-ftr {
  border-top: 0.35mm dashed #000000; padding-top: 0.65mm;
  display: flex; justify-content: space-between;
  font-size: 5.7pt; font-weight: 800;
}

.d03 {
  width: 46mm; height: 52.0mm;
  padding: 2.2mm 2.2mm;
  display: flex; flex-direction: column; justify-content: space-between;
  align-items: center; text-align: center;
}
.d03-hdr {
  width: 100%; background: #000000; color: #FFFFFF;
  font-size: 5.7pt; font-weight: 900; letter-spacing: 0.06em;
  padding: 0.65mm 1.0mm;
}
.d03-title { font-size: 7.0pt; font-weight: 900; letter-spacing: 0.03em; line-height: 1.3; }
.d03-ftr {
  width: 100%; border-top: 0.42mm solid #000000; padding-top: 0.65mm;
  display: flex; justify-content: space-between;
  font-size: 5.7pt; font-weight: 900;
}

/* ==================== ROW 2 (48.0 mm): 58 + 80 + 48 mm ==================== */
.d04 {
  width: 58mm; height: 48.0mm;
  padding: 2.1mm 2.5mm;
  display: flex; flex-direction: column; justify-content: space-between;
}
.d04-hdr {
  display: flex; justify-content: space-between; align-items: center;
  border-bottom: 0.42mm solid #000000; padding-bottom: 0.65mm;
  font-size: 6.1pt; font-weight: 900;
}
.d04-pill { background: #000000; color: #FFFFFF; padding: 0.2mm 1.4mm; font-size: 5.9pt; font-weight: 900; }
.d04-title { font-size: 9.2pt; font-weight: 900; letter-spacing: 0.02em; line-height: 1.2; }
.d04-sub {
  font-size: 6.5pt; font-weight: 700; line-height: 1.38;
  border-left: 1.2mm solid #000000; padding-left: 1.6mm;
}
.d04-ftr {
  border-top: 0.35mm dashed #000000; padding-top: 0.6mm;
  display: flex; justify-content: space-between;
  font-size: 5.6pt; font-weight: 800;
}

.d05 {
  width: 80mm; height: 48.0mm;
  padding: 2.1mm 2.6mm;
  display: flex; flex-direction: column; justify-content: space-between;
}
.d05-bar {
  background: #000000; color: #FFFFFF;
  padding: 0.75mm 2.0mm;
  display: flex; justify-content: space-between; align-items: center;
  font-size: 6.3pt; font-weight: 900; letter-spacing: 0.04em;
}
.d05-grid {
  display: grid; grid-template-columns: 1fr 1fr;
  row-gap: 1.5mm; column-gap: 2.2mm;
  font-size: 6.8pt; font-weight: 800;
  padding: 0.8mm 0;
}
.d05-write {
  border: 0.42mm solid #000000;
  padding: 1.0mm 1.8mm;
  font-size: 6.2pt; font-weight: 800;
  display: flex; justify-content: space-between;
}
.d05-ftr {
  border-top: 0.38mm solid #000000; padding-top: 0.6mm;
  display: flex; justify-content: space-between;
  font-size: 5.7pt; font-weight: 800;
}

.d06 {
  width: 48mm; height: 48.0mm;
  padding: 2.1mm 2.2mm;
  display: flex; flex-direction: column; justify-content: space-between; align-items: center;
}
.d06-matrix {
  width: 29.6mm; height: 29.6mm;
  border: 0.65mm solid #000000;
  display: grid; grid-template-columns: 1fr 1fr; grid-template-rows: 1fr 1fr;
}
.d06-cell {
  display: flex; justify-content: center; align-items: center;
  font-size: 15.5pt; font-weight: 900; line-height: 1.0;
}
.d06-cell.inv { background: #000000; color: #FFFFFF; }
.d06-bot {
  width: 100%; text-align: center;
  border-top: 0.42mm solid #000000; padding-top: 0.65mm;
}
.d06-b1 { font-size: 6.3pt; font-weight: 900; letter-spacing: 0.06em; }
.d06-b2 { font-size: 5.6pt; font-weight: 800; letter-spacing: 0.04em; margin-top: 0.3mm; }

/* ==================== ROW 3 (48.0 mm): 64 + 62 + 60 mm ==================== */
.d07 {
  width: 64mm; height: 48.0mm;
  padding: 2.1mm 2.5mm;
  display: flex; flex-direction: column; justify-content: space-between;
}
.d07-bar {
  background: #000000; color: #FFFFFF;
  padding: 0.7mm 1.8mm;
  display: flex; justify-content: space-between; align-items: center;
  font-size: 6.0pt; font-weight: 900; letter-spacing: 0.04em;
}
.d07-steps {
  font-size: 6.7pt; font-weight: 800; line-height: 1.38;
  border: 0.38mm solid #000000; padding: 1.0mm 1.6mm;
}
.d07-ftr {
  display: flex; justify-content: space-between;
  font-size: 5.6pt; font-weight: 800;
}

.d08 {
  width: 62mm; height: 48.0mm;
  padding: 2.1mm 2.5mm;
  display: flex; flex-direction: column; justify-content: space-between;
}
.d08-top {
  border-bottom: 0.45mm solid #000000; padding-bottom: 0.65mm;
  display: flex; justify-content: space-between; align-items: center;
  font-size: 6.0pt; font-weight: 900;
}
.d08-hero { display: flex; align-items: center; gap: 2.2mm; }
.d08-en { font-size: 7.4pt; font-weight: 900; line-height: 1.2; letter-spacing: 0.03em; }
.d08-cn { font-size: 7.2pt; font-weight: 900; line-height: 1.3; margin-top: 0.6mm; }
.d08-box {
  border: 0.4mm solid #000000; padding: 0.9mm 1.5mm;
  font-size: 6.1pt; font-weight: 800; text-align: center;
}
.d08-ftr {
  display: flex; justify-content: space-between;
  font-size: 5.6pt; font-weight: 800;
}

.d09 {
  width: 60mm; height: 48.0mm;
  padding: 2.1mm 2.5mm;
  display: flex; flex-direction: column; justify-content: space-between;
}
.d09-bar {
  background: #000000; color: #FFFFFF;
  padding: 0.7mm 1.8mm;
  display: flex; justify-content: space-between; align-items: center;
  font-size: 6.0pt; font-weight: 900;
}
.d09-field {
  border-bottom: 0.35mm solid #000000;
  padding: 1.1mm 0 0.6mm 0;
  font-size: 6.3pt; font-weight: 800;
  display: flex; justify-content: space-between;
}
.d09-bot {
  display: flex; justify-content: space-between; align-items: center;
  padding-top: 0.5mm;
}
.d09-stamp {
  border: 0.45mm solid #000000; padding: 0.35mm 1.4mm;
  font-size: 5.8pt; font-weight: 900;
}

/* ==================== ROW 4 (42.6 mm): 4 × 95.0 × 19.5 mm 窄条封条贴 ==================== */
.m-strip {
  width: 95.0mm; height: 19.5mm;
  padding: 1.5mm 2.2mm;
  display: flex; align-items: stretch; gap: 1.9mm;
}
.ms-badge {
  background: #000000; color: #FFFFFF;
  padding: 0 2.2mm;
  display: flex; flex-direction: column; justify-content: center; align-items: center;
  text-align: center; flex-shrink: 0;
}
.ms-badge-big { font-size: 9.6pt; font-weight: 900; letter-spacing: 0.08em; line-height: 1.0; }
.ms-badge-sub { font-size: 5.3pt; font-weight: 800; letter-spacing: 0.06em; margin-top: 0.5mm; }
.ms-body {
  flex: 1; display: flex; flex-direction: column; justify-content: space-between; min-width: 0;
}
.ms-line1 {
  font-size: 7.0pt; font-weight: 900; letter-spacing: 0.03em;
  border-bottom: 0.32mm solid #000000; padding-bottom: 0.45mm; white-space: nowrap;
}
.ms-line2 {
  font-size: 6.1pt; font-weight: 800;
  display: flex; justify-content: space-between; align-items: center; white-space: nowrap;
}

.m-strip-dark {
  width: 95.0mm; height: 19.5mm;
  padding: 1.4mm 1.9mm;
  display: flex; align-items: stretch;
}
.ms-dark-inner {
  width: 100%; height: 100%;
  background: #000000; color: #FFFFFF;
  padding: 1.3mm 2.6mm;
  display: flex; justify-content: space-between; align-items: center;
}
.ms-dark-logo { font-size: 13.8pt; font-weight: 900; letter-spacing: 0.14em; line-height: 1.0; }
.ms-dark-mid { text-align: right; }
.ms-dark-t1 { font-size: 6.6pt; font-weight: 900; letter-spacing: 0.06em; }
.ms-dark-t2 { font-size: 5.6pt; font-weight: 800; letter-spacing: 0.05em; margin-top: 0.45mm; }

/* ==================== ROW 5 (32.0 mm): 4 × 45.5 × 32.0 mm 迷你方章贴 ==================== */
.mini-card {
  width: 45.5mm; height: 32.0mm;
  padding: 1.8mm 2.1mm;
  display: flex; flex-direction: column; justify-content: space-between;
}

.mc-dark-inner {
  width: 100%; height: 100%;
  background: #000000; color: #FFFFFF;
  padding: 1.8mm 2.2mm;
  display: flex; flex-direction: column; justify-content: space-between;
}

.mc-hdr {
  border-bottom: 0.4mm solid #000000; padding-bottom: 0.45mm;
  display: flex; justify-content: space-between; align-items: center;
  font-size: 5.7pt; font-weight: 900;
}

.mc-tags-wrap {
  display: flex;
  flex-direction: column;
  gap: 1.2mm;
}
.mc-tags-row {
  display: flex;
  justify-content: space-between;
  gap: 1.2mm;
}
.mc-tags-row span {
  flex: 1;
  border: 0.38mm solid #000000;
  padding: 0.7mm 0;
  font-size: 6.1pt;
  font-weight: 900;
  text-align: center;
  line-height: 1.15;
}

.mc-qr-row {
  display: flex; align-items: center; justify-content: space-between; gap: 1.8mm;
  height: 100%;
}

/* ==================== 底部整页版本铭文栏 (194 × 5.2 mm) ==================== */
.sheet-colophon {
  width: 194mm;
  border-top: 0.5mm solid #000000;
  padding-top: 0.8mm;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 5.7pt;
  font-weight: 800;
  letter-spacing: 0.03em;
}
"""


def render_crops() -> str:
    return (
        '<div class="crop tl"></div><div class="crop tr"></div>'
        '<div class="crop bl"></div><div class="crop br"></div>'
    )


def render_sheet_page(
    serial_str: str,
    hz_d01: str,
    target_inv_svg: str,
    target_inv_sm_svg: str,
    target_sm_svg: str,
    compass_svg: str,
    orbit_svg: str,
    battery_svg: str,
    wave_svg: str,
    offline_svg: str,
    vbar_svg: str,
    bc_repo_svg: str,
    bc_asset_svg: str,
    qr_svg: str,
) -> str:
    crops = render_crops()
    return f"""
    <div class="page">
      <!-- 顶部收藏贴纸页总眉栏 -->
      <header class="sheet-masthead">
        <div class="sm-top">
          <div class="sm-brand">
            <span class="sm-pill mono">PREP</span>
            <span class="sm-title-cn">纪念徽标与日常现实锚定特典贴纸页</span>
            <span class="sm-title-en mono">// COMMEMORATIVE &amp; GROUNDING DECAL SHEET</span>
          </div>
          <span class="sm-quota mono">REV 01 · {escape(serial_str)}</span>
        </div>
        <div class="sm-sub">
          <span>■ 全页 17 枚独立裁切线 · 脱敏低敏工业风，可贴于电脑 / 手机壳 / 水杯 / 耳机仓 / 充电宝 / 随身药盒 / 活页夹封面</span>
          <span class="mono">COMPATIBLE: MATTE WHITE SYNTHETIC OR KRAFT ADHESIVE</span>
        </div>
      </header>

      <!-- 第 1 排 (52mm): 旗舰主徽标贴 (76mm) + 5-4-3-2-1 现实着陆罗盘贴 (64mm) + 三环共轨第一批纪念方章 (46mm) -->
      <div class="row-1">
        <div class="sticker d01">
          {crops}
          <div class="d01-hero mono">
            <div>
              <div class="d01-logo">PREP</div>
              <div class="d01-pill">REV 01 // ARCHIVE</div>
            </div>
            <div style="line-height:0;">{target_inv_svg}</div>
          </div>
          <div class="svg-line">{hz_d01}</div>
          <div>
            <div class="d01-en mono">PLURAL RESPONSE &amp; EMERGENCY PROTOCOL</div>
            <div class="d01-cn">开源安全协议 · 模块化离线应急架构</div>
          </div>
          <div class="d01-meta mono">
            <span>SPEC: 30-RING QRH</span>
            <span>FIRST BATCH · {escape(serial_str)}</span>
          </div>
          <div class="d01-ftr mono">
            <span>NON-COMMERCIAL OPEN PROTOCOL</span>
            <span>CC BY-NC-SA 4.0</span>
          </div>
        </div>

        <div class="sticker d02">
          {crops}
          <div class="d02-top mono">
            <span>ANCHOR // HERE &amp; NOW</span>
            <span>5-4-3-2-1</span>
          </div>
          <div class="d02-mid">
            <div style="line-height:0;flex-shrink:0;">{compass_svg}</div>
            <div>
              <div class="d02-en mono">PAST IS OVER.<br/>SAFE RIGHT NOW.</div>
              <div class="d02-cn">过去的危险已经结束<br/>你此刻在安全的当下</div>
            </div>
          </div>
          <div class="d02-54321">
            <span><b class="mono">5</b>看</span>
            <span><b class="mono">4</b>摸</span>
            <span><b class="mono">3</b>听</span>
            <span><b class="mono">2</b>闻</span>
            <span><b class="mono">1</b>尝</span>
          </div>
          <div class="d02-ftr mono">
            <span>REALITY CALIBRATION</span>
            <span>STAY GROUNDED</span>
          </div>
        </div>

        <div class="sticker d03">
          {crops}
          <div class="d03-hdr mono">FIRST BATCH EDITION</div>
          <div style="line-height:0;">{orbit_svg}</div>
          <div class="d03-title">
            <div class="mono">CO-ORBIT &amp; SAFETY</div>
            <div>第一批实体纪念章</div>
          </div>
          <div class="d03-ftr mono">
            <span>{escape(serial_str)}</span>
            <span>2026.12.24</span>
          </div>
        </div>
      </div>

      <!-- 第 2 排 (48mm): 低电量免打扰护盾贴 (58mm) + 随身安心物资包贴 (80mm) + [PR/EP] 棋盘大 Logo 章 (48mm) -->
      <div class="row-2">
        <div class="sticker d04">
          {crops}
          <div class="d04-hdr mono">
            <span>SYSTEM STANDBY</span>
            <span class="d04-pill">15% LOW</span>
          </div>
          <div style="line-height:0;">{battery_svg}</div>
          <div class="d04-title">低电量休眠中 · 勿催勿扰</div>
          <div class="d04-sub">不急的事全放明天再说。<br/>今天平安顺遂，就是满分。</div>
          <div class="d04-ftr mono">
            <span>RECHARGING MODE</span>
            <span>DO NOT RUSH</span>
          </div>
        </div>

        <div class="sticker d05">
          {crops}
          <div class="d05-bar mono">
            <span>ANCHOR &amp; CARE KIT // 随身安心物资包</span>
            <span>EDC</span>
          </div>
          <div class="d05-grid">
            <span><span class="chk-inline"></span>降噪耳机 / 耳塞</span>
            <span><span class="chk-inline"></span>薄荷糖 / 酸糖</span>
            <span><span class="chk-inline"></span>日常与按需备用物</span>
            <span><span class="chk-inline"></span>随身急救卡 / 零钱</span>
          </div>
          <div class="d05-write">
            <span>备注 <span class="mono">/ NOTE:</span></span>
            <span class="mono">_______________________</span>
          </div>
          <div class="d05-ftr mono">
            <span>KEEP WITHIN ARM'S REACH</span>
            <span>PREP // UTILITY</span>
          </div>
        </div>

        <div class="sticker d06">
          {crops}
          <div class="d06-matrix mono">
            <div class="d06-cell inv">P</div>
            <div class="d06-cell">R</div>
            <div class="d06-cell">E</div>
            <div class="d06-cell inv">P</div>
          </div>
          <div class="d06-bot mono">
            <div class="d06-b1">QUIET UTILITY</div>
            <div class="d06-b2">REV 01 · OPEN PROTOCOL</div>
          </div>
        </div>
      </div>

      <!-- 第 3 排 (48mm): 4-1-6 呼吸生理刹车波形贴 (64mm) + OFFLINE 离线兜底徽章 (62mm) + QRH 个人物品铭牌贴 (60mm) -->
      <div class="row-3">
        <div class="sticker d07">
          {crops}
          <div class="d07-bar mono">
            <span>PHYSIOLOGICAL BRAKE</span>
            <span>4-1-6</span>
          </div>
          <div style="line-height:0;">{wave_svg}</div>
          <div class="d07-steps">
            <div>1. 鼻慢吸 4 秒 → 停 1 秒 → 嘴慢吹 6 秒</div>
            <div>2. 双脚平踩地面，感受椅背稳稳托住身体</div>
          </div>
          <div class="d07-ftr mono">
            <span>PACED BREATHING</span>
            <span>SLOW DOWN</span>
          </div>
        </div>

        <div class="sticker d08">
          {crops}
          <div class="d08-top mono">
            <span>OFFLINE HARDCOPY</span>
            <span>0% NOISE</span>
          </div>
          <div class="d08-hero">
            <div style="line-height:0;flex-shrink:0;">{offline_svg}</div>
            <div>
              <div class="d08-en mono">NO BATTERY.<br/>NO POP-UPS.</div>
              <div class="d08-cn">不耗电 · 无弹窗干扰</div>
            </div>
          </div>
          <div class="d08-box">脱离屏幕的离线安全兜底介质</div>
          <div class="d08-ftr mono">
            <span>PAPER &amp; PVC READY</span>
            <span>ALWAYS ON</span>
          </div>
        </div>

        <div class="sticker d09">
          {crops}
          <div class="d09-bar mono">
            <span>ASSET &amp; POUCH TAG // 物品铭牌</span>
            <span>QRH</span>
          </div>
          <div>
            <div class="d09-field">
              <span>ITEM / 物品:</span>
              <span class="mono">__________________</span>
            </div>
            <div class="d09-field">
              <span>LOC / 常放处:</span>
              <span class="mono">__________________</span>
            </div>
          </div>
          <div class="d09-bot mono">
            <span class="d09-stamp">CALIBRATED</span>
            <span style="line-height:0;">{bc_asset_svg}</span>
          </div>
        </div>
      </div>

      <!-- 第 4 排 (42.6mm): 2×2 四联窄条战术封条贴 (单枚 95.0 × 19.5 mm) -->
      <div class="row-4">
        <div class="strip-pair">
          <div class="sticker m-strip">
            {crops}
            <div class="ms-badge mono">
              <span class="ms-badge-big">T+15M</span>
              <span class="ms-badge-sub">DELAY</span>
            </div>
            <div style="line-height:0;display:flex;align-items:center;">{vbar_svg}</div>
            <div class="ms-body">
              <div class="ms-line1">先推迟 15 分钟 · 此刻不必做任何决定</div>
              <div class="ms-line2">
                <span>熬过眼前的 15 分钟，就已经赢了</span>
                <span class="mono">PREP</span>
              </div>
            </div>
          </div>

          <div class="sticker m-strip">
            {crops}
            <div class="ms-badge mono">
              <span class="ms-badge-big">SAFE</span>
              <span class="ms-badge-sub">ANCHOR</span>
            </div>
            <div style="line-height:0;display:flex;align-items:center;">{vbar_svg}</div>
            <div class="ms-body">
              <div class="ms-line1 mono">KEEP CALM · STAY ANCHORED · STAY SAFE</div>
              <div class="ms-line2">
                <span>愿它安静待在角落，只在需要时稳稳接住你</span>
                <span class="mono">REV 01</span>
              </div>
            </div>
          </div>
        </div>

        <div class="strip-pair">
          <div class="sticker m-strip">
            {crops}
            <div style="line-height:0;display:flex;align-items:center;flex-shrink:0;">{target_sm_svg}</div>
            <div class="ms-body">
              <div class="ms-line1 mono">openlist.odyy345.com/PREP</div>
              <div class="ms-line2 mono">
                <span style="line-height:0;">{bc_repo_svg}</span>
                <span>CC BY-NC-SA 4.0</span>
              </div>
            </div>
          </div>

          <div class="sticker m-strip-dark">
            {crops}
            <div class="ms-dark-inner mono">
              <div class="ms-dark-logo">PREP</div>
              <div class="ms-dark-mid">
                <div class="ms-dark-t1">ARCHIVE EDITION // {escape(serial_str)}</div>
                <div class="ms-dark-t2">ISSUED 2026.12.24 · NON-COMMERCIAL</div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 第 5 排 (32.0mm): 4 枚迷你设备方章贴 (45.5 × 32.0 mm，适合充电头/耳塞盒/药盒盖/手账角) -->
      <div class="row-5">
        <div class="sticker mini-card" style="padding:1.4mm;">
          {crops}
          <div class="mc-dark-inner mono">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <span style="font-size:12.5pt;font-weight:900;letter-spacing:0.1em;">PREP</span>
              <span style="line-height:0;">{target_inv_sm_svg}</span>
            </div>
            <div style="font-size:5.6pt;font-weight:800;letter-spacing:0.05em;border-top:0.3mm solid #FFFFFF;padding-top:0.8mm;display:flex;justify-content:space-between;">
              <span>REV 01</span>
              <span>{escape(serial_str)}</span>
            </div>
          </div>
        </div>

        <div class="sticker mini-card">
          {crops}
          <div class="mc-hdr mono">
            <span>SENSORY // 感官锚</span>
            <span>KIT</span>
          </div>
          <div class="mc-tags-wrap">
            <div class="mc-tags-row">
              <span>冷水冲腕</span>
              <span>薄荷/酸糖</span>
            </div>
            <div class="mc-tags-row">
              <span>降噪静音</span>
              <span>厚毯裹紧</span>
            </div>
          </div>
          <div class="mono" style="font-size:5.3pt;font-weight:800;text-align:center;">PHYSICAL GROUNDING</div>
        </div>

        <div class="sticker mini-card">
          {crops}
          <div class="mc-hdr mono">
            <span>STEP BY STEP</span>
            <span>QRH</span>
          </div>
          <div style="text-align:center;padding:0.6mm 0;">
            <div style="font-size:8.4pt;font-weight:900;line-height:1.28;">做完一步<br/>再看下一步</div>
          </div>
          <div class="mono" style="font-size:5.4pt;font-weight:800;border-top:0.3mm dashed #000;padding-top:0.5mm;display:flex;justify-content:space-between;">
            <span>ONE AT A TIME</span>
            <span>NO HURRY</span>
          </div>
        </div>

        <div class="sticker mini-card">
          {crops}
          <div class="mc-qr-row">
            <div style="line-height:0;flex-shrink:0;border:0.35mm solid #000;padding:0.7mm;">{qr_svg}</div>
            <div style="display:flex;flex-direction:column;justify-content:space-between;height:21.5mm;text-align:right;">
              <div class="mono" style="font-size:7.6pt;font-weight:900;letter-spacing:0.06em;">PREP</div>
              <div style="font-size:6.0pt;font-weight:900;line-height:1.25;">扫码获取<br/>最新电子版</div>
              <div class="mono" style="font-size:5.1pt;font-weight:800;">OPEN REPO</div>
            </div>
          </div>
        </div>
      </div>

      <!-- 底部页脚铭文 -->
      <footer class="sheet-colophon mono">
        <span>PREP // FIRST BATCH COLLECTOR STICKER SHEET · LASER K100 MONOCHROME</span>
        <span>OPENLIST.ODYY345.COM/PREP · CC BY-NC-SA 4.0 · 2026.12.24</span>
      </footer>
    </div>
    """


def main() -> None:
    parser = argparse.ArgumentParser(
        description="生成 PREP 独立整页 A4 周边 / Logo / 日常锚定特典贴纸页 PDF（默认 15 页连号，适配哑光白防水不干胶或浅色牛皮不干胶）"
    )
    parser.add_argument("--count", type=int, default=15, help="套组总数（默认 15 套 = 15 页 A4）")
    parser.add_argument("--blank", action="store_true", help="仅生成 1 页无特定编号的通用版（UNIT: FIRST BATCH）")
    parser.add_argument("--url", type=str, default=DEFAULT_URL, help="二维码指向链接")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("dist/03_定制双本档案箱量产总包_360x257x85_5层E瓦/02_自家打印_不干胶贴纸与周边贴/prep_merch_stickers_a4.pdf"),
        help="输出 PDF 路径",
    )
    args = parser.parse_args()

    hz_d01 = make_hazard_ruler_svg(width_mm=70.8, hazard_h=1.9, with_ruler=True)
    target_inv_svg = make_target_svg(size_mm=12.2, invert=True)
    target_inv_sm_svg = make_target_svg(size_mm=8.6, invert=True)
    target_sm_svg = make_target_svg(size_mm=13.6, invert=False)
    compass_svg = make_compass_horizon_svg(size_mm=16.5)
    orbit_svg = make_plural_orbit_svg(size_mm=20.0)
    battery_svg = make_battery_standby_svg(width_mm=52.8, height_mm=8.0)
    wave_svg = make_breath_wave_svg(width_mm=58.6, height_mm=13.6)
    offline_svg = make_offline_shield_svg(size_mm=14.6)
    vbar_svg = make_vbar_svg(width_mm=2.6, height_mm=15.8)
    bc_repo_svg = make_barcode_svg("PREP-REV01", width_mm=39.0, height_mm=4.8)
    bc_asset_svg = make_barcode_svg("PREP-TAG", width_mm=26.5, height_mm=5.2)
    qr_svg = make_qr_svg(args.url, size_mm=19.2)

    pages_html: list[str] = []
    if args.blank:
        pages_html.append(
            render_sheet_page(
                "FIRST BATCH",
                hz_d01,
                target_inv_svg,
                target_inv_sm_svg,
                target_sm_svg,
                compass_svg,
                orbit_svg,
                battery_svg,
                wave_svg,
                offline_svg,
                vbar_svg,
                bc_repo_svg,
                bc_asset_svg,
                qr_svg,
            )
        )
    else:
        for i in range(1, args.count + 1):
            serial = f"NO. {i:02d}/{args.count:02d}"
            pages_html.append(
                render_sheet_page(
                    serial,
                    hz_d01,
                    target_inv_svg,
                    target_inv_sm_svg,
                    target_sm_svg,
                    compass_svg,
                    orbit_svg,
                    battery_svg,
                    wave_svg,
                    offline_svg,
                    vbar_svg,
                    bc_repo_svg,
                    bc_asset_svg,
                    qr_svg,
                )
            )

    html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <style>{CSS}</style>
</head>
<body>
  {''.join(pages_html)}
</body>
</html>
"""
    doc = HTML(string=html_doc).render()
    if len(doc.pages) != len(pages_html):
        raise RuntimeError(
            f"[版面溢出警告] 预期 {len(pages_html)} 页，实际渲染 {len(doc.pages)} 页！"
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    doc.write_pdf(str(args.output))
    print(f"Generated {args.output} ({len(doc.pages)} A4 portrait page(s), 17 die-cut stickers/sheet)")


if __name__ == "__main__":
    main()
