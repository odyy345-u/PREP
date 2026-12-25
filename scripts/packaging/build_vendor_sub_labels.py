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
【06 商家定制 5 层 EE 瓦双本盒配套】A4 浅色牛皮不干胶子件与独立裁切双卷书脊联拼贴生成器
严格延续 360×257×85mm 母盒的「瑞士国际网格 × 航空 QRH 工业风」视觉体系：
- 页面：A4 竖版（210 × 297 mm），纯黑 K100 矢量油墨 + 透明底色（专为浅色牛皮不干胶设计）
- 拼版：每张 A4 联拼 2 套完整盒内功能子件贴纸（15 套仅需 8 张 A4）
- 每半页（194 × 138.0 mm）包含：
  1. SUB-01 活页印刷品防潮包 · 封口核验签（194 × 41.5 mm）：黑底反白标题栏 + 45°斜纹刻度尺 + 版本勾选（184P/144P）+ QC签核 + Code39条码 + 分3叠装订防撕裂警示
  2. SUB-02 附录 C 实体塑料图形引导卡标签（106 × 41.0 mm）：黑底标题栏 + 靶标徽章 + 45°斜纹 + 13张100×140mm防水PVC参数与零长句兜底说明
  3. SUB-04 精密活页纸品防压防潮通用角标（84 × 41.0 mm）：无敏感词工业风，可用于快递外箱或内衬袋
  4. SUB-03A & SUB-03B 双卷活页夹可选书脊贴 × 2（单枚 186.4 × 20.2 mm，两枚各自拥有独立虚线裁切外框与四角 L 型准星，中间留出 3.4mm 独立下刀间距）：
     - 严格适配外壳 240×320mm、脊背 26mm 的 30 孔活页夹（20mm 贴宽在 26mm 脊背两侧各留 3mm 防起翘安全边）
     - VOL.01 与 VOL.02 成对设计，连底纸剪下随盒附赠

