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
零刀模费标准化现货飞机盒（公版 36 × 26 × 8 cm，内径约 346 × 252 × 75 mm）双活页本全套落地方案生成器

专门解决定制刀模昂贵与起订量高的问题：
直接采购淘宝/1688 现货公版 36×26×8cm 三层特硬素面飞机盒（约 ¥2/个，0元刀模费），
配合本脚本生成的 A4 浅色牛皮不干胶【克制脱敏工业风外装铠甲贴组】（或发给店家做单黑丝印），
即可容纳 2 × A4 活页本 (310×230×27.5mm) + 15mm 黑色珍珠棉双槽附件托盘 + 全套卡片信函。

输出产物（统一生成至 dist/）：
1. dist/prep_std36x26x8_top_plate_a4.pdf
   - A4 横版（297×210mm）：盒盖顶面克制脱敏主视觉铭牌贴（可整张免裁直贴 360×260mm 盒顶居中，亦可沿 278×192mm 准星裁切；也可直接作为工厂公版丝印菲林原稿）
2. dist/prep_std36x26x8_side_spine_seal_a4.pdf
   - A4 竖版（210×297mm，1张集齐1盒全部四立面贴）：
     * ARMOR-01 后背书架档案脊贴 (194 × 54 mm)
     * ARMOR-02L / 02R 左右双侧壁 Z 轴层高标尺贴 (95 × 50 mm × 2)
     * ARMOR-03 8cm盒高专用脱敏跨盖封箱签 (88 × 174 mm：顶盖 108mm + 80mm前立面 66mm，100% 零敏感词)
3. dist/prep_std36x26x8_engineering_guide.pdf
   - A4 横版 2 页《公版 36×26×8cm 现货盒贴装/丝印定位与 1m×1m 珍珠棉 10 盒零废料裁切工程图》
"""

import argparse
from html import escape
import math
from pathlib import Path
from weasyprint import HTML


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


def make_code39_svg(data: str, height: int = 22) -> str:
    encoded = f"*{data.upper()}*"
    narrow, wide, gap = 1.0, 2.5, 1.0
    x = 0.0
    rects = []
    for ch in encoded:
        pat = CODE39_MAP.get(ch, CODE39_MAP["-"])
        for idx, el in enumerate(pat):
            w = wide if el == "w" else narrow
            if idx % 2 == 0:
                rects.append(f'<rect x="{x:.2f}" y="0" width="{w:.2f}" height="{height}" fill="#000000"/>')
            x += w
        x += gap
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {x - gap:.2f} {height}" '
        f'preserveAspectRatio="none">{"".join(rects)}</svg>'
    )


def make_hazard_svg(width_mm: float, height_mm: float = 3.2, stripe_w: float = 1.8, period: float = 4.4) -> str:
    polys = []
    h = height_mm
    cur = -h
    while cur < width_mm + h:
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
        pts = clip_x(pts, width_mm, False)
        if len(pts) >= 3:
            pstr = " ".join(f"{px:.2f},{py:.2f}" for px, py in pts)
            polys.append(f'<polygon points="{pstr}" fill="#000000"/>')
        cur += period

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_mm}mm" height="{h}mm" '
        f'viewBox="0 0 {width_mm} {h}">'
        f'{"".join(polys)}'
        f'<rect x="0" y="0" width="{width_mm}" height="0.28" fill="#000000"/>'
        f'<rect x="0" y="{h - 0.28:.2f}" width="{width_mm}" height="0.28" fill="#000000"/>'
        f'</svg>'
    )


def make_emblem_svg(size_mm: float = 28.0) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size_mm}mm" height="{size_mm}mm" viewBox="-20 -20 40 40">'
        f'<circle cx="0" cy="0" r="14.5" fill="none" stroke="#000" stroke-width="1.2"/>'
        f'<circle cx="0" cy="0" r="8.5" fill="none" stroke="#000" stroke-width="1.0" stroke-dasharray="2.8 2.0"/>'
        f'<circle cx="0" cy="0" r="3.0" fill="#000"/>'
        f'<line x1="0" y1="-18.5" x2="0" y2="-11.5" stroke="#000" stroke-width="1.1"/>'
        f'<line x1="0" y1="11.5" x2="0" y2="18.5" stroke="#000" stroke-width="1.1"/>'
        f'<line x1="-18.5" y1="0" x2="-11.5" y2="0" stroke="#000" stroke-width="1.1"/>'
        f'<line x1="11.5" y1="0" x2="18.5" y2="0" stroke="#000" stroke-width="1.1"/>'
        f'</svg>'
    )


def make_ruler_svg(width_mm: float = 272.0) -> str:
    ticks = [f'<line x1="0" y1="0.4" x2="{width_mm}" y2="0.4" stroke="#000" stroke-width="0.55"/>']
    step_count = int(width_mm // 10)
    for i in range(step_count + 1):
        x = i * 10
        major = (i % 5 == 0)
        th = 3.8 if major else 1.9
        ticks.append(f'<line x1="{x}" y1="0.4" x2="{x}" y2="{0.4 + th:.1f}" stroke="#000" stroke-width="0.45"/>')
        if major:
            anc = "start" if i == 0 else ("end" if x >= width_mm - 5 else "middle")
            ticks.append(
                f'<text x="{x}" y="8.2" font-family="Adwaita Mono, JetBrains Mono, monospace" '
                f'font-size="3.3" font-weight="700" fill="#000" text-anchor="{anc}">{x:03d}MM</text>'
            )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_mm}mm" height="9.5mm" '
        f'viewBox="0 0 {width_mm} 9.5" style="display:block;">{"".join(ticks)}</svg>'
    )


# ==================== 1. 盒盖顶面 A4 横版脱敏主铭牌贴 ====================
TOP_PLATE_CSS = """
@page {
  size: A4 landscape;
  margin: 0;
}

* { box-sizing: border-box; margin: 0; padding: 0; }

body {
  font-family: "Inter", "Adwaita Sans", "Sarasa Gothic SC", "更纱黑体 SC", "方正黑体_GBK", "Noto Sans CJK SC", sans-serif;
  color: #000000;
  background: transparent;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}

.mono { font-family: "Adwaita Mono", "JetBrains Mono", "Sarasa Mono SC", monospace; }

.sheet {
  width: 297mm;
  height: 210mm;
  padding: 9.5mm 12.5mm;
  position: relative;
  page-break-after: always;
  overflow: hidden;
}

.sheet:last-child { page-break-after: auto; }

.plate-frame {
  width: 272mm;
  height: 191mm;
  position: relative;
  padding: 5.5mm 6.5mm;
  border: 0.35mm dashed #555555;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.corner {
  position: absolute;
  width: 6.5mm;
  height: 6.5mm;
  border-color: #000000;
  border-style: solid;
}
.corner.tl { top: 0; left: 0; border-width: 1.1mm 0 0 1.1mm; }
.corner.tr { top: 0; right: 0; border-width: 1.1mm 1.1mm 0 0; }
.corner.bl { bottom: 0; left: 0; border-width: 0 0 1.1mm 1.1mm; }
.corner.br { bottom: 0; right: 0; border-width: 0 1.1mm 1.1mm 0; }

