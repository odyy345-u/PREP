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
【06 商家定制 5 层特硬 EE 瓦双本盒（360×257×85mm · 刀图 769×724mm）】
工程总装、珍珠棉排样裁切与标准装箱 SOP 指引（3 页 A4 横版）

输出产物：
dist/06_双本盒_商家定制刀图_360x257x85_5层E瓦/04_工程图与装箱指引/prep_vendor_360x257x85_engineering_guide.pdf
"""

import sys
from pathlib import Path
from weasyprint import HTML

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "legacy_boxes"))
from build_std36x26x8_full_print import COL_INK, F_MONO, F_SANS, svg_hazard_stripes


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
  font-family: "Sarasa Gothic SC", "更纱黑体 SC", "Sarasa UI SC", "Source Han Sans SC", "思源黑体", "Noto Sans CJK SC", "方正黑体_GBK", sans-serif;
  color: #000000;
  background: #FFFFFF;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}

.mono {
  font-family: "JetBrainsMono Nerd Font", "JetBrains Mono", "Sarasa Mono SC", "Sarasa Gothic SC", "Source Han Sans SC", "Noto Sans CJK SC", sans-serif;
}

.page {
  width: 297mm;
  height: 210mm;
  padding: 10mm 11mm 9mm 11mm;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  page-break-after: always;
}

.page:last-child {
  page-break-after: auto;
}

/* 顶部工程图标题栏 */
.hdr {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  border-bottom: 0.9mm solid #000000;
  padding-bottom: 2.0mm;
}

.hdr-l {
  display: flex;
  align-items: center;
  gap: 3.0mm;
}

.badge {
  background: #000000;
  color: #FFFFFF;
  font-size: 11.5pt;
  font-weight: 900;
  letter-spacing: 0.1em;
  padding: 1.0mm 3.2mm;
}

.hdr-title {
  font-size: 11.2pt;
  font-weight: 900;
  letter-spacing: 0.01em;
  white-space: nowrap;
}

.hdr-sub {
  font-size: 7.2pt;
  font-weight: 700;
  color: #333333;
  margin-top: 0.5mm;
}

.hdr-r {
  text-align: right;
  font-size: 7.8pt;
  font-weight: 800;
  line-height: 1.35;
}

/* 底部页脚 */
.ftr {
  border-top: 0.45mm solid #000000;
  padding-top: 1.5mm;
  display: flex;
  justify-content: space-between;
  font-size: 6.8pt;
  font-weight: 800;
  letter-spacing: 0.04em;
}

/* 卡片与表格 */
.card {
  border: 0.5mm solid #000000;
  display: block;
}

.card-hdr {
  background: #000000;
  color: #FFFFFF;
  padding: 1.2mm 2.8mm;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 7.6pt;
  font-weight: 900;
  letter-spacing: 0.04em;
}

.card-body {
  padding: 2.4mm 3.0mm;
}

table.spec-tbl {
  width: 100%;
  border-collapse: collapse;
  font-size: 7.6pt;
}

table.spec-tbl th,
table.spec-tbl td {
  border-bottom: 0.3mm solid #000000;
  padding: 1.35mm 1.8mm;
  text-align: left;
  vertical-align: top;
  line-height: 1.38;
}

table.spec-tbl tr:last-child td,
table.spec-tbl tr:last-child th {
  border-bottom: none;
}

table.spec-tbl th {
  font-weight: 900;
  white-space: nowrap;
  width: 26%;
  background: #F4F4F4;
}

/* Sheet 1 主体 */
.s1-grid {
  display: flex;
  gap: 5.0mm;
  flex: 1;
  margin: 3.5mm 0;
}

.s1-left {
  width: 136mm;
  border: 0.5mm solid #000000;
  display: flex;
  flex-direction: column;
}

.s1-right {
  flex: 1;
  display: block;
}

.s1-right > .card:first-child {
  margin-bottom: 4.5mm;
}

/* Sheet 2 主体 */
.s2-grid {
  display: flex;
  gap: 5.5mm;
  flex: 1;
  margin: 3.2mm 0 2.8mm 0;
}

.s2-left {
  width: 106mm;
  display: flex;
  flex-direction: column;
  gap: 1.5mm;
}

.s2-right {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 1.5mm;
}

.sec-h {
  font-size: 9.2pt;
  font-weight: 900;
}

.sec-en {
  font-size: 6.6pt;
  font-weight: 800;
  color: #444444;
  margin-bottom: 1.2mm;
}

.notes-3 {
  display: flex;
  gap: 3.5mm;
}

.note-box {
  flex: 1;
  border: 0.45mm solid #000000;
  padding: 2.0mm 2.6mm;
  font-size: 7.2pt;
  line-height: 1.42;
}

.note-box > strong.nt {
  display: block;
  font-size: 7.5pt;
  margin-bottom: 0.8mm;
}

/* Sheet 3 主体 */
.s3-wrap {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 3.2mm;
  margin: 3.2mm 0;
}

.sop-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 2.8mm;
}

.sop-step {
  width: 89.5mm;
  border: 0.48mm solid #000000;
  padding: 2.0mm 2.6mm;
  display: flex;
  flex-direction: column;
  gap: 1.0mm;
}

.sop-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 0.35mm solid #000000;
  padding-bottom: 0.9mm;
}

.sop-num {
  background: #000000;
  color: #FFFFFF;
  font-size: 7.0pt;
  font-weight: 900;
  padding: 0.25mm 1.6mm;
}

.sop-title {
  font-size: 8.2pt;
  font-weight: 900;
}

.sop-txt {
  font-size: 7.2pt;
  line-height: 1.42;
}

table.bom-tbl {
  width: 100%;
  border-collapse: collapse;
  font-size: 7.1pt;
}

table.bom-tbl th {
  background: #000000;
  color: #FFFFFF;
  padding: 1.3mm 2.0mm;
  text-align: left;
  font-weight: 800;
}

table.bom-tbl td {
  border-bottom: 0.3mm solid #000000;
  padding: 1.25mm 2.0mm;
  vertical-align: middle;
  line-height: 1.32;
}

table.bom-tbl tr:nth-child(even) td {
  background: #F8F8F8;
}
"""