（注：随盒附赠的整页周边 / Logo / 日常锚定贴纸包已独立拆分为 `build_merch_stickers.py` -> `prep_merch_stickers_a4.pdf`，便于自由换用哑光白防水不干胶或牛皮纸打印。）
"""

import argparse
import sys
from html import escape
from pathlib import Path
from weasyprint import HTML

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "legacy_boxes"))
from build_std36x26x8_full_print import (
    COL_INK,
    svg_code39,
    svg_hazard_stripes,
    svg_target_emblem,
)


def make_hazard_ruler_svg(width_mm: float = 186.4, hazard_h: float = 2.0, with_ruler: bool = True) -> str:
    """生成与母盒顶盖同款的 45° 矢量警戒斜纹 + 精密毫米刻度尺。"""
    hz = svg_hazard_stripes(0.0, 0.0, width_mm, hazard_h, stripe_w=1.4, period=3.6)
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


def make_inline_target_svg(size_mm: float = 10.0) -> str:
    """生成迷你同心靶标矢量徽章（与母盒顶盖同款）。"""
    c = size_mm / 2.0
    emblem = svg_target_emblem(c, c, r=size_mm * 0.42, sw=0.45)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size_mm:.2f}mm" height="{size_mm:.2f}mm" '
        f'viewBox="0 0 {size_mm:.2f} {size_mm:.2f}">{emblem}</svg>'
    )


def make_barcode_svg(data: str, width_mm: float = 34.0, height_mm: float = 7.2) -> str:
    """生成纯黑矢量 Code 39 条码。"""
    bc = svg_code39(0.0, 0.0, width_mm, height_mm, data)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_mm:.2f}mm" height="{height_mm:.2f}mm" '
        f'viewBox="0 0 {width_mm:.2f} {height_mm:.2f}">{bc}</svg>'
    )


def make_spine_vbar_svg(width_mm: float = 3.1, height_mm: float = 17.6) -> str:
    """书脊贴内部竖向 45° 斜纹装饰带。"""
    hz = svg_hazard_stripes(0.0, 0.0, width_mm, height_mm, stripe_w=1.1, period=2.8)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_mm:.2f}mm" height="{height_mm:.2f}mm" '
        f'viewBox="0 0 {width_mm:.2f} {height_mm:.2f}">'
        f'{hz}<rect x="0" y="0" width="{width_mm:.2f}" height="{height_mm:.2f}" fill="none" stroke="{COL_INK}" stroke-width="0.28"/>'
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

.kit-set {
  width: 194mm;
  height: 137.8mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.kit-set.empty {
  visibility: hidden;
}

.mid-divider {
  width: 194mm;
  height: 6.0mm;
  display: flex;
  align-items: center;
  gap: 2.4mm;
}

.mid-divider::before,
.mid-divider::after {
  content: "";
  flex: 1;
  border-top: 0.38mm dashed #000000;
}

.mid-divider span {
  font-size: 5.9pt;
  font-weight: 800;
  letter-spacing: 0.04em;
  white-space: nowrap;
}

/* 通用独立裁切外框 + 四角 L 型准星 */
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

/* ==================== 1. SUB-01 活页印刷品防潮包封口核验签 (194 × 41.5 mm) ==================== */
.sub-01 {
  width: 194mm;
  height: 41.5mm;
  padding: 1.9mm 3.4mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.s01-bar {
  background: #000000;
  color: #FFFFFF;
  padding: 0.85mm 2.2mm;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.s01-bar-l {
  display: flex;
  align-items: center;
  gap: 2.2mm;
  font-size: 7.4pt;
  font-weight: 900;
  letter-spacing: 0.05em;
  white-space: nowrap;
}

.s01-bar-r {
  display: flex;
  align-items: center;
  gap: 2.4mm;
  font-size: 7.0pt;
  font-weight: 800;
  letter-spacing: 0.04em;
  white-space: nowrap;
}

.s01-quota-inv {
  background: #FFFFFF;
  color: #000000;
  padding: 0.15mm 1.8mm;
  font-size: 7.4pt;
  font-weight: 900;
}

.s01-grid {
  display: flex;
  border: 0.45mm solid #000000;
  height: 17.4mm;
}

.s01-col-l {
  flex: 1;
  padding: 1.2mm 2.4mm;
  border-right: 0.42mm solid #000000;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.s01-k {
  font-size: 5.8pt;
  font-weight: 800;
  letter-spacing: 0.04em;
}

.s01-editions {
  font-size: 7.4pt;
  font-weight: 900;
  display: flex;
  gap: 3.4mm;
  white-space: nowrap;
}

.s01-subspec {
  font-size: 6.1pt;
  font-weight: 800;
  border-top: 0.28mm dashed #000000;
  padding-top: 0.65mm;
  display: flex;
  justify-content: space-between;
  white-space: nowrap;
}

.s01-col-r {
  width: 56mm;
  padding: 1.1mm 2.2mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.s01-qc-row {
  display: flex;
  justify-content: space-between;
  font-size: 6.0pt;
  font-weight: 800;
  border-bottom: 0.32mm solid #000000;
  padding-bottom: 0.55mm;
}

.s01-bc-wrap {
  display: flex;
  flex-direction: column;
  align-items: center;
  line-height: 0;
}

.s01-bc-txt {
  font-size: 5.6pt;
  font-weight: 900;
  letter-spacing: 0.06em;
  line-height: 1.1;
  margin-top: 0.55mm;
}

.s01-warn {
  border: 0.48mm solid #000000;
  padding: 0.8mm 2.2mm;
  font-size: 7.0pt;
  font-weight: 800;
  display: flex;
  justify-content: space-between;
  align-items: center;
  white-space: nowrap;
}

/* ==================== 2. 中排：SUB-02 (106 × 41.0 mm) + SUB-04 (84 × 41.0 mm) ==================== */
.row-mid {
  width: 194mm;
  height: 41.0mm;
  display: flex;
  justify-content: space-between;
}

.sub-02 {
  width: 106mm;
  height: 41.0mm;
  padding: 1.9mm 3.0mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.s02-bar {
  background: #000000;
  color: #FFFFFF;
  padding: 0.72mm 2.0mm;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 6.5pt;
  font-weight: 900;
  letter-spacing: 0.05em;
}

.s02-hero {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 2.0mm;
}

.s02-name {
  font-size: 9.6pt;
  font-weight: 900;
  letter-spacing: 0.02em;
  line-height: 1.15;
}

.s02-sub {
  font-size: 6.3pt;
  font-weight: 800;
  letter-spacing: 0.02em;
  margin-top: 0.45mm;
}

.s02-desc {
  font-size: 6.6pt;
  font-weight: 700;
  line-height: 1.32;
  border: 0.35mm solid #000000;
  border-left: 1.2mm solid #000000;
  padding: 0.95mm 1.8mm;
}

.s02-ftr {
  border-top: 0.42mm solid #000000;
  padding-top: 0.65mm;
  display: flex;
  justify-content: space-between;
  font-size: 5.9pt;
  font-weight: 800;
  white-space: nowrap;
}

/* SUB-04 精密活页纸品防潮防压角标 (84 × 41.0 mm) */
.sub-04 {
  width: 84mm;
  height: 41.0mm;
  padding: 1.9mm 3.0mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.s04-bar {
  background: #000000;
  color: #FFFFFF;
  padding: 0.72mm 1.8mm;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 6.4pt;
  font-weight: 900;
  letter-spacing: 0.04em;
}

.s04-main {
  border: 0.55mm solid #000000;
  padding: 1.35mm 1.8mm;
  text-align: center;
}

.s04-big {
  font-size: 11.4pt;
  font-weight: 900;
  letter-spacing: 0.05em;
  line-height: 1.18;
}

.s04-en {
  font-size: 5.7pt;
  font-weight: 800;
  letter-spacing: 0.04em;
  margin-top: 0.55mm;
  border-top: 0.3mm solid #000000;
  padding-top: 0.45mm;
}

.s04-spec-row {
  display: flex;
  justify-content: space-between;
  font-size: 5.8pt;
  font-weight: 800;
}

.s04-tags {
  display: flex;
  justify-content: space-between;
  font-size: 6.2pt;
  font-weight: 800;
}

.s04-pill {
  border: 0.38mm solid #000000;
  padding: 0.2mm 1.3mm;
}

/* ==================== 3. SUB-03A & SUB-03B 独立分离裁切双书脊贴 (各 186.4 × 20.2 mm) ==================== */
.spine-zone {
  width: 194mm;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.s03-zone-hdr {
  width: 194mm;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 5.8pt;
  font-weight: 800;
  line-height: 1.1;
  margin-bottom: 1.2mm;
  padding: 0 0.6mm;
  white-space: nowrap;
}

.spine-sep-cut {
  width: 194mm;
  height: 3.4mm;
  display: flex;
  align-items: center;
  gap: 2.0mm;
}

.spine-sep-cut::before,
.spine-sep-cut::after {
  content: "";
  flex: 1;
  border-top: 0.25mm dashed #555555;
}

.spine-sep-cut span {
  font-size: 5.2pt;
  font-weight: 800;
  letter-spacing: 0.05em;
  white-space: nowrap;
}

.spine-sticker {
  width: 186.4mm;
  height: 20.2mm;
  padding: 0.85mm;
  display: flex;
  align-items: stretch;
}

.spine-inner {
  width: 100%;
  height: 100%;
  border: 0.45mm solid #000000;
  display: flex;
  align-items: stretch;
  overflow: hidden;
}

.sp-brand {
  width: 24.0mm;
  background: #000000;
  color: #FFFFFF;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  gap: 0.65mm;
}

.sp-brand-logo {
  font-size: 10.8pt;
  font-weight: 900;
  letter-spacing: 0.14em;
  line-height: 1.0;
}

.sp-brand-vol {
  background: #FFFFFF;
  color: #000000;
  font-size: 5.7pt;
  font-weight: 900;
  letter-spacing: 0.08em;
  padding: 0.12mm 1.7mm;
  line-height: 1.15;
}

.sp-vbar {
  width: 3.1mm;
  line-height: 0;
  display: flex;
  align-items: center;
}

.sp-main {
  flex: 1;
  padding: 1.1mm 2.6mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  border-right: 0.42mm solid #000000;
}

.sp-main-top {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  border-bottom: 0.3mm solid #000000;
  padding-bottom: 0.45mm;
}

.sp-title {
  font-size: 8.2pt;
  font-weight: 900;
  letter-spacing: 0.04em;
  white-space: nowrap;
}

.sp-tag {
  font-size: 5.9pt;
  font-weight: 800;
  letter-spacing: 0.03em;
  white-space: nowrap;
}

.sp-main-bot {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  white-space: nowrap;
}

.sp-cn {
  font-size: 7.0pt;
  font-weight: 800;
  letter-spacing: 0.02em;
}

.sp-spec {
  font-size: 5.6pt;
  font-weight: 800;
  letter-spacing: 0.02em;
}

.sp-slot {
  width: 34.0mm;
  padding: 1.1mm 2.0mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.sp-slot-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 6.0pt;
  font-weight: 900;
  border-bottom: 0.3mm dashed #000000;
  padding-bottom: 0.45mm;
}

.sp-slot-bot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 6.6pt;
  font-weight: 900;
}

.sp-quota-box {
  border: 0.42mm solid #000000;
  padding: 0.1mm 1.3mm;
  font-size: 6.4pt;
  font-weight: 900;
}
"""


