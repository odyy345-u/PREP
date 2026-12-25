#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "weasyprint>=62.0",
#   "fonttools>=4.40.0",
#   "pypdf>=4.0.0",
#   "reportlab>=4.0.0",
# ]
# ///
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。
"""
附录 C 硬塑料卡（PVC）Adobe InDesign 规范印前 PDF 生成脚本 (v2)
- 成品尺寸 (/TrimBox)：100mm × 140mm
- 出血尺寸 (/BleedBox)：104mm × 144mm（四边各 2mm 出血，#FAF8F5 满铺）
- 含标记画布 (/MediaBox)：128mm × 168mm（出血外扩 12mm 标记区）
- 印前标记（原生 CMYK）：四角裁切/出血线、四边套准十字线（C100M100Y100K100）、
  CMYK 原色/叠印/网点校准色卡、10%-100% K 灰度阶梯条、页面信息
- 年份更新：默认将 C-04 卡片年份设为 2027（可通过 --year 自定义）
"""

import argparse
import io
import os
import re
import subprocess
import zipfile
from pathlib import Path

import weasyprint
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTCollection, TTFont
from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject
from reportlab.lib.colors import CMYKColor
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas

# ======================== 印前尺寸参数（单位：mm） ========================
TRIM_W = 100.0
TRIM_H = 140.0
BLEED = 2.0
BLEED_W = TRIM_W + 2 * BLEED   # 104.0mm
BLEED_H = TRIM_H + 2 * BLEED   # 144.0mm
SLUG = 12.0                    # 出血外侧预留给 InDesign 标记的边距

# 原 SVG 比例 592:840，缩放到 96mm × 136.216mm 居中，确保内容距成品线 9–12mm
ART_W = 96.0
ART_H = ART_W * (840.0 / 592.0)

BG_COLOR = "#FAF8F5"

# 原生 CMYK 色值定义
REG_BLACK = CMYKColor(1.0, 1.0, 1.0, 1.0)  # 四色套准黑（C100 M100 Y100 K100）
CMYK_WHITE = CMYKColor(0.0, 0.0, 0.0, 0.0)
PURE_K = CMYKColor(0.0, 0.0, 0.0, 1.0)

CARDS_META = [
    ("C-01", "停下来 · 慢呼吸", "生理刹车", "若呼吸仍困难或身体发麻 → 翻到 C-03", "#2E7D6B"),
    ("C-02", "5-4-3-2-1 感官接地", "温和接地", "若思绪仍飘散/感官迟钝 → 翻到 C-03", "#2E7D6B"),
    ("C-03", "强物理与温度接地", "强物理接地", "若环境过吵或灯光刺眼 → 翻到 C-05", "#3A6EA5"),
    ("C-04", "现实与时间锚定", "现实锚定", "若仍分不清现在与过去 → 翻到 C-03 / C-12", "#3A6EA5"),
    ("C-05", "环境降噪与安全躲避", "环境降噪", "安顿好后检查身体状态 → 翻到 C-06", "#2E7D6B"),
    ("C-06", "身体基础需求排查", "基础需求", "若情绪冲动或状态恶化 → 翻到 C-07 / C-08", "#2E7D6B"),
    ("C-07", "防自伤与冲动隔离", "防损安全", "若 15 分钟后仍无法缓解 → 翻到 C-12", "#C0392B"),
    ("C-08", "现在绝对不能做", "红线禁令", "把手机放下，先稳住呼吸 → 翻到 C-01", "#C0392B"),
    ("C-09", "内部呼叫与交接", "系统协作", "若处于静默期且无法应对 → 翻到 C-12", "#2E7D6B"),
    ("C-10", "小朋友安全指引", "幼龄友好", "害怕或不知道怎么办 → 翻到 C-12 找大人", "#E6A23C"),
    ("C-11", "户外迷路回家指引", "户外应急", "若无法操作打车或感到危险 → 翻到 C-12", "#3A6EA5"),
    ("C-12", "寻求外部帮助", "分级求助", "若此刻无法开口说话 → 翻到 C-13 给旁人看", "#C0392B"),
    ("C-13", "非语言沟通卡（给旁人看）", "非语言沟通", "状态稍缓后按需排查需求 → 翻到 C-05 / C-06", "#2E7D6B"),
]

SOFT_BG = {
    "#2E7D6B": "#E3F0EC",
    "#3A6EA5": "#E6EFF7",
    "#C0392B": "#F9E7E5",
    "#E6A23C": "#FCF3E3",
}


