# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。
import os
import html

from pathlib import Path

OUT_DIR = str(Path(__file__).resolve().parents[2] / "assets/appendix_c/backs_svg")
os.makedirs(OUT_DIR, exist_ok=True)

# 13 张卡片元数据：(编号, 标题, 模块分类, 兜底跳转提示, 主强调色)
CARDS = [
    ("C-01", "停下来 · 慢呼吸", "生理刹车", "若呼吸仍困难或身体发麻 → 翻到 C-03", "#2E7D6B"),
    ("C-02", "5-4-3-2-1 感官接地", "温和接地", "若思绪仍飘散/感官迟钝 → 翻到 C-03", "#2E7D6B"),
    ("C-03", "强物理与温度接地", "强物理接地", "若环境过吵或灯光刺眼 → 翻到 C-05", "#3A6EA5"),
    ("C-04", "现实与时间锚定", "现实锚定", "若仍分不清现在与过去 → 翻到 C-03 或 C-12", "#3A6EA5"),
    ("C-05", "环境降噪与安全躲避", "环境降噪", "安顿好后检查身体状态 → 翻到 C-06", "#2E7D6B"),
    ("C-06", "身体基础需求排查", "基础需求", "若情绪冲动或状态恶化 → 翻到 C-07 / C-08", "#2E7D6B"),
    ("C-07", "防自伤与冲动隔离", "防损安全", "若 15 分钟后仍无法缓解 → 立刻翻到 C-12", "#C0392B"),
    ("C-08", "现在绝对不能做", "红线禁令", "把手机放下，先稳住呼吸 → 翻到 C-01", "#C0392B"),
    ("C-09", "内部呼叫与交接", "系统协作", "若处于静默期且无法独自应对 → 翻到 C-12", "#2E7D6B"),
    ("C-10", "小朋友安全指引", "幼龄友好", "害怕或不知道怎么办 → 翻到 C-12 找大人", "#E6A23C"),
    ("C-11", "户外迷路回家指引", "户外应急", "若无法操作打车或感到危险 → 翻到 C-12", "#3A6EA5"),
    ("C-12", "寻求外部帮助", "分级求助", "若此刻无法开口说话 → 翻到 C-13 给旁人看", "#C0392B"),
    ("C-13", "非语言沟通卡（给旁人看）", "非语言沟通", "状态稍缓后按需排查需求 → 翻到 C-05 / C-06", "#2E7D6B"),
]

FONT_STACK = "'Noto Sans CJK SC', 'Noto Sans SC', 'PingFang SC', 'Microsoft YaHei', sans-serif"

