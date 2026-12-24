# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "weasyprint>=62.0",
#   "segno>=1.6.1",
# ]
# ///
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。

import argparse
from pathlib import Path
import segno
from weasyprint import HTML

URL = "https://openlist.odyy345.com/PREP"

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
  display: flex;
  flex-direction: row;
  position: relative;
  overflow: hidden;
  page-break-after: always;
}

.sheet:last-child {
  page-break-after: auto;
}

/* 中缝裁切参考线与上下实线裁切标记 */
.cut-guide {
  position: absolute;
  left: 148.5mm;
  top: 0;
  bottom: 0;
  width: 0;
  border-left: 0.2mm dashed #BFBFBF;
  z-index: 10;
}

.cut-tick-top,
.cut-tick-bottom {
  position: absolute;
  left: 148.5mm;
  width: 0;
  height: 5mm;
  border-left: 0.35mm solid #000000;
  z-index: 11;
}
.cut-tick-top { top: 0; }
.cut-tick-bottom { bottom: 0; }

.card {
  width: 148.5mm;
  height: 210mm;
  padding: 11mm 10.5mm 10mm 10.5mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  overflow: hidden;
}

.card.empty {
  visibility: hidden;
}

/* 顶部航空手册标题区 */
.header-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  border-bottom: 1.2mm solid #000000;
  padding-bottom: 2.5mm;
}

.brand-block {
  display: flex;
  align-items: baseline;
}

.brand-code {
  background: #000000;
  color: #FFFFFF;
  font-weight: 800;
  font-size: 13pt;
  letter-spacing: 0.08em;
  padding: 1mm 2.5mm;
  margin-right: 2.5mm;
}

.brand-full {
  font-size: 7.5pt;
  font-weight: 600;
  letter-spacing: 0.03em;
  color: #4D4D4D;
}

.hatch-bar {
  height: 2.5mm;
  width: 100%;
  margin-top: 1.5mm;
  background-image: repeating-linear-gradient(
    -45deg,
    #000000 0,
    #000000 1.2px,
    transparent 1.2px,
    transparent 4.2px
  );
  border-top: 0.25mm solid #000000;
  border-bottom: 0.25mm solid #000000;
}

.doc-title-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-top: 3mm;
  padding-bottom: 2.5mm;
  border-bottom: 0.35mm solid #000000;
}

.doc-title-cn {
  font-size: 13pt;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.doc-title-en {
  font-size: 7.5pt;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: #4D4D4D;
}

.meta-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 2mm;
  font-size: 8pt;
  color: #000000;
}

.meta-pill {
  border: 0.3mm solid #000000;
  padding: 0.6mm 2mm;
  font-weight: 600;
  white-space: nowrap;
}

/* 章节通用样式 */
.section {
  margin-top: 4.5mm;
}

.section-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  border-bottom: 0.5mm solid #000000;
  padding-bottom: 1mm;
  margin-bottom: 2.8mm;
}

.section-head-left {
  font-size: 9.5pt;
  font-weight: 700;
  letter-spacing: 0.03em;
}

.section-head-right {
  font-size: 7.2pt;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: #4D4D4D;
}

/* 01 装箱清单 */
.check-item {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  padding: 1.8mm 0;
  border-bottom: 0.2mm solid #EDEDED;
}

.check-item:last-of-type {
  border-bottom: none;
}

.check-left {
  display: flex;
  align-items: flex-start;
  padding-right: 3mm;
}

.checkbox {
  width: 3.4mm;
  height: 3.4mm;
  border: 0.45mm solid #000000;
  margin-right: 2.5mm;
  margin-top: 0.5mm;
  flex-shrink: 0;
}

.item-name {
  font-size: 9pt;
  font-weight: 700;
  line-height: 1.35;
}

.item-spec {
  font-size: 7.5pt;
  color: #4D4D4D;
  margin-top: 0.4mm;
  line-height: 1.3;
}