# ======================== 字体转曲工具 ========================
def find_font_file(pattern: str, fallbacks: list[str]) -> str:
    try:
        out = subprocess.check_output(
            ["fc-match", "-f", "%{file}", pattern],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if out and os.path.isfile(out):
            return out
    except Exception:
        pass
    for path in fallbacks:
        if os.path.isfile(path):
            return path
    raise FileNotFoundError(
        "未找到中文字体，请安装 noto-fonts-cjk 或通过 --font-bold / --font-regular 指定。"
    )


def load_font(path: str):
    if path.lower().endswith(".ttc"):
        ttc = TTCollection(path)
        for font in ttc.fonts:
            name = font["name"].getDebugName(1) or ""
            if "SC" in name and "Mono" not in name:
                return font
        return ttc.fonts[0]
    return TTFont(path)


class TextOutliner:
    def __init__(self, bold_path: str, regular_path: str):
        fb = load_font(bold_path)
        fr = load_font(regular_path)
        self.bold = (fb.getBestCmap(), fb.getGlyphSet(), fb["head"].unitsPerEm)
        self.reg = (fr.getBestCmap(), fr.getGlyphSet(), fr["head"].unitsPerEm)

    def render(self, text: str, x: float, y: float, size: float,
               fill: str = "#222222", anchor: str = "start", bold: bool = True) -> str:
        cmap, gset, upm = self.bold if bold else self.reg
        scale = size / upm
        glyphs, total_w = [], 0.0
        for ch in str(text):
            gname = cmap.get(ord(ch))
            if gname is None:
                w = upm * 0.45
                glyphs.append((None, w))
                total_w += w
            else:
                w = gset[gname].width
                glyphs.append((gname, w))
                total_w += w

        if anchor == "middle":
            cur_x = x - (total_w * scale) / 2.0
        elif anchor == "end":
            cur_x = x - (total_w * scale)
        else:
            cur_x = x

        paths = []
        for gname, w in glyphs:
            if gname is not None:
                pen = SVGPathPen(gset)
                gset[gname].draw(pen)
                d = pen.getCommands()
                if d:
                    paths.append(
                        f'<path d="{d}" transform="translate({cur_x:.3f},{y:.3f}) '
                        f'scale({scale:.5f},{-scale:.5f})" fill="{fill}"/>'
                    )
            cur_x += w * scale
        return "\n  ".join(paths)


# ======================== 动态生成 C-04 正面（支持自定义年份） ========================
def make_c04_front_svg(outliner: TextOutliner, year: str = "2027") -> str:
    ink, teal, blue, red, gray, amber, white = (
        "#222222", "#2E7D6B", "#3A6EA5", "#C0392B", "#E5E5E5", "#E6A23C", "#FFFFFF"
    )
    sw_main, sw_border = 3.2, 2.2
    t = outliner.render
    p = [(52, 102, 232, 326), (308, 102, 232, 326), (52, 452, 232, 326), (308, 452, 232, 326)]

    def panel_box(x, y, w, h, num, label):
        return "\n  ".join([
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="18" ry="18" fill="{white}" stroke="{ink}" stroke-width="{sw_border}"/>',
            f'<circle cx="{x+24}" cy="{y+24}" r="14" fill="{gray}"/>',
            t(str(num), x+24, y+30, 16, fill=ink, anchor="middle", bold=True),
            t(label, x + w/2, y + h - 18, 17, fill=ink, anchor="middle", bold=True),
        ])

    def check_badge(cx, cy, r=18, color=teal):
        return (
            f'<g>\n'
            f'  <circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}" fill-opacity="0.15" stroke="{color}" stroke-width="2.6"/>\n'
            f'  <path d="M {cx-r*0.44:.1f} {cy+r*0.04:.1f} L {cx-r*0.1:.1f} {cy+r*0.38:.1f} L {cx+r*0.48:.1f} {cy-r*0.34:.1f}" fill="none" stroke="{color}" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/>\n'
            f'</g>'
        )

    def cross_overlay(cx, cy, r=30, color=red, sw=5.5):
        d = r * 0.72
        return (
            f'<g>\n'
            f'  <line x1="{cx-d:.1f}" y1="{cy-d:.1f}" x2="{cx+d:.1f}" y2="{cy+d:.1f}" stroke="{white}" stroke-width="{sw+4}" stroke-linecap="round" stroke-opacity="0.7"/>\n'
            f'  <line x1="{cx+d:.1f}" y1="{cy-d:.1f}" x2="{cx-d:.1f}" y2="{cy+d:.1f}" stroke="{white}" stroke-width="{sw+4}" stroke-linecap="round" stroke-opacity="0.7"/>\n'
            f'  <line x1="{cx-d:.1f}" y1="{cy-d:.1f}" x2="{cx+d:.1f}" y2="{cy+d:.1f}" stroke="{color}" stroke-width="{sw}" stroke-linecap="round"/>\n'
            f'  <line x1="{cx+d:.1f}" y1="{cy-d:.1f}" x2="{cx-d:.1f}" y2="{cy+d:.1f}" stroke="{color}" stroke-width="{sw}" stroke-linecap="round"/>\n'
            f'</g>'
        )

    def gubbe_head(cx, cy, r=18, look="front"):
        dx = 0 if look == "front" else (4 if look == "right" else -4)
        return "\n  ".join([
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{white}" stroke="{ink}" stroke-width="{sw_main}"/>',
            f'<circle cx="{cx-5+dx}" cy="{cy-2}" r="2.1" fill="{ink}"/>',
            f'<circle cx="{cx+5+dx}" cy="{cy-2}" r="2.1" fill="{ink}"/>',
            f'<path d="M {cx-5+dx} {cy+6} Q {cx+dx} {cy+10} {cx+5+dx} {cy+6}" fill="none" stroke="{ink}" stroke-width="2.1" stroke-linecap="round"/>',
        ])

    def gubbe_standing(cx, cy, s=1.0):
        return "\n  ".join([
            f'<path d="M {cx-8*s} {cy+22*s} L {cx-10*s} {cy+62*s} M {cx+8*s} {cy+22*s} L {cx+10*s} {cy+62*s}" stroke="{ink}" stroke-width="{5.5*s:.1f}" stroke-linecap="round"/>',
            f'<path d="M {cx-18*s} {cy+63*s} L {cx-7*s} {cy+63*s} M {cx+7*s} {cy+63*s} L {cx+18*s} {cy+63*s}" stroke="{ink}" stroke-width="{5*s:.1f}" stroke-linecap="round"/>',
            f'<path d="M {cx-13*s} {cy-18*s} Q {cx} {cy-22*s} {cx+13*s} {cy-18*s} L {cx+17*s} {cy+20*s} Q {cx+17*s} {cy+26*s} {cx+11*s} {cy+26*s} L {cx-11*s} {cy+26*s} Q {cx-17*s} {cy+26*s} {cx-17*s} {cy+20*s} Z" fill="{white}" stroke="{ink}" stroke-width="{sw_main}" stroke-linejoin="round"/>',
            f'<path d="M {cx-14*s} {cy-12*s} Q {cx-24*s} {cy+4*s} {cx-20*s} {cy+20*s}" fill="none" stroke="{ink}" stroke-width="{4.5*s:.1f}" stroke-linecap="round"/>',
            f'<path d="M {cx+14*s} {cy-12*s} Q {cx+24*s} {cy+4*s} {cx+20*s} {cy+20*s}" fill="none" stroke="{ink}" stroke-width="{4.5*s:.1f}" stroke-linecap="round"/>',
            gubbe_head(cx, cy-40*s, r=17*s),
        ])

    def phone_svg(x, y, w, h, screen):
        return (
            f'<g>\n'
            f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{white}" stroke="{ink}" stroke-width="{sw_main}"/>\n'
            f'  <rect x="{x+5}" y="{y+12}" width="{w-10}" height="{h-24}" rx="3" fill="{BG_COLOR}" stroke="{ink}" stroke-width="1.2"/>\n'
            f'  <line x1="{x+w/2-8}" y1="{y+6}" x2="{x+w/2+8}" y2="{y+6}" stroke="{ink}" stroke-width="2" stroke-linecap="round"/>\n'
            f'  <circle cx="{x+w/2}" cy="{y+h-6}" r="2.5" fill="{ink}"/>\n'
            f'  {screen}\n'
            f'</g>'
        )

    body = []
    # Panel 1: 核对手机年份日期
    x, y, w, h = p[0]
    body.append(panel_box(x, y, w, h, 1, f"看日期 · 现在是 {year}"))
    screen = "\n".join([
        f'<rect x="{x+76}" y="{y+98}" width="80" height="40" rx="8" fill="{blue}" fill-opacity="0.14" stroke="{blue}" stroke-width="3"/>',
        t(year, x+116, y+127, 24, fill=blue, anchor="middle", bold=True),
        t("现在", x+116, y+174, 20, fill=teal, anchor="middle", bold=True),
        f'<line x1="{x+88}" y1="{y+194}" x2="{x+144}" y2="{y+194}" stroke="{ink}" stroke-width="2" stroke-opacity="0.25"/>',
    ])
    body.append(phone_svg(x+64, y+68, 104, 172, screen))

    # Panel 2: 确认现在的安全房间
    x, y, w, h = p[1]
    body.append(panel_box(x, y, w, h, 2, "确认现在的安全房间"))
    body.append(gubbe_head(x+62, y+130, r=19, look="right"))
    body.append(f'<path d="M {x+44} {y+152} Q {x+62} {y+148} {x+80} {y+152} L {x+84} {y+218} L {x+40} {y+218} Z" fill="{white}" stroke="{ink}" stroke-width="{sw_main}" stroke-linejoin="round"/>')
    body.append(f'<line x1="{x+86}" y1="{y+126}" x2="{x+142}" y2="{y+102}" stroke="{teal}" stroke-width="2" stroke-dasharray="4 3"/>')
    body.append(f'<line x1="{x+86}" y1="{y+136}" x2="{x+142}" y2="{y+178}" stroke="{teal}" stroke-width="2" stroke-dasharray="4 3"/>')
    body.append(f'<rect x="{x+148}" y="{y+78}" width="52" height="48" rx="3" fill="{blue}" fill-opacity="0.1" stroke="{ink}" stroke-width="2.4"/>')
    body.append(f'<line x1="{x+174}" y1="{y+78}" x2="{x+174}" y2="{y+126}" stroke="{ink}" stroke-width="1.8"/>')
    body.append(f'<line x1="{x+148}" y1="{y+102}" x2="{x+200}" y2="{y+102}" stroke="{ink}" stroke-width="1.8"/>')
    body.append(f'<path d="M {x+152} {y+182} L {x+196} {y+182} L {x+186} {y+154} L {x+162} {y+154} Z" fill="{amber}" fill-opacity="0.25" stroke="{ink}" stroke-width="2.4"/>')
    body.append(f'<line x1="{x+174}" y1="{y+182}" x2="{x+174}" y2="{y+212}" stroke="{ink}" stroke-width="2.4"/>')
    body.append(f'<line x1="{x+158}" y1="{y+212}" x2="{x+190}" y2="{y+212}" stroke="{ink}" stroke-width="2.4"/>')
    body.append(check_badge(x+184, y+258, r=18, color=teal))

    # Panel 3: 确认身体已经长大
    x, y, w, h = p[2]
    body.append(panel_box(x, y, w, h, 3, "身体已长大 · 安全"))
    body.append(f'<line x1="{x+204}" y1="{y+82}" x2="{x+204}" y2="{y+242}" stroke="{ink}" stroke-width="1.5" stroke-opacity="0.4"/>')
    for hy in range(92, 240, 24):
        body.append(f'<line x1="{x+196}" y1="{y+hy}" x2="{x+204}" y2="{y+hy}" stroke="{ink}" stroke-width="1.5" stroke-opacity="0.4"/>')
    body.append(f'<g opacity="0.32">{gubbe_standing(x+66, y+202, s=0.58)}</g>')
    body.append(f'<line x1="{x+92}" y1="{y+182}" x2="{x+116}" y2="{y+182}" stroke="{teal}" stroke-width="3.2" marker-end="url(#arrow-teal)"/>')
    body.append(gubbe_standing(x+154, y+164, s=1.02))
    body.append(check_badge(x+186, y+56, r=17, color=teal))

    # Panel 4: 切断过去闪回 -> 现在
    x, y, w, h = p[3]
    body.append(panel_box(x, y, w, h, 4, "过去已结束 → 现在"))
    body.append(f'<path d="M {x+34} {y+184} Q {x+20} {y+164} {x+40} {y+148} Q {x+48} {y+122} {x+78} {y+130} Q {x+102} {y+134} {x+98} {y+162} Q {x+104} {y+184} {x+82} {y+186} Z" fill="{gray}" stroke="{ink}" stroke-width="2.4"/>')
    body.append(cross_overlay(x+64, y+158, r=30, color=red, sw=5.5))
    body.append(f'<line x1="{x+106}" y1="{y+160}" x2="{x+132}" y2="{y+160}" stroke="{teal}" stroke-width="3.6" marker-end="url(#arrow-teal)"/>')
    body.append(f'<rect x="{x+140}" y="{y+118}" width="72" height="86" rx="10" fill="{teal}" fill-opacity="0.08" stroke="{teal}" stroke-width="2.8"/>')
    body.append(check_badge(x+176, y+161, r=20, color=teal))

    joined = "\n  ".join(body)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="148mm" height="210mm" viewBox="0 0 592 840">\n'
        '  <defs>\n'
        '    <marker id="arrow-teal" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">\n'
        f'      <path d="M 1 1.5 L 8.5 5 L 1 8.5 z" fill="{teal}"/>\n'
        '    </marker>\n'
        '  </defs>\n'
        f'  <rect x="0" y="0" width="592" height="840" fill="{BG_COLOR}"/>\n'
        f'  <rect x="52" y="44" width="66" height="34" rx="8" fill="{teal}" fill-opacity="0.14"/>\n'
        f'  {t("C-04", 85, 69, 20, fill=teal, anchor="middle", bold=True)}\n'
        f'  {t("现实与时间锚定", 128, 70, 23, fill=ink, anchor="start", bold=True)}\n'
        f'  <line x1="52" y1="88" x2="540" y2="88" stroke="{ink}" stroke-width="1.5" stroke-opacity="0.2"/>\n'
        f'  {joined}\n'
        '</svg>'
    )


