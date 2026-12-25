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
A4 自粘牛皮纸【竖版跨盖封箱标签 v2】批量生成脚本
适配飞机盒尺寸：34 × 26 × 6 cm（340 × 260 × 60 mm）

v2 改进要点：
1. 全面放大字号：改用 A4 横版 3 拼（单枚 91 × 196 mm，比 v1 宽 34%），全篇字号整体放大 1–3pt，打印清晰易读。
2. 独立放大手写区：将「核验人签字」「封箱日期」「封装状态」独立成加高大格手写区（默认留白方便手写，也可通过参数预填）。
3. 修复警戒带斜线错乱：弃用易在打印机/PDF驱动中渲染异常的 CSS repeating-linear-gradient，改用纯矢量 SVG 精确裁切多边形绘制 45° 斜纹。

版面规格：
- 页面：A4 横版（297 × 210 mm），每页 3 拼（15 份共 5 张 A4）
- 单枚尺寸：91 × 196 mm
  - 上半区（盒盖顶面）：138 mm
  - 折贴/划开线：距顶 138 mm，精准对准飞机盒盖前缘箱缝
  - 下半区（盒身前立面）：58 mm（适配 60mm 盒高，底边留 2mm 防磨损余量）
- 油墨：纯黑油墨、透明底色，直接打印在棕色自粘牛皮纸上
"""

import argparse
from pathlib import Path
import segno
from weasyprint import HTML

DEFAULT_URL = "https://openlist.odyy345.com/PREP"
DEFAULT_DOC_ID = "PREP-REV01-KIT"

# 标准 Code 39 编码表（纯黑矢量条形码）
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
    "-": "nwnnnnwnw", ".": "wwnnnnwnn", " ": "nwwnnnwnn", "$": "nwnwnwnnn",
    "/": "nwnwnnnwn", "+": "nwnnnwnwn", "%": "nnnwnwnwn", "*": "nwnnwnwnn",
}


def make_code39_svg(data: str, height: int = 24) -> str:
    """将字符串渲染为纯黑矢量 Code 39 SVG 条形码。"""
    encoded = f"*{data.upper()}*"
    narrow = 1.0
    wide = 2.6
    gap = 1.0
    x = 0.0
    rects = []

    for ch in encoded:
        pattern = CODE39_MAP.get(ch, CODE39_MAP["-"])
        for idx, elem in enumerate(pattern):
            w = wide if elem == "w" else narrow
            if idx % 2 == 0:
                rects.append(f'<rect x="{x:.2f}" y="0" width="{w:.2f}" height="{height}" fill="#000000"/>')
            x += w
        x += gap

    total_w = x - gap
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total_w:.2f} {height}" '
        f'preserveAspectRatio="none">{"".join(rects)}</svg>'
    )


def make_hazard_svg(width_mm: float = 83.4, height_mm: float = 3.2, stripe_w: float = 2.0, period: float = 4.4) -> str:
    """生成纯矢量 SVG 45° 警戒斜纹条，数学精确裁切多边形顶点（不依赖 CSS 渐变或 clipPath），确保任意打印机零错乱。"""
    polys = []
    h = height_mm
    x = -h
    while x < width_mm + h:
        x0, x1 = x, x + stripe_w
        poly = [(x0, h), (x1, h), (x1 + h, 0.0), (x0 + h, 0.0)]

        def clip_x(pts, bound, keep_ge):
            out = []
            if not pts:
                return out
            for i in range(len(pts)):
                p1 = pts[i]
                p2 = pts[(i + 1) % len(pts)]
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

        poly = clip_x(poly, 0.0, True)
        poly = clip_x(poly, width_mm, False)
        if len(poly) >= 3:
            pts_str = " ".join(f"{px:.2f},{py:.2f}" for px, py in poly)
            polys.append(f'<polygon points="{pts_str}" fill="#000000"/>')
        x += period

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_mm}mm" height="{h}mm" '
        f'viewBox="0 0 {width_mm} {h}">'
        f'{"".join(polys)}'
        f'<rect x="0" y="0" width="{width_mm}" height="0.28" fill="#000000"/>'
        f'<rect x="0" y="{h - 0.28:.2f}" width="{width_mm}" height="0.28" fill="#000000"/>'
        f'</svg>'
    )


def make_qr_svg(url: str) -> str:
    """生成透明底纯黑矢量二维码 SVG。"""
    qr = segno.make(url, error="m")
    return qr.svg_inline(border=0, dark="#000000", light=None)


CSS = """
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
  font-family: "Inter", "Adwaita Sans", "Sarasa Gothic SC", "更纱黑体 SC", "Noto Sans CJK SC", "PingFang SC", sans-serif;
  color: #000000;
  background: transparent;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}