.item-qty {
  font-size: 8.5pt;
  font-weight: 700;
  white-space: nowrap;
  padding-top: 0.3mm;
}

.note-text {
  margin-top: 2.2mm;
  font-size: 7.3pt;
  color: #4D4D4D;
  line-height: 1.45;
}

/* 02 装订提示 */
.callout {
  background: #F2F2F2;
  border-left: 1.2mm solid #000000;
  padding: 2mm 2.8mm;
  font-size: 7.8pt;
  line-height: 1.45;
  margin-bottom: 3mm;
}

.step-list {
  display: flex;
  flex-direction: column;
}

.step-row {
  display: flex;
  align-items: flex-start;
  margin-bottom: 2.2mm;
  font-size: 8.2pt;
  line-height: 1.45;
}

.step-row:last-child {
  margin-bottom: 0;
}

.step-num {
  background: #000000;
  color: #FFFFFF;
  font-size: 7pt;
  font-weight: 700;
  width: 4.5mm;
  height: 4.5mm;
  line-height: 4.5mm;
  text-align: center;
  margin-right: 2.4mm;
  margin-top: 0.4mm;
  flex-shrink: 0;
}

/* 03 底部二维码与协议 */
.footer-block {
  border-top: 0.6mm solid #000000;
  padding-top: 3mm;
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
}

.footer-left {
  flex: 1;
  padding-right: 4mm;
}

.footer-title {
  font-size: 8pt;
  font-weight: 700;
  letter-spacing: 0.04em;
  margin-bottom: 1.2mm;
}

.footer-desc {
  font-size: 7.5pt;
  color: #4D4D4D;
  line-height: 1.4;
}

.footer-url {
  display: inline-block;
  margin-top: 1.5mm;
  font-size: 8pt;
  font-weight: 700;
  border-bottom: 0.3mm solid #000000;
  padding-bottom: 0.3mm;
}

.footer-license {
  margin-top: 2mm;
  font-size: 6.8pt;
  color: #4D4D4D;
  letter-spacing: 0.04em;
}

.qr-box {
  width: 21mm;
  height: 21mm;
  border: 0.35mm solid #000000;
  padding: 1mm;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}

