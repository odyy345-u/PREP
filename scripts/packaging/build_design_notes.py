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
《实体设计意图与档案盒留存说明》A4 竖版单页通用印刷稿生成器
DOC.ID: PREP-REV01-NOTE

规格特性：
- 严格 1 页 A4 竖版（210 × 297 mm），左侧 24mm 预留 30 孔活页装订区，右 16mm / 上 14mm / 下 14mm
- 纯黑白灰激光打印友好（灰阶底色不超过 #F2F2F2，无大面积实心黑块）
- 字体体系：英文/编号/元数据采用 JetBrainsMono Nerd Font，中文采用思源黑体（优先 Sarasa Gothic SC，缺失时无损回退至 Source Han Sans SC）
- 无需流水号，1 页通用版可直接批量打印
"""

import argparse
import sys
from pathlib import Path
import segno
from weasyprint import HTML

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "legacy_boxes"))
from build_std36x26x8_full_print import svg_hazard_stripes

DEFAULT_URL = "https://openlist.odyy345.com/PREP"


def make_hazard_bar(width_mm: float = 170.0, height_mm: float = 2.4) -> str:
    hz = svg_hazard_stripes(0.0, 0.0, width_mm, height_mm, stripe_w=1.4, period=3.6)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_mm}mm" height="{height_mm}mm" '
        f'viewBox="0 0 {width_mm} {height_mm}">'
        f'{hz}'
        f'<rect x="0" y="0" width="{width_mm}" height="0.24" fill="#000000"/>'
        f'<rect x="0" y="{height_mm - 0.24:.2f}" width="{width_mm}" height="0.24" fill="#000000"/>'
        f'</svg>'
    )


def make_qr_svg(url: str) -> str:
    qr = segno.make(url, error="m")
    return qr.svg_inline(border=0, dark="#000000", light=None)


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
  font-family: "Sarasa Gothic SC", "Sarasa UI SC", "Source Han Sans SC", "思源黑体", "Noto Sans CJK SC", sans-serif;
  color: #000000;
  background: #FFFFFF;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}

.mono {
  font-family: "JetBrainsMono Nerd Font", "JetBrains Mono", "Sarasa Mono SC", "Source Han Sans SC", "Noto Sans CJK SC", sans-serif;
}

.page {
  width: 210mm;
  height: 297mm;
  padding: 14mm 16mm 14mm 24mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  overflow: hidden;
  position: relative;
}

/* ==================== 1. 顶部页眉区 ==================== */
.hdr-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  border-bottom: 1.0mm solid #000000;
  padding-bottom: 2.0mm;
}

.brand-l {
  display: flex;
  align-items: center;
  gap: 2.0mm;
}

.badge-prep {
  background: #000000;
  color: #FFFFFF;
  font-size: 10.5pt;
  font-weight: 900;
  letter-spacing: 0.1em;
  padding: 0.65mm 2.4mm;
  line-height: 1.05;
}

.brand-en {
  font-size: 6.4pt;
  font-weight: 800;
  letter-spacing: 0.02em;
  white-space: nowrap;
}

.hdr-r {
  display: flex;
  align-items: center;
  gap: 1.5mm;
  font-size: 6.3pt;
  font-weight: 800;
  letter-spacing: 0.02em;
  white-space: nowrap;
}

.badge-rev {
  background: #000000;
  color: #FFFFFF;
  font-size: 6.8pt;
  font-weight: 900;
  padding: 0.35mm 1.8mm;
  letter-spacing: 0.05em;
}

.hdr-sep {
  color: #666666;
}

.hazard-wrap {
  margin-top: 1.6mm;
  line-height: 0;
}

.hazard-wrap svg {
  width: 100%;
  height: 2.4mm;
  display: block;
}

.title-strip {
  margin-top: 2.2mm;
  padding-bottom: 2.2mm;
  border-bottom: 0.45mm solid #000000;
  display: flex;
  justify-content: space-between;
  align-items: baseline;
}

.title-cn {
  font-size: 12.8pt;
  font-weight: 900;
  letter-spacing: 0.03em;
}

.title-en {
  font-size: 7.4pt;
  font-weight: 800;
  color: #444444;
  letter-spacing: 0.05em;
}

/* ==================== 通用小节标题 ==================== */
.sec-hdr {
  display: flex;
  align-items: center;
  gap: 2.2mm;
  margin-bottom: 2.6mm;
  padding-bottom: 1.2mm;
  border-bottom: 0.4mm solid #000000;
}

.sec-num {
  background: #000000;
  color: #FFFFFF;
  font-size: 7.8pt;
  font-weight: 900;
  padding: 0.35mm 1.8mm;
  letter-spacing: 0.06em;
  line-height: 1.1;
}

.sec-cn {
  font-size: 9.8pt;
  font-weight: 900;
  letter-spacing: 0.02em;
}

.sec-en {
  font-size: 7.0pt;
  font-weight: 800;
  color: #4D4D4D;
  letter-spacing: 0.04em;
  margin-left: auto;
  white-space: nowrap;
}

/* ==================== 2. 模块 01：2×2 网格卡片 ==================== */
.grid-2x2 {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  row-gap: 3.2mm;
}

.intent-card {
  width: 83.2mm;
  border: 0.38mm solid #000000;
  padding: 2.6mm 3.0mm;
  display: block;
}

.ic-head {
  display: flex;
  align-items: center;
  gap: 2.0mm;
  padding-bottom: 1.2mm;
  margin-bottom: 1.5mm;
  border-bottom: 0.25mm solid #000000;
}

.ic-code {
  background: #000000;
  color: #FFFFFF;
  font-size: 6.8pt;
  font-weight: 900;
  padding: 0.25mm 1.4mm;
  letter-spacing: 0.05em;
}

.ic-title {
  font-size: 8.8pt;
  font-weight: 900;
  letter-spacing: 0.01em;
}

.ic-body {
  font-size: 8.1pt;
  line-height: 1.56;
  text-align: justify;
  color: #111111;
}

/* ==================== 3. 模块 02：档案盒说明（视觉重点区） ==================== */
.callout-box {
  background: #F2F2F2;
  border: 0.35mm solid #000000;
  border-left: 1.4mm solid #000000;
  padding: 2.8mm 3.4mm;
  font-size: 8.4pt;
  line-height: 1.58;
  text-align: justify;
  margin-bottom: 3.2mm;
}

.callout-box strong {
  font-weight: 900;
}

.reuse-grid {
  width: 100%;
  border-collapse: separate;
  border-spacing: 0;
  margin-bottom: 2.8mm;
}

.reuse-grid td {
  width: 31.8%;
  vertical-align: top;
  border: 0.38mm solid #000000;
  padding: 2.4mm 2.8mm;
}

.reuse-grid td.rg-gap {
  width: 2.3%;
  border: none;
  padding: 0;
}

.rc-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 0.25mm dashed #000000;
  padding-bottom: 1.0mm;
  margin-bottom: 1.4mm;
}

.rc-idx {
  font-size: 6.8pt;
  font-weight: 900;
  border: 0.35mm solid #000000;
  padding: 0.15mm 1.3mm;
}

.rc-tag {
  font-size: 6.0pt;
  font-weight: 800;
  color: #4D4D4D;
  letter-spacing: 0.03em;
}

.rc-title {
  font-size: 8.5pt;
  font-weight: 900;
  line-height: 1.25;
  margin-bottom: 1.2mm;
}

.rc-body {
  font-size: 7.7pt;
  line-height: 1.52;
  text-align: justify;
  color: #111111;
}

.care-note {
  border: 0.32mm dashed #444444;
  padding: 1.6mm 2.8mm;
  font-size: 7.6pt;
  line-height: 1.45;
  color: #333333;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.care-note strong {
  color: #000000;
  font-weight: 900;
}

/* ==================== 4. 紧凑物理规格速览条（Colophon Strip） ==================== */
.colophon {
  border: 0.45mm solid #000000;
  display: flex;
}

.col-cell {
  flex: 1;
  padding: 2.0mm 2.4mm;
  border-right: 0.3mm solid #000000;
  display: flex;
  flex-direction: column;
  gap: 0.8mm;
}

.col-cell:last-child {
  border-right: none;
}

.col-k {
  font-size: 6.4pt;
  font-weight: 900;
  letter-spacing: 0.08em;
  color: #444444;
  border-bottom: 0.22mm solid #CCCCCC;
  padding-bottom: 0.5mm;
}

.col-v {
  font-size: 7.4pt;
  font-weight: 800;
  line-height: 1.32;
}

/* ==================== 5. 底部页脚区 ==================== */
.quote-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 3.0mm;
  margin-bottom: 2.0mm;
}

.quote-txt {
  font-size: 7.1pt;
  font-weight: 700;
  color: #222222;
  white-space: nowrap;
}

.motto-txt {
  font-size: 7.1pt;
  font-weight: 900;
  letter-spacing: 0.05em;
  white-space: nowrap;
}

.ftr-bar {
  border-top: 0.6mm solid #000000;
  padding-top: 2.2mm;
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
}

.ftr-info {
  font-size: 7.2pt;
  line-height: 1.56;
  color: #333333;
}

.ftr-strong {
  color: #000000;
  font-weight: 800;
}

.qr-box {
  width: 13.5mm;
  height: 13.5mm;
  border: 0.35mm solid #000000;
  padding: 0.8mm;
  flex-shrink: 0;
}

.qr-box svg {
  width: 100%;
  height: 100%;
  display: block;
}
"""