def make_isometric_box_svg() -> str:
    """绘制 360×257×85mm 5 层 EE 瓦母盒 3D 等轴测装配与封箱贴路径示意图。"""
    return f"""
    <svg xmlns="http://www.w3.org/2000/svg" width="134mm" height="142mm" viewBox="0 0 134 142">
      <!-- 盒体 3D 等轴测轮廓（浅牛皮色） -->
      <!-- 顶盖面 -->
      <polygon points="16,52 84,18 124,42 56,76" fill="#E6CDA9" stroke="#000000" stroke-width="0.9" stroke-linejoin="round"/>
      <!-- 左侧壁 -->
      <polygon points="16,52 56,76 56,104 16,80" fill="#D5B68C" stroke="#000000" stroke-width="0.9" stroke-linejoin="round"/>
      <!-- 前开启立面 -->
      <polygon points="56,76 124,42 124,70 56,104" fill="#DFC29B" stroke="#000000" stroke-width="0.9" stroke-linejoin="round"/>

      <!-- 顶盖 PREP 印刷版心示意 -->
      <polygon points="26,51 45,41.5 52,45.8 33,55.3" fill="#000000"/>
      <text x="38" y="49.5" font-family="{F_MONO}" font-size="4.4" font-weight="900" fill="#FFFFFF" transform="rotate(-26.5 38 49.5)">PREP</text>
      <text x="51" y="40.5" font-family="{F_MONO}" font-size="3.4" font-weight="900" fill="#000000" transform="rotate(-26.5 51 40.5)">REFERENCE ARCHIVE</text>

      <!-- 顶盖 96×66 补丁槽示意 -->
      <polygon points="73,38 92,28.5 103,35.2 84,44.7" fill="#FFFFFF" stroke="#000000" stroke-width="0.55" stroke-dasharray="1.6 1.0"/>
      <text x="80" y="38.5" font-family="{F_MONO}" font-size="3.2" font-weight="900" fill="#000000" transform="rotate(-26.5 80 38.5)">REV 01</text>
      <text x="85" y="42.5" font-family="{F_MONO}" font-size="2.3" font-weight="800" fill="#000000" transform="rotate(-26.5 85 42.5)">96×66 PATCH</text>

      <!-- 20cm C型三面封箱贴（顶55 + 前85 + 折入底60） -->
      <!-- 顶盖 55mm 段 -->
      <polygon points="74,55 92,46 102,52 84,61" fill="#F2F2F2" stroke="#000000" stroke-width="0.7"/>
      <!-- 前立面 85mm 贯通段 -->
      <polygon points="84,61 102,52 102,80 84,89" fill="#FFFFFF" stroke="#000000" stroke-width="0.7"/>
      <polygon points="84,61 102,52 102,57 84,66" fill="#000000"/>
      <text x="86.5" y="63.5" font-family="{F_MONO}" font-size="2.4" font-weight="900" fill="#FFFFFF" transform="rotate(-26.5 86.5 63.5)">SECURITY SEAL</text>
      <text x="86.5" y="75.5" font-family="{F_MONO}" font-size="2.6" font-weight="900" fill="#000000" transform="rotate(-26.5 86.5 75.5)">NO. 01/15</text>

      <!-- 跨底缝折入盒底 60mm 虚线箭标 -->
      <path d="M 93,85 L 93,104 L 78,108" fill="none" stroke="#000000" stroke-width="0.65" stroke-dasharray="2.0 1.2"/>
      <polygon points="75.5,108.6 80.2,109.2 78.8,105.6" fill="#000000"/>
      <text x="95.5" y="102.5" font-family="{F_SANS}" font-size="2.9" font-weight="900" fill="#000000">跨前底开盖缝</text>
      <text x="95.5" y="107.0" font-family="{F_MONO}" font-size="2.6" font-weight="800" fill="#000000">折贴盒底 60MM</text>

      <!-- 左侧壁 Z 轴标识 -->
      <text x="20" y="66" font-family="{F_MONO}" font-size="2.8" font-weight="900" fill="#000000" transform="rotate(31 20 66)">PREP // 5-PLY EE</text>
      <text x="20" y="73" font-family="{F_MONO}" font-size="2.5" font-weight="800" fill="#000000" transform="rotate(31 20 73)">Z-STACK: 78.0MM ▲</text>

      <!-- 尺寸标注线 -->
      <!-- 长 360mm (移至顶盖后上缘，彻底避开底部封箱箭标) -->
      <line x1="16" y1="45" x2="84" y2="11" stroke="#000000" stroke-width="0.45"/>
      <text x="48" y="25" font-family="{F_MONO}" font-size="3.0" font-weight="900" fill="#000000" text-anchor="middle" transform="rotate(-26.5 48 25)">L = 360MM (内净 330)</text>
      <!-- 宽 257mm -->
      <line x1="13" y1="84" x2="53" y2="108" stroke="#000000" stroke-width="0.45"/>
      <text x="30" y="100.5" font-family="{F_MONO}" font-size="2.9" font-weight="900" fill="#000000" text-anchor="middle" transform="rotate(31 30 100.5)">W = 257MM (内净 250)</text>
      <!-- 高 85mm -->
      <line x1="128" y1="42" x2="128" y2="70" stroke="#000000" stroke-width="0.45"/>
      <text x="130.5" y="58" font-family="{F_MONO}" font-size="2.9" font-weight="900" fill="#000000" transform="rotate(-90 130.5 58)">H=85MM</text>

      <!-- 底部 C 型路径公式框 -->
      <rect x="6" y="118" width="122" height="19" fill="#F6F6F6" stroke="#000000" stroke-width="0.55"/>
      <text x="10" y="125" font-family="{F_MONO}" font-size="3.1" font-weight="900" fill="#000000">20CM C-WRAP SEAL PATH // 三面跨底缝锁口公式</text>
      <text x="10" y="132.5" font-family="{F_SANS}" font-size="2.75" font-weight="800" fill="#000000">顶盖前缘 55mm + 前立面 85mm + 盒底锁口 60mm = 200mm（100% 锁死开盖缝）</text>
    </svg>
    """


