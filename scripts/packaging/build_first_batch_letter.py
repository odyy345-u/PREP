# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "weasyprint>=62.0",
#   "segno>=1.6.1",
#   "pillow>=10.0",
# ]
# ///
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。

"""
PREP (Plural Response & Emergency Protocol)
第一批实体套组（REV 01）致持有者信 v5 · 定稿正文 + 落款日期与地点 + 签名缩放与偏移控制

v5 调整：
- 在落款栏新增地点标识与完整日期：默认「中国·哈尔滨 ｜ 2026 年 12 月 20 日」
- 新增 --location 参数（默认「中国·哈尔滨」），--date 默认更新为「2026 年 12 月 20 日」，均可按需通过命令行自定义
- 保留 v4 全部能力：最新定稿正文、扫描件自动切分去白底、--sig-heights 独立高度控制、--sig-offsets / --ai-offset 上下偏移控制、RS-485 纤细矢量机械字形
"""

import argparse
import base64
from html import escape
from io import BytesIO
from pathlib import Path
from PIL import Image
import segno
from weasyprint import HTML

DEFAULT_URL = "https://openlist.odyy345.com/PREP"
DEFAULT_DOC_ID = "PREP-REV01-LTR"
DEFAULT_MEMBERS = "odyy345,SUNDEC,龙井茶,RS-485"
DEFAULT_SIG_HEIGHTS = "10.5,13.8,17.8"
DEFAULT_SIG_OFFSETS = "0,0,-6.5"
DEFAULT_DATE = ""
DEFAULT_LOCATION = "中国·哈尔滨"


def make_hazard_svg(
    width_mm: float = 172.0,
    height_mm: float = 2.6,
    stripe_w: float = 1.4,
    period: float = 3.6,
) -> str:
    """生成纯矢量 SVG 45° 斜纹分隔条（数学精确裁切顶点，不依赖 CSS 渐变或 clipPath）。"""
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
        f'<rect x="0" y="0" width="{width_mm}" height="0.22" fill="#000000"/>'
        f'<rect x="0" y="{h - 0.22:.2f}" width="{width_mm}" height="0.22" fill="#000000"/>'
        f'</svg>'
    )


def make_rs485_mechanical_svg(offset_mm: float = 0.0) -> str:
    """
    生成纤细精密版「RS-485」纯矢量工业机械/倒角电子字形 SVG。
    单字宽 10 单位、高 14 单位，45° 机械倒角折线，stroke-width=1.45，物理高度 8.8mm，不依赖系统字体。
    offset_mm: 正数向上移，负数向下移。
    """
    glyphs = {
        "R": [
            "M 1,14 L 1,0 L 7.2,0 L 9.5,2.3 L 9.5,5.5 L 7.2,7.5 L 1,7.5",
            "M 5.6,7.5 L 9.6,14",
        ],
        "S": [
            "M 9.4,2.2 L 7.4,0 L 2.6,0 L 0.6,2.2 L 0.6,5.2 L 2.4,6.8 L 7.6,7.2 L 9.4,8.8 L 9.4,11.8 L 7.4,14 L 2.6,14 L 0.6,11.8",
        ],
        "-": [
            "M 1.5,7 L 8.5,7",
        ],
        "4": [
            "M 7.8,14 L 7.8,0 L 0.8,9.2 L 9.6,9.2",
        ],
        "8": [
            "M 2.6,0 L 7.4,0 L 9.4,2.0 L 9.4,5.2 L 7.6,6.8 L 2.4,6.8 L 0.6,5.2 L 0.6,2.0 Z",
            "M 2.4,6.8 L 7.6,6.8 L 9.4,8.6 L 9.4,12.0 L 7.4,14 L 2.6,14 L 0.6,12.0 L 0.6,8.6 Z",
        ],
        "5": [
            "M 9.2,0 L 1.2,0 L 0.8,6.6 L 7.4,6.6 L 9.4,8.6 L 9.4,11.8 L 7.4,14 L 2.4,14 L 0.6,12.0",
        ],
    }

    text = "RS-485"
    step = 13.5
    paths = []
    for idx, ch in enumerate(text):
        ox = 2.0 + idx * step
        for d in glyphs[ch]:
            paths.append(
                f'<path d="{d}" transform="translate({ox:.1f}, 2.2)" '
                f'fill="none" stroke="#000000" stroke-width="1.45" '
                f'stroke-linecap="square" stroke-linejoin="miter"/>'
            )

    total_w = 2.0 + len(text) * step + 1.5
    total_h = 18.4
    svg_h_mm = 8.8
    svg_w_mm = svg_h_mm * (total_w / total_h)
    offset_style = f"transform:translateY({-offset_mm:.2f}mm);" if offset_mm != 0.0 else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{svg_w_mm:.2f}mm" height="{svg_h_mm:.2f}mm" '
        f'viewBox="0 0 {total_w:.1f} {total_h:.1f}" style="display:block; {offset_style}">'
        f'{"".join(paths)}'
        f'</svg>'
    )


