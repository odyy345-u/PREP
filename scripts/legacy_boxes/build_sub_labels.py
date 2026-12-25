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
A4 浅色牛皮不干胶【盒内子件封装与外箱无敏防压联拼贴】批量生成脚本
DOC.ID: PREP-REV01-SUB

版面规格：
- 页面：A4 竖版（210 × 297 mm），纯黑油墨 + 透明底色（专为浅色牛皮不干胶设计）
- 拼版：每张 A4 联拼 2 套完整盒内/盒外子标签（15 套仅需 8 张 A4，20 套仅需 10 张 A4）
- 每套包含 4 枚精密裁切标签：
  1. SUB-01 内页防潮包跨口封签（194 × 46 mm）：版本勾选（182P/146P）+ 配额号 + 分3叠装订防撕裂警示
  2. SUB-02 附录 C 图卡束口封签（100 × 50 mm）：13 张防水 PVC 图形引导卡标识
  3. SUB-04 飞机盒外盖防压防潮角标（90 × 50 mm）：严格去敏感词（零“多意识体/危机”字样），保护收件与居家隐私
  4. SUB-03 30孔活页夹可选书脊识别贴（外载具卡 194 × 28 mm，内含 154 × 17 mm 半切/沿线剪书脊贴；保留底纸随盒附赠，供持有者自主决定是否启用或保持空白封面伪装）