# ======================== 背面 SVG 生成 ========================
def make_back_svg(outliner: TextOutliner, cid: str, title: str,
                  category: str, fallback: str, accent: str) -> str:
    sbg = SOFT_BG.get(accent, "#EAEAEA")
    t = outliner.render
    emblem = (
        f'<g transform="translate(464, 694)">\n'
        '  <circle cx="0" cy="0" r="38" fill="none" stroke="#222222" stroke-width="2.4"/>\n'
        f'  <circle cx="0" cy="0" r="22" fill="none" stroke="{accent}" stroke-width="2.4" stroke-dasharray="7 5"/>\n'
        f'  <circle cx="0" cy="0" r="8" fill="{accent}"/>\n'
        '  <line x1="0" y1="-46" x2="0" y2="-30" stroke="#222222" stroke-width="2"/>\n'
        '  <line x1="0" y1="30" x2="0" y2="46" stroke="#222222" stroke-width="2"/>\n'
        '  <line x1="-46" y1="0" x2="-30" y2="0" stroke="#222222" stroke-width="2"/>\n'
        '  <line x1="30" y1="0" x2="46" y2="0" stroke="#222222" stroke-width="2"/>\n'
        '</g>'
    )
    parts = [
        f'<rect x="0" y="0" width="592" height="840" fill="{BG_COLOR}"/>',
        '<rect x="52" y="52" width="488" height="736" rx="20" ry="20" fill="#FFFFFF" stroke="#222222" stroke-width="2.2"/>',
        f'<rect x="84" y="86" width="96" height="40" rx="10" fill="{sbg}"/>',
        t(cid, 132, 114, 22, fill=accent, anchor="middle", bold=True),
        '<rect x="192" y="86" width="108" height="40" rx="10" fill="#F0EFEA"/>',
        t(category, 246, 113, 16, fill="#555555", anchor="middle", bold=True),
        t("背面 · BACK", 508, 113, 15, fill="#888888", anchor="end", bold=False),
        t(title, 84, 168, 25, fill="#222222", anchor="start", bold=True),
        '<line x1="84" y1="188" x2="508" y2="188" stroke="#DDDDDD" stroke-width="1.6"/>',
        t("个人补充 / 应急备注（可用油性笔手写锚定物或联系人）", 84, 226, 14.5, fill="#555555", anchor="start", bold=True),
        '<rect x="84" y="242" width="424" height="252" rx="12" fill="#FAF8F5" stroke="#CCCCCC" stroke-width="1.8" stroke-dasharray="8 6"/>',
        '<line x1="104" y1="300" x2="488" y2="300" stroke="#D5D2CA" stroke-width="1.4" stroke-dasharray="6 6"/>',
        '<line x1="104" y1="354" x2="488" y2="354" stroke="#D5D2CA" stroke-width="1.4" stroke-dasharray="6 6"/>',
        '<line x1="104" y1="408" x2="488" y2="408" stroke="#D5D2CA" stroke-width="1.4" stroke-dasharray="6 6"/>',
        '<line x1="104" y1="462" x2="488" y2="462" stroke="#D5D2CA" stroke-width="1.4" stroke-dasharray="6 6"/>',
        f'<rect x="84" y="518" width="424" height="58" rx="10" fill="{sbg}" stroke="{accent}" stroke-width="1.8"/>',
        t(fallback, 104, 554, 16.5, fill="#222222", anchor="start", bold=True),
        '<line x1="84" y1="608" x2="508" y2="608" stroke="#CCCCCC" stroke-width="1.8"/>',
        t(f"《多意识体危机状态安全协议》附录 C · {cid}", 84, 642, 16, fill="#222222", anchor="start", bold=True),
        t("作者署名：odyy345", 84, 672, 14.5, fill="#444444", anchor="start", bold=False),
        t("图卡绘制支持：Liminality系统", 84, 698, 14.5, fill="#444444", anchor="start", bold=False),
        t("发布协议：CC-BY-NC-SA 4.0", 84, 724, 14.5, fill="#444444", anchor="start", bold=False),
        t("署名-非商业性使用-相同方式共享 4.0 国际许可协议", 84, 750, 11.8, fill="#888888", anchor="start", bold=False),
        emblem,
    ]
    joined = "\n  ".join(parts)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="148mm" height="210mm" '
        f'viewBox="0 0 592 840">\n  {joined}\n</svg>'
    )


