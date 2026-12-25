#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "weasyprint>=62.0",
# ]
# ///
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。
"""
build_qrh_full_specimen.py
《多意识体危机状态安全协议》瑞士国际主义 × 航空 QRH 全控件与全场景测试样张编译程序 (对齐 v7 规范)。

直接通过 uv 零配置运行:
  # 默认同时编译 纯白活页印刷版 + 暖米黄电子屏读版 两份全量测试样张
  uv run build_qrh_full_specimen.py

  # 仅编译单一介质，或指定输出目录 / 保留中间 HTML
  uv run build_qrh_full_specimen.py --mode print --output-dir ./out
  uv run build_qrh_full_specimen.py --mode screen --save-html

  # 追加 00–09 十档书口切口标全阶梯校准页（用于实机激光打印边界与打孔边距实测）
  uv run build_qrh_full_specimen.py --mode both --include-tab-calibration

覆盖的全部控件与场景 (15 大测试维度):
  01. 封面铭牌 + 45° 矢量斜线带 + 元数据网格 + 底部紧急跳转条 (GOTO 00.002)
  02. 印刷版自动奇数页起节 + @page :blank 居中矢量铭牌（本页有意留空）
  03. 实时页码动态可点击目录 (target-counter) + 屏读版页眉一键回索引 (↑)
  04. 四级差异化标题 (H1 / H2 / H3 / H4) 与跨页防撕裂测试
  05. 三层阅读模式：简易版 (QUICK CHECK + □ 复选框) / 详细标准版 (双栏键值) / 逐步解释版 (2pt 导引轨)
  06. 逐步解释版双文体：段落引导体 (01–05 章) + 极短句分行体 (06–07 章) + 情景分支条 (CASE / ZONE)
  07. 高危红线体系：大红线警戒框 (.warning-frame) + 单条铁律警戒框 (.alert-callout) + 反白号码 (120/110/119)
  08. 话术引号块 (.speech-box)：单行话术 + 跨行多段失语话术
  09. 维护与元信息提示条 (.meta-strip)：INDEX / MAINT / USAGE / NOTE 全四类
  10. 流程步进链 (.flow-chain)：多步 A → B → C 几何胶囊
  11. 填空框与防重合测试：纯空白带底线 [ ____ ] + 混合文字多空格 [ __季/____ ] + 短占位 [家/宿舍]（含列表内 text-indent:0 校验）
  12. 行内增强与对齐：术语注音 (<ruby>) + 跨节细框微标 (.xref-link) + 伪脚注提示 (.hint-note) + 右对齐落款 / 居中提示
  13. 瑞士极简网格表：分级徽章 (LVL 1/2/3/SOS/完全知情/不知情) + 短列防折字 + 跨页自动重复表头测试
  14. 附录专项控件：附录 A/D 虚线剪裁便携卡 (.pocket-card) + 附录 C 工业图卡规格框 (.card-outline)
  15. 00–09 书口阶梯切口标（印刷版奇偶镜像 / 屏读版固定右侧）与三轨字体阶梯校准
"""

import argparse
import os
import time
import weasyprint

# 无缝等距 45° 矢量 SVG 斜线图案（8x8 严格整数周期，绝不断线）
SVG_HATCH_BOLD = (
    "data:image/svg+xml,"
    "%3Csvg xmlns='http://www.w3.org/2000/svg' width='8' height='8' viewBox='0 0 8 8'%3E"
    "%3Cpath d='M-2,2 L2,-2 M-2,10 L10,-2 M6,10 L10,6' stroke='%23000000' stroke-width='1.8'/%3E"
    "%3C/svg%3E"
)

# 打印版自动留空页居中矢量铭牌（上下双斜线带 + 大号中英双轨字标）
SVG_BLANK_PAGE_BANNER = (
    "data:image/svg+xml,"
    "%3Csvg xmlns='http://www.w3.org/2000/svg' width='560' height='104' viewBox='0 0 560 104'%3E"
    "%3Cdefs%3E"
    "%3Cpattern id='h' width='8' height='8' patternUnits='userSpaceOnUse'%3E"
    "%3Cpath d='M-2,2 L2,-2 M-2,10 L10,-2 M6,10 L10,6' stroke='%23555555' stroke-width='0.9'/%3E"
    "%3C/pattern%3E"
    "%3C/defs%3E"
    "%3Crect x='0' y='4' width='560' height='10' fill='url(%23h)' stroke='%23000000' stroke-width='0.9'/%3E"
    "%3Ctext x='280' y='49' font-family='Adwaita Sans, Inter, Sarasa Gothic SC, Noto Sans CJK SC, sans-serif' "
    "font-size='22' font-weight='700' letter-spacing='5' fill='%23111111' text-anchor='middle'%3E本 页 有 意 留 空%3C/text%3E"
    "%3Ctext x='280' y='74' font-family='Adwaita Mono, Inter, DejaVu Sans Mono, monospace' "
    "font-size='12.5' font-weight='700' letter-spacing='2.4' fill='%23444444' text-anchor='middle'%3EINTENTIONALLY LEFT BLANK%3C/text%3E"
    "%3Crect x='0' y='90' width='560' height='10' fill='url(%23h)' stroke='%23000000' stroke-width='0.9'/%3E"
    "%3C/svg%3E"
)


def build_thumb_index_css(is_screen: bool) -> str:
    rules = []
    for i in range(10):
        ch_code = f"{i:02d}"
        top_mm = 28 + i * 23
        if is_screen:
            rules.append(f"""
  @page ch{ch_code} {{
    @right-top {{
      content: "{ch_code}";
      font-family: var(--font-mono); font-size: 9pt; font-weight: 700;
      color: #ffffff; background-color: #000000;
      width: 9mm; height: 19mm; margin-top: {top_mm}mm;
      margin-left: auto; margin-right: 0; text-align: center; vertical-align: middle;
    }}
  }}""")
        else:
            rules.append(f"""
  @page ch{ch_code}:right {{
    @right-top {{
      content: "{ch_code}";
      font-family: var(--font-mono); font-size: 9pt; font-weight: 700;
      color: #ffffff; background-color: #000000;
      width: 10mm; height: 19mm; margin-top: {top_mm}mm;
      margin-left: auto; margin-right: 0; text-align: center; vertical-align: middle;
    }}
  }}
  @page ch{ch_code}:left {{
    @left-top {{
      content: "{ch_code}";
      font-family: var(--font-mono); font-size: 9pt; font-weight: 700;
      color: #ffffff; background-color: #000000;
      width: 10mm; height: 19mm; margin-top: {top_mm}mm;
      margin-left: 0; margin-right: auto; text-align: center; vertical-align: middle;
    }}
  }}""")
    return "\n".join(rules)