"""

import argparse
from html import escape
from pathlib import Path
from weasyprint import HTML


def make_hazard_svg(
    width_mm: float = 186.0,
    height_mm: float = 2.2,
    stripe_w: float = 1.4,
    period: float = 3.6,
) -> str:
    """生成纯矢量 SVG 45° 警戒斜纹条（数学精确裁切多边形顶点）。"""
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
        f'<rect x="0" y="0" width="{width_mm}" height="0.24" fill="#000000"/>'
        f'<rect x="0" y="{h - 0.24:.2f}" width="{width_mm}" height="0.24" fill="#000000"/>'
        f'</svg>'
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
  font-family: "Inter", "Adwaita Sans", "Sarasa Gothic SC", "更纱黑体 SC", "方正黑体_GBK", "Noto Sans CJK SC", sans-serif;
  color: #000000;
  background: transparent;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}

.mono {
  font-family: "Adwaita Mono", "JetBrains Mono", "Sarasa Mono SC", monospace;
}

.page {
  width: 210mm;
  height: 297mm;
  padding: 7.5mm 8mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  page-break-after: always;
}

.page:last-child {
  page-break-after: auto;
}

.kit-set {
  width: 194mm;
  height: 136mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.kit-set.empty {
  visibility: hidden;
}

.mid-divider {
  width: 194mm;
  display: flex;
  align-items: center;
  gap: 2.5mm;
}

.mid-divider::before,
.mid-divider::after {
  content: "";
  flex: 1;
  border-top: 0.35mm dashed #000000;
}

.mid-divider span {
  font-size: 6.2pt;
  font-weight: 800;
  letter-spacing: 0.06em;
  white-space: nowrap;
}

/* 通用裁切框与四角准星 */
.sticker {
  border: 0.25mm dashed #444444;
  position: relative;
  overflow: hidden;
}

.crop {
  position: absolute;
  width: 2.3mm;
  height: 2.3mm;
  border-color: #000000;
  border-style: solid;
  z-index: 5;
}
.crop.tl { top: 0; left: 0; border-width: 0.42mm 0 0 0.42mm; }
.crop.tr { top: 0; right: 0; border-width: 0.42mm 0.42mm 0 0; }
.crop.bl { bottom: 0; left: 0; border-width: 0 0 0.42mm 0.42mm; }
.crop.br { bottom: 0; right: 0; border-width: 0 0.42mm 0.42mm 0; }

.badge-prep {
  background: #000000;
  color: #FFFFFF;
  font-weight: 800;
  letter-spacing: 0.08em;
  padding: 0.35mm 1.8mm;
  font-size: 8.5pt;
}

.chk-inline {
  display: inline-block;
  width: 3.0mm;
  height: 3.0mm;
  border: 0.45mm solid #000000;
  vertical-align: -0.45mm;
  margin-right: 1.2mm;
}

/* 1. SUB-01 内页防潮包跨口封签 (194 × 46 mm) */
.sub-01 {
  width: 194mm;
  height: 46mm;
  padding: 2.6mm 3.8mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.s01-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 0.55mm solid #000000;
  padding-bottom: 1.1mm;
}

.s01-title-group {
  display: flex;
  align-items: center;
  gap: 2.2mm;
  white-space: nowrap;
}

.s01-title {
  font-size: 10.2pt;
  font-weight: 900;
  letter-spacing: 0.02em;
  white-space: nowrap;
}

.s01-meta {
  font-size: 7.4pt;
  font-weight: 800;
  display: flex;
  align-items: center;
  gap: 2.2mm;
  white-space: nowrap;
}

.s01-quota {
  border: 0.42mm solid #000000;
  padding: 0.3mm 1.8mm;
  font-size: 8.0pt;
  font-weight: 900;
  white-space: nowrap;
}

.hz-line {
  width: 100%;
  height: 2.2mm;
  line-height: 0;
}

.hz-line svg {
  width: 100%;
  height: 100%;
  display: block;
}

.s01-mid {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.8mm 0;
}

.s01-editions {
  font-size: 7.8pt;
  font-weight: 800;
  display: flex;
  gap: 4.5mm;
  white-space: nowrap;
}

.s01-spec {
  font-size: 6.9pt;
  font-weight: 700;
  white-space: nowrap;
}

.s01-warn {
  border: 0.45mm solid #000000;
  padding: 1.1mm 2.2mm;
  font-size: 7.6pt;
  font-weight: 800;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

/* 第二排：左 SUB-02 (100 × 52 mm) + 右 SUB-04 (90 × 52 mm) */
.row-mid {
  width: 194mm;
  height: 52mm;
  display: flex;
  justify-content: space-between;
}

.sub-02 {
  width: 100mm;
  height: 52mm;
  padding: 2.6mm 3.5mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.s02-hdr {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 0.5mm solid #000000;
  padding-bottom: 1.0mm;
}

.s02-name {
  font-size: 10.2pt;
  font-weight: 900;
  margin-top: 0.8mm;
}

.s02-sub {
  font-size: 7.2pt;
  font-weight: 800;
  letter-spacing: 0.03em;
  margin-top: 0.3mm;
}

.s02-desc {
  font-size: 7.3pt;
  font-weight: 700;
  line-height: 1.38;
  border-left: 0.9mm solid #000000;
  padding-left: 2.0mm;
}

.s02-ftr {
  border-top: 0.4mm solid #000000;
  padding-top: 0.9mm;
  display: flex;
  justify-content: space-between;
  font-size: 6.4pt;
  font-weight: 800;
}

/* SUB-04 飞机盒外盖无敏感词物流防压角标 (90 × 52 mm) */
.sub-04 {
  width: 90mm;
  height: 52mm;
  padding: 2.6mm 3.5mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.s04-banner {
  background: #000000;
  color: #FFFFFF;
  padding: 0.9mm 2.0mm;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 7.0pt;
  font-weight: 800;
  letter-spacing: 0.05em;
}

.s04-main {
  border: 0.55mm solid #000000;
  padding: 1.8mm 2.2mm;
  text-align: center;
}

.s04-big {
  font-size: 12.5pt;
  font-weight: 900;
  letter-spacing: 0.06em;
  line-height: 1.22;
}

.s04-en {
  font-size: 6.3pt;
  font-weight: 800;
  letter-spacing: 0.05em;
  margin-top: 0.8mm;
  border-top: 0.3mm solid #000000;
  padding-top: 0.6mm;
}

.s04-tags {
  display: flex;
  justify-content: space-between;
  font-size: 6.8pt;
  font-weight: 800;
}

.s04-pill {
  border: 0.38mm solid #000000;
  padding: 0.3mm 1.5mm;
}

/* 第三排：SUB-03 随盒附赠可选活页夹书脊贴 (外载具卡 194 × 31 mm) */
.sub-03-carrier {
  width: 194mm;
  height: 31mm;
  padding: 2.2mm 3.8mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.s03-guide {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  font-size: 6.7pt;
  font-weight: 800;
}

.spine-diecut {
  width: 186.4mm;
  height: 17.5mm;
  border: 0.45mm solid #000000;
  padding: 0 3.2mm;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.spine-left {
  display: flex;
  align-items: center;
  gap: 2.2mm;
  white-space: nowrap;
}

.spine-title {
  font-size: 8.8pt;
  font-weight: 900;
  letter-spacing: 0.04em;
  white-space: nowrap;
}

.spine-sub {
  font-size: 7.0pt;
  font-weight: 800;
  letter-spacing: 0.02em;
  white-space: nowrap;
}

.spine-right {
  display: flex;
  align-items: center;
  gap: 2.2mm;
  font-size: 7.4pt;
  font-weight: 800;
  white-space: nowrap;
}

.spine-box {
  border: 0.4mm solid #000000;
  padding: 0.35mm 1.8mm;
  white-space: nowrap;
}
"""