.mono {
  font-family: "Adwaita Mono", "JetBrains Mono", "Sarasa Mono SC", monospace;
}

/* A4 横版 297×210mm，3 枚 91×196mm 竖版标签并排 */
.page {
  width: 297mm;
  height: 210mm;
  padding: 6mm 7.5mm;
  display: flex;
  flex-direction: row;
  justify-content: space-between;
  align-items: flex-start;
  page-break-after: always;
}

.page:last-child {
  page-break-after: auto;
}

.label-wrap {
  width: 91mm;
  height: 196mm;
  border: 0.25mm dashed #555555;
  position: relative;
  overflow: hidden;
}

.label-wrap.empty {
  visibility: hidden;
}

/* 四角裁切十字准星 */
.crop {
  position: absolute;
  width: 2.6mm;
  height: 2.6mm;
  border-color: #000000;
  border-style: solid;
  pointer-events: none;
  z-index: 10;
}
.crop.tl { top: 0; left: 0; border-width: 0.45mm 0 0 0.45mm; }
.crop.tr { top: 0; right: 0; border-width: 0.45mm 0.45mm 0 0; }
.crop.bl { bottom: 0; left: 0; border-width: 0 0 0.45mm 0.45mm; }
.crop.br { bottom: 0; right: 0; border-width: 0 0.45mm 0.45mm 0; }

/* ========== 上半区：盒盖顶面（绝对锁定 top:0, height:138mm） ========== */
.zone-top {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 138mm;
  padding: 2.0mm 3.8mm 2.8mm 3.8mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  overflow: hidden;
}

.top-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-top: 0.75mm solid #000000;
  padding-top: 1.2mm;
}

.prep-badge {
  background: #000000;
  color: #FFFFFF;
  font-size: 10pt;
  font-weight: 800;
  letter-spacing: 0.08em;
  padding: 0.4mm 2.2mm;
}

.doc-id {
  font-size: 8.5pt;
  font-weight: 800;
  letter-spacing: 0.02em;
}

.sub-protocol {
  font-size: 6.6pt;
  font-weight: 700;
  letter-spacing: 0.04em;
  margin-top: 0.8mm;
}

.hazard-svg-wrap {
  margin-top: 1.4mm;
  width: 100%;
  height: 3.2mm;
  line-height: 0;
}

.hazard-svg-wrap svg {
  width: 100%;
  height: 3.2mm;
  display: block;
}

.title-block {
  margin-top: 1.2mm;
  padding-bottom: 1.2mm;
  border-bottom: 0.45mm solid #000000;
}

.title-en-pill {
  display: inline-block;
  border: 0.35mm solid #000000;
  padding: 0.35mm 1.6mm;
  font-size: 6.2pt;
  font-weight: 800;
  letter-spacing: 0.03em;
  margin-bottom: 1.1mm;
}

.title-cn {
  font-size: 14pt;
  font-weight: 900;
  line-height: 1.15;
  letter-spacing: 0.02em;
}

.title-sub {
  font-size: 8.2pt;
  font-weight: 800;
  letter-spacing: 0.06em;
  margin-top: 0.8mm;
}

.meta-grid {
  width: 100%;
  border-collapse: collapse;
  margin-top: 1.0mm;
  border-bottom: 0.45mm solid #000000;
}

.meta-grid td {
  width: 50%;
  padding: 0.7mm 1.2mm;
  vertical-align: top;
}

.meta-grid tr:first-child td {
  border-bottom: 0.25mm solid #000000;
}

.meta-grid td:first-child {
  border-right: 0.25mm solid #000000;
  padding-left: 0;
}

.meta-k {
  font-size: 5.8pt;
  font-weight: 700;
  letter-spacing: 0.04em;
  line-height: 1.1;
}

.meta-v {
  font-size: 7.8pt;
  font-weight: 800;
  margin-top: 0.2mm;
  line-height: 1.15;
}

.sec-block {
  margin-top: 1.2mm;
}

.sec-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  border-bottom: 0.45mm solid #000000;
  padding-bottom: 0.5mm;
  margin-bottom: 1mm;
}