def build_css(mode: str, rev: str) -> str:
    is_screen = (mode == "screen")
    page_bg = "#FDF6E3" if is_screen else "#FFFFFF"
    thumb_css = build_thumb_index_css(is_screen)

    if is_screen:
        page_margin_css = f"""
  @page {{
    size: A4 portrait;
    background-color: {page_bg};
    margin: 24mm 18mm 18mm 18mm;
    @top-center {{ content: element(running-header); width: 100%; }}
    @bottom-left {{
      content: "PSCSP // {rev} // SPECIMEN SCREEN EDITION";
      font-family: var(--font-mono); font-size: 6.5pt; letter-spacing: 0.08em;
      color: #555555; border-top: 0.5pt solid #000000; padding-top: 2mm; vertical-align: top;
    }}
    @bottom-right {{
      content: counter(page);
      font-family: var(--font-mono); font-size: 9pt; font-weight: 700;
      color: #000000; border-top: 0.5pt solid #000000; padding-top: 1.5mm; vertical-align: top;
    }}
  }}"""
    else:
        page_margin_css = f"""
  @page {{
    size: A4 portrait;
    background-color: {page_bg};
    margin-top: 24mm;
    margin-bottom: 18mm;
  }}
  @page :right {{
    margin-left: 26mm; margin-right: 18mm;
    @top-center {{ content: element(running-header); width: 100%; }}
    @bottom-left {{
      content: "PSCSP // {rev} // SPECIMEN PRINT EDITION";
      font-family: var(--font-mono); font-size: 6.5pt; letter-spacing: 0.08em;
      color: #555555; border-top: 0.5pt solid #000000; padding-top: 2mm; vertical-align: top;
    }}
    @bottom-right {{
      content: counter(page);
      font-family: var(--font-mono); font-size: 9pt; font-weight: 700;
      color: #000000; border-top: 0.5pt solid #000000; padding-top: 1.5mm; vertical-align: top;
    }}
  }}
  @page :left {{
    margin-left: 18mm; margin-right: 26mm;
    @top-center {{ content: element(running-header); width: 100%; }}
    @bottom-left {{
      content: counter(page);
      font-family: var(--font-mono); font-size: 9pt; font-weight: 700;
      color: #000000; border-top: 0.5pt solid #000000; padding-top: 1.5mm; vertical-align: top;
    }}
    @bottom-right {{
      content: "PSCSP // {rev} // SPECIMEN PRINT EDITION";
      font-family: var(--font-mono); font-size: 6.5pt; letter-spacing: 0.08em;
      color: #555555; border-top: 0.5pt solid #000000; padding-top: 2mm; vertical-align: top;
    }}
  }}
  @page :blank {{
    background-image: url("{SVG_BLANK_PAGE_BANNER}");
    background-repeat: no-repeat;
    background-position: center center;
    background-size: 156mm auto;
  }}"""

    ch_classes = "\n".join(f"  .ch-{i:02d} {{ page: ch{i:02d}; }}" for i in range(10))

    return f"""
  :root {{
    --font-head: "Adwaita Sans", "Inter", "方正黑体_GBK", "Sarasa Gothic SC", "更纱黑体 SC", "Noto Sans CJK SC", sans-serif;
    --font-body: "Adwaita Sans", "Inter", "Sarasa Gothic SC", "更纱黑体 SC", "Sarasa UI SC", "Noto Sans CJK SC", "Noto Sans CJK HK", sans-serif;
    --font-kai: "Adwaita Sans", "Inter", "方正楷体_GBK", "AR PL UKai CN", "Sarasa Gothic SC", serif;
    --font-mono: "Adwaita Mono", "Inter", "Sarasa Mono SC", "DejaVu Sans Mono", monospace;
    --black: #000000;
    --muted: #444444;
    --page-bg: {page_bg};
  }}

  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: var(--font-body); color: var(--black); font-size: 9.8pt; line-height: 1.62; text-align: left; }}
  a {{ color: inherit; text-decoration: none; }}

  {page_margin_css}

  @page cover {{
    background-color: {page_bg};
    margin: 20mm 20mm 20mm 24mm;
    @top-center {{ content: none; }}
    @bottom-left {{ content: none; }}
    @bottom-right {{ content: none; }}
    @right-top {{ content: none; }}
    @left-top {{ content: none; }}
  }}

  {thumb_css}
  {ch_classes}

  /* ==================== 开放式瑞士/QRH 页眉 ==================== */
  .running-header {{
    position: running(running-header);
    width: 100%; display: table; border-bottom: 1.5pt solid #000000;
    padding-bottom: 2mm; margin-bottom: 3.5mm;
  }}
  .hdr-left {{ display: table-cell; vertical-align: bottom; text-align: left; }}
  .hdr-doc {{ font-family: var(--font-body); font-size: 8.5pt; font-weight: 700; letter-spacing: 0.04em; line-height: 1.2; }}
  .hdr-sec {{ font-family: var(--font-mono); font-size: 6.8pt; color: var(--muted); letter-spacing: 0.04em; margin-top: 1pt; }}
  .hdr-right {{ display: table-cell; vertical-align: bottom; text-align: right; white-space: nowrap; }}
  .hdr-meta {{
    display: inline-block; vertical-align: middle; font-family: var(--font-mono);
    font-size: 6.8pt; line-height: 1.25; text-align: right; color: var(--muted); margin-right: 2.5mm;
  }}
  .hdr-badge {{
    display: inline-block; vertical-align: middle; background: #000000; color: #ffffff;
    font-family: var(--font-mono); font-size: 9.5pt; font-weight: 700; padding: 1mm 2.5mm; letter-spacing: 0.04em;
  }}

  /* ==================== 封面页 ==================== */
  .cover-page {{ page: cover; height: 257mm; position: relative; }}
  .cover-topbar {{
    display: table; width: 100%; border-bottom: 2.5pt solid #000000; padding-bottom: 3mm;
    font-family: var(--font-mono); font-size: 7.5pt; letter-spacing: 0.1em;
  }}
  .cover-topbar-left {{ display: table-cell; text-align: left; vertical-align: middle; }}
  .cover-topbar-right {{ display: table-cell; text-align: right; vertical-align: middle; }}
  .cover-topbar-tag {{ background: #000000; color: #ffffff; padding: 0.8mm 2.5mm; font-weight: 700; }}
  .cover-hero {{ margin-top: 18mm; }}
  .cover-kicker {{ font-family: var(--font-mono); font-size: 8.5pt; letter-spacing: 0.14em; color: var(--muted); margin-bottom: 4mm; }}
  .cover-title-sub {{ font-family: var(--font-head); font-size: 14pt; letter-spacing: 0.08em; margin-bottom: 2mm; }}
  .cover-title {{ font-family: var(--font-head); font-size: 36pt; font-weight: 700; line-height: 1.12; margin-bottom: 6mm; }}
  .cover-rule {{
    height: 4.5mm; background-image: url("{SVG_HATCH_BOLD}"); background-repeat: repeat;
    background-size: 3.5mm 3.5mm; border-top: 1.5pt solid #000000; border-bottom: 1.5pt solid #000000; margin: 6mm 0 8mm 0;
  }}
  .cover-desc {{ font-family: var(--font-kai); font-size: 13pt; line-height: 1.6; color: #111111; max-width: 145mm; }}
  .cover-meta-grid {{
    margin-top: 18mm; border-top: 1.5pt solid #000000; border-bottom: 1.5pt solid #000000;
    display: table; width: 100%; table-layout: fixed;
  }}
  .cover-meta-row {{ display: table-row; }}
  .cover-meta-cell {{ display: table-cell; padding: 3.5mm 3mm 3.5mm 0; border-bottom: 0.5pt solid #999999; vertical-align: top; }}
  .cover-meta-row:last-child .cover-meta-cell {{ border-bottom: none; }}
  .meta-label {{ font-family: var(--font-mono); font-size: 6.5pt; letter-spacing: 0.1em; color: #555555; display: block; margin-bottom: 1mm; }}
  .meta-val {{ font-family: var(--font-mono); font-size: 10pt; font-weight: 700; }}
  .meta-val-zh {{ font-family: var(--font-body); font-size: 10pt; font-weight: 700; }}
  .cover-emergency {{
    position: absolute; bottom: 0; left: 0; right: 0;
    background: #000000; color: #ffffff; padding: 4.5mm 5mm; display: table; width: 100%;
  }}
  .cover-emergency-left {{ display: table-cell; vertical-align: middle; font-family: var(--font-body); font-size: 10.5pt; font-weight: 700; }}
  .cover-emergency-right {{ display: table-cell; vertical-align: middle; text-align: right; }}
  .cover-emergency-btn {{ display: inline-block; font-family: var(--font-mono); font-size: 10.5pt; font-weight: 700; border: 1pt solid #ffffff; padding: 1mm 3mm; }}

  /* ==================== 分页控制 ==================== */
  .mod-break {{ break-before: {"page" if is_screen else "right"}; }}
  .ch-break {{ break-before: {"page" if is_screen else "right"}; }}
  .force-page {{ break-before: page; }}

  /* ==================== 四级差异化标题体系 ==================== */
  .h1-hero {{
    display: table; width: 100%; border-top: 3pt solid #000000; border-bottom: 0.75pt solid #000000;
    padding: 4mm 0 4.5mm 0; margin-bottom: 6mm; break-after: avoid;
  }}
  .h1-num-cell {{ display: table-cell; width: 21mm; vertical-align: middle; padding-right: 4mm; }}
  .h1-num-box {{
    background: #000000; color: #ffffff; font-family: var(--font-mono); font-size: 24pt;
    font-weight: 700; line-height: 1; text-align: center; padding: 2.5mm 2mm; letter-spacing: -0.02em;
  }}
  .h1-title-cell {{ display: table-cell; vertical-align: middle; }}
  .h1-en {{ font-family: var(--font-mono); font-size: 7.2pt; letter-spacing: 0.12em; color: #555555; margin-bottom: 1.5mm; }}
  .h1-zh {{ font-family: var(--font-head); font-size: 19pt; font-weight: 700; line-height: 1.2; }}

  .h2-section {{
    display: table; width: 100%; border-bottom: 1.25pt solid #000000;
    padding-bottom: 2mm; margin-bottom: 4.5mm; break-after: avoid;
  }}
  .h2-id-cell {{ display: table-cell; width: 22mm; vertical-align: middle; padding-right: 3mm; }}
  .h2-id-pill {{
    display: inline-block; font-family: var(--font-mono); font-size: 9.5pt; font-weight: 700;
    border: 1pt solid #000000; padding: 0.6mm 2mm; letter-spacing: 0.04em; white-space: nowrap;
  }}
  .h2-title-cell {{ display: table-cell; vertical-align: middle; font-family: var(--font-head); font-size: 14pt; font-weight: 700; line-height: 1.25; }}

  .h3-sub {{
    display: table; width: 100%; border-bottom: 0.5pt dashed #666666;
    padding-bottom: 1.2mm; margin-top: 4.5mm; margin-bottom: 2.8mm;
    break-inside: avoid; page-break-inside: avoid; break-after: avoid;
  }}
  .h3-title {{ display: table-cell; vertical-align: baseline; font-family: var(--font-head); font-size: 11.2pt; font-weight: 700; }}
  .h3-mark {{ display: inline-block; width: 2.2mm; height: 2.2mm; background: #000000; margin-right: 2.2mm; vertical-align: 0.5mm; }}
  .h3-code {{ display: table-cell; vertical-align: baseline; text-align: right; font-family: var(--font-mono); font-size: 7.8pt; color: #555555; white-space: nowrap; padding-left: 3mm; }}

  .h4-item {{
    border-left: 2pt solid #000000; padding-left: 2.8mm; margin-top: 3.2mm; margin-bottom: 1.8mm;
    font-family: var(--font-head); font-size: 10pt; font-weight: 700; line-height: 1.35;
    break-inside: avoid; break-after: avoid;
  }}
  .h4-code {{ font-family: var(--font-mono); font-size: 8.2pt; color: #555555; margin-right: 2mm; }}

  /* ==================== 三层阅读模式 ==================== */
  .mode-quick {{
    border-top: 1.5pt solid #000000; border-bottom: 0.75pt solid #000000;
    padding: 2.8mm 0 3mm 0; margin-bottom: 5mm;
  }}
  .mode-bar {{ display: table; width: 100%; margin-bottom: 2.2mm; break-after: avoid; }}
  .mode-bar-left {{ display: table-cell; vertical-align: middle; font-size: 8.5pt; font-weight: 700; }}
  .mode-bar-right {{ display: table-cell; vertical-align: middle; text-align: right; }}
  .mode-tag-outline {{
    font-family: var(--font-mono); font-size: 7.2pt; font-weight: 700; letter-spacing: 0.08em;
    border: 0.75pt solid #000000; padding: 0.5mm 2mm;
  }}

  .mode-step-header {{
    display: inline-block; background: #000000; color: #ffffff;
    padding: 1.4mm 3.5mm; margin-top: 4mm; margin-bottom: 3.5mm; break-after: avoid;
  }}
  .mode-step-header .en {{ font-family: var(--font-mono); font-size: 7.8pt; font-weight: 700; letter-spacing: 0.08em; margin-right: 2.5mm; }}
  .mode-step-header .zh {{ font-family: var(--font-head); font-size: 9.5pt; font-weight: 700; }}

  .step-rail {{
    border-left: 2pt solid #000000;
    padding-left: 4.5mm;
    font-family: var(--font-kai);
    font-size: 12.5pt;
    line-height: 1.72;
    margin-bottom: 3mm;
  }}
  .step-rail p {{ margin-bottom: 2mm; }}

  /* ==================== 正文、列表、双栏键值、复选框 ==================== */
  .body-para {{ margin-bottom: 2.2mm; color: #111111; }}
  .align-right {{ text-align: right; }}
  .align-center {{ text-align: center; }}
  .col-nowrap {{ white-space: nowrap; }}
  .body-li {{ padding-left: 5.5mm; text-indent: -5.5mm; margin-bottom: 1.6mm; }}
  .step-li {{ padding-left: 6mm; text-indent: -6mm; margin-bottom: 1.8mm; }}
  .indent-1 {{ margin-left: 5mm; }}
  .li-mark {{
    display: inline-block; width: 5.5mm; text-indent: 0;
    font-family: var(--font-mono); font-size: 8.8pt; font-weight: 700;
  }}
  .step-rail .li-mark {{ width: 6mm; font-size: 10.5pt; }}

  .chk-box {{
    display: inline-block; width: 2.7mm; height: 2.7mm;
    border: 0.8pt solid #000000; vertical-align: -0.3mm;
    margin-right: 2.5mm; text-indent: 0;
  }}
  .chk-li {{ padding-left: 5.5mm; text-indent: -5.5mm; margin-bottom: 1.6mm; }}

  .kv-row {{
    display: table; width: 100%; margin-bottom: 2mm; padding-bottom: 1.6mm;
    border-bottom: 0.35pt dotted #aaaaaa; break-inside: avoid;
  }}
  .kv-key {{
    display: table-cell; width: 31mm; padding-right: 3mm;
    font-family: var(--font-head); font-size: 9pt; font-weight: 700;
    color: #000000; vertical-align: top;
  }}
  .kv-val {{
    display: table-cell; font-family: var(--font-body); font-size: 9.5pt;
    line-height: 1.6; color: #111111; vertical-align: top;
  }}

  .meta-strip {{
    display: table; width: 100%; border-top: 0.6pt dashed #555555; border-bottom: 0.6pt dashed #555555;
    padding: 1.8mm 0; margin: 2mm 0 3mm 0; break-inside: avoid;
  }}
  .meta-strip-tag {{ display: table-cell; width: 16mm; vertical-align: top; padding-right: 2.5mm; }}
  .meta-pill {{
    display: inline-block; font-family: var(--font-mono); font-size: 6.5pt; font-weight: 700;
    letter-spacing: 0.06em; border: 0.75pt solid #000000; padding: 0.3mm 1.5mm; white-space: nowrap;
  }}
  .meta-strip-body {{
    display: table-cell; font-family: var(--font-body); font-size: 8.4pt;
    line-height: 1.5; color: #333333; vertical-align: top;
  }}

  .flow-chain {{ margin: 2mm 0 2.5mm 0; line-height: 1.9; break-inside: avoid; }}
  .flow-step {{
    display: inline-block; text-indent: 0; border: 0.75pt solid #000000;
    padding: 0.4mm 2mm; font-family: var(--font-body); font-size: 8.8pt; font-weight: 700;
    line-height: 1.3; vertical-align: baseline;
  }}
  .flow-arrow {{
    display: inline-block; text-indent: 0; font-family: var(--font-mono);
    font-size: 9pt; font-weight: 700; margin: 0 1.4mm;
  }}

  .case-banner {{
    margin: 3.5mm 0 2mm 0; padding-bottom: 1.2mm; border-bottom: 0.75pt solid #000000;
    break-inside: avoid; break-after: avoid;
  }}
  .case-pill {{
    display: inline-block; background: #000000; color: #ffffff;
    font-family: var(--font-mono); font-size: 7.5pt; font-weight: 700;
    padding: 0.4mm 2mm; margin-right: 2mm; letter-spacing: 0.06em; vertical-align: 0.5pt;
  }}
  .case-title {{ font-family: var(--font-head); font-size: 11pt; font-weight: 700; color: #000000; }}

  .hint-note {{
    font-family: var(--font-body); font-size: 8pt; color: #555555; line-height: 1.45;
    border-left: 1pt solid #999999; padding-left: 2.5mm; margin: -0.8mm 0 2mm 2mm;
  }}

  .speech-box {{
    border: 0.85pt solid #000000; border-left: 3.2pt solid #000000;
    padding: 2mm 3.2mm; margin: 2mm 0 2.8mm 0; break-inside: avoid;
  }}
  .speech-tag {{ font-family: var(--font-mono); font-size: 6.5pt; font-weight: 700; letter-spacing: 0.08em; color: #444444; margin-bottom: 0.8mm; }}
  .speech-text {{ font-family: var(--font-kai); font-size: 11.5pt; font-weight: 700; line-height: 1.55; color: #000000; }}

  ruby {{ ruby-align: center; }}
  rt {{ font-family: var(--font-body); font-size: 6.2pt; color: #333333; }}

  .blank-box {{
    display: inline-block; text-indent: 0; font-family: var(--font-mono); font-weight: 400;
    white-space: nowrap; vertical-align: baseline; margin: 0 0.8mm;
  }}
  .blank-gap {{
    display: inline-block; text-indent: 0; border-bottom: 0.75pt solid #000000;
    margin: 0 0.6mm; line-height: 1.05;
  }}
  .bracket-keep {{ white-space: nowrap; text-indent: 0; font-family: var(--font-mono); font-size: 0.92em; }}

  .xref-link {{
    display: inline-block; text-indent: 0; font-family: var(--font-mono);
    font-size: 0.84em; font-weight: 700; line-height: 1.2;
    border: 0.6pt solid #000000; padding: 0.1mm 1.1mm; margin: 0 0.5mm;
    white-space: nowrap; vertical-align: baseline;
  }}

  .sos-num {{
    display: inline-block; text-indent: 0; background: #000000; color: #ffffff;
    font-family: var(--font-mono); font-size: 0.86em; font-weight: 700; line-height: 1.15;
    padding: 0.15mm 1.3mm; margin: 0 0.4mm; white-space: nowrap; vertical-align: baseline;
  }}

  /* ==================== 高危红线警戒框 ==================== */
  .warning-frame {{ border: 1.25pt solid #000000; margin: 2.5mm 0 4mm 0; }}
  .warning-hatch {{
    height: 3.8mm; background-image: url("{SVG_HATCH_BOLD}"); background-repeat: repeat;
    background-size: 3.5mm 3.5mm; border-bottom: 1.25pt solid #000000;
  }}
  .warning-hdr {{
    display: table; width: 100%; padding: 1.5mm 3.5mm; border-bottom: 0.75pt solid #000000;
    break-after: avoid;
  }}
  .warning-hdr-zh {{ display: table-cell; font-family: var(--font-head); font-size: 9.5pt; font-weight: 700; }}
  .warning-hdr-en {{ display: table-cell; text-align: right; font-family: var(--font-mono); font-size: 7pt; font-weight: 700; letter-spacing: 0.08em; }}
  .warning-body {{ padding: 2.8mm 3.5mm; }}

  .alert-callout {{ border: 1pt solid #000000; margin: 2.5mm 0 3.2mm 0; break-inside: avoid; }}
  .alert-hatch {{
    height: 2.6mm; background-image: url("{SVG_HATCH_BOLD}"); background-repeat: repeat;
    background-size: 3mm 3mm; border-bottom: 1pt solid #000000;
  }}
  .alert-body {{ padding: 2mm 3mm; font-size: 9.4pt; line-height: 1.55; }}
  .alert-tag {{
    display: inline-block; background: #000000; color: #ffffff;
    font-family: var(--font-mono); font-size: 6.8pt; font-weight: 700;
    padding: 0.2mm 1.5mm; margin-right: 1.8mm; letter-spacing: 0.06em; vertical-align: 0.5pt;
  }}

  /* ==================== 附录卡片框 & 附录 C 图卡规格框 ==================== */
  .pocket-card {{ border: 1pt dashed #000000; padding: 3mm 3.5mm; margin: 3mm 0 4mm 0; break-inside: avoid; }}
  .pocket-card-hdr {{
    font-family: var(--font-head); font-size: 10.5pt; font-weight: 700;
    border-bottom: 1pt solid #000000; padding-bottom: 1.2mm; margin-bottom: 2mm;
  }}

  .card-outline {{ border: 0.85pt solid #000000; margin: 2.5mm 0 3.5mm 0; break-inside: avoid; }}
  .card-outline-hdr {{ background: #000000; color: #ffffff; padding: 1.4mm 3mm; display: table; width: 100%; }}
  .card-outline-id {{ display: table-cell; width: 14mm; font-family: var(--font-mono); font-size: 8.5pt; font-weight: 700; }}
  .card-outline-title {{ display: table-cell; font-family: var(--font-head); font-size: 9.5pt; font-weight: 700; }}
  .card-outline-body {{ padding: 2.2mm 3mm; font-size: 9pt; line-height: 1.52; }}

  /* ==================== 瑞士极简网格表 & 分级徽章 ==================== */
  table.swiss-table {{
    width: 100%; border-collapse: collapse; margin: 2.5mm 0 4mm 0;
    font-size: 8.6pt; line-height: 1.45;
  }}
  table.swiss-table thead {{ display: table-header-group; }}
  table.swiss-table thead th {{
    background: #000000; color: #ffffff; font-family: var(--font-body);
    font-size: 8.2pt; font-weight: 700; text-align: left; padding: 2mm 2.2mm;
    border-top: 1.5pt solid #000000; border-bottom: 1.5pt solid #000000;
  }}
  table.swiss-table tbody tr {{ break-inside: avoid; }}
  table.swiss-table tbody td {{ padding: 2.2mm 2.2mm; border-bottom: 0.4pt solid #888888; vertical-align: top; }}
  table.swiss-table tbody tr:last-child td {{ border-bottom: 1.5pt solid #000000; }}

  .lvl-badge {{
    display: inline-block; font-family: var(--font-mono); font-size: 7.4pt; font-weight: 700;
    border: 0.75pt solid #000000; padding: 0.25mm 1.5mm; white-space: nowrap; line-height: 1.25;
  }}
  .lvl-badge-solid {{ background: #000000; color: #ffffff; }}

  /* ==================== 动态可点击目录 ==================== */
  .toc-list {{ margin: 2mm 0 4mm 0; }}
  .toc-item {{
    display: block; font-size: 8.8pt; line-height: 1.55;
    border-bottom: 0.35pt dotted #999999; padding: 0.6mm 0;
  }}
  .toc-h1 {{
    font-weight: 700; font-size: 9.5pt; margin-top: 2mm;
    border-bottom: 0.75pt solid #000000; padding-bottom: 0.8mm;
  }}
  .toc-h2 {{ padding-left: 4mm; }}
  .toc-code {{ font-family: var(--font-mono); font-size: 8.2pt; font-weight: 700; margin-right: 2mm; }}
  .toc-item a {{ display: block; width: 100%; }}
  .toc-item a::after {{
    content: target-counter(attr(href), page);
    float: right;
    font-family: var(--font-mono); font-size: 8.2pt; font-weight: 700;
    margin-left: 3mm;
  }}

  /* ==================== 测试样张专用：字体阶梯与校准标尺 ==================== */
  .type-row {{
    display: table; width: 100%; border-bottom: 0.4pt dotted #999999; padding: 1.5mm 0;
  }}
  .type-meta {{
    display: table-cell; width: 32mm; font-family: var(--font-mono);
    font-size: 7pt; color: #555555; vertical-align: baseline;
  }}
  .type-sample {{ display: table-cell; vertical-align: baseline; }}
  .ruler-box {{
    border: 0.75pt solid #000000; padding: 3mm 4mm; margin-top: 4mm;
    font-family: var(--font-mono); font-size: 8pt; line-height: 1.6;
  }}
"""