def render_kit_set(serial_str: str, hz_wide: str, hz_narrow: str) -> str:
    return f"""
    <div class="kit-set">
      <!-- 1. SUB-01 内页防潮包跨口封签 -->
      <div class="sticker sub-01">
        <div class="crop tl"></div><div class="crop tr"></div>
        <div class="crop bl"></div><div class="crop br"></div>

        <div class="s01-top">
          <div class="s01-title-group">
            <span class="badge-prep mono">PREP</span>
            <span class="s01-title">活页内页独立防潮包 · 封口核验签</span>
          </div>
          <div class="s01-meta mono">
            <span>ITEM-01A // 30-HOLE SHEETS</span>
            <span class="s01-quota">{escape(serial_str)}</span>
          </div>
        </div>

        <div class="hz-line">{hz_wide}</div>

        <div class="s01-mid">
          <div class="s01-editions">
            <span><span class="chk-inline"></span>完整版 FULL（182P / 91张）</span>
            <span><span class="chk-inline"></span>精简版 STREAMLINED（146P / 73张）</span>
          </div>
          <span class="s01-spec mono">80G CREAM DOWLING PAPER · A4</span>
        </div>

        <div class="s01-warn">
          <span>▲ 防孔位撕裂分离封装：拆封后请<strong>分 3 叠依次套入活页夹环扣</strong>，切勿单次整本硬塞！</span>
          <span class="mono">DO NOT FORCE ALL AT ONCE</span>
        </div>
      </div>

      <!-- 2. 中排：左 SUB-02 图卡包封签 + 右 SUB-04 外箱无敏防压贴 -->
      <div class="row-mid">
        <div class="sticker sub-02">
          <div class="crop tl"></div><div class="crop tr"></div>
          <div class="crop bl"></div><div class="crop br"></div>

          <div>
            <div class="s02-hdr">
              <span class="badge-prep mono">PREP</span>
              <span class="mono" style="font-size:7.2pt;font-weight:800;">ITEM-02 // PVC DECK</span>
            </div>
            <div class="s02-name">附录 C 实体塑料图形引导卡</div>
            <div class="s02-sub mono">C-01 ~ C-13 · 13 CARDS · 100×140MM WATERPROOF</div>
          </div>

          <div class="s02-desc">
            专供重度解离、严重脑雾或短暂失语状态下零长句阅读兜底；拆封后建议置于书桌、床头或随身包顺手易取处。
          </div>

          <div class="s02-ftr mono">
            <span>BATCH: {escape(serial_str)}</span>
            <span>KEEP ACCESSIBLE · CC BY-NC-SA 4.0</span>
          </div>
        </div>

        <!-- SUB-04 外箱防压贴（严格零敏感词，保护收件人隐私） -->
        <div class="sticker sub-04">
          <div class="crop tl"></div><div class="crop tr"></div>
          <div class="crop bl"></div><div class="crop br"></div>

          <div class="s04-banner mono">
            <span>HANDLING SPECIFICATION</span>
            <span>DOC-KIT // REV 01</span>
          </div>

          <div class="hz-line">{hz_narrow}</div>

          <div class="s04-main">
            <div class="s04-big">精密活页纸品 · 防潮勿压</div>
            <div class="s04-en mono">PRECISION LOOSE-LEAF PAPERWORK · DO NOT BEND</div>
          </div>

          <div class="s04-tags">
            <span class="s04-pill">■ 严禁重压折弯</span>
            <span class="s04-pill">■ 防雨雪防潮湿</span>
            <span class="s04-pill mono">KEEP FLAT &amp; DRY</span>
          </div>
        </div>
      </div>

      <!-- 3. SUB-03 活页夹可选书脊识别贴（连底纸裁下随盒附赠） -->
      <div class="sticker sub-03-carrier">
        <div class="crop tl"></div><div class="crop tr"></div>
        <div class="crop bl"></div><div class="crop br"></div>

        <div class="s03-guide">
          <span>✂ 随盒附赠【可选活页夹书脊贴】（封装时请连同外框底纸整块剪下放入盒内，切勿替持有者预贴！）</span>
          <span class="mono">隐私提示：与不知情者同住请勿粘贴，保持普通空白外壳</span>
        </div>

        <div class="spine-diecut">
          <div class="spine-left">
            <span class="badge-prep mono">PREP</span>
            <span class="spine-title mono">REFERENCE MANUAL // REV 01</span>
            <span class="spine-sub">应急协议活页本（沿实线黑框剪下揭贴书脊）</span>
          </div>
          <div class="spine-right mono">
            <span>30-RING A4</span>
            <span class="spine-box">{escape(serial_str)}</span>
          </div>
        </div>
      </div>
    </div>
    """