def render_crops() -> str:
    return (
        '<div class="crop tl"></div><div class="crop tr"></div>'
        '<div class="crop bl"></div><div class="crop br"></div>'
    )


def render_spine_sticker(vol_code: str, vol_en: str, vol_cn: str, vol_note: str, serial_str: str, vbar_svg: str) -> str:
    return f"""
        <div class="sticker spine-sticker">
          {render_crops()}
          <div class="spine-inner">
            <div class="sp-brand mono">
              <span class="sp-brand-logo">PREP</span>
              <span class="sp-brand-vol">{escape(vol_code)}</span>
            </div>
            <div class="sp-vbar">{vbar_svg}</div>
            <div class="sp-main">
              <div class="sp-main-top">
                <span class="sp-title mono">REFERENCE ARCHIVE // {escape(vol_en)}</span>
                <span class="sp-tag mono">240×320MM · 26MM SPINE</span>
              </div>
              <div class="sp-main-bot">
                <span class="sp-cn">{escape(vol_cn)}</span>
                <span class="sp-spec mono">{escape(vol_note)} · 30-RING A4</span>
              </div>
            </div>
            <div class="sp-slot mono">
              <div class="sp-slot-top">
                <span>REV 01</span>
                <span>CC BY-NC-SA</span>
              </div>
              <div class="sp-slot-bot">
                <span>UNIT</span>
                <span class="sp-quota-box">{escape(serial_str)}</span>
              </div>
            </div>
          </div>
        </div>
    """