def running_header_html(is_screen: bool, ch_code: str, ch_title: str, sec_code: str, short_date: str, rev: str) -> str:
    doc_label = (
        '<a href="#sec-00-002">多意识体危机状态安全协议 &uarr;</a>'
        if is_screen else "多意识体危机状态安全协议"
    )
    return (
        f'<div class="running-header">'
        f'<div class="hdr-left">'
        f'<div class="hdr-doc">{doc_label}</div>'
        f'<div class="hdr-sec">{ch_code} // {ch_title}</div>'
        f'</div>'
        f'<div class="hdr-right">'
        f'<div class="hdr-meta">{short_date}<br>{rev}</div>'
        f'<div class="hdr-badge">{sec_code}</div>'
        f'</div></div>'
    )


def render_specimen_html(mode: str, rev: str, date_str: str, include_tab_calibration: bool = False) -> str:
    is_screen = (mode == "screen")
    short_date = "DEC 24"
    edition_tag = "ELECTRONIC SCREEN SPECIMEN // 暖米黄屏读测试集" if is_screen else "DUPLEX PRINT SPECIMEN // 纯白活页印刷测试集"
    css = build_css(mode, rev)

    toc_entries = [
        ("h1", "ch-00", "00", "扉页：动态目录、四类提示条与自动留空"),
        ("h2", "sec-00-002", "00.002", "动态实时页码目录与元信息提示条测试"),
        ("h1", "ch-01", "01", "三层阅读模式、双栏键值、填空底线与情景分支"),
        ("h2", "sec-01-001", "01.001", "四级标题、复选框、流程步进链与瑞士双栏键值"),
        ("h2", "sec-01-002", "01.002", "混合填空底线、术语注音与逐步解释版（段落体 + CASE）"),
        ("h2", "sec-01-004", "01.004", "瑞士极简网格表、分级徽章与跨页重复表头压力测试"),
        ("h1", "ch-04", "04", "高危红线警戒框、单条铁律与反白急救号"),
        ("h2", "sec-04-003", "04.003", "大红线警戒框、单条铁律框与紧急号码反白"),
        ("h1", "ch-06", "06", "极短句分行体、跨行合并话术框与情景分区"),
        ("h2", "sec-06-004", "06.004", "极短句分行体、ZONE 分区与跨行多段话术框"),
        ("h1", "ch-08", "08", "附录专项控件：虚线便携卡与工业图卡规格框"),
        ("h2", "sec-08-000", "08.000", "附录 A/D 虚线剪裁卡与附录 C 工业图卡规格框"),
        ("h1", "ch-09", "09", "落款右对齐、居中提示与全三轨字体阶梯校准"),
        ("h2", "sec-09-000", "09.000", "对齐回归校验与三轨字体阶梯总览"),
    ]
    if include_tab_calibration:
        toc_entries.append(("h2", "sec-09-001", "09.001", "00–09 十档切口标全阶梯实机校准页"))

    toc_lines = ['<div class="toc-list">']
    for lvl, anc, code, title in toc_entries:
        cls = "toc-h1" if lvl == "h1" else "toc-h2"
        sep = "." if lvl == "h1" else ""
        toc_lines.append(
            f'<div class="toc-item {cls}"><a href="#{anc}">'
            f'<span class="toc-code">{code}{sep}</span>{title}</a></div>'
        )
    toc_lines.append("</div>")
    toc_html = "\n".join(toc_lines)

    long_table_rows = [
        ('<span class="lvl-badge lvl-badge-solid">LVL 1 · 一级</span>', '[名字 A]', '电话：<span class="blank-box">[<span class="blank-gap" style="min-width:16mm;">&nbsp;</span>]</span><br>微信：<span class="blank-box">[<span class="blank-gap" style="min-width:16mm;">&nbsp;</span>]</span>', '<span class="lvl-badge lvl-badge-solid">完全知情</span>', '首选求助对象。可直接说明解离、断片或<ruby>控制身体<rt>前台</rt></ruby>状态，请求协助确认现实。'),
        ('<span class="lvl-badge lvl-badge-solid">LVL 1 · 一级</span>', '[名字 B]', '电话：<span class="blank-box">[<span class="blank-gap" style="min-width:16mm;">&nbsp;</span>]</span><br>微信：<span class="blank-box">[<span class="blank-gap" style="min-width:16mm;">&nbsp;</span>]</span>', '<span class="lvl-badge lvl-badge-solid">完全知情</span>', '联系不上 [名字 A] 时的第一备选知情联系人。'),
        ('<span class="lvl-badge">LVL 2 · 二级</span>', '[室友 / 熟人]', '电话：<span class="blank-box">[<span class="blank-gap" style="min-width:16mm;">&nbsp;</span>]</span><br>微信：<span class="blank-box">[<span class="blank-gap" style="min-width:16mm;">&nbsp;</span>]</span>', '<span class="lvl-badge">不知情</span>', '仅限突发身体急病、摔伤、忘带钥匙等现实事务。<strong>严禁提系统</strong>，统一用“低血糖/头晕”解释。'),
        ('<span class="lvl-badge">LVL 3 · 三级</span>', '心理咨询师', '预约入口：<span class="blank-box">[<span class="blank-gap" style="min-width:18mm;">&nbsp;</span>]</span>', '<span class="lvl-badge lvl-badge-solid">知情</span>', '情绪持续恶化、需要预约紧急咨询或复盘调整方案时联系。'),
        ('<span class="lvl-badge">LVL 3 · 三级</span>', '24h 心理热线', '<span class="bracket-keep">[12356 / 400-161-9995]</span>', '<span class="lvl-badge">专业热线</span>', '深夜崩溃、无人可联系、或产生强烈自伤冲动时拨打。'),
        ('<span class="lvl-badge lvl-badge-solid">SOS · 公共救援</span>', '急救 / 报警', '急救 <span class="sos-num">120</span> / 报警 <span class="sos-num">110</span><br>火警 <span class="sos-num">119</span>', '<span class="lvl-badge lvl-badge-solid">紧急救援</span>', '严重外伤、呼吸困难、过量服药（同步跳 <a class="xref-link" href="#sec-04-003">04.003</a>）、昏厥前兆或现实人身威胁。'),
    ]
    for idx in range(1, 11):
        lvl_html = '<span class="lvl-badge">LVL 2 · 二级</span>' if idx % 2 else '<span class="lvl-badge">LVL 3 · 三级</span>'
        long_table_rows.append((
            lvl_html,
            f'跨页测试行 #{idx:02d}',
            f'备用槽位：<span class="blank-box">[<span class="blank-gap" style="min-width:16mm;">&nbsp;</span>]</span>',
            '<span class="lvl-badge">不知情</span>',
            f'本行用于验证瑞士极简网格表在自然跨页时，黑底表头（thead）自动重复渲染且不出现单行劈裂（测试编号 T-{idx:02d}）。',
        ))

    long_table_html = (
        '<table class="swiss-table"><thead><tr>'
        '<th class="col-nowrap">级别</th><th class="col-nowrap">称呼</th>'
        '<th>联系方式 / 槽位</th><th class="col-nowrap">知情度</th><th>适用场景与跨页表头测试说明</th>'
        '</tr></thead><tbody>'
        + "".join(
            f'<tr><td class="col-nowrap">{c1}</td><td class="col-nowrap">{c2}</td>'
            f'<td>{c3}</td><td class="col-nowrap">{c4}</td><td>{c5}</td></tr>'
            for c1, c2, c3, c4, c5 in long_table_rows
        )
        + '</tbody></table>'
    )

    tab_cal_html = ""
    if include_tab_calibration:
        cal_pages = []
        for idx in range(10):
            cc = f"{idx:02d}"
            top_mm = 28 + idx * 23
            cal_pages.append(f"""
<div class="ch-{cc} force-page">
  {running_header_html(is_screen, cc, f"TAB CALIBRATION // 切口标 {cc} 校准", f"{cc}.CAL", short_date, rev)}
  <div class="h2-section" {"id='sec-09-001'" if idx == 0 else ""}>
    <div class="h2-id-cell"><span class="h2-id-pill">TAB {cc}</span></div>
    <div class="h2-title-cell">书口切口标第 {cc} 档实机校准页（距顶 {top_mm} mm · 高 19 mm）</div>
  </div>
  <div class="ruler-box">
    CHANNEL / CHAPTER TAB : {cc}<br>
    VERTICAL OFFSET (TOP) : {top_mm} mm (STEP +23 mm PER CHAPTER)<br>
    TAB DIMENSIONS        : {"9 mm × 19 mm (SCREEN FIXED RIGHT)" if is_screen else "10 mm × 19 mm (PRINT MIRRORED ODD=RIGHT / EVEN=LEFT)"}<br>
    SAFE BINDING MARGIN   : {"18 mm SYMMETRIC" if is_screen else "26 mm INNER (30-HOLE / 4-HOLE PUNCH SAFE) / 18 mm OUTER"}
  </div>
</div>""")
        tab_cal_html = "".join(cal_pages)

    body_html = f"""
<div class="cover-page">
  <div>
    <div class="cover-topbar">
      <div class="cover-topbar-left">DOC.ID: PSCSP-V7-SPECIMEN</div>
      <div class="cover-topbar-right"><span class="cover-topbar-tag">{edition_tag}</span></div>
    </div>
    <div class="cover-hero">
      <div class="cover-kicker">SWISS GRID &times; AVIATION QRH // FULL CONTROL SPECIMEN</div>
      <div class="cover-title-sub">多意识体危机状态安全协议</div>
      <div class="cover-title">全控件与全场景测试样张</div>
      <div class="cover-rule"></div>
      <div class="cover-desc">
        本样张覆盖 v7 渲染引擎的全部 15 类控件与排版边界场景：<br>
        四级标题、三层阅读模式、双栏键值、复选框、流程步进链、红线警戒带、话术框、跨页表、附录卡片及双面活页留空机制。
      </div>
    </div>
    <div class="cover-meta-grid">
      <div class="cover-meta-row">
        <div class="cover-meta-cell">
          <span class="meta-label">SPECIMEN / 测试套件</span>
          <span class="meta-val-zh">v7 全控件回归测试集</span>
        </div>
        <div class="cover-meta-cell">
          <span class="meta-label">REVISION / 规范版本</span>
          <span class="meta-val">{rev}</span>
        </div>
        <div class="cover-meta-cell">
          <span class="meta-label">COMPILED / 编译日期</span>
          <span class="meta-val">{date_str}</span>
        </div>
      </div>
      <div class="cover-meta-row">
        <div class="cover-meta-cell">
          <span class="meta-label">TYPOGRAPHY / 字体栈</span>
          <span class="meta-val">Adwaita / Sarasa / Kai</span>
        </div>
        <div class="cover-meta-cell">
          <span class="meta-label">CONTROLS / 覆盖控件</span>
          <span class="meta-val">15 MODULES / 100%</span>
        </div>
        <div class="cover-meta-cell">
          <span class="meta-label">MEDIUM / 输出介质</span>
          <span class="meta-val-zh">{"电子屏读（#FDF6E3 暖米黄）" if is_screen else "A4 双面活页（#FFFFFF 纯白）"}</span>
        </div>
      </div>
    </div>
  </div>
  <a href="#sec-00-002" class="cover-emergency">
    <div class="cover-emergency-left">测试项目 01：点击此处验证封面紧急跳转链接</div>
    <div class="cover-emergency-right"><span class="cover-emergency-btn">GOTO 00.002 &rarr;</span></div>
  </a>
</div>

<div class="ch-00 ch-break">
  {running_header_html(is_screen, "00", "扉页：动态目录与元信息提示条", "00.002", short_date, rev)}
  <div class="h1-hero" id="ch-00">
    <div class="h1-num-cell"><div class="h1-num-box">00</div></div>
    <div class="h1-title-cell">
      <div class="h1-en">CHAPTER 00 // DYNAMIC TOC &amp; META NOTICE STRIPS</div>
      <div class="h1-zh">扉页：动态目录、四类提示条与自动留空</div>
    </div>
  </div>

  <div class="h2-section" id="sec-00-002">
    <div class="h2-id-cell"><span class="h2-id-pill">00.002</span></div>
    <div class="h2-title-cell">动态实时页码目录与元信息提示条测试</div>
  </div>

  <div class="meta-strip">
    <div class="meta-strip-tag"><span class="meta-pill">INDEX</span></div>
    <div class="meta-strip-body">下方目录页码由 WeasyPrint 实时计算（target-counter），正文中所有带细线框的编号（如 <a class="xref-link" href="#sec-01-004">01.004</a>）均可直接点击跳转；电子屏读版点击左上角书名可随时返回本页。</div>
  </div>

  {toc_html}

  <div class="h3-sub">
    <div class="h3-title"><span class="h3-mark"></span>四类维护 / 使用提示条（MAINT / USAGE / NOTE / INDEX）对照</div>
    <div class="h3-code">00.002.001</div>
  </div>

  <div class="meta-strip">
    <div class="meta-strip-tag"><span class="meta-pill">MAINT</span></div>
    <div class="meta-strip-body">（此节只面向清醒状态下的维护者与填写者，危机查阅时看到 MAINT 虚线栏请直接跳过。）</div>
  </div>
  <div class="meta-strip">
    <div class="meta-strip-tag"><span class="meta-pill">USAGE</span></div>
    <div class="meta-strip-body">（使用说明：本测试集同步验证印刷版奇数页起节与偶数背面自动生成“本页有意留空”矢量铭牌。）</div>
  </div>
  <div class="meta-strip">
    <div class="meta-strip-tag"><span class="meta-pill">NOTE</span></div>
    <div class="meta-strip-body">（注：所有视觉层级仅依赖纯黑白对比与线条粗细，黑白激光打印下绝不糊灰。）</div>
  </div>
</div>

<div class="ch-01 ch-break">
  {running_header_html(is_screen, "01", "快速定位与安全确认（三层模式全测）", "01.001", short_date, rev)}
  <div class="h1-hero" id="ch-01">
    <div class="h1-num-cell"><div class="h1-num-box">01</div></div>
    <div class="h1-title-cell">
      <div class="h1-en">CHAPTER 01 // HEADINGS, READING MODES &amp; INLINE TOKENS</div>
      <div class="h1-zh">三层阅读模式、双栏键值、填空底线与情景分支</div>
    </div>
  </div>

  <div class="h2-section" id="sec-01-001">
    <div class="h2-id-cell"><span class="h2-id-pill">01.001</span></div>
    <div class="h2-title-cell">四级标题、复选框、流程步进链与瑞士双栏键值</div>
  </div>

  <div class="mode-quick">
    <div class="mode-bar">
      <div class="mode-bar-left">简易版（3 秒速查 · 物理可勾选复选框 &amp; 流程步进链）</div>
      <div class="mode-bar-right"><span class="mode-tag-outline">QUICK CHECK</span></div>
    </div>
    <div class="chk-li"><span class="chk-box"></span><strong>停动作：</strong>放下手里的一切，暂不回消息、不做决定。</div>
    <div class="chk-li"><span class="chk-box"></span><strong>看环境：</strong>确认周围无现实危险、身体无流血或剧痛（有危险跳 <a class="xref-link" href="#sec-01-004">01.004</a> 或打 <span class="sos-num">120</span>）。</div>
    <div class="chk-li"><span class="chk-box"></span><strong>HALTS 生理排查流程链：</strong></div>
    <div class="flow-chain">
      <span class="flow-step">喝水</span><span class="flow-arrow">&rarr;</span><span class="flow-step">吃东西</span><span class="flow-arrow">&rarr;</span><span class="flow-step">上厕所</span><span class="flow-arrow">&rarr;</span><span class="flow-step">调冷暖/松衣物</span><span class="flow-arrow">&rarr;</span><span class="flow-step">关灯降噪</span><span class="flow-arrow">&rarr;</span><span class="flow-step">闭眼休息</span>
    </div>
  </div>

  <div class="h3-sub">
    <div class="h3-title"><span class="h3-mark"></span>【详细（标准）版】</div>
    <div class="h3-code">01.001.001</div>
  </div>

  <div class="h4-item"><span class="h4-code">01.001.001.001</span>四级标题 H4：瑞士非对称双栏键值块（左 31mm 键 + 右自适应正文）</div>
  <div class="kv-row">
    <div class="kv-key">环境安全扫描</div>
    <div class="kv-val">迅速确认当前是否处于物理危险中（马路中央、火源旁、高处边缘）。支持术语注音：<ruby>刚切出<rt>刚接管身体</rt></ruby>、<ruby>共前<rt>共同控制身体</rt></ruby>、<ruby>记忆屏障<rt>记忆隔离</rt></ruby>。</div>
  </div>
  <div class="kv-row">
    <div class="kv-key">动作强制暂停</div>
    <div class="kv-val">立即中止正在进行的操作（停止打字、放下工具或手机），为大脑争取 1–3 分钟的缓冲时间。</div>
  </div>
  <div class="kv-row">
    <div class="kv-key">生理状态复位</div>
    <div class="kv-val">寻找支撑点坐下或背靠墙站稳，双脚平放地面；鼻吸 4 秒 &rarr; 停顿 1 秒 &rarr; 嘴慢呼 6 秒。</div>
  </div>

  <div class="h4-item"><span class="h4-code">01.001.001.002</span>多级有序 / 无序列表与二级缩进测试</div>
  <div class="body-li"><span class="li-mark">1.</span><strong>一级有序列表：</strong>核对分装药盒空格与手机打卡记录。</div>
  <div class="body-li indent-1"><span class="li-mark">(1)</span>二级缩进分支：格子里有药 + 手机未打卡 &rarr; 温水服药并 10 秒内打勾。</div>
  <div class="body-li indent-1"><span class="li-mark">(2)</span>二级缩进分支：只要拿不准是否已经服药，一律视为已服，严禁补服。</div>
  <div class="body-li"><span class="li-mark">&blacksquare;</span><strong>无序几何方点：</strong>严禁出现 Word 私有区 Wingdings 乱码字符。</div>

  <div class="mod-break"></div>
  {running_header_html(is_screen, "01", "快速定位与安全确认（填空与逐步解释版）", "01.002", short_date, rev)}
  <div class="h2-section" id="sec-01-002">
    <div class="h2-id-cell"><span class="h2-id-pill">01.002</span></div>
    <div class="h2-title-cell">混合填空底线、术语注音与逐步解释版（段落体 + CASE）</div>
  </div>

  <div class="mode-step-header">
    <span class="en">STEP-BY-STEP</span>
    <span class="zh">逐步解释版（12.5pt 楷体 + 2pt 左侧导引轨 · 列表内中括号防重合校验）</span>
  </div>
  <div class="step-rail">
    <p>如果你觉得时间乱了、认不出这个地方，请一行一行慢慢读，重点检视下方中括号与文字是否完全分离：</p>
    <div class="step-li"><span class="li-mark">&bull;</span><strong>纯空白带底线：</strong>你现在住在 <span class="blank-box">[<span class="blank-gap" style="min-width:16mm;">&nbsp;</span>]</span> 市的 <span class="blank-box">[<span class="blank-gap" style="min-width:34mm;">&nbsp;</span>]</span> 位置<sup>1</sup>。</div>
    <div class="hint-note"><sup>1</sup> [填写标志物或具体位置，如：书桌左手边第一个抽屉里的白色塑料盒]</div>
    <div class="step-li"><span class="li-mark">&bull;</span><strong>混合文字多空格底线：</strong>当前季节/人生阶段 <span class="blank-box">[<span class="blank-gap" style="min-width:9mm;">&nbsp;</span>季/<span class="blank-gap" style="min-width:30mm;">&nbsp;</span>]</span>，所在城市 <span class="blank-box">[<span class="blank-gap" style="min-width:12mm;">&nbsp;</span>省、<span class="blank-gap" style="min-width:12mm;">&nbsp;</span>市]</span>。</div>
    <div class="step-li"><span class="li-mark">&bull;</span><strong>短占位防断行：</strong>打开打车软件直接点收藏好的 <span class="bracket-keep">[家 / 宿舍]</span>，单日限额 <span class="bracket-keep">[50元]</span>。</div>

    <div class="case-banner">
      <span class="case-pill">CASE A</span>
      <span class="case-title">你很迷茫、头晕、害怕，需要懂我们的人帮忙</span>
    </div>
    <div class="step-li"><span class="li-mark">1.</span>解锁手机，点开 <span class="bracket-keep">[微信 / QQ]</span>，搜备注 <span class="blank-box">[<span class="blank-gap" style="min-width:18mm;">&nbsp;</span>]</span>，把下面这句话直接发给他：</div>
    <div class="speech-box">
      <div class="speech-tag">SPEECH SCRIPT // 可直接照念或出示（单段话术）</div>
      <div class="speech-text">“我现在有点解离/迷茫，脑子转不动，你能帮我确认一下现在的情况吗？”</div>
    </div>

    <div class="case-banner">
      <span class="case-pill">CASE B</span>
      <span class="case-title">身体剧痛、流血、喘不上气或外面有现实危险</span>
    </div>
    <div class="step-li"><span class="li-mark">1.</span>立刻拨打 <span class="sos-num">120</span>（生病受伤）或 <span class="sos-num">110</span>（遇到危险），或翻到 <a class="xref-link" href="#sec-01-004">01.004</a> 查看完整分级通讯录。</div>
  </div>

  <div class="mod-break"></div>
  {running_header_html(is_screen, "01", "快速定位与安全确认（跨页表格测试）", "01.004", short_date, rev)}
  <div class="h2-section" id="sec-01-004">
    <div class="h2-id-cell"><span class="h2-id-pill">01.004</span></div>
    <div class="h2-title-cell">瑞士极简网格表、分级徽章与跨页重复表头压力测试</div>
  </div>
  <p class="body-para">下表包含 16 行数据，用于验证：① 无左右外竖线 + 顶底 1.5pt 粗线；② 短列（级别 / 称呼 / 知情度）强制不竖排折字；③ 跨页时黑底白字表头自动重复渲染。</p>
  {long_table_html}
</div>

<div class="ch-04 ch-break">
  {running_header_html(is_screen, "04", "精神与心理疾病急性发作应急处置（红线控件）", "04.003", short_date, rev)}
  <div class="h1-hero" id="ch-04">
    <div class="h1-num-cell"><div class="h1-num-box">04</div></div>
    <div class="h1-title-cell">
      <div class="h1-en">CHAPTER 04 // HARD REDLINE FRAMES &amp; CRITICAL CALLOUTS</div>
      <div class="h1-zh">高危红线警戒框、单条铁律与反白急救号</div>
    </div>
  </div>

  <div class="h2-section" id="sec-04-003">
    <div class="h2-id-cell"><span class="h2-id-pill">04.003</span></div>
    <div class="h2-title-cell">大红线警戒框、单条铁律框与紧急号码反白</div>
  </div>

  <div class="warning-frame">
    <div class="warning-hatch"></div>
    <div class="warning-hdr">
      <span class="warning-hdr-zh">高危防损红线清单（45&deg; 矢量 SVG 粗斜线警戒带）</span>
      <span class="warning-hdr-en">HARD REDLINE // DO NOT EXECUTE</span>
    </div>
    <div class="warning-body">
      <div class="body-li"><span class="li-mark">&times;</span><strong>社交红线：</strong>严禁回复看不懂的工作/学业消息；严禁拉黑、删除联系人或发情绪长文。</div>
      <div class="body-li"><span class="li-mark">&times;</span><strong>财务红线：</strong>严禁网购、大额转账或借贷；基本餐饮交通单日限额 <span class="bracket-keep">[50元]</span>。</div>
      <div class="body-li"><span class="li-mark">&times;</span><strong>隐私红线：</strong>严禁向不知情者提“多意识体”“系统”“<ruby>前台<rt>控制身体</rt></ruby>”，只说“低血糖/头晕”。</div>
      <div class="body-li"><span class="li-mark">&times;</span><strong>安全红线：</strong>严禁饮酒、乱吃药、碰尖锐物；若已受伤或过量服药立刻打 <span class="sos-num">120</span> / <span class="sos-num">110</span>。</div>
    </div>
  </div>

  <div class="alert-callout">
    <div class="alert-hatch"></div>
    <div class="alert-body"><span class="alert-tag">REDLINE // 绝对红线</span><strong>防重服铁律：</strong>必须先查分装药盒空格与手机打卡记录；只要有一项无法确认，一律视为已服，严禁补服/重复服用！</div>
  </div>

  <div class="alert-callout">
    <div class="alert-hatch"></div>
    <div class="alert-body"><span class="alert-tag">SOS // 急症红线</span><strong>必须立即拨打 <span class="sos-num">120</span>：</strong>若出现胸口压榨性剧痛并向左肩/左臂/下巴放射、口唇青紫、呼吸困难、吐血或剧烈腹痛，切勿等待观察，立即拨打 <span class="sos-num">120</span> 或 <span class="sos-num">110</span>，并先解锁房门以便救援进入。</div>
  </div>
</div>

<div class="ch-06 ch-break">
  {running_header_html(is_screen, "06", "现实生活、社交掩护与安全边界（短句与话术）", "06.004", short_date, rev)}
  <div class="h1-hero" id="ch-06">
    <div class="h1-num-cell"><div class="h1-num-box">06</div></div>
    <div class="h1-title-cell">
      <div class="h1-en">CHAPTER 06 // STACCATO STEPS, ZONE BANNERS &amp; MULTI-LINE SCRIPTS</div>
      <div class="h1-zh">极短句分行体、跨行合并话术框与情景分区</div>
    </div>
  </div>

  <div class="h2-section" id="sec-06-004">
    <div class="h2-id-cell"><span class="h2-id-pill">06.004</span></div>
    <div class="h2-title-cell">极短句分行体、ZONE 分区与跨行多段话术框</div>
  </div>

  <div class="mode-step-header">
    <span class="en">STEP-BY-STEP</span>
    <span class="zh">逐步解释版（极短句分行体 · 最低阅读阻力）</span>
  </div>
  <div class="step-rail">
    <p>在外面突然很慌、头晕、撑不住。</p>
    <p>不要硬扛。照着下面做：</p>

    <div class="case-banner">
      <span class="case-pill">ZONE 1</span>
      <span class="case-title">一、如果现在在公共场所（地铁 / 超市 / 教室）</span>
    </div>
    <p>立刻停下，拿好手机和钥匙。</p>
    <p>腿软、眼前发黑，快晕倒了——立刻就地蹲下或靠墙坐地上。</p>
    <p>说不出话，就把下面这段跨行话术框直接指给旁边人看：</p>

    <div class="speech-box">
      <div class="speech-tag">SPEECH SCRIPT // 可直接照念或出示（跨行多段自动合并）</div>
      <div class="speech-text">“我突发头晕，暂时说不出话。<br>只需要安静坐 10 分钟。<br>谢谢，不用担心。”</div>
    </div>

    <div class="case-banner">
      <span class="case-pill">ZONE 2</span>
      <span class="case-title">二、如果现在在家里或宿舍</span>
    </div>
    <p>平时进门反锁；打了 <span class="sos-num">120</span> 等医生时，把门锁打开。</p>
    <p>闻到煤气味，千万别开灯！关总阀，开窗，跑出门外再打 <span class="sos-num">119</span>。</p>
  </div>
</div>

<div class="ch-08 ch-break">
  {running_header_html(is_screen, "08", "附录：便携工具与外部支持（卡片控件）", "08.000", short_date, rev)}
  <div class="h1-hero" id="ch-08">
    <div class="h1-num-cell"><div class="h1-num-box">08</div></div>
    <div class="h1-title-cell">
      <div class="h1-en">CHAPTER 08 // POCKET CUTOUT CARDS &amp; GRAPHICAL CARD SPECS</div>
      <div class="h1-zh">附录专项控件：虚线便携卡与工业图卡规格框</div>
    </div>
  </div>

  <div class="h2-section" id="sec-08-000">
    <div class="h2-id-cell"><span class="h2-id-pill">08.000</span></div>
    <div class="h2-title-cell">附录 A/D 虚线剪裁卡与附录 C 工业图卡规格框</div>
  </div>

  <div class="pocket-card">
    <div class="pocket-card-hdr">【卡片 D-1：递给急诊医生或分诊护士（虚线剪裁便携卡）】</div>
    <p class="body-para"><strong>医生/护士您好：</strong>我目前处于急性应激/头晕状态，思维较慢或暂时无法清晰口述。以下是我的真实医疗摘要：</p>
    <p class="body-para">法定姓名：<span class="blank-box">[<span class="blank-gap" style="min-width:16mm;">&nbsp;</span>]</span> &nbsp;|&nbsp; 药物过敏：<span class="blank-box">[<span class="blank-gap" style="min-width:28mm;">&nbsp;</span>]</span>（无则填“暂无”）</p>
    <p class="body-para" style="margin-bottom:0;">紧急联系人：<span class="blank-box">[<span class="blank-gap" style="min-width:16mm;">&nbsp;</span>]</span> &nbsp;|&nbsp; 电话：<span class="blank-box">[<span class="blank-gap" style="min-width:24mm;">&nbsp;</span>]</span> &nbsp;|&nbsp; 急救：<span class="sos-num">120</span></p>
  </div>

  <div class="card-outline">
    <div class="card-outline-hdr">
      <span class="card-outline-id">C-01</span>
      <span class="card-outline-title">停下来与慢呼吸（生理刹车 · 附录 C 工业图卡规格框）</span>
    </div>
    <div class="card-outline-body">
      <p class="body-para"><strong>适用状态：</strong><ruby>刚切出<rt>刚接管身体</rt></ruby>、极度惊恐、过度换气、喘不上气。</p>
      <div class="body-li"><span class="li-mark">&bull;</span><strong>格 1（放下物品）：</strong>小人将手中手机/杂物轻放桌面，上方配“停（手掌）”图标。</div>
      <div class="body-li"><span class="li-mark">&bull;</span><strong>格 2（坐下稳住）：</strong>小人坐椅或靠墙，双脚平踩地面，脚底画两道短横线表示“踩实”。</div>
      <div class="body-li" style="margin-bottom:0;"><span class="li-mark">&bull;</span><strong>格 3–4（4s 吸 / 6s 呼）：</strong>鼻前向内虚线标 4s，嘴前向外虚线标 6s，底部循环箭头标 &times;3。</div>
    </div>
  </div>
</div>

<div class="ch-09 ch-break">
  {running_header_html(is_screen, "09", "后记与全三轨字体阶梯校准", "09.000", short_date, rev)}
  <div class="h1-hero" id="ch-09">
    <div class="h1-num-cell"><div class="h1-num-box">09</div></div>
    <div class="h1-title-cell">
      <div class="h1-en">CHAPTER 09 // ALIGNMENT REGRESSION &amp; TYPOGRAPHY SCALE</div>
      <div class="h1-zh">落款右对齐、居中提示与全三轨字体阶梯校准</div>
    </div>
  </div>

  <div class="h2-section" id="sec-09-000">
    <div class="h2-id-cell"><span class="h2-id-pill">09.000</span></div>
    <div class="h2-title-cell">对齐回归校验与三轨字体阶梯总览</div>
  </div>

  <div class="h3-sub" style="margin-top:0;">
    <div class="h3-title"><span class="h3-mark"></span>三轨字体真实尺寸阶梯（Adwaita/Inter · 更纱黑体 · 方正黑体 · 方正楷体）</div>
    <div class="h3-code">09.000.001</div>
  </div>

  <div style="margin-bottom:5mm;">
    <div class="type-row">
      <div class="type-meta">HEAD 19PT BOLD</div>
      <div class="type-sample" style="font-family:var(--font-head); font-size:19pt; font-weight:700;">多意识体危机状态安全协议 01</div>
    </div>
    <div class="type-row">
      <div class="type-meta">HEAD 14PT BOLD</div>
      <div class="type-sample" style="font-family:var(--font-head); font-size:14pt; font-weight:700;">01.001 即时安全确认与生理刹车</div>
    </div>
    <div class="type-row">
      <div class="type-meta">KAI 12.5PT STEP</div>
      <div class="type-sample" style="font-family:var(--font-kai); font-size:12.5pt;">停一下。不要慌。你现在是安全的。（逐步解释版楷体）</div>
    </div>
    <div class="type-row">
      <div class="type-meta">BODY 9.8PT SARASA</div>
      <div class="type-sample" style="font-family:var(--font-body); font-size:9.8pt;">非楷体正文使用更纱黑体（Sarasa Gothic SC），西文与数字 0123456789 使用 Adwaita / Inter。</div>
    </div>
    <div class="type-row">
      <div class="type-meta">MONO 9PT / 7PT</div>
      <div class="type-sample" style="font-family:var(--font-mono); font-size:9pt; font-weight:700;">01.004 · REV 01 · DEC 24 · PSCSP &nbsp;<span style="font-size:7pt; font-weight:400; color:#555;">INTENTIONALLY LEFT BLANK</span></div>
    </div>
  </div>

  <div class="h3-sub">
    <div class="h3-title"><span class="h3-mark"></span>段落对齐回归测试（左对齐 / 右对齐落款 / 居中结束语）</div>
    <div class="h3-code">09.000.002</div>
  </div>
  <p class="body-para">【左对齐常规段落】愿这些由清醒时的我们提前写下的文字，能够穿过记忆的隔阂，稳稳接住此刻的你，陪你平安渡过眼前这一关。</p>
  <p class="body-para align-right"><strong>编者 @odyy345</strong></p>
  <p class="body-para align-right">2026 年 12 月 24 日</p>
  <p class="body-para align-center" style="margin-top:4mm; font-family:var(--font-mono); font-size:8.5pt;">https://openlist.odyy345.com/</p>
  <p class="body-para align-center">（协议结束）</p>
</div>

{tab_cal_html}
"""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>多意识体危机状态安全协议 — v7 全控件测试样张 ({mode})</title>
<style>{css}</style>
</head>
<body>
{body_html}
</body>
</html>"""


def main():
    parser = argparse.ArgumentParser(
        description="《多意识体危机状态安全协议》v7 全控件与全场景测试样张编译程序 (uv ready)"
    )
    parser.add_argument(
        "--mode",
        choices=["print", "screen", "both"],
        default="both",
        help="输出模式：print(纯白活页印刷版) / screen(暖米黄屏读版) / both(默认两者均编译)",
    )
    parser.add_argument("--output-dir", default=".", help="输出目录（默认当前目录）")
    parser.add_argument("--rev", default="REV 01", help="版本号，默认 'REV 01'")
    parser.add_argument("--date", default="2026.12.24", help="日期，默认 '2026.12.24'")
    parser.add_argument(
        "--include-tab-calibration",
        action="store_true",
        help="追加 00–09 十档切口标全阶梯实机校准页（+10页）",
    )
    parser.add_argument("--save-html", action="store_true", help="同时保留中间 HTML 文件便于调试")
    args = parser.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)
    modes = ["print", "screen"] if args.mode == "both" else [args.mode]

    for m in modes:
        t0 = time.time()
        suffix = "印刷版" if m == "print" else "屏读版"
        cal_tag = "_含全切口校准" if args.include_tab_calibration else ""
        out_pdf = os.path.join(args.output_dir, f"QRH_Swiss_v7全控件测试样张_{suffix}{cal_tag}.pdf")

        html_str = render_specimen_html(
            mode=m,
            rev=args.rev,
            date_str=args.date,
            include_tab_calibration=args.include_tab_calibration,
        )
        if args.save_html:
            with open(out_pdf.replace(".pdf", ".html"), "w", encoding="utf-8") as fh:
                fh.write(html_str)

        doc_obj = weasyprint.HTML(string=html_str).render()
        doc_obj.write_pdf(out_pdf)
        elapsed = time.time() - t0
        print(f"[OK] {out_pdf}  ({len(doc_obj.pages)} 页, 耗时 {elapsed:.1f}s)")


if __name__ == "__main__":
    main()
