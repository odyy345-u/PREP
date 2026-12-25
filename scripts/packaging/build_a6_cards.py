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
A6 350g 硬卡纸（105 × 148 mm）双卡系统批量生成脚本
延续瑞士国际主义网格 × 航空 QRH 检查单视觉体系（纯黑 K100 矢量印刷）。

产出文件：
1. prep_a6_01_assembly_anchor.pdf
   - 正面（奇数页，DOC.ID: PREP-REV01-ASM）：开箱物料速核 + 分离封装说明 + 30孔无损装订三步规程 + 配额编号 NO. XX/15
   - 背面（偶数页，DOC.ID: PREP-REV01-ANC）：日常桌面/床头现实锚定四步立卡（装订完手册后长期立于桌面或夹入首页）
   - 默认输出奇偶交替双面 PDF（共 30 页 = 15 张双面卡），可直接配合 ./mp2014-duplex.sh -t Manual 手送台双面打印。

2. prep_a6_02_tactical_wallet.pdf (& _single.pdf)
   - 正面（奇数页，DOC.ID: PREP-REV01-IDX）：附录 C 图卡舱顶盖症状分流速查卡（免裁切直嵌珍珠棉 106×149mm 卡槽覆盖 13 张 PVC 图卡）
   - 背面（偶数页，DOC.ID: PREP-REV01-WLT）：附录 A 随身钱包极简急救双联模版（上下共线双 85.6×54.0mm 标准银行卡框，可整张留存/锁屏拍照，亦可裁切对折入卡包）
"""

import argparse
from html import escape
from pathlib import Path
import segno
from weasyprint import HTML

DEFAULT_URL = "https://openlist.odyy345.com/PREP"


def make_hazard_svg(
    width_mm: float = 94.0,
    height_mm: float = 2.2,
    stripe_w: float = 1.35,
    period: float = 3.4,
) -> str:
    """纯矢量多边形精确裁切 45° 警戒斜纹条，杜绝任何打印机渐变失真。"""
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


def make_qr_svg(url: str) -> str:
    qr = segno.make(url, error="m")
    return qr.svg_inline(border=0, dark="#000000", light=None)


CSS = """
@page {
  size: 105mm 148mm;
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
  background: #FFFFFF;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}

.mono {
  font-family: "JetBrainsMono Nerd Font", "JetBrains Mono", "Sarasa Mono SC", "Sarasa Gothic SC", "Source Han Sans SC", "Noto Sans CJK SC", sans-serif;
}

.kai {
  font-family: "方正楷体_GBK", "FZKai-Z03", "Kaiti SC", "STKaiti", "Noto Serif CJK SC", serif;
}

.card-page {
  width: 105mm;
  height: 148mm;
  padding: 5.5mm 5.5mm 5.0mm 5.5mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  position: relative;
  overflow: hidden;
  page-break-after: always;
}

.card-page:last-child {
  page-break-after: auto;
}

/* 顶部通用铭牌头 */
.hdr-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 0.75mm solid #000000;
  padding-bottom: 1.2mm;
}

.hdr-brand {
  display: flex;
  align-items: center;
}

.badge-prep {
  background: #000000;
  color: #FFFFFF;
  font-size: 8.8pt;
  font-weight: 800;
  letter-spacing: 0.08em;
  padding: 0.4mm 1.8mm;
  margin-right: 1.8mm;
}

.hdr-sub {
  font-size: 6.4pt;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.hdr-docid {
  font-size: 6.4pt;
  font-weight: 700;
  color: #333333;
  letter-spacing: 0.03em;
}

.hazard-wrap {
  margin-top: 1.1mm;
  width: 94mm;
  height: 2.2mm;
  line-height: 0;
}

.hazard-wrap svg {
  width: 100%;
  height: 2.2mm;
  display: block;
}

.title-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 1.6mm;
  padding-bottom: 1.4mm;
  border-bottom: 0.35mm solid #000000;
}

.title-cn {
  font-size: 10.2pt;
  font-weight: 800;
  letter-spacing: 0.02em;
  line-height: 1.15;
}

.title-en {
  font-size: 5.8pt;
  font-weight: 700;
  color: #4D4D4D;
  letter-spacing: 0.05em;
  margin-top: 0.3mm;
}