def render_kit_set(
    idx: int,
    serial_str: str,
    hz_ruler_wide: str,
    hz_s02: str,
    hz_s04: str,
    target_svg: str,
    vbar_svg: str,
) -> str:
    bc_code = f"PREP-L-{idx:02d}" if idx > 0 else "PREP-LEAF"
    bc_svg = make_barcode_svg(bc_code, width_mm=44.0, height_mm=6.1)
    crops = render_crops()

    spine_1 = render_spine_sticker(
        vol_code="VOL.01",
        vol_en="VOLUME I",
        vol_cn="模块化活页资料 · 第一卷（主册）",
        vol_note="SPINE 20×186MM",
        serial_str=serial_str,
        vbar_svg=vbar_svg,
    )
    spine_2 = render_spine_sticker(
        vol_code="VOL.02",
        vol_en="VOLUME II",
        vol_cn="模块化活页资料 · 第二卷（副册 / 扩展）",
        vol_note="SPINE 20×186MM",
        serial_str=serial_str,
        vbar_svg=vbar_svg,
    )

    return f"""
    <div class="kit-set">
      <!-- 1. SUB-01 活页印刷品防潮包封口核验签 (194 × 41.5 mm) -->
      <div class="sticker sub-01">
        {crops}
        <div class="s01-bar mono">
          <div class="s01-bar-l">
            <span>01 // PREP · 活页内页独立防潮包封口核验签</span>
          </div>
          <div class="s01-bar-r">
            <span>ITEM-01A · 30-HOLE A4</span>
            <span class="s01-quota-inv">{escape(serial_str)}</span>
          </div>
        </div>

        <div class="svg-line">{hz_ruler_wide}</div>

        <div class="s01-grid">
          <div class="s01-col-l">
            <div class="s01-k mono">EDITION &amp; VOLUME CHECK // 印次版本与页数核检</div>
            <div class="s01-editions">
              <span><span class="chk-inline"></span>完整版 FULL（184P / 92张）</span>
              <span><span class="chk-inline"></span>精简版 STREAMLINED（144P / 72张）</span>
            </div>
            <div class="s01-subspec mono">
              <span>80G CREAM DOWLING · 210×297MM · 30-HOLE PUNCHED</span>
              <span>REV 01 · CC BY-NC-SA 4.0</span>
            </div>
          </div>
          <div class="s01-col-r mono">
            <div class="s01-qc-row">
              <span>QC: __________</span>
              <span>DATE: ____/__/__</span>
            </div>
            <div class="s01-bc-wrap">
              {bc_svg}
              <span class="s01-bc-txt">*{escape(bc_code)}*</span>
            </div>
          </div>
        </div>

        <div class="s01-warn">
          <span>▲ 防孔位撕裂分离封装：拆封后请<strong>分 3 叠依次套入 30 孔活页环</strong>，切勿单次整本硬塞！</span>
          <span class="mono">DO NOT FORCE ALL AT ONCE</span>
        </div>
      </div>

      <!-- 2. 中排：SUB-02 附录 C 图卡标签 (106 × 41.0 mm) + SUB-04 通用防压防潮角标 (84 × 41.0 mm) -->
      <div class="row-mid">
        <div class="sticker sub-02">
          {crops}
          <div class="s02-bar mono">
            <span>02 // PREP · ITEM-02 PVC DECK</span>
            <span>15MM EPE TRAY</span>
          </div>

          <div class="svg-line">{hz_s02}</div>

          <div class="s02-hero">
            <div>
              <div class="s02-name">附录 C 实体塑料图形引导卡</div>
              <div class="s02-sub mono">C-01 ~ C-13 · 13 CARDS · 100×140MM WATERPROOF</div>
            </div>
            <div style="line-height:0;flex-shrink:0;">{target_svg}</div>
          </div>

          <div class="s02-desc">
            专供重度解离、严重脑雾或短暂失语状态下零长句阅读兜底；拆封后建议置于书桌、床头或随身包顺手易取处。
          </div>

          <div class="s02-ftr mono">
            <span>UNIT: {escape(serial_str)} · REV 01</span>
            <span>KEEP ACCESSIBLE · CC BY-NC-SA 4.0</span>
          </div>
        </div>

        <div class="sticker sub-04">
          {crops}
          <div class="s04-bar mono">
            <span>03 // HANDLING SPEC</span>
            <span>DOC-KIT · 5-PLY EE</span>
          </div>

          <div class="svg-line">{hz_s04}</div>

          <div class="s04-main">
            <div class="s04-big">精密活页纸品 · 防潮勿压</div>
            <div class="s04-en mono">PRECISION LOOSE-LEAF · DO NOT BEND</div>
          </div>

          <div class="s04-spec-row mono">
            <span>KEEP CALM · STAY ANCHORED</span>
            <span>STAY SAFE</span>
          </div>

          <div class="s04-tags">
            <span class="s04-pill">■ 严禁重压</span>
            <span class="s04-pill">■ 防雨防潮</span>
            <span class="s04-pill mono">KEEP FLAT</span>
          </div>
        </div>
      </div>

      <!-- 3. SUB-03A & SUB-03B 独立分离裁切双书脊贴 × 2 (各 186.4 × 20.2 mm) -->
      <div class="spine-zone">
        <div class="s03-zone-hdr">
          <span>▼ 04 // 随盒附赠【可选活页夹书脊贴 × 2】适配 240×320mm · 脊背 26mm（两枚各自独立裁切线，连底纸剪下入盒）</span>
          <span class="mono">隐私提示：与不知情者同住可不粘贴</span>
        </div>
        {spine_1}
        <div class="spine-sep-cut mono"><span>✂ SPINE SEPARATION CUT // 两枚书脊贴独立裁切分界线 ✂</span></div>
        {spine_2}
      </div>
    </div>
    """