# ======================== 读取正面 SVG ========================
def resolve_default_input() -> str:
    repo_root = Path(__file__).resolve().parents[2]
    for candidate in (
        str(repo_root / "assets/appendix_c/fronts_svg"),
        "assets/appendix_c/fronts_svg",
        "appendix_c_cards_svg-v2.3",
        "appendix_c_cards_svg-v2.3.zip",
    ):
        if os.path.exists(candidate):
            return candidate
    return str(repo_root / "assets/appendix_c/fronts_svg")


def load_front_svgs(source: Path) -> dict[str, str]:
    fronts: dict[str, str] = {}
    if source.is_file() and source.suffix.lower() == ".zip":
        with zipfile.ZipFile(source, "r") as zf:
            for name in sorted(zf.namelist()):
                base = os.path.basename(name)
                if base.endswith(".svg") and re.match(r"^C-\d{2}", base):
                    fronts[base[:4]] = zf.read(name).decode("utf-8")
    elif source.is_dir():
        for p in sorted(source.glob("C-*.svg")):
            fronts[p.name[:4]] = p.read_text(encoding="utf-8")
    else:
        raise FileNotFoundError(f"找不到正面 SVG 来源：{source}")

    missing = [c[0] for c in CARDS_META if c[0] not in fronts]
    if missing:
        raise ValueError(f"缺少以下正面 SVG：{', '.join(missing)}")
    return fronts