def render_html(url: str) -> str:
    hazard_svg = make_hazard_bar(170.0, 2.4)
    qr_svg = make_qr_svg(url)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <style>{CSS}</style>
</head>
<body>
  <div class="page">
    <!-- 1. 顶部页眉区 -->
    <header>
      <div class="hdr-top">
        <div class="brand-l">
          <span class="badge-prep mono">PREP</span>
          <span class="brand-en mono">PLURAL RESPONSE &amp; EMERGENCY PROTOCOL</span>
        </div>
        <div class="hdr-r mono">
          <span>DOC.ID: PREP-REV01-NOTE</span>
          <span class="hdr-sep">|</span>
          <span class="badge-rev">REV 01</span>
          <span class="hdr-sep">|</span>
          <span>■ NON-COMMERCIAL OPEN PROTOCOL</span>
        </div>
      </div>

      <div class="hazard-wrap">{hazard_svg}</div>

      <div class="title-strip">
        <span class="title-cn">实体设计意图与档案盒留存说明</span>
        <span class="title-en mono">// DESIGN NOTES &amp; CONTAINER GUIDE</span>
      </div>
    </header>

    <!-- 2. 模块 01：设计思路与物理考量 -->
    <section>
      <div class="sec-hdr">
        <span class="sec-num mono">01</span>
        <span class="sec-cn">为什么做成这个样子</span>
        <span class="sec-en mono">// DESIGN INTENT</span>
      </div>

      <div class="grid-2x2">
        <div class="intent-card">
          <div class="ic-head">
            <span class="ic-code mono">01.1</span>
            <span class="ic-title">航空检查单与低认知负荷</span>
          </div>
          <p class="ic-body">
            人在高压、解离或认知过载时，视觉搜寻与阅读能力会大幅下降。手册放弃常规书籍的装饰排版，参考航空检查单（QRH）采用高对比度层级、网格分区与阶梯切口标，让你在极度疲惫时仅靠余光和直觉也能快速定位目标页面。
          </p>
        </div>

        <div class="intent-card">
          <div class="ic-head">
            <span class="ic-code mono">01.2</span>
            <span class="ic-title">去眩光纸张与单色工艺</span>
          </div>
          <p class="ic-body">
            内页选用 80g 低白度米白道林纸配单色激光印刷，避免高白度铜版纸在台灯或顶灯下产生刺眼反光；同时兼顾书写阻尼，方便用中性笔或铅笔直接勾画填涂而不易透墨。
          </p>
        </div>

        <div class="intent-card">
          <div class="ic-head">
            <span class="ic-code mono">01.3</span>
            <span class="ic-title">30 孔活页与物理可裁剪结构</span>
          </div>
          <p class="ic-body">
            采用 30 孔活页与双面“有意留空”分页，让每一小节在物理上彼此独立。你可以在状态平稳时毫无负担地抽走不适用的共病章节、插入自建记录页，或按第 00.004 节要求制作脱敏版，而不破坏整书编号体系。
          </p>
        </div>

        <div class="intent-card">
          <div class="ic-head">
            <span class="ic-code mono">01.4</span>
            <span class="ic-title">脱离屏幕的离线兜底介质</span>
          </div>
          <p class="ic-body">
            随附的 100×140mm 防水 PVC 图形引导卡（编号 C-01 至 C-13）专为严重解离、失语或无法阅读长句的极端状态设计。它耐水、耐揉捏、不耗电、无弹窗干扰，适合提前放在床头或桌面伸手可及处。
          </p>
        </div>
      </div>
    </section>

    <!-- 3. 模块 02：档案盒说明与复用建议（视觉重点区） -->
    <section>
      <div class="sec-hdr">
        <span class="sec-num mono">02</span>
        <span class="sec-cn">关于这个盒子：它不是一次性快递箱，建议留作收纳</span>
        <span class="sec-en mono">// ARCHIVE CONTAINER GUIDE</span>
      </div>

      <div class="callout-box">
        <strong>这不是普通的一次性物流纸箱。</strong>本套组的外盒按长期桌面档案盒标准定制，采用 <strong>五层特硬双 E 瓦（EE 瓦）</strong> 材质与 <strong class="mono">FEFCO-0427</strong> 一体折叠结构，兼具高抗压强度与平整折痕，侧壁多层叠合耐反复开合，拆箱后不必丢弃。
      </div>

      <table class="reuse-grid">
        <tr>
          <td>
            <div class="rc-top mono">
              <span class="rc-idx">USE 01</span>
              <span class="rc-tag">QUICK ACCESS</span>
            </div>
            <div class="rc-title">床头 / 桌面应急收纳盒</div>
            <p class="rc-body">
              将活页手册、PVC 引导卡、日常药盒，以及对你有效的现实锚定小物（如降噪耳塞、薄荷糖、触感解压物、备用耳机等）集中收于盒内，需要时整盒取用。
            </p>
          </td>
          <td class="rg-gap"></td>
          <td>
            <div class="rc-top mono">
              <span class="rc-idx">USE 02</span>
              <span class="rc-tag">LOW PROFILE</span>
            </div>
            <div class="rc-title">低存在感隐私收纳</div>
            <p class="rc-body">
              原色瓦楞与克制的档案盒外观在视觉上接近普通办公资料盒，合盖置于书架或桌角不易引人注意，适合需要保护隐私的居住环境。
            </p>
          </td>
          <td class="rg-gap"></td>
          <td>
            <div class="rc-top mono">
              <span class="rc-idx">USE 03</span>
              <span class="rc-tag">SPARE ARCHIVE</span>
            </div>
            <div class="rc-title">替换页与旧版暂存库</div>
            <p class="rc-body">
              从活页夹中抽出的暂不适用章节、空白备用活页纸，或定期更新换下的旧版记录，可直接平放于盒底归档，日后随时调取。
            </p>
          </td>
        </tr>
      </table>

      <div class="care-note">
        <span><strong>存放提示：</strong>纸质档案盒虽具备较高结构强度，日常存放仍请远离潮湿窗台、水源及明火。</span>
        <span class="mono" style="font-size:6.6pt;font-weight:800;">KEEP FLAT &amp; DRY</span>
      </div>
    </section>

    <!-- 4. 紧凑物理规格速览条（Colophon Strip） -->
    <section class="colophon">
      <div class="col-cell">
        <span class="col-k mono">PAPER</span>
        <span class="col-v">80g 米白道林纸<br/>（双面黑白）</span>
      </div>
      <div class="col-cell">
        <span class="col-k mono">BINDING</span>
        <span class="col-v">A4 30 孔活页<br/>（可抽换结构）</span>
      </div>
      <div class="col-cell">
        <span class="col-k mono">CARDS</span>
        <span class="col-v">100×140mm 防水 PVC<br/>（C-01–C-13）</span>
      </div>
      <div class="col-cell">
        <span class="col-k mono">CONTAINER</span>
        <span class="col-v">五层特硬双 E 瓦<br/>FEFCO-0427</span>
      </div>
    </section>

    <!-- 5. 底部页脚区 -->
    <footer>
      <div class="quote-row">
        <span class="quote-txt"><span class="mono" style="font-size:6.6pt;">Designed for quiet utility and long-term keeping.</span> // 愿它安静待在角落，只在需要时稳稳接住你。</span>
        <span class="motto-txt mono">KEEP CALM · STAY ANCHORED · STAY SAFE</span>
      </div>

      <div class="ftr-bar">
        <div class="ftr-info">
          <div>
            <span class="ftr-strong">电子版与最新图卡: </span>
            <span class="mono ftr-strong">{url}</span>
          </div>
          <div>
            勘误与修订建议（不提供实时危机干预）:
            <span class="mono">odyy345@odyy345.com</span> | QQ群 <span class="mono">1137303483</span>
          </div>
          <div class="mono" style="font-size:6.8pt;font-weight:700;">LICENSE: CC BY-NC-SA 4.0 // NON-COMMERCIAL OPEN PROTOCOL</div>
        </div>
        <div class="qr-box">{qr_svg}</div>
      </div>
    </footer>
  </div>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 PREP REV 01 《实体设计意图与档案盒留存说明》A4 单页 PDF")
    parser.add_argument("--url", type=str, default=DEFAULT_URL, help="二维码与数字仓库链接")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("dist/03_定制双本档案箱量产总包_360x257x85_5层E瓦/03_自家打印_盒内白卡与A6硬卡/prep_design_notes_rev01_a4.pdf"),
        help="输出 PDF 路径（默认 ./prep_design_notes_rev01_a4.pdf）",
    )
    args = parser.parse_args()

    doc = HTML(string=render_html(args.url)).render()
    if len(doc.pages) != 1:
        raise RuntimeError(f"[版面溢出警告] 预期严格 1 页 A4，实际渲染 {len(doc.pages)} 页！")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    doc.write_pdf(str(args.output))
    print(f"Generated {args.output} (1 A4 portrait page · verified zero overflow)")


if __name__ == "__main__":
    main()