def make_z_stack_svg() -> str:
    """绘制 75.0mm 内净高 Z 轴分层剖面图。"""
    return f"""
    <svg xmlns="http://www.w3.org/2000/svg" width="129mm" height="58mm" viewBox="0 0 129 58">
      <!-- 外盒上下盖壁 -->
      <rect x="3" y="2" width="123" height="3.2" fill="#D8BC94" stroke="#000000" stroke-width="0.45"/>
      <text x="64.5" y="4.5" font-family="{F_MONO}" font-size="2.3" font-weight="900" text-anchor="middle">TOP LID (5-PLY EE t=3.2MM) · 内贴 A4 满幅技术铭牌</text>

      <!-- 余量 11mm -->
      <rect x="6" y="5.5" width="117" height="5.5" fill="#FFFFFF" stroke="#000000" stroke-width="0.35" stroke-dasharray="1.8 1.2"/>
      <text x="64.5" y="9.2" font-family="{F_SANS}" font-size="2.7" font-weight="800" text-anchor="middle">缓冲余量 11mm：230g A4 签名信 (v6) + 可选双卷书脊贴载具卡（充足不鼓盖）</text>

      <!-- L3 TOP: 15mm EPE 托盘 -->
      <rect x="6" y="11.5" width="117" height="12.0" fill="#222222" stroke="#000000" stroke-width="0.5"/>
      <rect x="14" y="13.5" width="44" height="8.0" fill="#FFFFFF" stroke="#000000" stroke-width="0.4"/>
      <text x="36" y="18.6" font-family="{F_SANS}" font-size="2.6" font-weight="900" text-anchor="middle">13×PVC 引导卡 (100×140)</text>
      <rect x="68" y="13.5" width="44" height="8.0" fill="#FFFFFF" stroke="#000000" stroke-width="0.4"/>
      <text x="90" y="18.6" font-family="{F_SANS}" font-size="2.6" font-weight="900" text-anchor="middle">2×A6 350g 硬卡 (105×148)</text>
      <text x="8.2" y="18.6" font-family="{F_MONO}" font-size="2.3" font-weight="900" fill="#FFFFFF">15</text>

      <!-- L2 MID: VOL.02 -->
      <rect x="6" y="24.2" width="117" height="13.5" fill="#F2F2F2" stroke="#000000" stroke-width="0.5"/>
      <rect x="108" y="24.2" width="15" height="13.5" fill="#000000"/>
      <text x="115.5" y="32.0" font-family="{F_MONO}" font-size="2.4" font-weight="900" fill="#FFFFFF" text-anchor="middle">SPINE R</text>
      <text x="56" y="30.2" font-family="{F_SANS}" font-size="3.0" font-weight="900" text-anchor="middle">L2 中层：VOL.02 30孔活页夹（240×320×26mm）</text>
      <text x="56" y="35.0" font-family="{F_MONO}" font-size="2.4" font-weight="800" text-anchor="middle">26.0MM · 环扣/脊背朝右（错脊防偏沉）</text>

      <!-- L1 BOT: VOL.01 -->
      <rect x="6" y="38.2" width="117" height="13.5" fill="#FFFFFF" stroke="#000000" stroke-width="0.5"/>
      <rect x="6" y="38.2" width="15" height="13.5" fill="#000000"/>
      <text x="13.5" y="46.0" font-family="{F_MONO}" font-size="2.4" font-weight="900" fill="#FFFFFF" text-anchor="middle">SPINE L</text>
      <text x="72" y="44.2" font-family="{F_SANS}" font-size="3.0" font-weight="900" text-anchor="middle">L1 底层：VOL.01 30孔活页夹（240×320×26mm）</text>
      <text x="72" y="49.0" font-family="{F_MONO}" font-size="2.4" font-weight="800" text-anchor="middle">26.0MM · 环扣/脊背朝左 · 底部压 25MM 提书织带</text>

      <!-- 底板 -->
      <rect x="3" y="52.2" width="123" height="3.2" fill="#D8BC94" stroke="#000000" stroke-width="0.45"/>
      <text x="64.5" y="54.7" font-family="{F_MONO}" font-size="2.3" font-weight="900" text-anchor="middle">BOTTOM BASE (5-PLY EE t=3.2MM) · 总内净高 78.0MM (67MM 实装)</text>
    </svg>
    """