def main() -> None:
    parser = argparse.ArgumentParser(
        description="生成 PREP 06 双本盒配套 A4 浅色牛皮不干胶子件与独立裁切双卷书脊贴（每页 2 套 = 8 页 A4）"
    )
    parser.add_argument("--count", type=int, default=15, help="套组总数（默认 15 套，共 8 页 A4）")
    parser.add_argument("--blank", action="store_true", help="仅生成 1 页编号留空通用版（含 2 套）")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("dist/03_定制双本档案箱量产总包_360x257x85_5层E瓦/02_自家打印_不干胶贴纸与周边贴/prep_sub_labels_kraft_a4_2up.pdf"),
        help="输出 PDF 路径",
    )
    args = parser.parse_args()

    hz_ruler_wide = make_hazard_ruler_svg(width_mm=187.2, hazard_h=2.0, with_ruler=True)
    hz_s02 = make_hazard_ruler_svg(width_mm=100.0, hazard_h=1.85, with_ruler=False)
    hz_s04 = make_hazard_ruler_svg(width_mm=78.0, hazard_h=1.85, with_ruler=False)
    target_svg = make_inline_target_svg(size_mm=9.2)
    vbar_svg = make_spine_vbar_svg(width_mm=3.1, height_mm=17.6)

    sets: list[str] = []
    if args.blank:
        serial = f"NO. [  /{args.count:02d}]"
        sets = [render_kit_set(0, serial, hz_ruler_wide, hz_s02, hz_s04, target_svg, vbar_svg)] * 2
    else:
        for i in range(1, args.count + 1):
            serial = f"NO. {i:02d}/{args.count:02d}"
            sets.append(render_kit_set(i, serial, hz_ruler_wide, hz_s02, hz_s04, target_svg, vbar_svg))

    pages_html: list[str] = []
    for idx in range(0, len(sets), 2):
        top = sets[idx]
        bot = sets[idx + 1] if idx + 1 < len(sets) else '<div class="kit-set empty"></div>'
        pages_html.append(
            f"""
            <div class="page">
              {top}
              <div class="mid-divider mono"><span>✂ SHEET CENTER CUT LINE // 沿此虚线横向一分为二（每半页对应 1 盒全套子签 + 2 枚独立裁切 26mm 活页夹书脊贴） ✂</span></div>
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