def extract_inner(svg_str: str, prefix: str) -> str:
    m = re.search(r"<svg[^>]*>(.*)</svg>", svg_str, flags=re.S)
    inner = m.group(1) if m else svg_str
    for mid in ("arrow-ink", "arrow-teal", "arrow-blue", "arrow-red"):
        inner = inner.replace(f'id="{mid}"', f'id="{prefix}_{mid}"')
        inner = inner.replace(f"url(#{mid})", f"url(#{prefix}_{mid})")
    return inner


def wrap_card_page_svg(svg_str: str, prefix: str, with_marks: bool) -> str:
    slug = SLUG if with_marks else 0.0
    media_w = BLEED_W + 2 * slug
    media_h = BLEED_H + 2 * slug
    art_x = slug + (BLEED_W - ART_W) / 2.0
    art_y = slug + (BLEED_H - ART_H) / 2.0
    inner = extract_inner(svg_str, prefix)

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{media_w}mm" height="{media_h}mm" '
        f'viewBox="0 0 {media_w} {media_h}" style="display:block;width:{media_w}mm;height:{media_h}mm;">\n'
        f'  <rect x="0" y="0" width="{media_w}" height="{media_h}" fill="#FFFFFF"/>\n'
        f'  <rect x="{slug}" y="{slug}" width="{BLEED_W}" height="{BLEED_H}" fill="{BG_COLOR}"/>\n'
        f'  <svg x="{art_x:.3f}" y="{art_y:.3f}" width="{ART_W:.3f}" height="{ART_H:.3f}" viewBox="0 0 592 840">\n'
        f'    {inner}\n'
        '  </svg>\n'
        '</svg>'
    )