.top-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 1.0mm solid #000000;
  padding-bottom: 2.0mm;
  font-size: 8.5pt;
  font-weight: 800;
  letter-spacing: 0.06em;
}

.hero-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 3.5mm;
}

.hero-left {
  display: flex;
  align-items: center;
  gap: 5.5mm;
}

.prep-giant {
  background: #000000;
  color: #FFFFFF;
  font-size: 46pt;
  font-weight: 900;
  letter-spacing: 0.12em;
  padding: 2.0mm 7.0mm;
  line-height: 1.0;
}

.hero-titles {
  display: flex;
  flex-direction: column;
  gap: 1.4mm;
}

.hero-en-main {
  font-size: 19pt;
  font-weight: 900;
  letter-spacing: 0.06em;
  line-height: 1.05;
}

.hero-en-sub {
  font-size: 9.2pt;
  font-weight: 800;
  letter-spacing: 0.06em;
  white-space: nowrap;
}

.hero-cn-safe {
  font-size: 11.0pt;
  font-weight: 800;
  letter-spacing: 0.08em;
  margin-top: 0.8mm;
  white-space: nowrap;
}

.hz-wrap {
  margin-top: 3.2mm;
  line-height: 0;
}

.ruler-wrap {
  margin-top: 2.6mm;
}

/* 下半部瑞士非对称规格矩阵 */
.spec-matrix {
  margin-top: 2.5mm;
  border: 0.85mm solid #000000;
  display: flex;
  height: 74mm;
}

.spec-left {
  width: 66%;
  border-right: 0.75mm solid #000000;
  display: flex;
  flex-direction: column;
}

.spec-row-2col {
  display: flex;
  flex: 1;
  border-bottom: 0.45mm solid #000000;
}