def make_qr_svg(url: str) -> str:
    """生成透明底纯黑矢量二维码 SVG。"""
    qr = segno.make(url, error="m")
    return qr.svg_inline(border=0, dark="#000000", light=None)


def extract_signatures_from_scan(
    image_path: Path,
    expected_count: int = 3,
    threshold: int = 210,
) -> list[str]:
    """
    从白底竖排签名扫描件中自动切分多枚签名，去白底转为纯黑透明底 PNG，返回 base64 data URI 列表。
    """
    im = Image.open(image_path).convert("L")
    w, h = im.size
    pixels = im.load()

    row_has_ink = []
    for y in range(h):
        cnt = 0
        for x in range(w):
            if pixels[x, y] < threshold:
                cnt += 1
        row_has_ink.append(cnt > 0)

    bands = []
    in_band = False
    start = 0
    for y, has in enumerate(row_has_ink):
        if has and not in_band:
            start = y
            in_band = True
        elif not has and in_band:
            bands.append((start, y - 1))
            in_band = False
    if in_band:
        bands.append((start, h - 1))

    merge_gap = max(12, int(h * 0.035))
    merged = []
    for y0, y1 in bands:
        if merged and (y0 - merged[-1][1]) <= merge_gap:
            merged[-1] = (merged[-1][0], y1)
        else:
            merged.append((y0, y1))

    min_h = max(8, int(h * 0.015))
    valid_bands = [(y0, y1) for (y0, y1) in merged if (y1 - y0 + 1) >= min_h]

    if len(valid_bands) != expected_count:
        print(
            f"[提示] 在 {image_path} 中检测到 {len(valid_bands)} 个签名区块（预期 {expected_count} 个），"
            f"将按从上到下顺序依次填入。"
        )

    data_uris: list[str] = []
    pad = max(4, int(min(w, h) * 0.004))

    for y0, y1 in valid_bands:
        x_min, x_max = w, 0
        for y in range(y0, y1 + 1):
            for x in range(w):
                if pixels[x, y] < threshold:
                    if x < x_min:
                        x_min = x
                    if x > x_max:
                        x_max = x
        if x_min >= x_max:
            continue

        crop_box = (
            max(0, x_min - pad),
            max(0, y0 - pad),
            min(w, x_max + pad + 1),
            min(h, y1 + pad + 1),
        )
        sub = im.crop(crop_box)
        sw, sh = sub.size
        sub_px = sub.load()

        rgba = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        out_px = rgba.load()
        black_cutoff = 90
        span = max(1, threshold - black_cutoff)

        for yy in range(sh):
            for xx in range(sw):
                v = sub_px[xx, yy]
                if v < threshold:
                    if v <= black_cutoff:
                        alpha = 255
                    else:
                        alpha = int(255 * (threshold - v) / span)
                    out_px[xx, yy] = (0, 0, 0, alpha)

        buf = BytesIO()
        rgba.save(buf, format="PNG", optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        data_uris.append(f"data:image/png;base64,{b64}")

    return data_uris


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

.kai {
  font-family: "方正楷体_GBK", "FZKai-Z03", "Kaiti SC", "STKaiti", "Noto Serif CJK SC", "Sarasa Gothic SC", serif;
}

.page {
  width: 210mm;
  height: 296mm;
  padding: 12.5mm 19mm 30mm 19mm;
  position: relative;
  overflow: hidden;
  page-break-after: always;
}

.page:last-child {
  page-break-after: auto;
}

/* ========== 顶部铭牌信头 ========== */
.letterhead-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  border-bottom: 1.0mm solid #000000;
  padding-bottom: 2.2mm;
}

.brand-left {
  display: flex;
  align-items: baseline;
}