# ======================== Adobe InDesign 风格原生 CMYK 印前标记 ========================
def draw_registration_target(c: rl_canvas.Canvas, cx_mm: float, cy_mm: float):
    """仿 Adobe InDesign 标准套准十字线（四色 100% 套印，圆心反白）"""
    cx, cy = cx_mm * mm, cy_mm * mm
    r_outer = 2.2 * mm
    r_inner = 1.0 * mm
    arm = 4.0 * mm

    c.saveState()
    c.setStrokeColor(REG_BLACK)
    c.setLineWidth(0.25)
    c.line(cx - arm, cy, cx + arm, cy)
    c.line(cx, cy - arm, cx, cy + arm)
    c.circle(cx, cy, r_outer, stroke=1, fill=0)
    c.setFillColor(REG_BLACK)
    c.circle(cx, cy, r_inner, stroke=0, fill=1)
    c.setStrokeColor(CMYK_WHITE)
    c.setLineWidth(0.3)
    c.line(cx - r_inner, cy, cx + r_inner, cy)
    c.line(cx, cy - r_inner, cx, cy + r_inner)
    c.restoreState()


def build_indesign_marks_overlay(page_labels: list[str], out_filename: str,
                                 show_safe_guides: bool = False) -> io.BytesIO:
    """用 ReportLab 生成全原生 CMYK 的 InDesign 印前标记层 PDF"""
    media_w = BLEED_W + 2 * SLUG   # 128mm
    media_h = BLEED_H + 2 * SLUG   # 168mm
    bx0, by0 = SLUG, SLUG
    bx1, by1 = SLUG + BLEED_W, SLUG + BLEED_H
    tx0, ty0 = SLUG + BLEED, SLUG + BLEED
    tx1, ty1 = tx0 + TRIM_W, ty0 + TRIM_H
    cx_mid, cy_mid = media_w / 2.0, media_h / 2.0

    cmyk_primary = [
        CMYKColor(1, 0, 0, 0),  # C
        CMYKColor(0, 1, 0, 0),  # M
        CMYKColor(0, 0, 1, 0),  # Y
        CMYKColor(0, 0, 0, 1),  # K
        CMYKColor(0, 1, 1, 0),  # M+Y (R)
        CMYKColor(1, 0, 1, 0),  # C+Y (G)
        CMYKColor(1, 1, 0, 0),  # C+M (B)
        CMYKColor(1, 1, 1, 0),  # C+M+Y (3C)
    ]
    cmyk_tints = [
        CMYKColor(0.5, 0, 0, 0),
        CMYKColor(0, 0.5, 0, 0),
        CMYKColor(0, 0, 0.5, 0),
        CMYKColor(0, 0, 0, 0.5),
        CMYKColor(0.25, 0, 0, 0),
        CMYKColor(0, 0.25, 0, 0),
        CMYKColor(0, 0, 0.25, 0),
        CMYKColor(0, 0, 0, 0.25),
    ]

    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(media_w * mm, media_h * mm))
    total = len(page_labels)

    for idx, label in enumerate(page_labels, start=1):
        # 1. 四角裁切线（Crop Marks，距成品线 3mm 起笔，长 7mm，四色套准黑 0.25pt）
        c.saveState()
        c.setStrokeColor(REG_BLACK)
        c.setLineWidth(0.25)
        crop_off = 3.0
        crop_len = 7.0
        for y in (ty0, ty1):
            c.line((tx0 - crop_off - crop_len) * mm, y * mm, (tx0 - crop_off) * mm, y * mm)
            c.line((tx1 + crop_off) * mm, y * mm, (tx1 + crop_off + crop_len) * mm, y * mm)
        for x in (tx0, tx1):
            c.line(x * mm, (ty0 - crop_off - crop_len) * mm, x * mm, (ty0 - crop_off) * mm)
            c.line(x * mm, (ty1 + crop_off) * mm, x * mm, (ty1 + crop_off + crop_len) * mm)

        # 2. 四角出血线（Bleed Marks，与 104×144mm 出血边对齐，短线区分）
        bleed_off = 2.0
        bleed_len = 4.5
        for y in (by0, by1):
            c.line((bx0 - bleed_off - bleed_len) * mm, y * mm, (bx0 - bleed_off) * mm, y * mm)
            c.line((bx1 + bleed_off) * mm, y * mm, (bx1 + bleed_off + bleed_len) * mm, y * mm)
        for x in (bx0, bx1):
            c.line(x * mm, (by0 - bleed_off - bleed_len) * mm, x * mm, (by0 - bleed_off) * mm)
            c.line(x * mm, (by1 + bleed_off) * mm, x * mm, (by1 + bleed_off + bleed_len) * mm)
        c.restoreState()

        # 3. 四边中点套准十字线（Registration Marks）
        draw_registration_target(c, cx_mid, by1 + 5.5)  # 上
        draw_registration_target(c, cx_mid, by0 - 5.5)  # 下
        draw_registration_target(c, bx0 - 5.5, cy_mid)  # 左
        draw_registration_target(c, bx1 + 5.5, cy_mid)  # 右

        # 4. 顶部 CMYK 校准色卡（左：原色+叠印，右：50%/25% 网点）
        pw, ph = 4.2, 4.2
        bar_y = by1 + 3.4
        c.saveState()
        c.setLineWidth(0.25)
        c.setStrokeColor(PURE_K)
        for i, col in enumerate(cmyk_primary):
            c.setFillColor(col)
            c.rect((19.0 + i * pw) * mm, bar_y * mm, pw * mm, ph * mm, stroke=1, fill=1)
        for i, col in enumerate(cmyk_tints):
            c.setFillColor(col)
            c.rect((75.4 + i * pw) * mm, bar_y * mm, pw * mm, ph * mm, stroke=1, fill=1)

        # 5. 左侧 10%–100% K 灰度校准阶梯条（位于左中点十字线上方）
        gw, gh = 4.2, 4.5
        gx = bx0 - 5.5 - gw / 2.0
        for step in range(10):
            k_val = (step + 1) / 10.0
            c.setFillColor(CMYKColor(0, 0, 0, k_val))
            c.rect(gx * mm, (98.0 + step * gh) * mm, gw * mm, gh * mm, stroke=1, fill=1)
        c.restoreState()

        # 6. 底部页面信息（Page Information，仿 InDesign）
        c.saveState()
        c.setFillColor(REG_BLACK)
        c.setFont("Helvetica", 5.5)
        c.drawString(tx0 * mm, 5.2 * mm, f"{out_filename}   {label}   ({idx}/{total})")
        c.drawRightString(tx1 * mm, 5.2 * mm, "Trim: 100x140mm  Bleed: 2mm (104x144mm)")
        c.restoreState()

        # 可选：自检参考线（成品圆角线 + 内缩 6mm 安全区）
        if show_safe_guides:
            c.saveState()
            c.setDash([2 * mm, 1.5 * mm])
            c.setLineWidth(0.35)
            c.setStrokeColor(CMYKColor(1, 0, 0, 0))  # 100% C 成品裁切线
            c.roundRect(tx0 * mm, ty0 * mm, TRIM_W * mm, TRIM_H * mm, 4 * mm, stroke=1, fill=0)
            c.setStrokeColor(CMYKColor(0, 1, 0, 0))  # 100% M 内缩 6mm 安全线
            c.roundRect((tx0 + 6) * mm, (ty0 + 6) * mm, (TRIM_W - 12) * mm, (TRIM_H - 12) * mm, 2 * mm, stroke=1, fill=0)
            c.restoreState()

        c.showPage()

    c.save()
    buf.seek(0)
    return buf


