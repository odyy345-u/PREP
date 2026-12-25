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
06 号商家定制盒（360×257×85mm · 5层E瓦）专用【C 型三面跨底缝脱敏封箱贴】生成脚本

精准匹配盒体三面封口物理路径（总长严格 200.0mm，A4 横版 3 拼，单枚 90 × 200 mm）：
- 第 1 段（0 ~ 55.0 mm）：贴于盒盖顶面前缘 55mm `C-WRAP SEAL ZONE`（品牌徽标 + 核验签字 + 折贴提示）
- 第 1 道折线（距顶 55.0 mm）：精准对准盒盖前折线向下折 90°
- 第 2 段（55.0 ~ 140.0 mm，长 85.0 mm）：完整覆盖 85mm 前开启立面（脱敏档案箱铭牌 + 配额编号 + Code 39 矢量条码 + 撕毁无效标语）
- 第 2 道折线 / 真正开盖防拆撕裂线（距顶 140.0 mm）：精准对准前立面最底边与盒底交界的真正开盖缝！
- 第 3 段（140.0 ~ 200.0 mm，长 60.0 mm）：折贴于盒底 `BOTTOM SEAL LOCK ZONE (60MM)` 牢牢锁死箱口（附开源仓二维码与格言）

全签 100% 遵循克制脱敏工业风（零“多意识体/危机”敏感汉字），纯黑 K100 矢量油墨直印浅色牛皮不干胶。
"""

import argparse
from html import escape
from pathlib import Path
import segno
from weasyprint import HTML

DEFAULT_URL = "https://openlist.odyy345.com/PREP"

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


def make_hazard_svg(width_mm: float = 82.4, height_mm: float = 2.8, stripe_w: float = 1.8, period: float = 4.2) -> str:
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
        f'<rect x="0" y="0" width="{width_mm}" height="0.26" fill="#000000"/>'
        f'<rect x="0" y="{h - 0.26:.2f}" width="{width_mm}" height="0.26" fill="#000000"/>'
        f'</svg>'
    )


def make_qr_svg(url: str) -> str:
    qr = segno.make(url, error="m")
    return qr.svg_inline(border=0, dark="#000000", light=None)


CSS = """
@page { size: A4 landscape; margin: 0; }
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: "Sarasa Gothic SC", "更纱黑体 SC", "Sarasa UI SC", "Source Han Sans SC", "思源黑体", "Noto Sans CJK SC", "方正黑体_GBK", sans-serif;
  color: #000000;
  background: transparent;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}
.mono { font-family: "JetBrainsMono Nerd Font", "JetBrains Mono", "Sarasa Mono SC", "Sarasa Gothic SC", "Source Han Sans SC", "Noto Sans CJK SC", sans-serif; }

/* A4 横版 297×210mm，3 枚 90×200mm 竖排并列 */
.page {
  width: 297mm;
  height: 210mm;
  padding: 5mm 8mm;
  display: flex;
  flex-direction: row;
  justify-content: space-between;
  align-items: center;
  page-break-after: always;
}
.page:last-child { page-break-after: auto; }

.seal {
  width: 90mm;
  height: 200mm;
  border: 0.25mm dashed #555555;
  position: relative;
  overflow: hidden;
}
.seal.empty { visibility: hidden; }

.crop {
  position: absolute;
  width: 2.5mm; height: 2.5mm;
  border-color: #000000; border-style: solid;
  z-index: 10;
}
.crop.tl { top: 0; left: 0; border-width: 0.45mm 0 0 0.45mm; }
.crop.tr { top: 0; right: 0; border-width: 0.45mm 0.45mm 0 0; }
.crop.bl { bottom: 0; left: 0; border-width: 0 0 0.45mm 0.45mm; }
.crop.br { bottom: 0; right: 0; border-width: 0 0.45mm 0.45mm 0; }

/* 两条精确物理折线：55.0mm (前折线) 与 140.0mm (前底开盖缝) */
.fold-line {
  position: absolute;
  left: 0; right: 0; height: 0;
  border-top: 0.5mm dashed #000000;
  z-index: 8;
}
.fold-1 { top: 55mm; }
.fold-2 { top: 140mm; border-top-width: 0.65mm; }