.quota-pill {
  border: 0.45mm solid #000000;
  padding: 0.5mm 1.8mm;
  font-size: 8.0pt;
  font-weight: 800;
  letter-spacing: 0.04em;
  white-space: nowrap;
}

/* 区块小标题 */
.sec-bar {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  border-bottom: 0.4mm solid #000000;
  padding-bottom: 0.5mm;
  margin-top: 2.1mm;
  margin-bottom: 1.5mm;
}

.sec-bar-l {
  font-size: 7.8pt;
  font-weight: 800;
}

.sec-bar-r {
  font-size: 5.8pt;
  font-weight: 700;
  color: #4D4D4D;
  letter-spacing: 0.06em;
}

/* A6-01 正面：分离封装提示与三步装订 */
.callout-box {
  background: #F2F2F2;
  border-left: 1.0mm solid #000000;
  padding: 1.3mm 2.0mm;
  font-size: 6.9pt;
  line-height: 1.38;
  margin-bottom: 1.6mm;
}

.step-row {
  display: flex;
  align-items: flex-start;
  margin-bottom: 1.5mm;
  font-size: 7.1pt;
  line-height: 1.38;
}

.step-row:last-child {
  margin-bottom: 0;
}

.step-num {
  background: #000000;
  color: #FFFFFF;
  font-size: 6.4pt;
  font-weight: 800;
  width: 3.8mm;
  height: 3.8mm;
  line-height: 3.8mm;
  text-align: center;
  margin-right: 1.8mm;
  margin-top: 0.25mm;
  flex-shrink: 0;
}

.chk-grid {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  row-gap: 1.1mm;
}

.chk-cell {
  width: 48.5%;
  display: flex;
  align-items: center;
  font-size: 6.8pt;
  font-weight: 700;
}

.chk-sq {
  width: 2.8mm;
  height: 2.8mm;
  border: 0.4mm solid #000000;
  margin-right: 1.3mm;
  flex-shrink: 0;
}

.chk-note {
  margin-top: 1.1mm;
  font-size: 6.1pt;
  color: #4D4D4D;
  line-height: 1.32;
}

/* 底部二维码栏 */
.ftr-qr {
  border-top: 0.5mm solid #000000;
  padding-top: 1.5mm;
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
}

.ftr-left {
  flex: 1;
  padding-right: 2.5mm;
}

.ftr-kicker {
  font-size: 6.2pt;
  font-weight: 800;
  letter-spacing: 0.03em;
}

.ftr-url {
  font-size: 6.8pt;
  font-weight: 800;
  margin-top: 0.4mm;
  border-bottom: 0.25mm solid #000000;
  display: inline-block;
}

.ftr-flip {
  margin-top: 0.9mm;
  font-size: 6.2pt;
  font-weight: 700;
  color: #000000;
}

.qr-mini {
  width: 13.5mm;
  height: 13.5mm;
  border: 0.3mm solid #000000;
  padding: 0.7mm;
  flex-shrink: 0;
}

.qr-mini svg {
  width: 100%;
  height: 100%;
  display: block;
}