.spec-cell {
  width: 50%;
  padding: 2.8mm 4.0mm;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.spec-cell:first-child {
  border-right: 0.45mm solid #000000;
}

.sk {
  font-size: 7.5pt;
  font-weight: 800;
  letter-spacing: 0.07em;
}

.sv {
  font-size: 12.5pt;
  font-weight: 900;
  margin-top: 1.2mm;
  letter-spacing: 0.02em;
}

.spec-config-row {
  height: 23mm;
  padding: 2.4mm 4.0mm;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.cfg-checks {
  display: flex;
  gap: 8mm;
  margin-top: 1.5mm;
  font-size: 10.2pt;
  font-weight: 800;
}

.chk-lg {
  display: inline-block;
  width: 4.2mm;
  height: 4.2mm;
  border: 0.6mm solid #000000;
  vertical-align: -0.7mm;
  margin-right: 1.8mm;
}

.spec-right {
  width: 34%;
  display: flex;
  flex-direction: column;
}

.rev-banner {
  background: #000000;
  color: #FFFFFF;
  height: 33mm;
  padding: 3.0mm 4.5mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.rev-k {
  font-size: 7.8pt;
  font-weight: 800;
  letter-spacing: 0.12em;
}

.rev-v {
  font-size: 34pt;
  font-weight: 900;
  letter-spacing: 0.06em;
  line-height: 1.0;
}

.serial-zone {
  flex: 1;
  padding: 2.8mm 4.5mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.serial-box {
  border: 0.55mm dashed #000000;
  height: 24mm;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18pt;
  font-weight: 900;
  letter-spacing: 0.06em;
}

.btm-bar {
  border-top: 0.85mm solid #000000;
  padding-top: 2.0mm;
  margin-top: 3.0mm;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 8.6pt;
  font-weight: 800;
  letter-spacing: 0.08em;
}
"""


def build_top_plate_pdf(count: int, blank: bool, out_pdf: Path) -> None:
    hz_svg = make_hazard_svg(width_mm=259.0, height_mm=4.2, stripe_w=2.2, period=5.2)
    ruler_svg = make_ruler_svg(width_mm=259.0)
    emblem_svg = make_emblem_svg(size_mm=29.0)

    serials = [f"NO. [    / {count:02d}]"] if blank else [f"NO. {i:02d} / {count:02d}" for i in range(1, count + 1)]
    pages = []
    for s in serials:
        pages.append(f"""
        <div class="sheet">
          <div class="plate-frame">
            <div class="corner tl"></div><div class="corner tr"></div>
            <div class="corner bl"></div><div class="corner br"></div>

            <div>
              <div class="top-bar mono">
                <span>ARCHIVE.ID: PREP-REV01-DUAL // TECHNICAL DOCUMENTATION CASE</span>
                <span>STD-BOX 360×260×80MM · ISO-A4 × 2</span>
              </div>

              <div class="hero-row">
                <div class="hero-left">
                  <span class="prep-giant mono">PREP</span>
                  <div class="hero-titles">
                    <div class="hero-en-main mono">REFERENCE ARCHIVE</div>
                    <div class="hero-en-sub mono">DUAL-VOLUME LOOSE-LEAF &amp; CARD MODULE</div>
                    <div class="hero-cn-safe">模块化双卷活页资料与图卡收纳箱</div>
                  </div>
                </div>
                <div>{emblem_svg}</div>
              </div>

              <div class="hz-wrap">{hz_svg}</div>
              <div class="ruler-wrap">{ruler_svg}</div>
            </div>

            <div class="spec-matrix">
              <div class="spec-left">
                <div class="spec-row-2col">
                  <div class="spec-cell">
                    <div class="sk mono">CONTAINER SPEC // 舱体规格</div>
                    <div class="sv mono">360 × 260 × 80 MM</div>
                  </div>
                  <div class="spec-cell">
                    <div class="sk mono">PRIMARY CAPACITY // 主容量</div>
                    <div class="sv mono">2 × A4 30-RING (55MM)</div>
                  </div>
                </div>
                <div class="spec-row-2col">
                  <div class="spec-cell">
                    <div class="sk mono">UPPER TRAY // 顶层模块</div>
                    <div class="sv mono">15MM EPE · DUAL A6/PVC</div>
                  </div>
                  <div class="spec-cell">
                    <div class="sk mono">OPEN LICENSE // 许可协议</div>
                    <div class="sv mono">CC BY-NC-SA 4.0</div>
                  </div>
                </div>
                <div class="spec-config-row">
                  <div class="sk mono">VOLUME CONFIGURATION // 归档卷册配置</div>
                  <div class="cfg-checks">
                    <span><span class="chk-lg"></span>VOL.I + VOL.II 双卷合装</span>
                    <span><span class="chk-lg"></span>CUSTOM ARCHIVE 自定义归档</span>
                  </div>
                </div>
              </div>

              <div class="spec-right">
                <div class="rev-banner">
                  <div class="rev-k mono">REVISION EDITION</div>
                  <div class="rev-v mono">REV 01</div>
                </div>
                <div class="serial-zone">
                  <div class="sk mono">ARCHIVE UNIT SERIAL // 单元编号</div>
                  <div class="serial-box mono">{escape(s)}</div>
                </div>
              </div>
            </div>

            <div class="btm-bar mono">
              <span>KEEP CALM · STAY ANCHORED · STAY SAFE</span>
              <span>▼ FRONT OPENING EDGE // 前开启侧 ▼</span>
            </div>
          </div>
        </div>
        """)

    html_doc = f"<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'/><style>{TOP_PLATE_CSS}</style></head><body>{''.join(pages)}</body></html>"
    doc = HTML(string=html_doc).render()
    if len(doc.pages) != len(pages):
        raise RuntimeError(f"Expected {len(pages)} pages, got {len(doc.pages)}")
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    doc.write_pdf(str(out_pdf))
    print(f"Generated {out_pdf} ({len(doc.pages)} A4 landscape page(s))")


# ==================== 2. 四立面环绕贴组（书脊 + 左右层高尺 + 8cm跨盖脱敏封箱贴） ====================
ARMOR_CSS = """
@page {
  size: A4 portrait;
  margin: 0;
}

* { box-sizing: border-box; margin: 0; padding: 0; }

body {
  font-family: "Inter", "Adwaita Sans", "Sarasa Gothic SC", "更纱黑体 SC", "方正黑体_GBK", "Noto Sans CJK SC", sans-serif;
  color: #000000;
  background: transparent;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}

.mono { font-family: "Adwaita Mono", "JetBrains Mono", "Sarasa Mono SC", monospace; }

.page {
  width: 210mm;
  height: 297mm;
  padding: 8mm 8mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  page-break-after: always;
  overflow: hidden;
}

.page:last-child { page-break-after: auto; }

.sheet-hdr {
  display: flex;
  justify-content: space-between;
  font-size: 6.8pt;
  font-weight: 800;
  border-bottom: 0.4mm solid #000000;
  padding-bottom: 1.2mm;
}

.cut-box {
  border: 0.25mm dashed #444444;
  position: relative;
  overflow: hidden;
}

.crop {
  position: absolute;
  width: 2.5mm;
  height: 2.5mm;
  border-color: #000000;
  border-style: solid;
}
.crop.tl { top: 0; left: 0; border-width: 0.45mm 0 0 0.45mm; }
.crop.tr { top: 0; right: 0; border-width: 0.45mm 0.45mm 0 0; }
.crop.bl { bottom: 0; left: 0; border-width: 0 0 0.45mm 0.45mm; }
.crop.br { bottom: 0; right: 0; border-width: 0 0.45mm 0.45mm 0; }

/* ARMOR-01: 后背书架档案脊贴 (194 × 56 mm，贴于 360×80mm 后立面正中) */
.spine-sticker {
  width: 194mm;
  height: 56mm;
  padding: 4.0mm 4.5mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.sp-inner {
  border: 0.75mm solid #000000;
  flex: 1;
  display: flex;
  align-items: stretch;
}

.sp-blk {
  background: #000000;
  color: #FFFFFF;
  width: 44mm;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.sp-prep {
  font-size: 22pt;
  font-weight: 900;
  letter-spacing: 0.1em;
  line-height: 1.0;
}

.sp-rev {
  font-size: 7.5pt;
  font-weight: 800;
  letter-spacing: 0.12em;
  margin-top: 1.2mm;
  border-top: 0.3mm solid #FFFFFF;
  padding-top: 0.8mm;
}

.sp-mid {
  flex: 1;
  padding: 2.5mm 4.5mm;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.sp-t1 {
  font-size: 13pt;
  font-weight: 900;
  letter-spacing: 0.05em;
  white-space: nowrap;
}

.sp-t2 {
  font-size: 7.6pt;
  font-weight: 800;
  letter-spacing: 0.06em;
  margin-top: 1.2mm;
  white-space: nowrap;
}

.sp-num-col {
  width: 42mm;
  border-left: 0.65mm solid #000000;
  padding: 2.2mm 3.0mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  align-items: center;
}

.sp-num-k {
  font-size: 6.5pt;
  font-weight: 800;
  letter-spacing: 0.08em;
}

.sp-num-v {
  font-size: 13pt;
  font-weight: 900;
  white-space: nowrap;
}

.micro-guide {
  font-size: 6.0pt;
  font-weight: 800;
  display: flex;
  justify-content: space-between;
  margin-bottom: 1.0mm;
}

/* 下半部左右分栏：左侧上下叠放 2 枚侧壁层高贴 + 1 枚前立面防压贴；右侧竖放 8cm 跨盖脱敏封箱贴 */
.lower-grid {
  width: 194mm;
  height: 212mm;
  display: flex;
  justify-content: space-between;
}

.left-stack {
  width: 100mm;
  height: 212mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

/* 左右侧壁 Z 轴层高标尺贴 (100 × 64 mm × 2) */
.side-sticker {
  width: 100mm;
  height: 64mm;
  padding: 3.2mm 3.8mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.sd-box {
  border: 0.65mm solid #000000;
  width: 100%;
  height: 52.5mm;
  display: flex;
}

.sd-left {
  width: 55%;
  height: 100%;
  padding: 2.5mm 3.0mm;
  border-right: 0.55mm solid #000000;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.sd-badge {
  background: #000000;
  color: #FFFFFF;
  font-size: 8.5pt;
  font-weight: 900;
  padding: 0.4mm 1.8mm;
  display: inline-block;
  letter-spacing: 0.08em;
}

.sd-title {
  font-size: 9.2pt;
  font-weight: 900;
  margin-top: 1.0mm;
}

.sd-meta {
  font-size: 6.6pt;
  font-weight: 800;
  line-height: 1.38;
}

.sd-right {
  width: 45%;
  height: 100%;
  display: flex;
  flex-direction: column;
}

.z-tier {
  padding: 0.8mm 2.2mm;
  font-size: 6.3pt;
  font-weight: 800;
  line-height: 1.25;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.z-tier.tray {
  height: 14.5mm;
  border-bottom: 0.4mm dashed #000000;
}

.z-tier.vol {
  height: 18.5mm;
  border-bottom: 0.4mm dashed #000000;
}

.z-tier.vol:last-child {
  border-bottom: none;
}

/* 左下：前立面辅助脱敏防压铭牌贴 (100 × 74 mm) */
.front-aux {
  width: 100mm;
  height: 74mm;
  padding: 3.2mm 3.8mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.fa-banner {
  background: #000000;
  color: #FFFFFF;
  padding: 1.0mm 2.2mm;
  font-size: 7.2pt;
  font-weight: 800;
  display: flex;
  justify-content: space-between;
}

.fa-center {
  border: 0.6mm solid #000000;
  padding: 2.5mm;
  text-align: center;
}

.fa-cn {
  font-size: 13pt;
  font-weight: 900;
  letter-spacing: 0.06em;
}

.fa-en {
  font-size: 6.4pt;
  font-weight: 800;
  margin-top: 1.0mm;
  border-top: 0.3mm solid #000000;
  padding-top: 0.8mm;
}

/* 右侧：ARMOR-03 8cm 盒高专用脱敏跨盖封箱签 (90 × 212 mm：顶盖 136mm + 前立面 76mm) */
.seal-8cm {
  width: 90mm;
  height: 212mm;
  position: relative;
}

.seal-top-zone {
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 136mm;
  padding: 3.2mm 3.8mm 2.8mm 3.8mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.seal-fold-line {
  position: absolute;
  top: 136mm;
  left: 0; right: 0;
  border-top: 0.55mm dashed #000000;
  z-index: 6;
}

.notch-l, .notch-r {
  position: absolute;
  top: -1.6mm;
  width: 0; height: 0;
  border-top: 1.6mm solid transparent;
  border-bottom: 1.6mm solid transparent;
}
.notch-l { left: 0; border-left: 2.6mm solid #000000; }
.notch-r { right: 0; border-right: 2.6mm solid #000000; }

.seal-front-zone {
  position: absolute;
  top: 136mm; left: 0; right: 0;
  height: 76mm;
  padding: 2.6mm 3.8mm 3.2mm 3.8mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.st-hdr {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-top: 0.75mm solid #000000;
  padding-top: 1.2mm;
}

.st-prep {
  background: #000000;
  color: #FFFFFF;
  font-size: 10pt;
  font-weight: 900;
  padding: 0.4mm 2.2mm;
  letter-spacing: 0.08em;
}

.st-title {
  font-size: 13pt;
  font-weight: 900;
  letter-spacing: 0.03em;
  margin-top: 1.5mm;
}

.st-sub {
  font-size: 7.5pt;
  font-weight: 800;
  letter-spacing: 0.06em;
  margin-top: 0.6mm;
  padding-bottom: 1.4mm;
  border-bottom: 0.45mm solid #000000;
}

.st-signbox {
  border: 0.55mm solid #000000;
}

.st-srow {
  border-bottom: 0.35mm solid #000000;
  padding: 1.2mm 2.0mm;
  height: 11.5mm;
}

.st-srow:last-child {
  border-bottom: none;
  height: auto;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.st-sk {
  font-size: 6.4pt;
  font-weight: 800;
}

.sf-banner {
  background: #000000;
  color: #FFFFFF;
  text-align: center;
  padding: 0.8mm;
  font-size: 7.2pt;
  font-weight: 900;
  letter-spacing: 0.06em;
}

.sf-quota {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-top: 0.5mm solid #000000;
  border-bottom: 0.5mm solid #000000;
  padding: 1.0mm 0;
}

.sf-qnum {
  font-size: 15pt;
  font-weight: 900;
}

.sf-bc svg {
  width: 100%;
  height: 6.5mm;
  display: block;
}
"""


def build_side_spine_seal_pdf(count: int, blank: bool, out_pdf: Path) -> None:
    hz_82 = make_hazard_svg(width_mm=82.4, height_mm=3.0, stripe_w=1.8, period=4.2)
    hz_92 = make_hazard_svg(width_mm=92.4, height_mm=2.8, stripe_w=1.8, period=4.2)

    indices = [0] if blank else list(range(1, count + 1))
    pages = []
    for idx in indices:
        s_str = f"NO.[  /{count:02d}]" if blank else f"NO.{idx:02d}/{count:02d}"
        bc_val = f"PREP-DUAL-{idx:02d}/{count:02d}" if not blank else f"PREP-DUAL-REV01"
        bc_svg = make_code39_svg(bc_val)

        def side_card(label_tag: str) -> str:
            return f"""
            <div class="cut-box side-sticker">
              <div class="crop tl"></div><div class="crop tr"></div>
              <div class="crop bl"></div><div class="crop br"></div>
              <div class="micro-guide mono">
                <span>✂ {label_tag} (100×64MM)</span>
                <span>贴于 260×80mm 左右侧壁正中</span>
              </div>
              <div class="sd-box">
                <div class="sd-left">
                  <div>
                    <span class="sd-badge mono">PREP</span>
                    <div class="sd-title mono">ARCHIVE UNIT</div>
                  </div>
                  <div class="sd-meta mono">
                    STD 360×260×80<br/>
                    Z-STACK: 75MM<br/>
                    <strong>{escape(s_str)}</strong>
                  </div>
                </div>
                <div class="sd-right mono">
                  <div class="z-tier tray">▲ TOP 15MM<br/>EPE TRAY</div>
                  <div class="z-tier vol">■ MID 27.5MM<br/>VOLUME 02</div>
                  <div class="z-tier vol">■ BOT 27.5MM<br/>VOLUME 01</div>
                </div>
              </div>
            </div>
            """

        pages.append(f"""
        <div class="page">
          <div class="sheet-hdr mono">
            <span>PREP // STD-BOX 36×26×8CM EXTERIOR ARMOR SUITE (100% DISCREET / 零敏感词外装四立面套贴)</span>
            <span>UNIT: {escape(s_str)}</span>
          </div>

          <!-- 1. 后背书架档案脊贴 -->
          <div class="cut-box spine-sticker">
            <div class="crop tl"></div><div class="crop tr"></div>
            <div class="crop bl"></div><div class="crop br"></div>
            <div class="micro-guide mono">
              <span>✂ ARMOR-01 // BACK SPINE PLATE (194×56MM · 贴于飞机盒后背 360×80mm 书脊面正中，书架朝外展示)</span>
              <span>DISCREET ARCHIVE STYLE</span>
            </div>
            <div class="sp-inner">
              <div class="sp-blk mono">
                <div class="sp-prep">PREP</div>
                <div class="sp-rev">REV 01</div>
              </div>
              <div class="sp-mid">
                <div class="sp-t1 mono">REFERENCE ARCHIVE // DUAL A4</div>
                <div class="sp-t2 mono">2 × 30-RING LOOSE-LEAF VOLUMES + TACTICAL TRAY</div>
              </div>
              <div class="sp-num-col mono">
                <span class="sp-num-k">ARCHIVE UNIT</span>
                <span class="sp-num-v">{escape(s_str)}</span>
                <span style="font-size:5.8pt;font-weight:700;">CC BY-NC-SA 4.0</span>
              </div>
            </div>
          </div>

          <!-- 2. 下半区：左列（左右侧壁贴×2 + 前立面防压副铭牌）+ 右列（8cm盒高专用脱敏跨盖封箱贴） -->
          <div class="lower-grid">
            <div class="left-stack">
              {side_card("ARMOR-02L // LEFT SIDE WALL")}
              {side_card("ARMOR-02R // RIGHT SIDE WALL")}

              <div class="cut-box front-aux">
                <div class="crop tl"></div><div class="crop tr"></div>
                <div class="crop bl"></div><div class="crop br"></div>
                <div class="micro-guide mono">
                  <span>✂ ARMOR-04 // FRONT CAUTION (100×74MM)</span>
                  <span>贴于前立面左侧或外底面</span>
                </div>
                <div class="fa-banner mono">
                  <span>HANDLING SPECIFICATION</span>
                  <span>KEEP FLAT &amp; DRY</span>
                </div>
                <div style="line-height:0;">{hz_92}</div>
                <div class="fa-center">
                  <div class="fa-cn">精密活页资料 · 防潮勿压</div>
                  <div class="fa-en mono">DUAL A4 LOOSE-LEAF ARCHIVE · DO NOT BEND</div>
                </div>
                <div class="micro-guide mono" style="margin-bottom:0;">
                  <span>■ 严禁重压折弯</span>
                  <span>■ 防雨雪潮湿</span>
                  <span>OPEN SPEC · REV 01</span>
                </div>
              </div>
            </div>

            <!-- 右列：8cm 盒高专用脱敏跨盖封箱贴 (90 × 212 mm) -->
            <div class="cut-box seal-8cm">
              <div class="crop tl"></div><div class="crop tr"></div>
              <div class="crop bl"></div><div class="crop br"></div>

              <div class="seal-top-zone">
                <div>
                  <div class="st-hdr mono">
                    <span class="st-prep">PREP</span>
                    <span style="font-size:7.6pt;font-weight:800;">DOC.ID: PREP-DUAL-R1</span>
                  </div>
                  <div style="margin-top:1.5mm;line-height:0;">{hz_82}</div>
                  <div class="st-title">双卷活页资料归档箱</div>
                  <div class="st-sub mono">DUAL-VOLUME ARCHIVE · DISCREET SEAL</div>

                  <div style="margin-top:2.2mm;font-size:7.2pt;font-weight:800;line-height:1.5;">
                    <div class="mono" style="border-bottom:0.4mm solid #000;padding-bottom:0.4mm;margin-bottom:1.0mm;">01 / INTERNAL MODULES</div>
                    <div>■ VOL.I &amp; VOL.II 双册 A4 活页本 (55mm)</div>
                    <div>■ 15mm 珍珠棉顶层双槽托盘与图卡组</div>
                    <div>■ 230g 致持有者信 &amp; 350g A6 双卡</div>
                  </div>

                  <div style="margin-top:2.4mm;">
                    <div class="mono" style="font-size:7.0pt;font-weight:800;margin-bottom:1.0mm;">02 / INSPECTOR SIGN-OFF</div>
                    <div class="st-signbox">
                      <div class="st-srow">
                        <div class="st-sk">核验人 <span class="mono">/ INSPECTOR</span></div>
                      </div>
                      <div class="st-srow">
                        <div class="st-sk">封箱日期 <span class="mono">/ DATE: &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; / &nbsp;&nbsp;&nbsp;&nbsp; / &nbsp;&nbsp;&nbsp;&nbsp;</span></div>
                      </div>
                      <div class="st-srow mono" style="font-size:7.2pt;font-weight:900;">
                        <span>□ 完好 &nbsp; □ 加固</span>
                        <span>PASS · REV 01</span>
                      </div>
                    </div>
                  </div>
                </div>

                <div class="mono" style="text-align:center;font-size:6.3pt;font-weight:800;">
                  ▼ FOLD AT 80MM BOX EDGE / 对准盒盖前缘折贴 ▼
                </div>
              </div>

              <div class="seal-fold-line">
                <div class="notch-l"></div>
                <div class="notch-r"></div>
              </div>

              <div class="seal-front-zone">
                <div class="mono" style="text-align:center;font-size:6.3pt;font-weight:800;">
                  ✂ CUT ALONG SEAM TO OPEN / 沿箱缝划开（底签可长期保留）
                </div>
                <div class="sf-banner mono">SECURITY SEAL · ARCHIVE CONTAINER</div>
                <div class="sf-quota">
                  <div style="font-size:6.8pt;font-weight:800;">UNIT QUOTA<br/>归档配额</div>
                  <div class="sf-qnum mono">{escape(s_str)}</div>
                </div>
                <div class="sf-bc">
                  {bc_svg}
                  <div class="mono" style="text-align:center;font-size:6.2pt;font-weight:800;margin-top:0.5mm;">*{escape(bc_val)}*</div>
                </div>
                <div class="mono" style="border-top:0.45mm solid #000;padding-top:0.8mm;text-align:center;font-size:6.2pt;font-weight:900;letter-spacing:0.05em;">
                  KEEP CALM · STAY ANCHORED · STAY SAFE
                </div>
              </div>
            </div>
          </div>
        </div>
        """)

    html_doc = f"<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'/><style>{ARMOR_CSS}</style></head><body>{''.join(pages)}</body></html>"
    doc = HTML(string=html_doc).render()
    if len(doc.pages) != len(pages):
        raise RuntimeError(f"Expected {len(pages)} pages, got {len(doc.pages)}")
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    doc.write_pdf(str(out_pdf))
    print(f"Generated {out_pdf} ({len(doc.pages)} A4 portrait page(s))")


# ==================== 3. 公版 36×26×8cm 贴装/丝印与 1m×1m 珍珠棉 10 盒排样工程图册 ====================
GUIDE_CSS = """
@page { size: A4 landscape; margin: 0; }
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: "Inter", "Adwaita Sans", "Sarasa Gothic SC", "更纱黑体 SC", "方正黑体_GBK", "Noto Sans CJK SC", sans-serif;
  color: #000;
  background: #FFF;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}
.mono { font-family: "Adwaita Mono", "JetBrains Mono", "Sarasa Mono SC", monospace; }
.sheet {
  width: 297mm; height: 210mm;
  padding: 9mm 11mm 8.5mm 11mm;
  display: flex; flex-direction: column; justify-content: space-between;
  page-break-after: always; overflow: hidden;
}
.sheet:last-child { page-break-after: auto; }
.hdr {
  display: flex; justify-content: space-between; align-items: flex-end;
  border-bottom: 0.9mm solid #000; padding-bottom: 2mm;
}
.prep-blk { background: #000; color: #FFF; font-size: 12pt; font-weight: 800; letter-spacing: 0.1em; padding: 0.8mm 2.8mm; }
.card { border: 0.4mm solid #000; padding: 2.5mm 3.2mm; }
.card-h { font-size: 8.5pt; font-weight: 800; border-bottom: 0.35mm solid #000; padding-bottom: 0.8mm; margin-bottom: 1.5mm; display: flex; justify-content: space-between; }
.kv { width: 100%; border-collapse: collapse; font-size: 7.4pt; }
.kv td { padding: 0.75mm 0; border-bottom: 0.18mm solid #E0E0E0; }
.kv tr:last-child td { border-bottom: none; }
.ftr { border-top: 0.5mm solid #000; padding-top: 1.5mm; display: flex; justify-content: space-between; font-size: 6.8pt; font-weight: 700; color: #333; }
"""


def build_engineering_guide_pdf(out_pdf: Path) -> None:
    f_mono = "Adwaita Mono, JetBrains Mono, monospace"
    f_sans = "Inter, Adwaita Sans, Sarasa Gothic SC, Noto Sans CJK SC, sans-serif"

    # 等轴测 360×260×80mm 素面盒 + 牛皮不干胶铠甲贴装示意图
    ox, oy, sc = 200.0, 212.0, 0.48
    ca, sa = math.cos(math.radians(28)), math.sin(math.radians(28))

    def pt(u, v, z):
        return ox + (u * ca - v * ca) * sc, oy - (u * sa + v * sa + z) * sc

    def pstr(coords):
        return " ".join(f"{pt(*c)[0]:.2f},{pt(*c)[1]:.2f}" for c in coords)

    L, W, H = 360.0, 260.0, 80.0
    tx0, ty0 = pt(0, W, H)
    top_m = f"matrix({ca*sc:.4f},{-sa*sc:.4f},{ca*sc:.4f},{sa*sc:.4f},{tx0:.2f},{ty0:.2f})"
    fx0, fy0 = pt(0, 0, H)
    fr_m = f"matrix({ca*sc:.4f},{-sa*sc:.4f},0,{sc:.4f},{fx0:.2f},{fy0:.2f})"
    lx0, ly0 = pt(0, W, H)
    lf_m = f"matrix({ca*sc:.4f},{sa*sc:.4f},0,{sc:.4f},{lx0:.2f},{ly0:.2f})"

    iso_armor_svg = f"""
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="42 22 365 212" style="width:100%;height:auto;display:block;">
      <polygon points="{pstr([(-8,-8,-4),(L+8,-8,-4),(L+8,W+8,-4),(-8,W+8,-4)])}" fill="#E6E3DD"/>
      <polygon points="{pstr([(0,0,0),(0,W,0),(0,W,H),(0,0,H)])}" fill="#CFAF82" stroke="#000" stroke-width="1.4"/>
      <polygon points="{pstr([(0,0,0),(L,0,0),(L,0,H),(0,0,H)])}" fill="#DFC298" stroke="#000" stroke-width="1.4"/>
      <polygon points="{pstr([(0,0,H),(L,0,H),(L,W,H),(0,W,H)])}" fill="#EAD1AC" stroke="#000" stroke-width="1.5"/>

      <!-- 顶面贴装的 A4 浅色牛皮不干胶 (297×210 居中于 360×260) -->
      <g transform="{top_m}">
        <rect x="31.5" y="25" width="297" height="210" fill="#F5E6CE" stroke="#000" stroke-width="1.3"/>
        <rect x="44" y="46" width="92" height="32" fill="#000"/>
        <text x="90" y="69" font-family="{f_mono}" font-size="23" font-weight="900" fill="#FFF" text-anchor="middle">PREP</text>
        <text x="145" y="59" font-family="{f_mono}" font-size="11" font-weight="900">REFERENCE ARCHIVE</text>
        <text x="145" y="74" font-family="{f_sans}" font-size="8.2" font-weight="800">模块化双卷活页资料与图卡收纳箱</text>
        <rect x="44" y="86" width="272" height="5" fill="#000"/>
        <rect x="44" y="108" width="272" height="86" fill="none" stroke="#000" stroke-width="1.3"/>
        <rect x="224" y="108" width="92" height="36" fill="#000"/>
        <text x="270" y="133" font-family="{f_mono}" font-size="18" font-weight="900" fill="#FFF" text-anchor="middle">REV 01</text>
        <text x="52" y="132" font-family="{f_mono}" font-size="8.5" font-weight="800">STD 360×260×80 MM</text>
        <text x="52" y="158" font-family="{f_mono}" font-size="8.5" font-weight="800">2 × A4 30-RING (55MM)</text>
        <text x="270" y="174" font-family="{f_mono}" font-size="10" font-weight="900" text-anchor="middle">NO.01/10</text>
        <!-- 跨盖封箱贴上半部 -->
        <rect x="135" y="124" width="90" height="136" fill="#F2DEC0" stroke="#000" stroke-width="1.2"/>
        <text x="180" y="155" font-family="{f_sans}" font-size="9" font-weight="900" text-anchor="middle">双卷归档封箱签</text>
        <rect x="143" y="166" width="74" height="36" fill="none" stroke="#000" stroke-width="1.0"/>
      </g>

      <!-- 前立面跨盖封箱贴下半部 + 左侧防压贴 -->
      <g transform="{fr_m}">
        <rect x="135" y="0" width="90" height="72" fill="#EBD3AF" stroke="#000" stroke-width="1.2"/>
        <rect x="141" y="12" width="78" height="12" fill="#000"/>
        <text x="180" y="21" font-family="{f_mono}" font-size="6.8" font-weight="900" fill="#FFF" text-anchor="middle">SECURITY SEAL</text>
        <text x="180" y="42" font-family="{f_mono}" font-size="11" font-weight="900" text-anchor="middle">NO.01/10</text>
        <rect x="20" y="10" width="96" height="60" fill="#F5E6CE" stroke="#000" stroke-width="1.0"/>
        <text x="68" y="44" font-family="{f_sans}" font-size="8.2" font-weight="900" text-anchor="middle">精密活页资料·防潮勿压</text>
      </g>

      <!-- 左侧壁层高标尺贴 -->
      <g transform="{lf_m}">
        <rect x="80" y="10" width="100" height="60" fill="#F5E6CE" stroke="#000" stroke-width="1.1"/>
        <text x="88" y="34" font-family="{f_mono}" font-size="8.5" font-weight="900">PREP</text>
        <text x="88" y="50" font-family="{f_mono}" font-size="6.8" font-weight="800">Z: 75MM</text>
        <line x1="136" y1="10" x2="136" y2="70" stroke="#000" stroke-width="0.9"/>
        <text x="140" y="24" font-family="{f_mono}" font-size="5.6" font-weight="800">▲ 15MM TRAY</text>
        <text x="140" y="44" font-family="{f_mono}" font-size="5.6" font-weight="800">■ VOL.02</text>
        <text x="140" y="63" font-family="{f_mono}" font-size="5.6" font-weight="800">■ VOL.01</text>
      </g>
    </svg>
    """

    # Page 2 SVG: 1000×1000×15mm 黑色珍珠棉 10 盒双本内胆零废料排样图 + 346×252×75mm 内舱立式防撞墙示意图
    epe_svg = f"""
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 780 315" style="width:100%;height:auto;display:block;">
      <!-- 左：1000×1000mm 整张黑色珍珠棉 10 盒排样图 -->
      <text x="10" y="18" font-family="{f_sans}" font-size="10.8" font-weight="800">A. 1m×1m×1.5cm 珍珠棉 → 10 套双本内胆排样图</text>
      <text x="10" y="31" font-family="{f_mono}" font-size="6.6" font-weight="700" fill="#444">1000×1000×15MM // 10 TRAYS + 20 END WALLS</text>

      <g transform="translate(18, 44)">
        <!-- 1000×1000 缩放 0.25 -> 250 × 250 -->
        <rect x="0" y="0" width="250" height="250" fill="#222" stroke="#000" stroke-width="1.6"/>
        <!-- 左 688mm (172px) × 4行 (每行 250mm = 62.5px) = 8 块一体式顶托盘 (344×250mm) -->
        {"".join(
            f'<g>'
            f'<rect x="{col*86}" y="{row*62.5}" width="86" height="62.5" fill="#2B2B2B" stroke="#FFF" stroke-width="0.8"/>'
            f'<rect x="{col*86 + 10}" y="{row*62.5 + 12}" width="26.5" height="37.2" fill="#FFF"/>'
            f'<rect x="{col*86 + 43}" y="{row*62.5 + 12}" width="26.5" height="37.2" fill="#FFF"/>'
            f'<text x="{col*86 + 43}" y="{row*62.5 + 9}" font-family="{f_mono}" font-size="5.5" font-weight="800" fill="#FFF" text-anchor="middle">TRAY #{row*2+col+1:02d} (344×250)</text>'
            f'</g>'
            for row in range(4) for col in range(2)
        )}
        <!-- 右侧剩余 312 × 1000mm (78px × 250px) -->
        <rect x="172" y="0" width="78" height="125" fill="#3A3A3A" stroke="#FFF" stroke-width="0.8"/>
        <text x="211" y="55" font-family="{f_sans}" font-size="6.8" font-weight="800" fill="#FFF" text-anchor="middle">TRAY #09 &amp; #10</text>
        <text x="211" y="68" font-family="{f_mono}" font-size="5.8" font-weight="700" fill="#DDD" text-anchor="middle">(双拼顶层托盘×2)</text>

        <rect x="172" y="125" width="78" height="125" fill="#1A1A1A" stroke="#FFF" stroke-width="0.8"/>
        <text x="211" y="176" font-family="{f_sans}" font-size="6.8" font-weight="800" fill="#FFF" text-anchor="middle">20 块左右立式护脊墙</text>
        <text x="211" y="190" font-family="{f_mono}" font-size="5.8" font-weight="700" fill="#DDD" text-anchor="middle">230 × 55 × 15 mm</text>
        <text x="211" y="205" font-family="{f_sans}" font-size="6.0" font-weight="700" fill="#BBB" text-anchor="middle">(连同左区挖出的20块白芯</text>
        <text x="211" y="216" font-family="{f_sans}" font-size="6.0" font-weight="700" fill="#BBB" text-anchor="middle">切出全部前后10mm限位条)</text>
      </g>

      <!-- 右：36×26×8cm 现货盒底层“原厚 15mm 立插护脊墙”俯视与剖面装配图 -->
      <text x="320" y="18" font-family="{f_sans}" font-size="10.8" font-weight="800">B. 现货 36×26×8cm 盒内（净 346×252×75mm）免削薄立式防撞装配图</text>
      <text x="320" y="31" font-family="{f_mono}" font-size="6.6" font-weight="700" fill="#444">NATURAL 15MM STANDING END-WALLS // ZERO FOAM SPLITTING REQUIRED</text>

      <g transform="translate(325, 48)">
        <!-- 盒底俯视图 346×252mm (按 1.15x 缩放 = 398 × 242 -> 用 1.0x: 346 × 242) -->
        <rect x="0" y="0" width="420" height="242" fill="#E5D3B7" stroke="#000" stroke-width="1.6"/>
        <rect x="12" y="12" width="396" height="218" fill="#FFF" stroke="#000" stroke-width="1.1"/>

        <!-- 左右两块原厚 15mm 珍珠棉立放墙 (230×55×15mm) -->
        <rect x="15" y="24" width="18" height="194" fill="#222"/>
        <rect x="387" y="24" width="18" height="194" fill="#222"/>

        <!-- 前后两根 10mm 限位条 -->
        <rect x="36" y="13" width="348" height="10" fill="#222"/>
        <rect x="36" y="219" width="348" height="10" fill="#222"/>

        <!-- 中央双叠 310×230mm A4 活页本 -->
        <rect x="36" y="25" width="348" height="192" fill="#F4F1EA" stroke="#000" stroke-width="1.3"/>
        <text x="210" y="106" font-family="{f_sans}" font-size="11" font-weight="900" text-anchor="middle">2 × A4 30孔活页本错脊叠放区</text>
        <text x="210" y="124" font-family="{f_mono}" font-size="8.5" font-weight="800" text-anchor="middle">310 (L) × 230 (W) × 55.0 (H) MM</text>
        <text x="210" y="144" font-family="{f_sans}" font-size="8.0" font-weight="700" fill="#333" text-anchor="middle">下册环扣朝左 + 上册环扣朝右 + 底部压 25mm 黑色提书织带</text>

        <!-- 尺寸精算标注 -->
        <text x="24" y="121" font-family="{f_mono}" font-size="6.8" font-weight="800" fill="#FFF" text-anchor="middle" transform="rotate(-90 24 121)">15MM 原厚立放护墙</text>
        <text x="396" y="121" font-family="{f_mono}" font-size="6.8" font-weight="800" fill="#FFF" text-anchor="middle" transform="rotate(90 396 121)">15MM 原厚立放护墙</text>
        <text x="210" y="20" font-family="{f_mono}" font-size="6.2" font-weight="800" fill="#FFF" text-anchor="middle">后沿 10×15MM 珍珠棉限位轨（芯材切条复用）</text>
        <text x="210" y="226.5" font-family="{f_mono}" font-size="6.2" font-weight="800" fill="#FFF" text-anchor="middle">前沿 10×15MM 珍珠棉限位轨（芯材切条复用）</text>
      </g>
    </svg>
    """

    html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"/><style>{GUIDE_CSS}</style></head>
<body>
  <!-- PAGE 1 -->
  <div class="sheet">
    <div class="hdr">
      <div style="display:flex;align-items:center;gap:3mm;">
        <span class="prep-blk mono">PREP</span>
        <div>
          <div style="font-size:12.2pt;font-weight:800;white-space:nowrap;">零刀模费标准化方案：现货公版 36×26×8cm 飞机盒改造与丝印总图</div>
          <div class="mono" style="font-size:7.2pt;font-weight:700;color:#4D4D4D;">ZERO-MOLD-FEE OFF-THE-SHELF SOLUTION // STD 360×260×80MM CORRUGATED BOX + A4 KRAFT ARMOR</div>
        </div>
      </div>
      <div class="mono" style="text-align:right;font-size:7.5pt;font-weight:800;">
        <div>STD-BOX: 36×26×8 CM</div>
        <div>SHEET 01 / 02</div>
      </div>
    </div>

    <div style="display:flex;gap:7mm;flex:1;align-items:center;margin:2.5mm 0;">
      <div style="width:55%;border:0.35mm solid #000;padding:3mm;background:#FAF9F6;">
        {iso_armor_svg}
      </div>
      <div style="width:45%;display:flex;flex-direction:column;gap:2.8mm;">
        <div class="card">
          <div class="card-h"><span>01 / 为什么选公版 36×26×8cm 现货盒？</span><span class="mono">COST &amp; FIT</span></div>
          <table class="kv">
            <tr><td style="width:36%;font-weight:700;">开模与起订门槛</td><td style="font-weight:800;">0 元刀模费 · 10–20 个即可零售包邮（单盒仅 ¥1.8–2.5）</td></tr>
            <tr><td style="font-weight:700;">实测盒内净空</td><td class="mono" style="font-weight:800;">约 346 (长) × 252 (宽) × 75.0 (高) mm</td></tr>
            <tr><td style="font-weight:700;">Z 轴高度契合度</td><td style="font-weight:800;">双本 <span class="mono">55mm</span> + 织带隔页 <span class="mono">2.5mm</span> + 珍珠棉顶托盘 <span class="mono">15mm</span> + 信函余量 <span class="mono">2.5mm</span> = <strong>75.0mm</strong></td></tr>
            <tr><td style="font-weight:700;">XY 平面免削薄优势</td><td style="font-weight:800;"><span class="mono">346 - 310 = 36mm</span>，左右刚好<strong>直接竖立插入 15mm 原厚珍珠棉</strong>护住环扣！</td></tr>
            <tr><td style="font-weight:700;">淘宝/1688 选购词</td><td style="font-weight:800;">搜“<strong>飞机盒 36*26*8 特硬</strong>”（选 K3K/加硬 E 瓦或 B 瓦，勿买软质普硬）</td></tr>
          </table>
        </div>

        <div class="card" style="background:#F3F3F3;padding:2.2mm 3.0mm;">
          <div class="card-h" style="margin-bottom:1.1mm;"><span>02 / 两种低成本外观落地路径（均 100% 脱敏零敏感词）</span><span class="mono">2 PATHS</span></div>
          <div style="font-size:7.0pt;line-height:1.42;">
            • <strong>路径 A（0 元制版 · 自家 MP-2014 不干胶直印贴装）：</strong>每盒仅用 <strong>2 张 A4 浅色牛皮不干胶</strong>——1 张横版直贴顶盖（<span class="mono">prep_std36x26x8_top_plate_a4.pdf</span>，免裁切自带匀称牛皮留边），1 张竖版裁出书脊贴、左右层高贴与 8cm 跨盖封箱贴（<span class="mono">prep_std36x26x8_side_spine_seal_a4.pdf</span>）。<br/>
            • <strong>路径 B（工厂公版单黑丝印 · 约 ¥40–60 网版费）：</strong>直接买素面现货盒让店家加印单黑丝印，直接将顶盖 PDF（版心 <span class="mono">272×191mm</span>，距折线均 &gt;30mm）发给客服晒网版即可。
          </div>
        </div>
      </div>
    </div>

    <div class="ftr mono">
      <span>PREP STANDARDIZED OFF-THE-SHELF PACKAGING · ZERO DIE-MOLD COST</span>
      <span>KEEP CALM · STAY ANCHORED · STAY SAFE</span>
    </div>
  </div>

  <!-- PAGE 2 -->
  <div class="sheet">
    <div class="hdr">
      <div style="display:flex;align-items:center;gap:3mm;">
        <span class="prep-blk mono">PREP</span>
        <div>
          <div style="font-size:12.2pt;font-weight:800;white-space:nowrap;">现有 1m×1m×1.5cm 黑色珍珠棉 → 10 套双本盒内胆裁切与装配图</div>
          <div class="mono" style="font-size:7.2pt;font-weight:700;color:#4D4D4D;">1000×1000×15MM EPE CUTTING LAYOUT FOR 10 DUAL-BINDER KITS (20 BINDERS TOTAL)</div>
        </div>
      </div>
      <div class="mono" style="text-align:right;font-size:7.5pt;font-weight:800;">
        <div>1 SHEET = 10 DUAL BOXES</div>
        <div>SHEET 02 / 02</div>
      </div>
    </div>

    <div style="margin:2mm 0;">
      {epe_svg}
    </div>

    <div style="display:flex;gap:5mm;">
      <div class="card" style="flex:1;font-size:7.3pt;line-height:1.45;">
        <strong>① 顶层双槽托盘尺寸（344 × 250 × 15 mm）：</strong><br/>
        比公版盒内径（<span class="mono">346×252mm</span>）单边小 <span class="mono">1mm</span>，顺滑平放于两本活页本上方，手指一勾指扣槽即可整盘端出下层活页本。
      </div>
      <div class="card" style="flex:1;font-size:7.3pt;line-height:1.45;">
        <strong>② 左右“原厚立放”防撞墙（230 × 55 × 15 mm × 2）：</strong><br/>
        直接利用珍珠棉原生 <span class="mono">15mm</span> 厚度竖立贴于盒底左右两端，无需费力削薄，<span class="mono">310 + 15 + 15 = 340mm</span>（留 <span class="mono">6mm</span> 取放与织带余量）。
      </div>
      <div class="card" style="flex:1;font-size:7.3pt;line-height:1.45;">
        <strong>③ 盒盖内壁 100% 兼容既有内铭牌：</strong><br/>
        已印好的 A4 横版《盒盖内侧技术铭牌》（<span class="mono">297×210mm</span>）可直接居中贴于 <span class="mono">346×252mm</span> 上盖内侧，无需重排重印！
      </div>
    </div>

    <div class="ftr mono">
      <span>20 BINDERS = 10 DUAL-VOLUME ARCHIVE BOXES · 100% COMPATIBLE WITH EXISTING A4/A6 PRINT ASSETS</span>
      <span>SHEET 02 / 02</span>
    </div>
  </div>
</body>
</html>
"""
    doc = HTML(string=html_doc).render()
    if len(doc.pages) != 2:
        raise RuntimeError(f"Expected 2 pages, got {len(doc.pages)}")
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    doc.write_pdf(str(out_pdf))
    print(f"Generated {out_pdf} (2 A4 landscape pages)")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="生成零刀模费公版 36×26×8cm 现货飞机盒双活页本改造贴组与工程图册（输出至 dist/）"
    )
    parser.add_argument("--count", type=int, default=10, help="双本装套数（默认 10 套 = 容纳 20 本活页本）")
    parser.add_argument("--blank", action="store_true", help="仅生成 1 套编号留空通用版")
    parser.add_argument("--out-dir", type=Path, default=Path("dist/04_历史与备选包装方案/B_双本盒_公版36x26x8cm免开模方案"), help="输出目录")
    args = parser.parse_args()

    sticker_dir = args.out_dir / "A_素面盒自印不干胶贴装版"
    sticker_dir.mkdir(parents=True, exist_ok=True)
    build_top_plate_pdf(args.count, args.blank, sticker_dir / "prep_std36x26x8_top_plate_a4.pdf")
    build_side_spine_seal_pdf(args.count, args.blank, sticker_dir / "prep_std36x26x8_side_spine_seal_a4.pdf")
    build_engineering_guide_pdf(args.out_dir / "prep_std36x26x8_engineering_guide.pdf")


if __name__ == "__main__":
    main()