.brand-badge {
  background: #000000;
  color: #FFFFFF;
  font-size: 12pt;
  font-weight: 800;
  letter-spacing: 0.08em;
  padding: 0.8mm 2.8mm;
  margin-right: 2.8mm;
}

.brand-name {
  font-size: 8.5pt;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: #000000;
}

.doc-code {
  font-size: 8pt;
  font-weight: 700;
  color: #4D4D4D;
  letter-spacing: 0.04em;
}

.hatch-wrap {
  margin-top: 1.6mm;
  width: 100%;
  height: 2.6mm;
  line-height: 0;
}

.hatch-wrap svg {
  width: 100%;
  height: 2.6mm;
  display: block;
}

.meta-strip {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 2.2mm;
  padding-bottom: 2.2mm;
  border-bottom: 0.35mm solid #000000;
  font-size: 8pt;
}

.meta-title {
  font-weight: 700;
  letter-spacing: 0.04em;
}

.meta-right {
  display: flex;
  align-items: center;
}

.meta-rev {
  color: #4D4D4D;
  font-weight: 600;
  margin-right: 3mm;
}

.serial-pill {
  border: 0.4mm solid #000000;
  padding: 0.4mm 2.2mm;
  font-weight: 800;
  letter-spacing: 0.05em;
}

/* ========== 正文区 ========== */
.letter-body {
  margin-top: 4.5mm;
}

.salutation {
  font-size: 11.2pt;
  font-weight: 700;
  letter-spacing: 0.04em;
  margin-bottom: 2.6mm;
}

.para {
  font-size: 9.5pt;
  line-height: 1.56;
  text-align: justify;
  margin-bottom: 2.3mm;
  color: #000000;
}

.closing-quote {
  margin-top: 2.4mm;
  margin-bottom: 2.3mm;
  padding: 1.9mm 3.5mm;
  border-left: 0.9mm solid #000000;
  font-size: 9.5pt;
  line-height: 1.54;
  text-align: justify;
}

.closing-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 2.2mm;
}

.motto-line {
  font-size: 8.6pt;
  font-weight: 800;
  letter-spacing: 0.08em;
  color: #000000;
}

.ps-note {
  font-size: 8.8pt;
  line-height: 1.5;
  color: #4D4D4D;
  padding: 1.5mm 2.8mm;
  border: 0.3mm dashed #4D4D4D;
  margin-top: 1.2mm;
}

.ps-note strong {
  color: #000000;
  font-weight: 700;
}

/* ========== 落款与签名区 ========== */
.sign-section {
  margin-top: 3.2mm;
  padding-top: 2.4mm;
  border-top: 0.5mm solid #000000;
}

.sign-header {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 2.2mm;
}