def main() -> None:
    parser = argparse.ArgumentParser(
        description="生成 PREP REV 01 A4 浅色牛皮不干胶子件封装与外箱防压联拼贴 PDF（每页 2 套）"
    )
    parser.add_argument("--count", type=int, default=15, help="套组总数（默认 15 套，共 8 页 A4）")
    parser.add_argument("--blank", action="store_true", help="仅生成 1 页编号留空通用版（含 2 套）")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("dist/04_历史与备选包装方案/A_单本盒不干胶套件_34x26x6cm/prep_sub_labels_kraft_a4_2up.pdf"),
        help="输出 PDF 路径",
    )
    args = parser.parse_args()

    hz_wide = make_hazard_svg(width_mm=186.4, height_mm=2.2, stripe_w=1.4, period=3.6)
    hz_narrow = make_hazard_svg(width_mm=83.0, height_mm=2.2, stripe_w=1.4, period=3.6)

    sets: list[str] = []
    if args.blank:
        serial = f"NO. [  /{args.count:02d}]"
        sets = [render_kit_set(serial, hz_wide, hz_narrow)] * 2
    else:
        for i in range(1, args.count + 1):
            serial = f"NO. {i:02d}/{args.count:02d}"
            sets.append(render_kit_set(serial, hz_wide, hz_narrow))

    pages_html: list[str] = []
    for idx in range(0, len(sets), 2):
        top = sets[idx]
        bot = sets[idx + 1] if idx + 1 < len(sets) else '<div class="kit-set empty"></div>'
        pages_html.append(
            f"""
            <div class="page">
              {top}
              <div class="mid-divider mono"><span>✂ SHEET CENTER CUT LINE // 沿此虚线横向一分为二（每半页对应 1 盒全套子签） ✂</span></div>
              {bot}
            </div>
            """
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
    print(f"Generated {args.output} ({len(doc.pages)} A4 portrait page(s), {args.count if not args.blank else 2} kit set(s))")


if __name__ == "__main__":
    main()