.notch-l, .notch-r {
  position: absolute; top: -1.5mm;
  width: 0; height: 0;
  border-top: 1.5mm solid transparent;
  border-bottom: 1.5mm solid transparent;
}
.notch-l { left: 0; border-left: 2.5mm solid #000000; }
.notch-r { right: 0; border-right: 2.5mm solid #000000; }

/* ========== 第 1 段：盒盖顶面前缘 (top: 0, height: 55mm) ========== */
.z-top {
  position: absolute;
  top: 0; left: 0; right: 0; height: 55mm;
  padding: 2.4mm 3.8mm 2.2mm 3.8mm;
  display: flex; flex-direction: column; justify-content: space-between;
}
.t-hdr {
  display: flex; justify-content: space-between; align-items: center;
  border-top: 0.75mm solid #000; padding-top: 1.2mm;
}
.badge-prep {
  background: #000; color: #FFF;
  font-size: 9.5pt; font-weight: 900; letter-spacing: 0.08em;
  padding: 0.4mm 2.2mm;
}
.sign-box {
  border: 0.48mm solid #000;
}
.sign-row {
  border-bottom: 0.32mm solid #000;
  padding: 1.0mm 2.0mm;
  height: 10.5mm;
  font-size: 6.4pt; font-weight: 800;
}
.sign-row:last-child {
  border-bottom: none; height: auto;
  display: flex; justify-content: space-between; align-items: center;
  padding: 1.1mm 2.0mm;
}
.fold-hint {
  text-align: center;
  font-size: 6.0pt; font-weight: 800; letter-spacing: 0.03em;
}

/* ========== 第 2 段：完整 85mm 前开启立面 (top: 55mm, height: 85mm) ========== */
.z-front {
  position: absolute;
  top: 55mm; left: 0; right: 0; height: 85mm;
  padding: 2.8mm 3.8mm 2.6mm 3.8mm;
  display: flex; flex-direction: column; justify-content: space-between;
}
.f-banner {
  background: #000; color: #FFF;
  text-align: center; padding: 1.0mm;
  font-size: 7.4pt; font-weight: 900; letter-spacing: 0.06em;
}
.f-title-box {
  border-bottom: 0.45mm solid #000; padding-bottom: 1.5mm;
}
.f-cn { font-size: 13pt; font-weight: 900; letter-spacing: 0.03em; }
.f-en { font-size: 6.8pt; font-weight: 800; letter-spacing: 0.05em; margin-top: 0.6mm; }
.f-quota {
  display: flex; justify-content: space-between; align-items: center;
  border-top: 0.55mm solid #000; border-bottom: 0.55mm solid #000;
  padding: 1.4mm 0;
}
.f-qnum { font-size: 15.5pt; font-weight: 900; letter-spacing: 0.04em; }
.f-bc svg { width: 100%; height: 6.8mm; display: block; }
.f-bc-txt { text-align: center; font-size: 6.2pt; font-weight: 800; letter-spacing: 0.06em; margin-top: 0.5mm; }
.seam-warn {
  border: 0.45mm solid #000;
  text-align: center; padding: 0.8mm;
  font-size: 6.3pt; font-weight: 900; letter-spacing: 0.04em;
}

/* ========== 第 3 段：盒底锁口区 (top: 140mm, height: 60mm) ========== */
.z-bot {
  position: absolute;
  top: 140mm; left: 0; right: 0; height: 60mm;
  padding: 2.6mm 3.8mm 2.4mm 3.8mm;
  display: flex; flex-direction: column; justify-content: space-between;
}
.b-lock-tag {
  border-bottom: 0.45mm solid #000; padding-bottom: 1.0mm;
  text-align: center; font-size: 6.4pt; font-weight: 900; letter-spacing: 0.05em;
}
.qr-row {
  display: flex; align-items: center; gap: 2.5mm;
}
.qr-box {
  width: 14.5mm; height: 14.5mm;
  border: 0.35mm solid #000; padding: 0.8mm; flex-shrink: 0;
}
.qr-box svg { width: 100%; height: 100%; display: block; }
.qr-meta {
  font-size: 6.3pt; font-weight: 800; line-height: 1.4; word-break: break-all;
}
.motto {
  border-top: 0.5mm solid #000; padding-top: 1.0mm;
  text-align: center; font-size: 6.4pt; font-weight: 900; letter-spacing: 0.06em;
}
"""


def render_seal(idx: int, total: int, rev: str, blank: bool, url: str, qr_svg: str, hz_svg: str) -> str:
    s_str = f"NO. [  /{total:02d}]" if blank else f"NO. {idx:02d}/{total:02d}"
    bc_val = f"PREP-{rev.replace(' ', '')}-{idx:02d}/{total:02d}" if not blank else f"PREP-{rev.replace(' ', '')}-STD"
    bc_svg = make_code39_svg(bc_val)
    return f"""
    <div class="seal">
      <div class="crop tl"></div><div class="crop tr"></div>
      <div class="crop bl"></div><div class="crop br"></div>

      <!-- 第 1 段：顶盖前缘 55.0 mm -->
      <div class="z-top">
        <div>
          <div class="t-hdr mono">
            <span class="badge-prep">PREP</span>
            <span style="font-size:7.6pt;font-weight:900;">{escape(rev)} · C-WRAP SEAL</span>
          </div>
          <div style="margin-top:1.3mm;line-height:0;">{hz_svg}</div>
        </div>

        <div class="sign-box">
          <div class="sign-row">核验人 <span class="mono">/ INSPECTOR</span></div>
          <div class="sign-row">日期 <span class="mono">/ DATE: &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; / &nbsp;&nbsp;&nbsp;&nbsp; / &nbsp;&nbsp;&nbsp;&nbsp;</span></div>
          <div class="sign-row mono" style="font-size:6.8pt;font-weight:900;">
            <span>□ 完好 &nbsp; □ 加固</span>
            <span>PASS · {escape(rev)}</span>
          </div>
        </div>

        <div class="fold-hint mono">▼ FOLD 1 (55MM): FRONT LID CREASE / 对准盒盖前折线 ▼</div>
      </div>

      <div class="fold-line fold-1"><div class="notch-l"></div><div class="notch-r"></div></div>

      <!-- 第 2 段：完整 85.0 mm 前立面 -->
      <div class="z-front">
        <div class="f-banner mono">SECURITY SEAL · 归档箱防拆封条 · 撕毁无效</div>

        <div class="f-title-box">
          <div class="f-cn">双卷活页资料归档箱</div>
          <div class="f-en mono">REFERENCE ARCHIVE // 360×257×85MM (5-PLY EE)</div>
        </div>

        <div class="f-quota">
          <div style="font-size:7.0pt;font-weight:800;line-height:1.25;">ARCHIVE QUOTA<br/>归档单元编号</div>
          <div class="f-qnum mono">{escape(s_str)}</div>
        </div>

        <div class="f-bc">
          {bc_svg}
          <div class="f-bc-txt mono">*{escape(bc_val)}*</div>
        </div>

        <div class="seam-warn mono">✂ FOLD 2 (140MM): OPENING SEAM / 沿底缝划开拆箱 ✂</div>
      </div>

      <div class="fold-line fold-2"><div class="notch-l"></div><div class="notch-r"></div></div>

      <!-- 第 3 段：盒底锁口区 60.0 mm -->
      <div class="z-bot">
        <div class="b-lock-tag mono">▲ BOTTOM LOCK ZONE (60MM) · 贴牢盒底防开启 ▲</div>

        <div class="qr-row">
          <div class="qr-box">{qr_svg}</div>
          <div class="qr-meta mono">
            OPEN SPECIFICATION REPOSITORY<br/>
            <span style="font-size:6.8pt;font-weight:900;">{escape(url)}</span><br/>
            LICENSE: CC BY-NC-SA 4.0
          </div>
        </div>

        <div style="font-size:6.6pt;font-weight:700;line-height:1.35;border-left:0.8mm solid #000;padding-left:2.0mm;">
          精密活页纸品与配套图卡 · 防潮防压勿弯折。完整清点单与使用规程位于盒盖内侧。
        </div>

        <div class="motto mono">KEEP CALM · STAY ANCHORED · STAY SAFE</div>
      </div>
    </div>
    """


def main() -> None:
    parser = argparse.ArgumentParser(
        description="生成 06 号商家定制盒（360×257×85mm）专用 55+85+60=200mm 三段折线 C 型封箱贴（A4 横版 3 拼）"
    )
    parser.add_argument("--count", type=int, default=15, help="封箱贴总数（默认 15 枚 = 5 张 A4）")
    parser.add_argument("--rev", type=str, default="REV 01", help="版本号（默认 REV 01）")
    parser.add_argument("--blank", action="store_true", help="仅生成 1 页编号留空手写版（3 枚）")
    parser.add_argument("--url", type=str, default=DEFAULT_URL, help="二维码网址")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("dist/03_定制双本档案箱量产总包_360x257x85_5层E瓦/02_自家打印_不干胶贴纸与周边贴/prep_vendor_cwrap_seal_55_85_60_a4_3up.pdf"),
        help="输出 PDF 路径",
    )
    args = parser.parse_args()

    qr_svg = make_qr_svg(args.url)
    hz_svg = make_hazard_svg(82.4, 2.8, 1.8, 4.2)

    if args.blank:
        seals = [render_seal(0, args.count, args.rev, True, args.url, qr_svg, hz_svg)] * 3
    else:
        seals = [render_seal(i, args.count, args.rev, False, args.url, qr_svg, hz_svg) for i in range(1, args.count + 1)]

    pages = []
    for i in range(0, len(seals), 3):
        chunk = seals[i : i + 3]
        while len(chunk) < 3:
            chunk.append('<div class="seal empty"></div>')
        pages.append(f'<div class="page">{"".join(chunk)}</div>')

    html = f"<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'/><style>{CSS}</style></head><body>{''.join(pages)}</body></html>"
    doc = HTML(string=html).render()
    if len(doc.pages) != len(pages):
        raise RuntimeError(f"Expected {len(pages)} pages, got {len(doc.pages)}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    doc.write_pdf(str(args.output))
    print(f"Generated {args.output} ({len(doc.pages)} A4 landscape page(s), {len(seals)} C-wrap seal(s))")


if __name__ == "__main__":
    main()