def make_epe_cutting_svg() -> str:
    """绘制 1000×1000×15mm 黑色珍珠棉裁切排样图（适配 328×248mm 顶托盘 × 10 套）。"""
    # Scale: 1000mm -> 98mm
    s = 0.098
    ox, oy = 3.0, 2.0
    tw, th = 328 * s, 248 * s  # 32.144 x 24.304 mm

    els = [
        f'<rect x="{ox:.2f}" y="{oy:.2f}" width="{1000*s:.2f}" height="{1000*s:.2f}" fill="#1E1E1E" stroke="#000000" stroke-width="0.6"/>'
    ]
    # 左 2 列 × 4 行 = 8 个托盘 (328×248)
    idx = 1
    for r in range(4):
        for c in range(2):
            tx = ox + c * tw
            ty = oy + r * th
            els.append(f'<rect x="{tx:.2f}" y="{ty:.2f}" width="{tw:.2f}" height="{th:.2f}" fill="#262626" stroke="#FFFFFF" stroke-width="0.35"/>')
            els.append(f'<text x="{tx + tw/2:.2f}" y="{ty + 4.3:.2f}" font-family="{F_MONO}" font-size="2.3" font-weight="800" fill="#FFFFFF" text-anchor="middle">TRAY #{idx:02d} (328×248)</text>')
            # 双槽镂空 (102×142 & 107×150)
            b1w, b1h = 102 * s, 142 * s
            b2w, b2h = 107 * s, 150 * s
            els.append(f'<rect x="{tx + 3.6:.2f}" y="{ty + 6.5:.2f}" width="{b1w:.2f}" height="{b1h:.2f}" fill="#FFFFFF"/>')
            els.append(f'<rect x="{tx + 17.5:.2f}" y="{ty + 6.0:.2f}" width="{b2w:.2f}" height="{b2h:.2f}" fill="#FFFFFF"/>')
            idx += 1

    # 右列 (宽 344mm): 竖排 2 个托盘 (248×328 × 2 = 656mm) + 下方 344×344mm 备用缓冲块料区
    rx = ox + 2 * tw
    rw = (1000 - 2 * 328) * s
    for k in range(2):
        ty = oy + k * tw
        els.append(f'<rect x="{rx:.2f}" y="{ty:.2f}" width="{th:.2f}" height="{tw:.2f}" fill="#2E2E2E" stroke="#FFFFFF" stroke-width="0.35"/>')
        els.append(f'<text x="{rx + th/2:.2f}" y="{ty + tw/2:.2f}" font-family="{F_MONO}" font-size="2.5" font-weight="900" fill="#FFFFFF" text-anchor="middle">TRAY #{idx:02d}</text>')
        els.append(f'<text x="{rx + th/2:.2f}" y="{ty + tw/2 + 3.8:.2f}" font-family="{F_MONO}" font-size="2.1" font-weight="700" fill="#DDDDDD" text-anchor="middle">(248×328 旋转)</text>')
        idx += 1

    by = oy + 2 * tw
    bh = 1000 * s - 2 * tw
    els.append(f'<rect x="{rx:.2f}" y="{by:.2f}" width="{rw:.2f}" height="{bh:.2f}" fill="#3A3A3A" stroke="#FFFFFF" stroke-width="0.35"/>')
    els.append(f'<text x="{rx + rw/2:.2f}" y="{by + 11.5:.2f}" font-family="{F_SANS}" font-size="2.6" font-weight="900" fill="#FFFFFF" text-anchor="middle">备用防撞垫块余料区</text>')
    els.append(f'<text x="{rx + rw/2:.2f}" y="{by + 16.5:.2f}" font-family="{F_MONO}" font-size="2.2" font-weight="800" fill="#FFFFFF" text-anchor="middle">344 × 344 × 15 MM</text>')
    els.append(f'<text x="{rx + rw/2:.2f}" y="{by + 21.5:.2f}" font-family="{F_SANS}" font-size="2.1" font-weight="700" fill="#DDDDDD" text-anchor="middle">（长宽已自带10mm贴合余量</text>')
    els.append(f'<text x="{rx + rw/2:.2f}" y="{by + 25.3:.2f}" font-family="{F_SANS}" font-size="2.1" font-weight="700" fill="#DDDDDD" text-anchor="middle">无需另切侧向护墙）</text>')

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="104mm" height="103mm" viewBox="0 0 104 103">'
        f'{"".join(els)}</svg>'
    )