/* ========== A6-01 背面：桌面现实锚定立卡 ========== */
.inv-banner {
  background: #000000;
  color: #FFFFFF;
  padding: 1.4mm 2.2mm;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.inv-title {
  font-size: 8.6pt;
  font-weight: 800;
  letter-spacing: 0.04em;
}

.inv-tag {
  border: 0.3mm solid #FFFFFF;
  padding: 0.2mm 1.2mm;
  font-size: 6.0pt;
  font-weight: 800;
  letter-spacing: 0.06em;
}

.anchor-lead {
  font-size: 7.0pt;
  font-weight: 700;
  padding: 1.4mm 0;
  border-bottom: 0.4mm solid #000000;
  line-height: 1.35;
  white-space: nowrap;
}

.rail-wrap {
  border-left: 1.1mm solid #000000;
  padding-left: 2.6mm;
  margin-top: 2.2mm;
  display: flex;
  flex-direction: column;
  gap: 2.5mm;
}

.anc-item-head {
  display: flex;
  align-items: center;
  margin-bottom: 0.4mm;
}

.anc-code {
  background: #000000;
  color: #FFFFFF;
  font-size: 6.4pt;
  font-weight: 800;
  padding: 0.15mm 1.3mm;
  margin-right: 1.5mm;
}

.anc-name {
  font-size: 8.2pt;
  font-weight: 800;
}

.anc-desc {
  font-size: 7.5pt;
  font-weight: 700;
  line-height: 1.38;
}

.local-box {
  border: 0.35mm dashed #000000;
  padding: 1.8mm 2.2mm;
  margin-top: 2.4mm;
  font-size: 7.0pt;
  line-height: 1.75;
}

.local-box-head {
  font-size: 6.2pt;
  font-weight: 800;
  letter-spacing: 0.04em;
  border-bottom: 0.25mm solid #000000;
  padding-bottom: 0.4mm;
  margin-bottom: 0.8mm;
  display: flex;
  justify-content: space-between;
}

.u-line {
  display: inline-block;
  border-bottom: 0.3mm solid #000000;
  height: 3.0mm;
  vertical-align: -0.3mm;
}

.sos-pill {
  background: #000000;
  color: #FFFFFF;
  font-weight: 800;
  padding: 0.1mm 1.1mm;
  font-size: 6.6pt;
}

.motto-ftr {
  border-top: 0.5mm solid #000000;
  padding-top: 1.1mm;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 6.0pt;
  font-weight: 800;
  letter-spacing: 0.05em;
}

/* ========== A6-02 正面：附录 C 图卡舱顶盖战术检索卡 ========== */
.idx-group {
  margin-top: 1.4mm;
}

.idx-ghead {
  background: #EFEFEF;
  border-left: 0.9mm solid #000000;
  border-bottom: 0.25mm solid #000000;
  padding: 0.45mm 1.5mm;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 6.4pt;
  font-weight: 800;
  margin-bottom: 0.7mm;
}

.idx-ghead.redline {
  background: #000000;
  color: #FFFFFF;
}

.idx-table {
  width: 100%;
  border-collapse: collapse;
}

.idx-table td {
  padding: 0.42mm 0;
  font-size: 6.5pt;
  line-height: 1.24;
  border-bottom: 0.18mm solid #E2E2E2;
  vertical-align: middle;
}

.idx-table tr:last-child td {
  border-bottom: none;
}

.cid-tag {
  display: inline-block;
  border: 0.32mm solid #000000;
  font-size: 6.1pt;
  font-weight: 800;
  padding: 0.1mm 1.0mm;
  text-align: center;
  width: 9.6mm;
}

.cid-tag.inv {
  background: #000000;
  color: #FFFFFF;
}

.idx-sym {
  padding-left: 1.3mm;
  color: #222222;
}

.idx-act {
  text-align: right;
  font-weight: 800;
  white-space: nowrap;
}

.c13-highlight td {
  background: #F2F2F2;
  font-weight: 800;
  padding-top: 0.65mm;
  padding-bottom: 0.65mm;
  border-top: 0.3mm solid #000000;
  border-bottom: 0.3mm solid #000000 !important;
}

/* ========== A6-02 背面：ISO 85.6×54.0mm 双联随身钱包急救卡 ========== */
.wlt-page {
  width: 105mm;
  height: 148mm;
  padding: 4.5mm 5.5mm 4.5mm 5.5mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  align-items: center;
  page-break-after: always;
}

.wlt-page:last-child {
  page-break-after: auto;
}

.wlt-top-hint {
  width: 94mm;
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  border-bottom: 0.4mm solid #000000;
  padding-bottom: 0.8mm;
  font-size: 5.9pt;
  font-weight: 800;
}

.wlt-sub-hint {
  width: 94mm;
  font-size: 5.6pt;
  color: #333333;
  line-height: 1.28;
  text-align: center;
}

/* 上下共线对折双银行卡总框：85.6mm × 108.0mm（单张严格 85.6 × 54.0mm） */
.bifold-frame {
  width: 85.6mm;
  height: 108.0mm;
  position: relative;
  border: 0.25mm dashed #333333;
}

.wlt-crop {
  position: absolute;
  width: 2.4mm;
  height: 2.4mm;
  border-color: #000000;
  border-style: solid;
}
.wlt-crop.tl { top: -0.3mm; left: -0.3mm; border-width: 0.4mm 0 0 0.4mm; }
.wlt-crop.tr { top: -0.3mm; right: -0.3mm; border-width: 0.4mm 0.4mm 0 0; }
.wlt-crop.bl { bottom: -0.3mm; left: -0.3mm; border-width: 0 0 0.4mm 0.4mm; }
.wlt-crop.br { bottom: -0.3mm; right: -0.3mm; border-width: 0 0.4mm 0.4mm 0; }

.iso-card {
  width: 85.6mm;
  height: 54.0mm;
  padding: 2.3mm 2.8mm 2.1mm 2.8mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  overflow: hidden;
}

.iso-card.top-card {
  border-bottom: 0.35mm dashed #000000;
}

.iso-hdr {
  background: #000000;
  color: #FFFFFF;
  padding: 0.8mm 1.8mm;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 6.4pt;
  font-weight: 800;
}

.iso-body {
  font-size: 6.2pt;
  line-height: 1.42;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  flex: 1;
  padding-top: 1.2mm;
}

.iso-step {
  margin-bottom: 0.7mm;
}

.iso-redlines {
  background: #F3F3F3;
  border-left: 0.9mm solid #000000;
  padding: 0.9mm 1.4mm;
  font-size: 5.95pt;
  line-height: 1.36;
}

.med-row {
  border-bottom: 0.22mm solid #BBBBBB;
  padding: 0.55mm 0;
  font-size: 6.1pt;
  line-height: 1.36;
}

.med-notice {
  border: 0.35mm solid #000000;
  padding: 0.95mm 1.3mm;
  font-size: 5.85pt;
  line-height: 1.34;
  margin-top: 0.6mm;
}

.wlt-ftr {
  width: 94mm;
  border-top: 0.35mm solid #000000;
  padding-top: 0.8mm;
  display: flex;
  justify-content: space-between;
  font-size: 5.6pt;
  font-weight: 700;
  color: #333333;
}
"""


def render_a6_01_front(serial_text: str, qr_svg: str, hazard_svg: str, url: str) -> str:
    return f"""
    <div class="card-page">
      <div>
        <div class="hdr-top">
          <div class="hdr-brand">
            <span class="badge-prep mono">PREP</span>
            <span class="hdr-sub mono">REV 01 // KIT GUIDE</span>
          </div>
          <span class="hdr-docid mono">DOC.ID: PREP-REV01-ASM</span>
        </div>

        <div class="hazard-wrap">{hazard_svg}</div>

        <div class="title-row">
          <div>
            <div class="title-cn">活页装订与开箱核验卡</div>
            <div class="title-en mono">SAFE BINDING &amp; PACKING CHECKLIST</div>
          </div>
          <span class="quota-pill mono">{escape(serial_text)}</span>
        </div>

        <div class="sec-bar">
          <span class="sec-bar-l">01 / 无损装订三步规程</span>
          <span class="sec-bar-r mono">ASSEMBLY SOP</span>
        </div>

        <div class="callout-box">
          为防快递运输中纸张惯性拉裂 30 个活页孔或撞弯环扣，<strong>手册内页与活页夹外壳已做分离封装</strong>，请按顺序装订：
        </div>

        <div>
          <div class="step-row">
            <span class="step-num mono">1</span>
            <div><strong>拆封保序：</strong>划开内页防潮袋封签，保持原有页码与外侧阶梯切口标对齐，切勿打乱顺序。</div>
          </div>
          <div class="step-row">
            <span class="step-num mono">2</span>
            <div><strong>分叠入环（关键）：</strong>打开活页夹环扣，<strong>将内页分 3 叠依次套入</strong>（单次整本硬塞极易压裂孔位边缘）。</div>
          </div>
          <div class="step-row">
            <span class="step-num mono">3</span>
            <div><strong>落位与按需抽换：</strong>轻拍纸边确认 30 孔全部顺滑落位后扣紧环扣；用不上的共病章节可在稳定期整节抽走。</div>
          </div>
        </div>

        <div class="sec-bar">
          <span class="sec-bar-l">02 / 盒内核心组件核对</span>
          <span class="sec-bar-r mono">MANIFEST</span>
        </div>

        <div class="chk-grid">
          <div class="chk-cell"><span class="chk-sq"></span><span>A4 活页内页包 + 外壳</span></div>
          <div class="chk-cell"><span class="chk-sq"></span><span>附录 C 防水 PVC 卡(13张)</span></div>
          <div class="chk-cell"><span class="chk-sq"></span><span>230g 致持有者签名信</span></div>
          <div class="chk-cell"><span class="chk-sq"></span><span>350g A6 速查与锚定双卡</span></div>
        </div>
        <div class="chk-note">
          注：活页夹口袋内附赠 1 枚保留底纸的【可选书脊贴】；如需居家隐私伪装，请保持空白外壳勿粘贴。若有缺页折损请扫码反馈补发。
        </div>
      </div>

      <div class="ftr-qr">
        <div class="ftr-left">
          <div class="ftr-kicker">03 / 开源电子档与修订仓 <span class="mono" style="color:#4D4D4D;">REPOSITORY</span></div>
          <div class="ftr-url mono">{escape(url)}</div>
          <div class="ftr-flip">↻ 装订完成后请翻至背面：日常桌面/床头现实锚定立卡</div>
        </div>
        <div class="qr-mini">{qr_svg}</div>
      </div>
    </div>
    """


def render_a6_01_back(year: str = "2027") -> str:
    return f"""
    <div class="card-page">
      <div>
        <div class="inv-banner">
          <span class="inv-title">现实锚定立卡 <span class="mono" style="font-size:7.2pt;font-weight:700;">// DESK ANCHOR</span></span>
          <span class="inv-tag mono">STEP-BY-STEP</span>
        </div>

        <div class="anchor-lead">
          头晕、断片或分不清时空时，停下手里的事，顺着左黑线做这 4 步：
        </div>

        <div class="rail-wrap">
          <div>
            <div class="anc-item-head">
              <span class="anc-code mono">STEP 01</span>
              <span class="anc-name">看日期 · 确认当下安全</span>
            </div>
            <div class="anc-desc kai">
              看一眼手机锁屏上的当前年份与日期：过去的危险已经结束，身体已经长大，你现在很安全。
            </div>
          </div>

          <div>
            <div class="anc-item-head">
              <span class="anc-code mono">STEP 02</span>
              <span class="anc-name">踩地面 · 唤醒身体触感</span>
            </div>
            <div class="anc-desc kai">
              坐稳或靠墙，双脚用力往下踩实地板；伸手摸一摸冰凉的桌面硬边，或握紧手边的固定锚定物。
            </div>
          </div>

          <div>
            <div class="anc-item-head">
              <span class="anc-code mono">STEP 03</span>
              <span class="anc-name">慢呼气 · 给生理踩刹车</span>
            </div>
            <div class="anc-desc kai">
              闭嘴用鼻子慢吸气数 4 下 → 嘟起嘴慢慢吹气数 6 下。重复做 3 次，把紧绷的肩膀放下来。
            </div>
          </div>

          <div>
            <div class="anc-item-head">
              <span class="anc-code mono">STEP 04</span>
              <span class="anc-name">拿工具 · 不靠脑子硬撑</span>
            </div>
            <div class="anc-desc kai">
              读不进长句 → 直接拿盒内【PVC 图形卡】；<br/>找处置步骤 → 按手册外侧黑块一翻直达【08 极简汇总】。
            </div>
          </div>
        </div>

        <div class="local-box">
          <div class="local-box-head">
            <span>个人安全锚点速查（状态平稳时手写填入）</span>
            <span class="mono">DOC.ID: PREP-REV01-ANC</span>
          </div>
          <div>本房间安全标志物：<span class="u-line" style="width:54mm;"></span></div>
          <div>手册 / 图卡 / 药盒位置：<span class="u-line" style="width:48mm;"></span></div>
          <div>首选知情联系人：<span class="u-line" style="width:30mm;"></span> &nbsp;急症直拨 <span class="sos-pill mono">120</span> <span class="sos-pill mono">110</span></div>
        </div>
      </div>

      <div class="motto-ftr mono">
        <span>PREP // REV 01</span>
        <span>KEEP CALM · STAY ANCHORED · STAY SAFE</span>
      </div>
    </div>
    """


def render_a6_02_front(hazard_svg: str) -> str:
    return f"""
    <div class="card-page">
      <div>
        <div class="hdr-top">
          <div class="hdr-brand">
            <span class="badge-prep mono">PREP</span>
            <span class="hdr-sub mono">APPENDIX C // C-01 ~ C-13</span>
          </div>
          <span class="hdr-docid mono">DOC.ID: PREP-REV01-IDX</span>
        </div>

        <div class="hazard-wrap">{hazard_svg}</div>

        <div class="title-row">
          <div>
            <div class="title-cn">图形引导卡 · 症状分流顶盖卡</div>
            <div class="title-en mono">TACTICAL PVC DECK COVER &amp; 0.5S ROUTING INDEX</div>
          </div>
          <span class="quota-pill mono">13 CARDS</span>
        </div>

        <!-- GROUP A -->
        <div class="idx-group">
          <div class="idx-ghead">
            <span>01 / 惊恐刹车与现实接地</span>
            <span class="mono">GROUNDING</span>
          </div>
          <table class="idx-table">
            <tr>
              <td style="width:10.5mm;"><span class="cid-tag mono">C-01</span></td>
              <td class="idx-sym">惊恐喘不上气 / 心慌发抖</td>
              <td class="idx-act">停下来 · 4-6 慢呼吸</td>
            </tr>
            <tr>
              <td><span class="cid-tag mono">C-02</span></td>
              <td class="idx-sym">轻中度解离 / 思绪飘散走神</td>
              <td class="idx-act">5-4-3-2-1 感官拉回</td>
            </tr>
            <tr>
              <td><span class="cid-tag mono">C-03</span></td>
              <td class="idx-sym">重度解离 / 身体麻木隔层膜</td>
              <td class="idx-act">冷水 / 握冰 / 推墙强接地</td>
            </tr>
            <tr>
              <td><span class="cid-tag mono">C-04</span></td>
              <td class="idx-sym">创伤闪回 / 分不清过去与现在</td>
              <td class="idx-act">核对年份房间 · 现实锚定</td>
            </tr>
          </table>
        </div>

        <!-- GROUP B -->
        <div class="idx-group">
          <div class="idx-ghead">
            <span>02 / 感官过载与基础需求</span>
            <span class="mono">REGULATION</span>
          </div>
          <table class="idx-table">
            <tr>
              <td style="width:10.5mm;"><span class="cid-tag mono">C-05</span></td>
              <td class="idx-sym">嫌吵怕光 / 崩溃或关机失语</td>
              <td class="idx-act">离人群 · 关灯戴耳机躲避</td>
            </tr>
            <tr>
              <td><span class="cid-tag mono">C-06</span></td>
              <td class="idx-sym">莫名烦躁 / 虚弱头晕发冷</td>
              <td class="idx-act">喝水 / 吃糖 / 如厕 / 保暖</td>
            </tr>
          </table>
        </div>

        <!-- GROUP C -->
        <div class="idx-group">
          <div class="idx-ghead redline">
            <span>03 / 防损安全红线（高危冲动必看）</span>
            <span class="mono">REDLINE</span>
          </div>
          <table class="idx-table">
            <tr>
              <td style="width:10.5mm;"><span class="cid-tag mono">C-07</span></td>
              <td class="idx-sym">强烈自伤冲动 / 绝望破坏欲</td>
              <td class="idx-act">隔离危险品 + 等 15 分钟</td>
            </tr>
            <tr>
              <td><span class="cid-tag mono">C-08</span></td>
              <td class="idx-sym">脑雾 / 躁狂 / 失控期铁律</td>
              <td class="idx-act">禁乱发言 · 禁花钱 · 禁乱服药</td>
            </tr>
          </table>
        </div>

        <!-- GROUP D -->
        <div class="idx-group">
          <div class="idx-ghead">
            <span>04 / 系统协作 · 幼龄 · 户外与外部求助</span>
            <span class="mono">SUPPORT</span>
          </div>
          <table class="idx-table">
            <tr>
              <td style="width:10.5mm;"><span class="cid-tag mono">C-09</span></td>
              <td class="idx-sym">撑不住想换人 / 内部静默失联</td>
              <td class="idx-act">歌单锚物呼叫 / 安心躺平</td>
            </tr>
            <tr>
              <td><span class="cid-tag mono">C-10</span></td>
              <td class="idx-sym">小朋友 / 幼龄成员在前台</td>
              <td class="idx-act">锁门待屋内 · 禁火电 · 找大人</td>
            </tr>
            <tr>
              <td><span class="cid-tag mono">C-11</span></td>
              <td class="idx-sym">在室外迷路 / 突发记忆断片</td>
              <td class="idx-act">看蓝点 · 进亮堂店 · 打车回家</td>
            </tr>
            <tr>
              <td><span class="cid-tag mono">C-12</span></td>
              <td class="idx-sym">独自无法应对需外部介入</td>
              <td class="idx-act">按一/二/三级顺序求助</td>
            </tr>
            <tr class="c13-highlight">
              <td><span class="cid-tag inv mono">C-13</span></td>
              <td class="idx-sym"><strong>此刻失语说不出话</strong></td>
              <td class="idx-act">直接抽出递给旁人看 →</td>
            </tr>
          </table>
        </div>
      </div>

      <div class="motto-ftr">
        <span style="font-size:5.9pt;">置于珍珠棉卡舱顶层防尘 · 背面附可裁切随身钱包急救卡 ↻</span>
        <span class="mono">PREP-REV01</span>
      </div>
    </div>
    """


def render_a6_02_back() -> str:
    return """
    <div class="wlt-page">
      <div class="wlt-top-hint">
        <span>APPENDIX A // 随身钱包/锁屏急救双联卡</span>
        <span class="mono">ISO 85.6×54.0MM × 2</span>
      </div>

      <div class="wlt-sub-hint">
        稳定期填写（易遗失场景请按脱敏规范隐去门牌与具体药名）。可整张保留作卡舱底板/手机锁屏拍照，或沿外框剪下、沿中线对折背靠背塑封塞入卡包。
      </div>

      <div class="bifold-frame">
        <div class="wlt-crop tl"></div>
        <div class="wlt-crop tr"></div>
        <div class="wlt-crop bl"></div>
        <div class="wlt-crop br"></div>

        <!-- 上卡：给自己看 (85.6 × 54.0 mm) -->
        <div class="iso-card top-card">
          <div class="iso-hdr">
            <span>PREP // 01 给自己看（头晕 · 断片 · 迷茫时）</span>
            <span class="mono">现在是 [ 202_ ] 年</span>
          </div>
          <div class="iso-body">
            <div>
              <div class="iso-step"><strong>停一下，你现在是安全的。</strong>不需要立刻解决任何事，照做 3 步：</div>
              <div class="iso-step"><strong>1. 稳住身体：</strong>坐下或靠墙踩实地面。鼻吸 4 秒 → 嘴慢吹 6 秒，做 3 次。</div>
              <div class="iso-step"><strong>2. 找知情人：</strong>首选 [ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; ] 电话 [ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; ]</div>
              <div class="iso-step">&nbsp;&nbsp;&nbsp;&nbsp;备选 [ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; ] 电话 [ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; ] ｜ 急救 <span class="sos-pill mono" style="font-size:5.5pt;">120</span> <span class="sos-pill mono" style="font-size:5.5pt;">110</span></div>
            </div>
            <div class="iso-redlines">
              <div><strong>× 守住底线：</strong>不乱回消息/不公开发言/不向不知情者泄密；不网购/不刷大钱/不转账；不喝酒/不乱吃药/不骑车开车。</div>
              <div><strong>→ 回家方式：</strong>打开打车软件直接点收藏的 [ 家 / 宿舍 ]，或发定位给上方联系人。</div>
            </div>
          </div>
        </div>

        <!-- 下卡：给医护或路人看 (85.6 × 54.0 mm) -->
        <div class="iso-card">
          <div class="iso-hdr">
            <span>紧急医疗与协助提示 // 02 给医护或路人看</span>
            <span class="mono">MEDICAL &amp; AID</span>
          </div>
          <div class="iso-body">
            <div>
              <div class="med-row"><strong>姓名：</strong>[ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; ] &nbsp;<strong>药物/食物过敏史：</strong>[ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; ]（无填“无”）</div>
              <div class="med-row"><strong>基础病史 / 随身急救物：</strong>[ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; ]</div>
              <div class="med-row"><strong>当前长期服药：</strong>[ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; ]（详见药袋或问联系人）</div>
              <div class="med-row" style="border-bottom:none;"><strong>紧急联系人：</strong>[ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; ]（关系:[ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; ]）<strong>电话：</strong>[ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; ]</div>
            </div>
            <div class="med-notice">
              <strong>您好，打扰了：</strong>我目前突发头晕/低血糖或暂时无法开口说话（无攻击性）。<strong>若我意识清醒：</strong>请帮我找安静座位休息 10 分钟即可，无需急着与我对话或拨打 120；<strong>若我昏迷、抽搐、呼吸困难或受伤：</strong>请立即拨打 <strong>120</strong> 并联系上方紧急联系人。非常感谢您的善意！
            </div>
          </div>
        </div>
      </div>

      <div class="wlt-ftr mono">
        <span>✂ OUTER CUT: 85.6×108MM · CENTER FOLD: 85.6×54MM</span>
        <span>DOC.ID: PREP-REV01-WLT</span>
      </div>
    </div>
    """


def write_html_pdf(pages: list[str], output_path: Path) -> None:
    html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <style>{CSS}</style>
</head>
<body>
  {''.join(pages)}
</body>
</html>
"""
    doc = HTML(string=html_doc).render()
    expected = len(pages)
    if len(doc.pages) != expected:
        raise RuntimeError(
            f"[版面溢出警告] {output_path.name} 预期 {expected} 页，实际渲染出 {len(doc.pages)} 页！"
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.write_pdf(str(output_path))
    print(f"Generated {output_path} ({len(doc.pages)} A6 page(s) = {len(doc.pages)//2} duplex card(s))")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="生成 PREP REV 01 A6 350g 硬卡纸双卡系统 PDF（105×148mm 原生奇偶交替双面版）"
    )
    parser.add_argument("--count", type=int, default=15, help="套组配额总数（默认 15 套）")
    parser.add_argument("--blank", action="store_true", help="A6-01 仅生成 1 张编号留空手写版（2 页）")
    parser.add_argument("--year", type=str, default="2027", help="现实锚定卡默认年份（默认 2027）")
    parser.add_argument("--url", type=str, default=DEFAULT_URL, help="二维码与数字仓库链接")
    parser.add_argument(
        "--out-card1",
        type=Path,
        default=Path("dist/03_定制双本档案箱量产总包_360x257x85_5层E瓦/03_自家打印_盒内白卡与A6硬卡/prep_a6_01_assembly_anchor_duplex.pdf"),
        help="A6-01 输出路径",
    )
    parser.add_argument(
        "--out-card2",
        type=Path,
        default=Path("dist/03_定制双本档案箱量产总包_360x257x85_5层E瓦/03_自家打印_盒内白卡与A6硬卡/prep_a6_02_tactical_wallet_duplex.pdf"),
        help="A6-02 批量双面输出路径（与 count 相同张数，便于直接走 mp2014-duplex.sh）",
    )
    parser.add_argument(
        "--out-card2-single",
        type=Path,
        default=Path("dist/03_定制双本档案箱量产总包_360x257x85_5层E瓦/03_自家打印_盒内白卡与A6硬卡/prep_a6_02_tactical_wallet_single.pdf"),
        help="A6-02 单张母版输出路径（仅 2 页，便于 lp -n 多份打印）",
    )
    args = parser.parse_args()

    qr_svg = make_qr_svg(args.url)
    hazard_svg = make_hazard_svg(width_mm=94.0, height_mm=2.2, stripe_w=1.35, period=3.4)

    # 1. 构建 A6-01（配额编号奇偶交替）
    c1_pages: list[str] = []
    back_01 = render_a6_01_back(year=args.year)
    if args.blank:
        serial = f"NO. [   / {args.count:02d}]"
        c1_pages.append(render_a6_01_front(serial, qr_svg, hazard_svg, args.url))
        c1_pages.append(back_01)
    else:
        for i in range(1, args.count + 1):
            serial = f"NO. {i:02d} / {args.count:02d}"
            c1_pages.append(render_a6_01_front(serial, qr_svg, hazard_svg, args.url))
            c1_pages.append(back_01)
    write_html_pdf(c1_pages, args.out_card1)

    # 2. 构建 A6-02（单张母版 2 页 + 批量双面版 2*count 页）
    front_02 = render_a6_02_front(hazard_svg)
    back_02 = render_a6_02_back()
    write_html_pdf([front_02, back_02], args.out_card2_single)
    if not args.blank:
        write_html_pdf([front_02, back_02] * args.count, args.out_card2)


if __name__ == "__main__":
    main()