.qr-box svg {
  width: 100%;
  height: 100%;
  display: block;
}
"""


def make_qr_svg(url: str) -> str:
    qr = segno.make(url, error="m")
    return qr.svg_inline(border=0, dark="#000000", light=None)


def render_card(batch: str, serial_text: str, qr_svg: str) -> str:
    return f"""
    <div class="card">
      <div class="card-top">
        <div class="header-top">
          <div class="brand-block">
            <span class="brand-code mono">PREP</span>
            <span class="brand-full">Plural Response &amp; Emergency Protocol</span>
          </div>
        </div>
        <div class="hatch-bar"></div>

        <div class="doc-title-row">
          <span class="doc-title-cn">装箱清单与装订说明</span>
          <span class="doc-title-en mono">PACKING LIST &amp; ASSEMBLY</span>
        </div>

        <div class="meta-bar mono">
          <span>BATCH: {batch}</span>
          <span class="meta-pill">{serial_text}</span>
        </div>

        <div class="section">
          <div class="section-head">
            <span class="section-head-left">01 / 装箱清单</span>
            <span class="section-head-right mono">CONTENTS</span>
          </div>

          <div class="check-item">
            <div class="check-left">
              <div class="checkbox"></div>
              <div>
                <div class="item-name">手册内页</div>
                <div class="item-spec">A4 规格 / 30 孔活页 / 80g 米白道林纸</div>
              </div>
            </div>
            <div class="item-qty mono">× 1 套</div>
          </div>

          <div class="check-item">
            <div class="check-left">
              <div class="checkbox"></div>
              <div>
                <div class="item-name">PVC 便携图卡</div>
                <div class="item-spec">100×140mm 配套附件</div>
              </div>
            </div>
            <div class="item-qty mono">× 1 套</div>
          </div>

          <div class="check-item">
            <div class="check-left">
              <div class="checkbox"></div>
              <div>
                <div class="item-name">30 孔活页夹外壳</div>
                <div class="item-spec">配套活页装订壳</div>
              </div>
            </div>
            <div class="item-qty mono">× 1 个</div>
          </div>

          <div class="note-text">
            请开箱后核对物料。如运输途中出现缺页、折损或配件缺失，请通过下方链接或联络渠道反馈补发。
          </div>
        </div>

        <div class="section">
          <div class="section-head">
            <span class="section-head-left">02 / 装订提示</span>
            <span class="section-head-right mono">ASSEMBLY</span>
          </div>

          <div class="callout">
            为防止快递运输中纸张惯性拉扯导致活页孔撕裂或环扣变形，<strong>内页与外壳已做分离封装</strong>，请按以下步骤装订：
          </div>

          <div class="step-list">
            <div class="step-row">
              <div class="step-num mono">1</div>
              <div>拆开内页防潮袋与腰封，保持原有页码顺序，勿打乱。</div>
            </div>
            <div class="step-row">
              <div class="step-num mono">2</div>
              <div>打开活页夹环扣，<strong>将内页分 2–3 叠依次套入</strong>（单次整本硬塞易压伤孔位边缘）。</div>
            </div>
            <div class="step-row">
              <div class="step-num mono">3</div>
              <div>轻拍纸张边缘确认 30 孔全部对齐落位后，扣紧环扣即可使用。</div>
            </div>
          </div>
        </div>
      </div>

      <div class="footer-block">
        <div class="footer-left">
          <div class="footer-title">03 / 电子档与勘误 <span class="mono" style="color:#4D4D4D;font-weight:600;">DIGITAL &amp; ERRATA</span></div>
          <div class="footer-desc">获取最新修订版、PDF 电子档及提交勘误反馈：</div>
          <div class="footer-url mono">{URL}</div>
          <div class="footer-license mono">LICENSE: CC-BY-NC-SA 4.0</div>
        </div>
        <div class="qr-box">
          {qr_svg}
        </div>
      </div>
    </div>
    """


def build_pdf(count: int, batch: str, blank: bool, output: Path) -> None:
    qr_svg = make_qr_svg(URL)
    cards = []

    if blank:
        # 留空手写模式：默认只生成 1 张 A4（含 2 张相同 A5）
        serial = f"NO. [   / {count:02d}]"
        cards = [render_card(batch, serial, qr_svg)] * 2
    else:
        for i in range(1, count + 1):
            serial = f"NO. {i:02d} / {count:02d}"
            cards.append(render_card(batch, serial, qr_svg))

    sheets_html = []
    for idx in range(0, len(cards), 2):
        left = cards[idx]
        right = cards[idx + 1] if idx + 1 < len(cards) else '<div class="card empty"></div>'
        sheets_html.append(
            f"""
            <div class="sheet">
              <div class="cut-tick-top"></div>
              <div class="cut-guide"></div>
              <div class="cut-tick-bottom"></div>
              {left}
              {right}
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
  {''.join(sheets_html)}
</body>
</html>
"""
    HTML(string=html_doc).write_pdf(str(output))
    print(f"Generated {output} ({len(sheets_html)} A4 landscape sheet(s))")


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 A4 横版双拼 A5 装箱清单与装订提示卡 PDF")
    parser.add_argument("--count", type=int, default=10, help="总卡片数量（默认 10，即 5 张 A4）")
    parser.add_argument("--batch", type=str, default="2026.12.24", help="版本批次日期（默认 2026.12.24）")
    parser.add_argument("--blank", action="store_true", help="编号留空手写（仅生成 1 张双拼 A4）")
    parser.add_argument("-o", "--output", type=Path, default=Path("prep_packing_card_a4_2up.pdf"), help="输出 PDF 路径")
    args = parser.parse_args()

    build_pdf(args.count, args.batch, args.blank, args.output)


if __name__ == "__main__":
    main()