def make_plan_view_svg() -> str:
    """绘制 330×250mm 盒内平面装配图（精准适配 240×320×26mm 双活页夹，长宽各留 10mm 拿取余量）。"""
    s = 0.41
    ox, oy = 6.0, 2.0
    ow, oh = 360 * s, 257 * s
    iw, ih = 330 * s, 250 * s
    ix, iy = ox + (ow - iw) / 2.0, oy + (oh - ih) / 2.0

    bw, bh = 320 * s, 240 * s
    bx = ix + (iw - bw) / 2.0  # 左右各 5mm（合计 10mm 拿取余量）
    by = iy + (ih - bh) / 2.0  # 前后各 5mm（合计 10mm 拿取余量）

    return f"""
    <svg xmlns="http://www.w3.org/2000/svg" width="160mm" height="110mm" viewBox="0 0 160 110">
      <!-- 5层EE瓦外箱壁 -->
      <rect x="{ox:.2f}" y="{oy:.2f}" width="{ow:.2f}" height="{oh:.2f}" fill="#E6CDA9" stroke="#000000" stroke-width="0.7"/>
      <!-- 内净空 330×250mm -->
      <rect x="{ix:.2f}" y="{iy:.2f}" width="{iw:.2f}" height="{ih:.2f}" fill="#FFFFFF" stroke="#000000" stroke-width="0.5"/>

      <!-- 双本 240×320mm 活页夹错脊叠放区 -->
      <rect x="{bx:.2f}" y="{by:.2f}" width="{bw:.2f}" height="{bh:.2f}" fill="#F6F6F6" stroke="#000000" stroke-width="0.6" stroke-dasharray="2.4 1.4"/>
      <!-- 底部提书织带示意 -->
      <rect x="{bx + bw/2 - 5:.2f}" y="{by:.2f}" width="10.0" height="{bh:.2f}" fill="#E5E5E5" stroke="#666666" stroke-width="0.3" stroke-dasharray="1.5 1.2"/>

      <text x="{bx + bw/2:.2f}" y="{by + bh/2 - 9:.2f}" font-family="{F_SANS}" font-size="4.6" font-weight="900" fill="#000000" text-anchor="middle">2 × A4 30孔活页夹错脊叠放区</text>
      <text x="{bx + bw/2:.2f}" y="{by + bh/2 - 1:.2f}" font-family="{F_MONO}" font-size="3.8" font-weight="900" fill="#000000" text-anchor="middle">320 (L) × 240 (W) × 52.0 (H) MM</text>
      <text x="{bx + bw/2:.2f}" y="{by + bh/2 + 6.5:.2f}" font-family="{F_SANS}" font-size="3.1" font-weight="800" fill="#000000" text-anchor="middle">下册 VOL.01 脊背朝左 (26mm) + 上册 VOL.02 脊背朝右 (26mm)</text>
      <text x="{bx + bw/2:.2f}" y="{by + bh/2 + 12.5:.2f}" font-family="{F_SANS}" font-size="2.8" font-weight="700" fill="#333333" text-anchor="middle">长度净空：320mm 居中于 330mm（左右各留 5mm，合计 10mm 拿取缝）</text>
      <text x="{bx + bw/2:.2f}" y="{by + bh/2 + 18.0:.2f}" font-family="{F_SANS}" font-size="2.8" font-weight="700" fill="#333333" text-anchor="middle">宽度净空：240mm 居中于 250mm（前后各留 5mm，免加侧向护墙）</text>

      <!-- 标注左右双折壁 -->
      <text x="{ox + 3.2:.2f}" y="{oy + oh/2:.2f}" font-family="{F_MONO}" font-size="2.4" font-weight="900" fill="#000000" text-anchor="middle" transform="rotate(-90 {ox + 3.2:.2f} {oy + oh/2:.2f})">双折加强侧壁</text>
      <text x="{ox + ow - 3.2:.2f}" y="{oy + oh/2:.2f}" font-family="{F_MONO}" font-size="2.4" font-weight="900" fill="#000000" text-anchor="middle" transform="rotate(-90 {ox + ow - 3.2:.2f} {oy + oh/2:.2f})">双折加强侧壁</text>
    </svg>
    """