.sec-head-cn {
  font-size: 8.4pt;
  font-weight: 900;
}

.sec-head-en {
  font-size: 6.4pt;
  font-weight: 800;
  letter-spacing: 0.04em;
}

.item-list {
  font-size: 7.5pt;
  font-weight: 700;
  line-height: 1.38;
}

/* ========== 独立放大的手写核验区 ========== */
.signoff-box {
  border: 0.55mm solid #000000;
  margin-top: 0.8mm;
}

.signoff-row {
  border-bottom: 0.35mm solid #000000;
  padding: 1mm 2mm 1.1mm 2mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.signoff-row:last-child {
  border-bottom: none;
}

.signoff-row.write-tall {
  height: 10mm;
}

.signoff-label {
  font-size: 6.5pt;
  font-weight: 800;
  letter-spacing: 0.03em;
  line-height: 1.1;
}

.signoff-val {
  font-size: 10.5pt;
  font-weight: 800;
  letter-spacing: 0.05em;
  line-height: 1.1;
}

.signoff-date-guide {
  font-size: 10pt;
  font-weight: 800;
  letter-spacing: 0.05em;
  line-height: 1.1;
}

.signoff-status-row {
  padding: 1.3mm 2mm;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.status-checks {
  font-size: 8.2pt;
  font-weight: 800;
  white-space: nowrap;
}

.checkbox {
  display: inline-block;
  width: 3.1mm;
  height: 3.1mm;
  border: 0.45mm solid #000000;
  vertical-align: -0.45mm;
  margin-right: 1mm;
}

.pass-tag {
  border: 0.45mm solid #000000;
  padding: 0.35mm 1.5mm;
  font-size: 6.8pt;
  font-weight: 900;
  letter-spacing: 0.05em;
  white-space: nowrap;
}

.quote-box {
  border: 0.35mm solid #000000;
  padding: 1mm 1.5mm;
  font-size: 7pt;
  font-weight: 700;
  line-height: 1.3;
  text-align: center;
}

.fold-hint-top {
  text-align: center;
  font-size: 6.4pt;
  font-weight: 800;
  letter-spacing: 0.03em;
  padding-top: 0.8mm;
}

/* ========== 箱口折贴线 / 划开线（绝对锁定距顶 138mm 处） ========== */
.fold-seam {
  position: absolute;
  top: 138mm;
  left: 0;
  right: 0;
  height: 0;
  border-top: 0.5mm dashed #000000;
  z-index: 5;
}

.fold-notch-l,
.fold-notch-r {
  position: absolute;
  top: -1.6mm;
  width: 0;
  height: 0;
  border-top: 1.6mm solid transparent;
  border-bottom: 1.6mm solid transparent;
}
.fold-notch-l { left: 0; border-left: 2.5mm solid #000000; }
.fold-notch-r { right: 0; border-right: 2.5mm solid #000000; }

/* ========== 下半区：盒身前立面（绝对锁定 top:138mm, height:58mm，适配 60mm 盒高） ========== */
.zone-front {
  position: absolute;
  top: 138mm;
  left: 0;
  right: 0;
  height: 58mm;
  padding: 2.2mm 3.8mm 2.2mm 3.8mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  overflow: hidden;
}

.tear-hint {
  text-align: center;
  font-size: 6.4pt;
  font-weight: 800;
  letter-spacing: 0.04em;
  line-height: 1.1;
}

.seal-banner {
  border: 0.45mm solid #000000;
  text-align: center;
  padding: 0.55mm 1mm;
  font-size: 6.8pt;
  font-weight: 900;
  letter-spacing: 0.04em;
  line-height: 1.15;
}

.quota-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-top: 0.5mm solid #000000;
  border-bottom: 0.5mm solid #000000;
  padding: 0.45mm 0;
}

.quota-label {
  font-size: 6.8pt;
  font-weight: 800;
  line-height: 1.2;
}

.quota-num {
  font-size: 14.5pt;
  font-weight: 900;
  letter-spacing: 0.05em;
  line-height: 1;
}

.barcode-wrap {
  text-align: center;
}

.barcode-wrap svg {
  width: 100%;
  height: 5.0mm;
  display: block;
}

.barcode-text {
  font-size: 6.2pt;
  font-weight: 800;
  letter-spacing: 0.06em;
  margin-top: 0.25mm;
  line-height: 1.1;
}

.qr-row {
  display: flex;
  align-items: center;
}

.qr-box {
  width: 9.6mm;
  height: 9.6mm;
  flex-shrink: 0;
  margin-right: 2mm;
}

.qr-box svg {
  width: 100%;
  height: 100%;
  display: block;
}

.qr-info {
  font-size: 6.2pt;
  line-height: 1.3;
  font-weight: 700;
  word-break: break-all;
}

.qr-url {
  font-weight: 900;
  font-size: 6.6pt;
}

.motto-bar {
  border-top: 0.45mm solid #000000;
  padding-top: 0.5mm;
  text-align: center;
  font-size: 6.4pt;
  font-weight: 900;
  letter-spacing: 0.06em;
  line-height: 1.1;
}
"""


def render_label(
    index: int,
    total: int,
    doc_id: str,
    rev: str,
    issued: str,
    inspector: str,
    seal_date: str,
    url: str,
    qr_svg: str,
    hazard_svg: str,
) -> str:
    serial_str = f"NO. {index:02d}/{total:02d}"
    barcode_val = f"{doc_id}-{index:02d}/{total:02d}"
    barcode_svg = make_code39_svg(barcode_val)

    inspector_html = (
        f'<div class="signoff-val mono">{inspector}</div>'
        if inspector
        else '<div class="signoff-val mono">&nbsp;</div>'
    )
    date_html = (
        f'<div class="signoff-date-guide mono">{seal_date}</div>'
        if seal_date
        else '<div class="signoff-date-guide mono">&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;/&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;/&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;</div>'
    )

    return f"""
    <div class="label-wrap">
      <div class="crop tl"></div>
      <div class="crop tr"></div>
      <div class="crop bl"></div>
      <div class="crop br"></div>

      <!-- 上半区：贴于盒盖顶面（138mm） -->
      <div class="zone-top">
        <div>
          <div class="top-bar mono">
            <span class="prep-badge">PREP</span>
            <span class="doc-id">DOC.ID: {doc_id}</span>
          </div>
          <div class="sub-protocol mono">■ NON-COMMERCIAL OPEN PROTOCOL</div>
          <div class="hazard-svg-wrap">{hazard_svg}</div>

          <div class="title-block">
            <div class="title-en-pill mono">PLURAL RESPONSE &amp; EMERGENCY PROTOCOL</div>
            <div class="title-cn">多意识体危机状态安全协议</div>
            <div class="title-sub">实体应急套组 · 封箱专用标签</div>
          </div>

          <table class="meta-grid mono">
            <tr>
              <td>
                <div class="meta-k">REVISION</div>
                <div class="meta-v">{rev}</div>
              </td>
              <td>
                <div class="meta-k">ISSUED</div>
                <div class="meta-v">{issued if issued.strip() else "&nbsp;"}</div>
              </td>
            </tr>
            <tr>
              <td>
                <div class="meta-k">MAINTAINER</div>
                <div class="meta-v">@odyy345</div>
              </td>
              <td>
                <div class="meta-k">LICENSE</div>
                <div class="meta-v">CC BY-NC-SA 4.0</div>
              </td>
            </tr>
          </table>

          <div class="sec-block">
            <div class="sec-head">
              <span class="sec-head-cn">01 盒内组件核验</span>
              <span class="sec-head-en mono">CONTENTS</span>
            </div>
            <div class="item-list">
              <div>■ 实体活页手册本体 × 1（A4 活页）</div>
              <div>■ 附录C 实体塑料图形引导卡 × 1套</div>
              <div>■ 附录A/B/D 便携与外部沟通页</div>
            </div>
          </div>

          <!-- 独立放大手写区 -->
          <div class="sec-block">
            <div class="sec-head">
              <span class="sec-head-cn">02 封箱核验手写区</span>
              <span class="sec-head-en mono">SIGN-OFF</span>
            </div>
            <div class="signoff-box">
              <div class="signoff-row write-tall">
                <div class="signoff-label">核验人签字 <span class="mono">/ INSPECTOR</span></div>
                {inspector_html}
              </div>
              <div class="signoff-row write-tall">
                <div class="signoff-label">封箱日期 <span class="mono">/ SEAL DATE</span></div>
                {date_html}
              </div>
              <div class="signoff-status-row">
                <div class="status-checks">
                  <span class="checkbox"></span><span>完好</span>&nbsp;&nbsp;&nbsp;
                  <span class="checkbox"></span><span>加固</span>
                </div>
                <div class="pass-tag mono">PASS · {rev}</div>
              </div>
            </div>
          </div>
        </div>

        <div>
          <div class="quote-box">
            “若遇风浪，愿提前写下的文字，能稳稳接住此刻的你。”
          </div>
          <div class="fold-hint-top mono">▼ FOLD AT BOX EDGE / 对准盒盖前缘折贴 ▼</div>
        </div>
      </div>

      <!-- 箱口折线 / 划开线（距顶 138mm） -->
      <div class="fold-seam">
        <div class="fold-notch-l"></div>
        <div class="fold-notch-r"></div>
      </div>

      <!-- 下半区：贴于盒身 60mm 前立面（58mm） -->
      <div class="zone-front">
        <div class="tear-hint mono">✂ TEAR TO OPEN / 沿箱缝划开</div>

        <div class="seal-banner mono">SECURITY SEAL · 封箱专贴 · 撕毁无效</div>

        <div class="quota-row">
          <div class="quota-label">BATCH QUOTA<br/>配额编号</div>
          <div class="quota-num mono">{serial_str}</div>
        </div>

        <div class="barcode-wrap">
          {barcode_svg}
          <div class="barcode-text mono">*{barcode_val}*</div>
        </div>

        <div class="qr-row">
          <div class="qr-box">{qr_svg}</div>
          <div class="qr-info mono">
            DIGITAL REPOSITORY // PREP<br/>
            <span class="qr-url">{url}</span>
          </div>
        </div>

        <div class="motto-bar mono">KEEP CALM · STAY ANCHORED · STAY SAFE</div>
      </div>
    </div>
    """


def build_pdf(
    count: int,
    doc_id: str,
    rev: str,
    issued: str,
    inspector: str,
    seal_date: str,
    url: str,
    output: Path,
) -> None:
    qr_svg = make_qr_svg(url)
    hazard_svg = make_hazard_svg(width_mm=83.4, height_mm=3.2, stripe_w=2.0, period=4.4)

    labels = [
        render_label(i, count, doc_id, rev, issued, inspector, seal_date, url, qr_svg, hazard_svg)
        for i in range(1, count + 1)
    ]

    pages_html = []
    for start in range(0, len(labels), 3):
        chunk = labels[start : start + 3]
        while len(chunk) < 3:
            chunk.append('<div class="label-wrap empty"></div>')
        pages_html.append(f'<div class="page">{"".join(chunk)}</div>')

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
    output.parent.mkdir(parents=True, exist_ok=True)
    HTML(string=html_doc).write_pdf(str(output))
    print(f"Generated {output} ({len(pages_html)} A4 landscape page(s), {count} label(s))")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="生成 PREP (Plural Response & Emergency Protocol) 竖版跨盖封箱标签 v2 PDF（适配 34×26×6cm 飞机盒）"
    )
    parser.add_argument("--count", type=int, default=15, help="总标签数量（默认 15，A4 横版每页 3 拼，共 5 页）")
    parser.add_argument("--doc-id", type=str, default=DEFAULT_DOC_ID, help="文档编号（默认 PREP-REV01-KIT）")
    parser.add_argument("--rev", type=str, default="REV 01", help="修订版本（默认 REV 01）")
    parser.add_argument("--issued", type=str, default="2026.12.24", help="版本发布日期（默认 2026.12.24）")
    parser.add_argument("--inspector", type=str, default="", help="核验人（默认留白方便手写，也可传入如 @odyy345）")
    parser.add_argument("--seal-date", type=str, default="", help="封箱日期（默认留白   /   /   方便手写）")
    parser.add_argument("--url", type=str, default=DEFAULT_URL, help="二维码与数字仓库链接")
    parser.add_argument("-o", "--output", type=Path, default=Path("dist/04_历史与备选包装方案/A_单本盒不干胶套件_34x26x6cm/prep_seal_labels_vertical_v2_a4.pdf"), help="输出 PDF 文件路径")
    args = parser.parse_args()

    build_pdf(
        count=args.count,
        doc_id=args.doc_id,
        rev=args.rev,
        issued=args.issued,
        inspector=args.inspector,
        seal_date=args.seal_date,
        url=args.url,
        output=args.output,
    )


if __name__ == "__main__":
    main()