.sign-from {
  font-size: 10pt;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.sign-meta {
  font-size: 8.4pt;
  color: #4D4D4D;
  font-weight: 600;
}

.sign-loc {
  color: #000000;
  font-weight: 700;
}

.date-blank-y,
.date-blank-md {
  display: inline-block;
  border-bottom: 0.7pt solid #4D4D4D;
  height: 3.1mm;
  vertical-align: -0.3mm;
}

.date-blank-y {
  width: 12.0mm;
}

.date-blank-md {
  width: 6.5mm;
}

.team-label {
  font-size: 8.6pt;
  font-weight: 700;
  letter-spacing: 0.03em;
  margin-bottom: 1.8mm;
}

.sig-role-en {
  font-size: 7.2pt;
  color: #4D4D4D;
  margin-left: 1.5mm;
  font-weight: 600;
}

.sig-grid {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  width: 100%;
}

.sig-slot {
  width: 82mm;
  margin-bottom: 2.6mm;
}

.sig-canvas {
  height: 15.0mm;
  border-bottom: 0.35mm solid #4D4D4D;
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  padding: 0 0.5mm 1.0mm 0.5mm;
  overflow: visible;
}

.sig-canvas.ai-canvas {
  border-bottom: 0.45mm solid #000000;
}

.sig-img {
  max-width: 66mm;
  width: auto;
  height: auto;
  display: block;
  position: relative;
}

.sig-caption {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-top: 0.9mm;
  font-size: 7.4pt;
  color: #4D4D4D;
}

.sig-slot-index {
  font-size: 6.8pt;
  color: #4D4D4D;
  letter-spacing: 0.04em;
}

.sig-member-name {
  font-size: 7.8pt;
  font-weight: 700;
  color: #000000;
  letter-spacing: 0.03em;
}

.ai-sig-tag {
  font-size: 6.4pt;
  font-weight: 700;
  color: #4D4D4D;
  letter-spacing: 0.05em;
  border: 0.28mm solid #4D4D4D;
  padding: 0.35mm 1.3mm;
  line-height: 1.1;
  white-space: nowrap;
}

/* ========== 底部信息与二维码 ========== */
.footer {
  position: absolute;
  left: 19mm;
  right: 19mm;
  bottom: 12mm;
  padding-top: 2.4mm;
  border-top: 0.6mm solid #000000;
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
}

.footer-left {
  font-size: 7.5pt;
  line-height: 1.55;
  color: #4D4D4D;
}

.footer-strong {
  color: #000000;
  font-weight: 700;
}

.qr-box {
  width: 14mm;
  height: 14mm;
  border: 0.3mm solid #000000;
  padding: 0.8mm;
  flex-shrink: 0;
}

.qr-box svg {
  width: 100%;
  height: 100%;
  display: block;
}
"""


def parse_members(members_arg: str) -> list[str]:
    """解析逗号（支持中英文逗号）分隔的成员列表。"""
    normalized = members_arg.replace("，", ",")
    return [m.strip() for m in normalized.split(",") if m.strip()]


def parse_float_list(arg: str) -> list[float]:
    """解析逗号分隔的浮点数值列表（单位 mm）。"""
    normalized = arg.replace("，", ",")
    vals = []
    for part in normalized.split(","):
        part = part.strip()
        if part:
            vals.append(float(part))
    return vals


def build_signature_grid(
    members: list[str],
    ai_member: str,
    sig_data_uris: list[str],
    sig_heights_mm: list[float],
    sig_offsets_mm: list[float],
    rs485_svg: str,
) -> str:
    """
    生成 2 列编写组签名格：
    - 匹配 ai_member（默认 RS-485）的成员渲染纯矢量机械字形 + SYS.AI // AUTO-SIGN 标牌
    - 其余成员依次嵌入从扫描件抠出的透明底手写签名 PNG，并按 sig_heights_mm 与 sig_offsets_mm 独立控制高度与上下偏移
    """
    slots = []
    ai_key = ai_member.strip().upper()
    human_idx = 0

    for idx, name in enumerate(members, start=1):
        is_ai = name.upper() == ai_key
        is_ascii = name.isascii()
        name_cls = "sig-member-name mono" if is_ascii else "sig-member-name"

        if is_ai:
            canvas_html = (
                '<div class="sig-canvas ai-canvas">'
                f'{rs485_svg}'
                '<span class="ai-sig-tag mono">SYS.AI // AUTO-SIGN</span>'
                '</div>'
            )
        else:
            if human_idx < len(sig_data_uris):
                h_mm = sig_heights_mm[human_idx] if human_idx < len(sig_heights_mm) else 13.8
                y_off = sig_offsets_mm[human_idx] if human_idx < len(sig_offsets_mm) else 0.0
                img_html = (
                    f'<img class="sig-img" src="{sig_data_uris[human_idx]}" '
                    f'alt="{escape(name)}" style="height:{h_mm:.1f}mm; transform:translateY({-y_off:.2f}mm);" />'
                )
            else:
                img_html = ""
            human_idx += 1
            canvas_html = f'<div class="sig-canvas">{img_html}</div>'

        caption_html = (
            '<div class="sig-caption">'
            f'<span class="sig-slot-index mono">SIGN {idx:02d}</span>'
            f'<span class="{name_cls}">{escape(name)}</span>'
            '</div>'
        )
        slots.append(f'<div class="sig-slot">{canvas_html}{caption_html}</div>')

    return f'<div class="sig-grid">{"".join(slots)}</div>'


def render_page(
    serial_text: str,
    doc_id: str,
    rev: str,
    date_label: str,
    location: str,
    url: str,
    members: list[str],
    ai_member: str,
    sig_data_uris: list[str],
    sig_heights_mm: list[float],
    sig_offsets_mm: list[float],
    qr_svg: str,
    hazard_svg: str,
    rs485_svg: str,
) -> str:
    sig_grid_html = build_signature_grid(
        members, ai_member, sig_data_uris, sig_heights_mm, sig_offsets_mm, rs485_svg
    )

    loc_html = f'<span class="sign-loc">{escape(location)}</span> ｜ ' if location.strip() else ""

    return f"""
    <div class="page">
      <!-- 顶部信头 -->
      <div class="header-block">
        <div class="letterhead-top">
          <div class="brand-left">
            <span class="brand-badge mono">PREP</span>
            <span class="brand-name mono">PLURAL RESPONSE &amp; EMERGENCY PROTOCOL</span>
          </div>
          <div class="doc-code mono">DOC.ID: {escape(doc_id)}</div>
        </div>

        <div class="hatch-wrap">{hazard_svg}</div>

        <div class="meta-strip">
          <span class="meta-title">致第一批实体套组持有者 <span class="mono" style="color:#4D4D4D;font-weight:600;margin-left:1.5mm;">// FIRST BATCH LETTER</span></span>
          <div class="meta-right mono">
            <span class="meta-rev">{escape(rev)}</span>
            <span class="serial-pill">{escape(serial_text)}</span>
          </div>
        </div>
      </div>

      <!-- 正文 -->
      <div class="letter-body">
        <div class="salutation">致 PREP 第一批实体套组的持有者：</div>

        <p class="para">你好。</p>

        <p class="para">
          拆开这个盒子，你拿到的是《多意识体危机状态安全协议》（Plural Response &amp; Emergency Protocol，简称 PREP）的第一批实体成品（{escape(rev)}）。
        </p>

        <p class="para">
          这套东西没有经过出版社或商业印刷厂的流水线。从最初确定框架、参考航空检查单反复调整字号、行距与阶梯切口标，到挑选不刺眼的 80g 米白道林纸、打样防水 PVC 图形引导卡，再到逐份核对页码、贴上盒盖清点单与封箱签，都是编写组和几位朋友在屏幕前和桌子边一点点攒出来的。
        </p>

        <p class="para">
          我们花力气把一份电子文档做成实体，理由其实很直接：人在慌乱、解离、失语或者脑袋发沉的时候，手机屏幕往往太亮、消息太多，光解锁、找文件、在一堆通知里划来划去，就会耗掉不少力气。相比之下，纸页和硬卡足够安静，不耗电、不联网，也不会突然弹出别的干扰。整本手册适合平时放在书桌或床头，而那套 100×140mm 的 PVC 图卡，是专门留给连长句都读不进去的时候兜底用的——只要提前放在顺手的地方，需要时伸手就能拿到。
        </p>

        <p class="para">
          这只是第一版，而且是做给你自己用的工具。里面留白的方括号、双面“有意留空”的分页，以及可以自由抽换的 30 孔活页结构，本来就是为了方便你按真实生活去改的——找一个状态平稳的下午，写上自己的联系人、常用药与现实锚点，把用不上的共病章节整节抽出来收好，或者给活页夹换个普通的封面。它不需要被供起来，也不用保持崭新；被你写满记号、改得越贴合日常，它才越有用。
        </p>

        <p class="para">
          这份协议我们还在继续维护。作为非商业开源项目，后续的修订版和电子档都会持续更新在文末的链接里。身为第一批拿到实体套组的人，如果你平时在翻看、填写，或者事后回过头整理时，发现哪一页排版别扭、某句话太绕、某个步骤不够顺手，又或者图卡的字号与图示还不够清楚，随时可以通过下面的邮箱或群聊告诉我们。这些来自真实使用的反馈，都会帮我们在下一版里改得更顺手，也能帮到后面拿到它的人。
        </p>

        <div class="closing-quote kai">
          说到底，我们还是希望手册里最沉重的那几章，你往后一直都用不上。但假如真有那么一天需要翻开它，希望这些提前整理好的纸和卡，能替你省下一点力气，帮你稳稳当当地把当下渡过去。
        </div>

        <div class="closing-row">
          <span class="para" style="margin-bottom:0;">祝日常安稳。</span>
          <span class="motto-line mono">KEEP CALM · STAY ANCHORED · STAY SAFE</span>
        </div>

        <div class="ps-note">
          <strong>附：</strong>为了防止快递运输拉裂 30 个活页孔，我们把内页和活页夹分开封装了，收到后分两三叠装进去就好。
        </div>
      </div>

      <!-- 落款与签名区 -->
      <div class="sign-section">
        <div class="sign-header">
          <span class="sign-from">PREP 维护者与编写组</span>
          <span class="sign-meta">{loc_html}{escape(date_label) if date_label.strip() else '<span class="date-blank-y"></span> 年 <span class="date-blank-md"></span> 月 <span class="date-blank-md"></span> 日'} · 第一批实体版（{escape(rev)}）</span>
        </div>

        <div class="team-label">
          编写组签名 <span class="sig-role-en mono">/ EDITORIAL TEAM SIGN-OFF</span>
        </div>
        {sig_grid_html}
      </div>

      <!-- 底部信息栏 -->
      <div class="footer">
        <div class="footer-left">
          <div>
            <span class="footer-strong">电子版与最新图卡：</span>
            <span class="mono footer-strong">{escape(url)}</span>
          </div>
          <div>
            勘误与修订建议（不提供实时危机干预）：
            <span class="mono">odyy345@odyy345.com</span> ｜ QQ群 <span class="mono">1137303483</span>
          </div>
          <div class="mono">LICENSE: CC BY-NC-SA 4.0 · NON-COMMERCIAL OPEN PROTOCOL</div>
        </div>
        <div class="qr-box">{qr_svg}</div>
      </div>
    </div>
    """



def extract_signatures_from_pdf(pdf_path: Path, expected_count: int = 3) -> list[str]:
    """当原始扫描件不存在时，直接从既有 PDF 无损提取 RGB + SMask 合成透明底 PNG 签名。"""
    import subprocess
    import tempfile

    data_uris: list[str] = []
    with tempfile.TemporaryDirectory() as tmpdir:
        prefix = Path(tmpdir) / "sig"
        subprocess.run(
            ["pdfimages", "-png", "-f", "1", "-l", "1", str(pdf_path), str(prefix)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        pngs = sorted(Path(tmpdir).glob("sig-*.png"))
        for i in range(0, len(pngs) - 1, 2):
            rgb = Image.open(pngs[i]).convert("RGB")
            alpha = Image.open(pngs[i + 1]).convert("L")
            rgba = rgb.copy()
            rgba.putalpha(alpha)
            buf = BytesIO()
            rgba.save(buf, format="PNG", optimize=True)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            data_uris.append(f"data:image/png;base64,{b64}")
            if len(data_uris) >= expected_count:
                break
    return data_uris


def build_pdf(
    count: int,
    blank: bool,
    doc_id: str,
    rev: str,
    date_label: str,
    location: str,
    url: str,
    members: list[str],
    ai_member: str,
    sig_image: Path | None,
    sig_heights_mm: list[float],
    sig_offsets_mm: list[float],
    ai_offset_mm: float,
    threshold: int,
    output: Path,
) -> None:
    qr_svg = make_qr_svg(url)
    hazard_svg = make_hazard_svg(width_mm=172.0, height_mm=2.6, stripe_w=1.4, period=3.6)
    rs485_svg = make_rs485_mechanical_svg(offset_mm=ai_offset_mm)

    human_count = sum(1 for m in members if m.upper() != ai_member.strip().upper())
    sig_data_uris: list[str] = []
    if sig_image and sig_image.exists():
        sig_data_uris = extract_signatures_from_scan(
            sig_image, expected_count=human_count, threshold=threshold
        )
        print(f"Extracted {len(sig_data_uris)} signature(s) from {sig_image}")
    elif sig_image:
        fallback_pdf = Path("prep_first_batch_letter_signed_v5_a4.pdf")
        if fallback_pdf.exists():
            sig_data_uris = extract_signatures_from_pdf(fallback_pdf, expected_count=human_count)
            print(f"Extracted {len(sig_data_uris)} lossless signature(s) from {fallback_pdf}")
        else:
            print(f"[警告] 未找到签名扫描件 {sig_image}，将保留空白手写格。")

    pages = []
    if blank:
        serial = f"NO. [    / {count:02d}]"
        pages.append(
            render_page(
                serial, doc_id, rev, date_label, location, url,
                members, ai_member, sig_data_uris, sig_heights_mm, sig_offsets_mm,
                qr_svg, hazard_svg, rs485_svg
            )
        )
    else:
        for i in range(1, count + 1):
            serial = f"NO. {i:02d} / {count:02d}"
            pages.append(
                render_page(
                    serial, doc_id, rev, date_label, location, url,
                    members, ai_member, sig_data_uris, sig_heights_mm, sig_offsets_mm,
                    qr_svg, hazard_svg, rs485_svg
                )
            )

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
    output.parent.mkdir(parents=True, exist_ok=True)
    HTML(string=html_doc).write_pdf(str(output))
    print(
        f"Generated {output} ({len(pages)} A4 portrait page(s), "
        f"location={location!r}, date={date_label!r})"
    )


def resolve_default_sig_image() -> Path:
    repo_root = Path(__file__).resolve().parents[2]
    for candidate in (
        repo_root / "assets/packaging/16601.jpeg",
        repo_root / "assets/packaging/16601.jpg",
        Path("assets/packaging/16601.jpeg"),
        Path("16601.jpeg"),
        Path("16601.jpg"),
    ):
        if candidate.exists():
            return candidate
    return repo_root / "assets/packaging/16601.jpeg"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="生成 PREP 第一批实体套组用户致信 v6 A4 PDF（定稿正文 + 地点日期 + 签名缩放与偏移）"
    )
    parser.add_argument(
        "--sig-image",
        type=Path,
        default=resolve_default_sig_image(),
        help="竖排手写签名扫描件路径（默认自动检测 16601.jpeg / 16601.jpg，自上而下依次对应非 AI 成员）",
    )
    parser.add_argument(
        "--sig-heights",
        type=str,
        default=DEFAULT_SIG_HEIGHTS,
        help="逗号分隔的各位手写签名高度（单位 mm，默认 10.5,13.8,17.8 分别对应 欧定远/SUNDEC/龙井茶）",
    )
    parser.add_argument(
        "--sig-offsets",
        type=str,
        default=DEFAULT_SIG_OFFSETS,
        help="逗号分隔的各位手写签名上下偏移量（单位 mm，正数向上、负数向下，默认 0,0,0；含负数时请用等号写法如 --sig-offsets=-1,0,-2.5）",
    )
    parser.add_argument(
        "--ai-offset",
        type=float,
        default=0.0,
        help="RS-485 机械字形的上下偏移量（单位 mm，正数向上、负数向下，默认 0）",
    )
    parser.add_argument(
        "--threshold",
        type=int,
        default=210,
        help="去白底亮度阈值（0-255，默认 210；若纸底发灰可适当调低至 185-200）",
    )
    parser.add_argument("--count", type=int, default=15, help="配额总数（默认 15，自动输出 NO. 01/15 ~ 15/15 共 15 页）")
    parser.add_argument("--blank", action="store_true", help="仅生成 1 页编号留空版")
    parser.add_argument(
        "--members",
        type=str,
        default=DEFAULT_MEMBERS,
        help="逗号分隔的编写组成员列表（默认：odyy345,SUNDEC,龙井茶,RS-485）",
    )
    parser.add_argument("--ai-member", type=str, default="RS-485", help="机械矢量字体成员名（默认 RS-485）")
    parser.add_argument("--doc-id", type=str, default=DEFAULT_DOC_ID, help="文档编号（默认 PREP-REV01-LTR）")
    parser.add_argument("--rev", type=str, default="REV 01", help="修订版本（默认 REV 01）")
    parser.add_argument("--location", type=str, default=DEFAULT_LOCATION, help="落款地点（默认 中国·哈尔滨）")
    parser.add_argument("--date", type=str, default=DEFAULT_DATE, help="落款日期（默认留空供手写，亦可传如 '2027 年 3 月 15 日'）")
    parser.add_argument("--url", type=str, default=DEFAULT_URL, help="二维码与数字仓库链接")
    parser.add_argument("-o", "--output", type=Path, default=Path("dist/03_定制双本档案箱量产总包_360x257x85_5层E瓦/03_自家打印_盒内白卡与A6硬卡/prep_first_batch_letter_signed_v6_a4.pdf"), help="输出 PDF 路径")
    args = parser.parse_args()

    members = parse_members(args.members) or parse_members(DEFAULT_MEMBERS)
    sig_heights_mm = parse_float_list(args.sig_heights) or parse_float_list(DEFAULT_SIG_HEIGHTS)
    sig_offsets_mm = parse_float_list(args.sig_offsets) if args.sig_offsets.strip() else parse_float_list(DEFAULT_SIG_OFFSETS)

    build_pdf(
        count=args.count,
        blank=args.blank,
        doc_id=args.doc_id,
        rev=args.rev,
        date_label=args.date,
        location=args.location,
        url=args.url,
        members=members,
        ai_member=args.ai_member,
        sig_image=args.sig_image,
        sig_heights_mm=sig_heights_mm,
        sig_offsets_mm=sig_offsets_mm,
        ai_offset_mm=args.ai_offset,
        threshold=args.threshold,
        output=args.output,
    )


if __name__ == "__main__":
    main()