def build_pdf(output: Path) -> None:
    iso_svg = make_isometric_box_svg()
    z_svg = make_z_stack_svg()
    epe_svg = make_epe_cutting_svg()
    plan_svg = make_plan_view_svg()

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <style>{CSS}</style>
</head>
<body>
  <!-- ==================== SHEET 01 / 03 ==================== -->
  <div class="page">
    <div class="hdr">
      <div class="hdr-l">
        <span class="badge mono">PREP</span>
        <div>
          <div class="hdr-title">商家定制 5 层特硬 EE 瓦双本母盒：总装规格与 Z 轴分层工程图</div>
          <div class="hdr-sub mono">CUSTOM DIE 769×724MM // EXT 360×257×85MM · INT 330×250×78MM · 5-PLY HEAVY EE-FLUTE · EVERGREEN CHASSIS</div>
        </div>
      </div>
      <div class="hdr-r mono">
        <div>VENDOR-BOX: 360×257×85 MM</div>
        <div>SHEET 01 / 03</div>
      </div>
    </div>

    <div class="s1-grid">
      <div class="s1-left">
        <div class="card-hdr mono">
          <span>3D ISOMETRIC &amp; 20CM C-WRAP SEAL PATH</span>
          <span>100% 脱敏工业风</span>
        </div>
        <div style="flex:1;display:flex;align-items:center;justify-content:center;padding:1mm;">
          {iso_svg}
        </div>
      </div>

      <div class="s1-right">
        <div class="card">
          <div class="card-hdr mono">
            <span>01 // 商家定制刀图与 5 层 EE 瓦核心参数</span>
            <span>DIE 769×724MM</span>
          </div>
          <div class="card-body" style="padding:1.2mm 2.2mm;">
            <table class="spec-tbl">
              <tr>
                <th>展开毛坯刀图</th>
                <td><strong>769.0 × 724.0 mm</strong>（横向 <span class="mono">81+257+85+261+85</span> / 纵向 <span class="mono">182+360+182</span>）</td>
              </tr>
              <tr>
                <th>外径 / 内净空</th>
                <td>外径 <strong>360 × 257 × 85 mm</strong>｜实测内净空 <strong>330 × 250 × 78.0 mm</strong>（5 层双 E 坑）</td>
              </tr>
              <tr>
                <th>适配双活页夹</th>
                <td><strong>2 × 240×320×26mm</strong> 30 孔活页夹错脊叠放，双本总高 <strong>52mm</strong> + 15mm 托盘 = <strong>67mm</strong>（长宽各留 10mm 拿取余量）</td>
              </tr>
              <tr>
                <th>永久免改版设计</th>
                <td>盒体零版本号；顶盖留 <strong>96×66mm</strong>、后书脊留 <strong>80×42mm</strong> 模块化版本补丁虚线槽，升级 REV 02 仅重打贴纸</td>
              </tr>
              <tr>
                <th>20cm 跨底缝封口</th>
                <td>C 型三面封箱贴（<span class="mono">90×200mm</span>）：顶面 <strong>55mm</strong> + 前立面 <strong>85mm</strong> + 盒底锁口 <strong>60mm</strong> = <strong>200mm</strong>，彻底锁死前底开盖缝</td>
              </tr>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-hdr mono">
            <span>02 // INTERNAL Z-STACK CROSS-SECTION (78.0MM 净高剖面)</span>
            <span>52 + 15 = 67MM ≤ 78MM</span>
          </div>
          <div class="card-body" style="padding:1.8mm 2.0mm;display:flex;justify-content:center;">
            {z_svg}
          </div>
        </div>
      </div>
    </div>

    <div class="ftr mono">
      <span>PREP CUSTOM 5-PLY EE-FLUTE PACKAGING ENGINEERING GUIDE // 06 CONFIRMED PRODUCTION</span>
      <span>KEEP CALM · STAY ANCHORED · STAY SAFE</span>
    </div>
  </div>

  <!-- ==================== SHEET 02 / 03 ==================== -->
  <div class="page">
    <div class="hdr">
      <div class="hdr-l">
        <span class="badge mono">PREP</span>
        <div>
          <div class="hdr-title">1m × 1m × 1.5cm 黑色珍珠棉裁切排样与 330×250mm 盒内防撞装配图</div>
          <div class="hdr-sub mono">1000×1000×15MM EPE CUTTING LAYOUT FOR 10 DUAL-BINDER KITS (FITS 240×320×26MM BINDERS)</div>
        </div>
      </div>
      <div class="hdr-r mono">
        <div>1 SHEET = 10 DUAL BOXES</div>
        <div>SHEET 02 / 03</div>
      </div>
    </div>

    <div class="s2-grid">
      <div class="s2-left">
        <div class="sec-h">A. 1m×1m×1.5cm 珍珠棉 → 10 套顶托盘排样</div>
        <div class="sec-en mono">1000×1000×15MM // 10 TRAYS (328×248MM) + SPARE FOAM</div>
        <div style="border:0.45mm solid #000000;padding:1.2mm;display:flex;justify-content:center;">
          {epe_svg}
        </div>
      </div>

      <div class="s2-right">
        <div class="sec-h">B. 盒内（净空 330×250×78mm）适配 240×320×26mm 活页夹装配图</div>
        <div class="sec-en mono">NATURAL 10MM PULL CLEARANCE ON BOTH LENGTH &amp; WIDTH</div>
        <div style="border:0.45mm solid #000000;padding:1.2mm;display:flex;justify-content:center;align-items:center;flex:1;">
          {plan_svg}
        </div>
      </div>
    </div>

    <div class="notes-3">
      <div class="note-box">
        <strong class="nt">① 顶层双槽定型托盘（328 × 248 × 15 mm）</strong>
        比盒内净径（330×250mm）单边小 1mm，平放于双本活页夹正上方；左槽镂空 <span class="mono">102×142mm</span> 装 13 张 PVC 引导卡，右槽镂空 <span class="mono">107×150mm</span> 装 2 张 A6 350g 硬卡，中间留指抠口方便整盘端出。
      </div>
      <div class="note-box">
        <strong class="nt">② 长宽各留 10mm 自然拿取余量（免加侧护墙）</strong>
        单本活页夹 <strong>240×320×26mm</strong> 置入 <strong>330×250×78mm</strong> 净内径中，长宽四周恰好各留 5mm（合计 10mm）顺滑拿取余量；双本 52mm + 顶托盘 15mm = 67mm ≤ 78mm，余量充足不鼓盖。
      </div>
      <div class="note-box">
        <strong class="nt">③ 盒盖内壁 100% 兼容既有 A4 满幅铭牌</strong>
        已设计的 A4 横版 <span class="mono">prep_lid_labels_a4.pdf</span>（297×210mm）在折盒前直接居中平贴于上盖内壁（330×250mm），四周留白均匀，开盖即见完整清点单与操作规程。
      </div>
    </div>

    <div class="ftr mono">
      <span>20 BINDERS = 10 DUAL-VOLUME ARCHIVE BOXES · 100% COMPATIBLE WITH EXISTING A4/A6 PRINT ASSETS</span>
      <span>KEEP CALM · STAY ANCHORED · STAY SAFE</span>
    </div>
  </div>

  <!-- ==================== SHEET 03 / 03 ==================== -->
  <div class="page">
    <div class="hdr">
      <div class="hdr-l">
        <span class="badge mono">PREP</span>
        <div>
          <div class="hdr-title">06 定制量产包：标准六步装箱 SOP 与自家 MP-2014 印制速查总表</div>
          <div class="hdr-sub mono">STANDARD PACKING PROCEDURE (SOP) &amp; COMPLETE PRODUCTION BILL OF MATERIALS (15 KITS)</div>
        </div>
      </div>
      <div class="hdr-r mono">
        <div>REV 01 · 15-KIT BATCH</div>
        <div>SHEET 03 / 03</div>
      </div>
    </div>

    <div class="s3-wrap">
      <div class="sop-grid">
        <div class="sop-step">
          <div class="sop-top"><span class="sop-num mono">STEP 01</span><span class="sop-title">折盒前平贴内盖铭牌</span></div>
          <div class="sop-txt">将 5 层 EE 瓦平铺纸板翻至<strong>内面朝上</strong>，取 A4 牛皮不干胶 <span class="mono">prep_lid_labels_a4.pdf</span> 居中贴于上盖内壁（330×250mm），压平除泡后再折盒。</div>
        </div>
        <div class="sop-step">
          <div class="sop-top"><span class="sop-num mono">STEP 02</span><span class="sop-title">折起双折侧壁锁底槽</span></div>
          <div class="sop-txt">沿压痕折起左右双折侧壁，将 4 枚凸耳稳稳扣入盒底 4 个矩形锁槽，再折起内前壁与防尘翼，形成双层 6.4mm 抗压箱体。</div>
        </div>
        <div class="sop-step">
          <div class="sop-top"><span class="sop-num mono">STEP 03</span><span class="sop-title">底层错脊装入双活页夹</span></div>
          <div class="sop-txt">盒底居中放 25mm 黑色提书织带；放入 <strong>VOL.01</strong>（脊背朝左 26mm）与 <strong>VOL.02</strong>（脊背朝右 26mm）；活页内页装防潮袋贴 <strong>SUB-01</strong>（分离防撕裂）。</div>
        </div>
        <div class="sop-step">
          <div class="sop-top"><span class="sop-num mono">STEP 04</span><span class="sop-title">中层平铺签名信与书脊贴</span></div>
          <div class="sop-txt">在双本活页夹上方平放 <strong>230g A4 签名信（v6）</strong>，并将连底纸整块剪下的 <strong>双卷可选书脊贴（20×186mm × 2）</strong> 随盒放入（切勿替持有者预贴）。</div>
        </div>
        <div class="sop-step">
          <div class="sop-top"><span class="sop-num mono">STEP 05</span><span class="sop-title">顶层落槽放入珍珠棉托盘</span></div>
          <div class="sop-txt">盖上 <span class="mono">328×248×15mm</span> 黑色珍珠棉托盘：左槽嵌入贴好 <strong>SUB-02</strong> 的 13 张 PVC 引导卡，右槽嵌入 <strong>A6-01</strong> 与 <strong>A6-02</strong> 两张 350g 硬卡。</div>
        </div>
        <div class="sop-step">
          <div class="sop-top"><span class="sop-num mono">STEP 06</span><span class="sop-title">合盖贴版本补丁与 C 型封签</span></div>
          <div class="sop-txt">顶盖虚线槽贴 <strong>96×66mm</strong> 版本补丁，后书脊贴 <strong>80×42mm</strong> 补丁；最后贴 <strong>90×200mm C 型封箱贴</strong>（顶 55 → 前 85 → 跨底缝贴牢盒底 60mm 锁口）。</div>
        </div>
      </div>

      <div class="card">
        <div class="card-hdr mono">
          <span>COMPLETE PRODUCTION BOM // 06 目录全套印制与打印参数速查表（15 套基准）</span>
          <span>RICOH MP-2014 手送台直印</span>
        </div>
        <table class="bom-tbl">
          <thead>
            <tr>
              <th style="width:14%;">子目录</th>
              <th style="width:34%;">定稿文件名</th>
              <th style="width:20%;">纸张 / 材质</th>
              <th style="width:14%;">15套印量</th>
              <th style="width:18%;">打印 / 加工设置</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td class="mono">01_发纸箱厂</td>
              <td class="mono">prep_vendor_360x257x85_full_print_plate_only_1to1.pdf</td>
              <td>5 层特硬 EE 瓦（769×724）</td>
              <td>30–50 个</td>
              <td>单黑 K100 1:1 套入商家刀图</td>
            </tr>
            <tr>
              <td class="mono">02_牛皮贴纸</td>
              <td class="mono">prep_vendor_cwrap_seal_55_85_60_a4_3up.pdf</td>
              <td>A4 浅色牛皮不干胶</td>
              <td>5 张（15枚）</td>
              <td>手送台 · 100% 实际大小横版</td>
            </tr>
            <tr>
              <td class="mono">02_牛皮贴纸</td>
              <td class="mono">prep_evergreen_revision_patches_rev01_a4_4up.pdf</td>
              <td>A4 浅色牛皮不干胶</td>
              <td>4 张（16套）</td>
              <td>手送台 · 96×66 / 80×42 补丁</td>
            </tr>
            <tr>
              <td class="mono">02_牛皮贴纸</td>
              <td class="mono">prep_lid_labels_a4.pdf</td>
              <td>A4 浅色牛皮不干胶</td>
              <td>15 张</td>
              <td>手送台 · 盒盖内壁居中平贴</td>
            </tr>
            <tr>
              <td class="mono">02_牛皮贴纸</td>
              <td class="mono">prep_sub_labels_kraft_a4_2up.pdf</td>
              <td>A4 浅色牛皮不干胶</td>
              <td>8 张（15套）</td>
              <td>核验签/图卡签 + 2×独立裁切书脊贴</td>
            </tr>
            <tr>
              <td class="mono">02_周边贴纸</td>
              <td class="mono">prep_merch_stickers_a4.pdf</td>
              <td>A4 哑白防水 / 牛皮不干胶</td>
              <td>15 张（15套）</td>
              <td>整页17枚周边/Logo贴 · 免裁整张入盒</td>
            </tr>
            <tr>
              <td class="mono">03_白卡A6卡</td>
              <td class="mono">prep_first_batch_letter_signed_v6_a4.pdf</td>
              <td>230g A4 白卡纸</td>
              <td>15 张</td>
              <td>手送台厚纸模式 · 单面直印</td>
            </tr>
            <tr>
              <td class="mono">03_白卡A6卡</td>
              <td class="mono">prep_a6_01_assembly_anchor_duplex.pdf &amp; a6_02</td>
              <td>350g A6 硬卡纸</td>
              <td>30 张（各15）</td>
              <td><span class="mono">./mp2014-duplex.sh -t Manual</span></td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div class="ftr mono">
      <span>ALL STICKER DIMENSIONS LOCKED: 96×66MM PATCH · 80×42MM SPINE · 90×200MM C-WRAP · 20×186MM BINDER SPINE × 2</span>
      <span>KEEP CALM · STAY ANCHORED · STAY SAFE</span>
    </div>
  </div>
</body>
</html>
"""
    output.parent.mkdir(parents=True, exist_ok=True)
    doc = HTML(string=html).render()
    if len(doc.pages) != 3:
        raise RuntimeError(f"预期 3 页 A4 横版，实际渲染 {len(doc.pages)} 页！")
    doc.write_pdf(str(output))
    print(f"Generated {output} ({len(doc.pages)} A4 landscape pages)")


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="生成 06 商家定制 5 层 EE 瓦母盒 3 页 A4 横版工程图与装箱 SOP 指引")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("dist/03_定制双本档案箱量产总包_360x257x85_5层E瓦/04_工程图与装箱指引/prep_vendor_360x257x85_engineering_guide.pdf"),
        help="输出 PDF 路径",
    )
    args = parser.parse_args()
    build_pdf(args.output)


if __name__ == "__main__":
    main()