# ======================== PDF 合成与标准 Box 写入 ========================
def build_pdf(pages_svg: list[str], page_labels: list[str], output_path: Path,
              with_marks: bool, show_safe_guides: bool):
    slug = SLUG if with_marks else 0.0
    media_w = BLEED_W + 2 * slug
    media_h = BLEED_H + 2 * slug

    body = "".join(f'<div class="page">{p}</div>' for p in pages_svg)
    html_doc = (
        '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><style>'
        f'@page {{ size: {media_w}mm {media_h}mm; margin: 0; }}'
        'html, body { margin: 0; padding: 0; }'
        f'.page {{ width: {media_w}mm; height: {media_h}mm; page-break-after: always; overflow: hidden; }}'
        '.page:last-child { page-break-after: auto; }'
        f'</style></head><body>{body}</body></html>'
    )

    raw_pdf_bytes = weasyprint.HTML(string=html_doc).write_pdf()
    base_reader = PdfReader(io.BytesIO(raw_pdf_bytes))
    writer = PdfWriter()

    marks_reader = None
    if with_marks:
        marks_buf = build_indesign_marks_overlay(page_labels, output_path.name, show_safe_guides)
        marks_reader = PdfReader(marks_buf)

    bleed_box = RectangleObject((slug * mm, slug * mm, (slug + BLEED_W) * mm, (slug + BLEED_H) * mm))
    trim_box = RectangleObject(((slug + BLEED) * mm, (slug + BLEED) * mm,
                                (slug + BLEED + TRIM_W) * mm, (slug + BLEED + TRIM_H) * mm))

    for i, page in enumerate(base_reader.pages):
        attached = writer.add_page(page)
        if marks_reader is not None:
            attached.merge_page(marks_reader.pages[i])
        attached.bleedbox = bleed_box
        attached.trimbox = trim_box

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "wb") as f:
        writer.write(f)