def render_back_svg(cid, title, category, fallback, accent):
    # 浅色徽章底色映射
    soft_bg = {
        "#2E7D6B": "#E3F0EC",
        "#3A6EA5": "#E6EFF7",
        "#C0392B": "#F9E7E5",
        "#E6A23C": "#FCF3E3",
    }.get(accent, "#EAEAEA")

    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="148mm" height="210mm" viewBox="0 0 148 210">
  <!-- 基底背景 -->
  <rect x="0" y="0" width="148" height="210" fill="#FAF8F5"/>

  <!-- 外层安全边框 (15mm 边距) -->
  <rect x="15" y="15" width="118" height="180" rx="5" ry="5"
        fill="#FFFFFF" stroke="#222222" stroke-width="0.6"/>

  <!-- 顶部识别区 -->
  <rect x="22" y="23" width="24" height="10" rx="2.5" ry="2.5" fill="{soft_bg}"/>
  <text x="34" y="30" text-anchor="middle" font-family="{FONT_STACK}"
        font-size="5.5" font-weight="700" fill="{accent}">{html.escape(cid)}</text>

  <rect x="49" y="23" width="24" height="10" rx="2.5" ry="2.5" fill="#F0EFEA"/>
  <text x="61" y="29.8" text-anchor="middle" font-family="{FONT_STACK}"
        font-size="3.8" font-weight="600" fill="#555555">{html.escape(category)}</text>

  <text x="126" y="29.8" text-anchor="end" font-family="{FONT_STACK}"
        font-size="3.6" fill="#888888">背面 · BACK</text>

  <text x="22" y="43" font-family="{FONT_STACK}"
        font-size="6.2" font-weight="700" fill="#222222">{html.escape(title)}</text>

  <line x1="22" y1="48" x2="126" y2="48" stroke="#DDDDDD" stroke-width="0.4"/>

  <!-- 中部：个人应急手写备注区 -->
  <text x="22" y="57" font-family="{FONT_STACK}"
        font-size="3.8" font-weight="600" fill="#555555">个人补充 / 应急备注（可手写锚定物、联系人或提醒）</text>

  <rect x="22" y="61" width="104" height="62" rx="3" ry="3"
        fill="#FAF8F5" stroke="#CCCCCC" stroke-width="0.45" stroke-dasharray="2 1.5"/>

  <!-- 4 条手写引导虚线 -->
  <line x1="27" y1="75" x2="121" y2="75" stroke="#D5D2CA" stroke-width="0.35" stroke-dasharray="1.5 1.5"/>
  <line x1="27" y1="88" x2="121" y2="88" stroke="#D5D2CA" stroke-width="0.35" stroke-dasharray="1.5 1.5"/>
  <line x1="27" y1="101" x2="121" y2="101" stroke="#D5D2CA" stroke-width="0.35" stroke-dasharray="1.5 1.5"/>
  <line x1="27" y1="114" x2="121" y2="114" stroke="#D5D2CA" stroke-width="0.35" stroke-dasharray="1.5 1.5"/>

  <!-- 兜底跳转提示条 -->
  <rect x="22" y="130" width="104" height="14" rx="2.5" ry="2.5"
        fill="{soft_bg}" stroke="{accent}" stroke-width="0.4"/>
  <text x="27" y="138.6" font-family="{FONT_STACK}"
        font-size="3.9" font-weight="600" fill="#222222">{html.escape(fallback)}</text>

  <!-- 底部版权与元数据分隔线 -->
  <line x1="22" y1="154" x2="126" y2="154" stroke="#CCCCCC" stroke-width="0.45"/>

  <!-- 左下角：必填元数据 -->
  <text x="22" y="162" font-family="{FONT_STACK}"
        font-size="4.0" font-weight="700" fill="#222222">《多意识体危机状态安全协议》附录 C · {html.escape(cid)}</text>

  <text x="22" y="169" font-family="{FONT_STACK}"
        font-size="3.6" fill="#444444">作者署名：odyy345</text>

  <text x="22" y="175.5" font-family="{FONT_STACK}"
        font-size="3.6" fill="#444444">图卡绘制支持：Liminality系统</text>

  <text x="22" y="182" font-family="{FONT_STACK}"
        font-size="3.6" fill="#444444">发布协议：CC-BY-NC-SA 4.0</text>

  <text x="22" y="188" font-family="{FONT_STACK}"
        font-size="2.9" fill="#888888">署名-非商业性使用-相同方式共享 4.0 国际许可协议</text>

  <!-- 右下角：极简锚点几何徽标（黑白打印友好） -->
  <g transform="translate(115, 174)">
    <circle cx="0" cy="0" r="9.5" fill="none" stroke="#222222" stroke-width="0.6"/>
    <circle cx="0" cy="0" r="5.5" fill="none" stroke="{accent}" stroke-width="0.6" stroke-dasharray="1.8 1.2"/>
    <circle cx="0" cy="0" r="2.0" fill="{accent}"/>
    <line x1="0" y1="-11.5" x2="0" y2="-7.5" stroke="#222222" stroke-width="0.5"/>
    <line x1="0" y1="7.5" x2="0" y2="11.5" stroke="#222222" stroke-width="0.5"/>
    <line x1="-11.5" y1="0" x2="-7.5" y2="0" stroke="#222222" stroke-width="0.5"/>
    <line x1="7.5" y1="0" x2="11.5" y2="0" stroke="#222222" stroke-width="0.5"/>
  </g>
</svg>
'''

cards_html = []
for cid, title, category, fallback, accent in CARDS:
    fname = f"{cid}_背面.svg"
    fpath = os.path.join(OUT_DIR, fname)
    with open(fpath, "w", encoding="utf-8") as f:
        f.write(render_back_svg(cid, title, category, fallback, accent))
    cards_html.append(f'<div class="card"><h3>{cid} 背面</h3><img src="{fname}" alt="{fname}"/></div>')

index_html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>附录 C：图形化引导卡背面（全 13 张）</title>
<style>
  body {{ font-family: {FONT_STACK}; background: #eee; margin: 24px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 24px; }}
  .card {{ background: #fff; padding: 12px; border-radius: 12px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }}
  .card h3 {{ margin: 0 0 8px 0; font-size: 15px; color: #222; }}
  .card img {{ width: 100%; height: auto; display: block; border: 1px solid #ddd; }}
  @media print {{
    body {{ background: #fff; margin: 0; }}
    .grid {{ display: block; }}
    .card {{ page-break-after: always; box-shadow: none; padding: 0; border-radius: 0; }}
    .card h3 {{ display: none; }}
    .card img {{ border: none; width: 148mm; height: 210mm; }}
  }}
</style>
</head>
<body>
  <h1>附录 C：图形化引导卡背面（C-01 至 C-13）</h1>
  <p>按 Ctrl+P 选择 A5 纸张即可逐页导出为矢量 PDF，或与正面 PDF 合并用于双面打印。</p>
  <div class="grid">
    {"".join(cards_html)}
  </div>
</body>
</html>
'''

with open(os.path.join(OUT_DIR, "index_backs.html"), "w", encoding="utf-8") as f:
    f.write(index_html)

print(f"已生成 13 张背面 SVG 与预览页至 ./{OUT_DIR}/")