def main():
    parser = argparse.ArgumentParser(description="生成带 Adobe InDesign 印前标记的 104×144mm PVC 卡 PDF")
    parser.add_argument("-i", "--input", default=resolve_default_input(),
                        help="正面 SVG 压缩包或目录（默认自动检测 v2.3.zip / v2.2.zip）")
    parser.add_argument("-o", "--output", default="dist/02_附录C_PVC防水引导卡_100x140mm/appendix_c_pvc_104x144_indesign.pdf",
                        help="输出 PDF 路径")
    parser.add_argument("--year", default="2027",
                        help="C-04 卡片显示的当前年份（默认：2027）")
    parser.add_argument("--split", action="store_true",
                        help="额外拆分输出正面 13 页与背面 13 页两个独立 PDF")
    parser.add_argument("--no-marks", action="store_true",
                        help="仅输出 104×144mm 净出血版，不添加外部色卡与十字线")
    parser.add_argument("--guides", action="store_true",
                        help="叠加青色成品圆角线与品红安全区参考线（仅自检用，勿直接印刷）")
    parser.add_argument("--font-bold", help="手动指定粗体中文字体路径")
    parser.add_argument("--font-regular", help="手动指定常规中文字体路径")
    args = parser.parse_args()

    bold_font = args.font_bold or find_font_file(
        "Noto Sans CJK SC:style=Bold",
        [
            "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        ],
    )
    reg_font = args.font_regular or find_font_file(
        "Noto Sans CJK SC:style=Regular",
        [
            "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc",
            bold_font,
        ],
    )

    outliner = TextOutliner(bold_font, reg_font)
    fronts = load_front_svgs(Path(args.input))
    # 动态用指定年份重建 C-04，确保即使输入为旧版 v2.2.zip 也会更新为 2027
    fronts["C-04"] = make_c04_front_svg(outliner, year=args.year)
    with_marks = not args.no_marks

    inter_svgs, inter_labels = [], []
    f_svgs, f_labels = [], []
    b_svgs, b_labels = [], []

    for cid, title, cat, fb, acc in CARDS_META:
        tag = cid.replace("-", "")
        f_page = wrap_card_page_svg(fronts[cid], f"{tag}_f", with_marks)
        b_svg = make_back_svg(outliner, cid, title, cat, fb, acc)
        b_page = wrap_card_page_svg(b_svg, f"{tag}_b", with_marks)

        inter_svgs.extend([f_page, b_page])
        inter_labels.extend([f"{cid} FRONT", f"{cid} BACK"])
        f_svgs.append(f_page)
        f_labels.append(f"{cid} FRONT")
        b_svgs.append(b_page)
        b_labels.append(f"{cid} BACK")

    out_path = Path(args.output)
    build_pdf(inter_svgs, inter_labels, out_path, with_marks, args.guides)
    mode = "InDesign 印前标记版 (128×168mm, Trim 100×140mm, Bleed 2mm)" if with_marks else "净出血版 (104×144mm)"
    print(f"[OK] 已生成 26 页正反交替 PDF：{out_path} [{mode} | C-04 年份：{args.year}]")

    if args.split:
        stem = out_path.with_suffix("")
        build_pdf(f_svgs, f_labels, Path(f"{stem}_fronts.pdf"), with_marks, args.guides)
        build_pdf(b_svgs, b_labels, Path(f"{stem}_backs.pdf"), with_marks, args.guides)
        print(f"[OK] 已拆分输出：{stem}_fronts.pdf / {stem}_backs.pdf")


if __name__ == "__main__":
    main()
