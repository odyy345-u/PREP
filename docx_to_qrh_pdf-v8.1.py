#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "lxml>=5.0.0",
#     "weasyprint>=62.0",
# ]
# ///
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。
"""
docx_to_qrh_pdf-v8.1.py
《多意识体危机状态安全协议》Word (.docx) -> 瑞士国际主义 × 航空 QRH 出版级 PDF 转换器 (全控件增强版)。

直接通过 uv 零配置运行:
  # 同时生成纯白活页打印版 + 暖米黄电子屏读版
  uv run docx_to_qrh_pdf-v8.1.py 多意识体危机状态安全协议_待测量_排版完成.docx --mode both --date 2026.12.24
  uv run docx_to_qrh_pdf-v8.1.py 多意识体危机状态安全协议_精简版_待测量_排版完成.docx --mode both --date 2026.12.24

v7 全控件升级清单:
  [核心 6 类控件]
  1. 高危红线警戒框 (.warning-frame / .alert-callout): 45° 矢量斜线警戒带，自动覆盖 01.007、
     04.003、05.004、05.001 铁律及全书所有“急症红线 / 必须立即拨打 120 / 绝对禁止”条目
  2. 维护/使用提示条 (.meta-strip): 自动识别括号说明/维护/脱敏提示，渲染为带等宽徽标 (MAINT/USAGE/NOTE) 的虚线通栏
  3. 表格分级徽章 (.lvl-badge): 自动高亮表格中的 一级/二级/三级/公共救援/完全知情/不知情
  4. 增强型话术框 (.speech-box): 支持单段及跨行多段引号自动合并（如 06.004 失语三行提示）
  5. 跨节跳转微标 (.xref-link): 升级为 0.6pt 细线框等宽徽标，电子版点击直达
  6. 瑞士非对称双栏键值块 (.kv-row): 在【详细（标准）版】中自动将“短键：长说明”排为左 30mm 键 + 右自适应正文

  [自由发挥的 5 类 QRH 专属增强控件]
  7. 紧急号码反白徽标 (.sos-num): 正文中的 120 / 110 / 119 自动反白高亮，视线模糊也能 0.5 秒锁定
  8. 流程步进链 (.flow-chain): 自动将多步 “A → B → C” 动作链渲染为几何步进胶囊
  9. 逐步解释版情景分支条 (.case-banner): 自动高亮 “情况 A/B/C” 与 “一、/二、” 情景切换，并保留纯净导引轨
  10. 物理可勾选复选框 (.chk-box): 在【简易版】及核验清单中自动渲染 2.6mm 实线空心方框，支持纸质本手写打勾
  11. 附录 C 工业图卡规格框 (.card-outline) + 屏读版页眉一键回索引 (点击页眉左上书名直达 00.002)
"""

import argparse
import html
import os
import re
import time
import zipfile
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from lxml import etree
import pydyf
import weasyprint

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = f"{{{W_NS}}}"
NS = {"w": W_NS}

CHAPTER_EN_MAP = {
    0: "FRONT MATTER // PREFACE, LEGAL & QUICK INDEX",
    1: "ORIENTATION & IMMEDIATE SAFETY CONFIRMATION",
    2: "SYSTEM PROFILE & INTERNAL COMMUNICATION",
    3: "PLURAL-SPECIFIC ACUTE SCENARIO PROTOCOLS",
    4: "CONCURRENT ACUTE SYMPTOM RESPONSE",
    5: "MEDICATION SAFETY & MEDICAL EMERGENCIES",
    6: "DAILY LIFE, SOCIAL MASKING & BOUNDARIES",
    7: "AFTERCARE, HANDOVER & MANUAL MAINTENANCE",
    8: "EMERGENCY STEP-BY-STEP SUMMARY // BRAIN-FOG DIRECT",
    9: "APPENDIX // PORTABLE CARDS & EXTERNAL SUPPORT",
    10: "POSTSCRIPT // REVISION & CONTINUOUS CARE",
}

CROSS_REF_FIXES = []

# 无缝等距 45° 矢量 SVG 斜线图案（8x8 严格整数周期，绝不缺线）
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


def load_numbering_map(z: zipfile.ZipFile) -> dict:
    if "word/numbering.xml" not in z.namelist():
        return {}
    num_root = etree.fromstring(z.read("word/numbering.xml"))
    abs_map = {}
    for ab in num_root.findall("./w:abstractNum", NS):
        aid = ab.get(W + "abstractNumId")
        lvls = {}
        for lvl in ab.findall("./w:lvl", NS):
            ilvl = lvl.get(W + "ilvl")
            nf = lvl.find("./w:numFmt", NS)
            lvls[ilvl] = nf.get(W + "val") if nf is not None else "bullet"
        abs_map[aid] = lvls
    num_map = {}
    for num in num_root.findall("./w:num", NS):
        nid = num.get(W + "numId")
        abref = num.find("./w:abstractNumId", NS)
        if abref is not None:
            num_map[nid] = abs_map.get(abref.get(W + "val"), {})
    return num_map


def clean_plain_text(text: str) -> str:
    if not text:
        return ""
    text = text.replace("❌", "×")
    text = text.replace("`", "")
    text = text.replace("［", "[").replace("］", "]")
    text = text.replace("->", "→")
    text = re.sub(r"[\uf000-\uf8ff]", "", text)
    for bad, good in CROSS_REF_FIXES:
        if bad in text:
            text = text.replace(bad, good)
    return text


def format_inline_html(raw_html: str, valid_anchors: set, highlight_sos: bool = True) -> str:
    # 0. 先把跨行空括号（如 [   <br>   ]）合并为单行空括号，避免跨行撕裂
    raw_html = re.sub(
        r"\[((?:[\s\u00a0\u3000]|<br\s*/?>)+)\]",
        lambda m: "[" + (" " * max(8, len(re.sub(r"<br\s*/?>", "        ", m.group(1))))) + "]",
        raw_html,
    )

    parts = re.split(r"(<[^>]+>)", raw_html)
    out = []
    in_ruby_or_rt = 0
    span_stack = []
    in_link = 0
    for part in parts:
        if part.startswith("<"):
            low = part.lower()
            if low.startswith("<ruby") or low.startswith("<rt"):
                in_ruby_or_rt += 1
            elif low.startswith("</ruby") or low.startswith("</rt"):
                in_ruby_or_rt = max(0, in_ruby_or_rt - 1)
            elif low.startswith("<span"):
                if 'class="qrh-ruby"' in low or 'class="qrh-rt"' in low:
                    span_stack.append("ruby")
                else:
                    span_stack.append("other")
            elif low.startswith("</span>"):
                if span_stack:
                    span_stack.pop()
            elif low.startswith("<a "):
                in_link += 1
            elif low.startswith("</a>"):
                in_link = max(0, in_link - 1)
            out.append(part)
            continue

        if in_ruby_or_rt > 0 or ("ruby" in span_stack) or in_link > 0:
            out.append(part)
            continue

        # 1. 填空框处理（纯空白 + 混合文字多空格 + 短占位词）
        def repl_blank(m):
            inner = m.group(1)
            if not re.sub(r"[\s\u00a0\u3000]", "", inner):
                w_mm = max(20, min(96, (int(len(inner) * 1.15) + 6) * 2))
                return f'<span class="blank-box">[<span class="blank-gap" style="min-width:{w_mm}mm;">&nbsp;</span>]</span>'
            if re.search(r"[\s\u00a0\u3000]{2,}", inner):
                def _gap(gm):
                    n = len(gm.group(0))
                    w_mm = max(14, min(84, (int(n * 1.1) + 4) * 2))
                    return f'<span class="blank-gap" style="min-width:{w_mm}mm;">&nbsp;</span>'
                rendered_inner = re.sub(r"[\s\u00a0\u3000]{2,}", _gap, inner)
                return f'<span class="blank-box">[{rendered_inner}]</span>'
            if len(inner) <= 22:
                return f'<span class="bracket-keep">[{inner.replace(" ", "&nbsp;")}]</span>'
            return m.group(0)

        part = re.sub(r"\[([\s\u00a0\u3000]{81,400})\]", lambda m: "[" + (" " * 36) + "]", part)
        part = re.sub(r"\[([^\[\]\n]{0,80})\]", repl_blank, part)
        # 同步支持纯空白圆括号填空位（如 02.002 简易版 `（            ）`）
        part = re.sub(
            r"（([\s\u00a0\u3000]{2,40})）",
            lambda m: f'<span class="blank-box">（<span class="blank-gap" style="min-width:{max(16, min(48, len(m.group(1)) * 2))}mm;">&nbsp;</span>）</span>',
            part,
        )

        # 2. 跨节编号 -> 0.6pt 细线框微标 + 点击跳转
        def repl_xref(m):
            code = m.group(0)
            anchor = "sec-" + code.replace(".", "-")
            if anchor in valid_anchors:
                return f'<a class="xref-link" href="#{anchor}">{code}</a>'
            return code

        # 避免破坏刚生成的 span 标签属性
        sub_parts = re.split(r"(<[^>]+>)", part)
        rebuilt = []
        for sp in sub_parts:
            if sp.startswith("<"):
                rebuilt.append(sp)
                continue
            # 2.5 裸露外部 URL 与邮箱自动转为可点击链接
            def _repl_bare_url(um):
                raw_u = um.group(0)
                trail = ""
                while raw_u and raw_u[-1] in ".,;:!?)】）。，；：":
                    trail = raw_u[-1] + trail
                    raw_u = raw_u[:-1]
                if not raw_u:
                    return um.group(0)
                return f'<a class="ext-link" href="{raw_u}">{raw_u}</a>{trail}'

            sp = re.sub(r"https?://[^\s<>\"'）)】]+", _repl_bare_url, sp)
            if "@" in sp and "mailto:" not in sp:
                sp_u_nodes = re.split(r"(<[^>]+>)", sp)
                sp_u_out = []
                in_ua = 0
                for un in sp_u_nodes:
                    if un.startswith("<"):
                        if un.lower().startswith("<a "):
                            in_ua += 1
                        elif un.lower().startswith("</a>"):
                            in_ua = max(0, in_ua - 1)
                        sp_u_out.append(un)
                    elif in_ua > 0:
                        sp_u_out.append(un)
                    else:
                        un = re.sub(
                            r"([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})",
                            r'<a class="ext-link" href="mailto:\1">\1</a>',
                            un,
                        )
                        sp_u_out.append(un)
                sp = "".join(sp_u_out)

            # 仅在非 <a> 文本节点中执行跨节编号与紧急号码高亮
            sp_nodes = re.split(r"(<[^>]+>)", sp)
            sp_out = []
            in_a = 0
            for sn in sp_nodes:
                if sn.startswith("<"):
                    if sn.lower().startswith("<a "):
                        in_a += 1
                    elif sn.lower().startswith("</a>"):
                        in_a = max(0, in_a - 1)
                    sp_out.append(sn)
                elif in_a > 0:
                    sp_out.append(sn)
                else:
                    sn = re.sub(r"(?<!\d)((?:0[0-9]|10)\.0[0-9]{2}(?:\.0[0-9]{2})?)(?!\d)", repl_xref, sn)
                    if highlight_sos and "http" not in sn:
                        sn_sub = re.split(r"(<[^>]+>)", sn)
                        sn_rebuilt = []
                        in_a2 = 0
                        for s2 in sn_sub:
                            if s2.startswith("<"):
                                if s2.lower().startswith("<a "):
                                    in_a2 += 1
                                elif s2.lower().startswith("</a>"):
                                    in_a2 = max(0, in_a2 - 1)
                                sn_rebuilt.append(s2)
                            elif in_a2 > 0:
                                sn_rebuilt.append(s2)
                            else:
                                s2 = re.sub(
                                    r"(?<![0-9A-Za-z.\-])(120|110|119)(?![0-9A-Za-z.\-])",
                                    r'<span class="sos-num">\1</span>',
                                    s2,
                                )
                                sn_rebuilt.append(s2)
                        sn = "".join(sn_rebuilt)
                    sp_out.append(sn)
            rebuilt.append("".join(sp_out))

        out.append("".join(rebuilt))

    return "".join(out)


R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_ID_ATTR = f"{{{R_NS}}}id"


def load_external_rels_map(z: zipfile.ZipFile) -> dict:
    rel_path = "word/_rels/document.xml.rels"
    if rel_path not in z.namelist():
        return {}
    rel_root = etree.fromstring(z.read(rel_path))
    out = {}
    for rel in rel_root:
        if rel.get("TargetMode") == "External" and rel.get("Id") and rel.get("Target"):
            out[rel.get("Id")] = rel.get("Target")
    return out


def extract_paragraph_content(p, ext_rels: Optional[dict] = None) -> Tuple[str, str, bool]:
    tokens = []
    plain_parts = []

    in_field = False
    field_phase = None
    field_instr_buf = []
    first_nonempty_is_sup = None

    def flush_eq(instr_str: str):
        m = re.search(r"\\s\s*\\up\s*\d+\s*\(([^)]+)\)\s*,\s*([^)]+)\)", instr_str)
        if m:
            rt_txt = clean_plain_text(m.group(1).strip())
            base_txt = clean_plain_text(m.group(2).strip())
            tokens.append(
                f'<span class="qrh-ruby"><span class="qrh-rt">{html.escape(rt_txt)}</span>'
                f'<span class="qrh-rb">{html.escape(base_txt)}</span></span>'
            )
            plain_parts.append(base_txt)
            return True
        return False

    for child in p:
        hl_href = None
        if child.tag == W + "r":
            runs = [child]
        elif child.tag == W + "hyperlink":
            runs = child.findall("./w:r", NS)
            if ext_rels:
                rid = child.get(REL_ID_ATTR)
                if rid and rid in ext_rels:
                    hl_href = ext_rels[rid]
        else:
            continue

        tok_start_idx = len(tokens)
        for r in runs:
            fld = r.find("./w:fldChar", NS)
            if fld is not None:
                ftype = fld.get(W + "fldCharType")
                if ftype == "begin":
                    in_field = True
                    field_phase = "instr"
                    field_instr_buf = []
                elif ftype == "separate":
                    field_phase = "result"
                elif ftype == "end":
                    instr_joined = "".join(field_instr_buf)
                    if "EQ" in instr_joined.upper():
                        flush_eq(instr_joined)
                    in_field = False
                    field_phase = None
                    field_instr_buf = []
                continue

            if in_field and field_phase == "instr":
                for it in r.findall("./w:instrText", NS):
                    if it.text:
                        field_instr_buf.append(it.text)
                continue

            if in_field and field_phase == "result":
                if "EQ" in "".join(field_instr_buf).upper():
                    continue

            r_texts = []
            for sub in r:
                if sub.tag == W + "t" and sub.text:
                    r_texts.append(sub.text)
                elif sub.tag == W + "tab":
                    r_texts.append(" ")
                elif sub.tag == W + "br":
                    r_texts.append("\n")

            if not r_texts:
                continue

            raw_txt = clean_plain_text("".join(r_texts))
            if not raw_txt:
                continue

            rPr = r.find("./w:rPr", NS)
            is_bold = False
            is_sup = False
            if rPr is not None:
                b_el = rPr.find("./w:b", NS)
                if b_el is not None and b_el.get(W + "val", "1") not in ("0", "false"):
                    is_bold = True
                va_el = rPr.find("./w:vertAlign", NS)
                if va_el is not None and va_el.get(W + "val") == "superscript":
                    is_sup = True

            if first_nonempty_is_sup is None and raw_txt.strip():
                first_nonempty_is_sup = is_sup and bool(re.match(r"^\d+$", raw_txt.strip()))

            plain_parts.append(raw_txt)
            esc = html.escape(raw_txt).replace("\n", "<br>")
            if is_sup:
                tokens.append(f"<sup>{esc}</sup>")
            elif is_bold:
                tokens.append(f"<strong>{esc}</strong>")
            else:
                tokens.append(esc)

        if hl_href and len(tokens) > tok_start_idx:
            inner_hl = "".join(tokens[tok_start_idx:])
            tokens[tok_start_idx:] = [f'<a class="ext-link" href="{html.escape(hl_href)}">{inner_hl}</a>']

    merged = "".join(tokens).strip()
    merged = merged.replace("</strong><strong>", "").replace("</sup><sup>", "")
    return merged, "".join(plain_parts).strip(), bool(first_nonempty_is_sup)


@dataclass
class DocBlock:
    kind: str
    html: str = ""
    plain: str = ""
    num_id: Optional[str] = None
    ilvl: int = 0
    num_fmt: Optional[str] = None
    starts_sup: bool = False
    align: Optional[str] = None
    rows: List[List[Tuple[str, str]]] = field(default_factory=list)
    ch_idx: int = 0
    code: str = ""
    anchor: str = ""


def parse_docx(docx_path: str, strip_step_suffix: bool = False):
    with zipfile.ZipFile(docx_path, "r") as z:
        num_map = load_numbering_map(z)
        ext_rels = load_external_rels_map(z)
        doc = etree.fromstring(z.read("word/document.xml"))

    body = doc.find("./w:body", NS)
    blocks: List[DocBlock] = []
    cover_meta = {"edition": "完整版本", "rev": "REV 01", "date": "2026.12.24"}

    in_cover = True
    ch_counter = -1
    h2_counter = -1
    h3_counter = -1
    h4_counter = 0

    for child in body:
        if child.tag == W + "sdt":
            continue

        if child.tag == W + "p":
            ps = child.find("./w:pPr/w:pStyle", NS)
            sid = ps.get(W + "val") if ps is not None else None
            frag, plain, starts_sup = extract_paragraph_content(child, ext_rels)

            if in_cover:
                if sid == "2":
                    in_cover = False
                else:
                    if "精简版本" in plain:
                        cover_meta["edition"] = "精简版本"
                    elif "脱敏版本" in plain:
                        cover_meta["edition"] = "脱敏版本"
                    elif "完整版本" in plain:
                        cover_meta["edition"] = "完整版本"
                    m_rev = re.search(r"REV\s*\d+", plain)
                    if m_rev:
                        cover_meta["rev"] = m_rev.group(0)
                    m_date = re.search(r"20\d{2}[/.]\d{1,2}[/.]\d{1,2}", plain)
                    if m_date:
                        cover_meta["date"] = m_date.group(0).replace("/", ".")
                    continue

            if not plain or ("有意留空" in plain and len(plain) <= 12):
                continue

            if sid == "2":
                ch_counter += 1
                h2_counter = -1
                h3_counter = -1
                h4_counter = 0
                code = f"{ch_counter:02d}"
                blocks.append(DocBlock(
                    kind="h1", html=frag, plain=plain,
                    ch_idx=ch_counter, code=code, anchor=f"ch-{code}"
                ))
            elif sid == "4":
                h2_counter += 1
                h3_counter = -1
                h4_counter = 0
                code = f"{ch_counter:02d}.{h2_counter:03d}"
                clean_title = plain
                clean_frag = frag
                if strip_step_suffix and "【逐步解释版】" in clean_title and "汇总" not in clean_title:
                    clean_title = re.sub(r"\s*【逐步解释版】\s*", "", clean_title).strip()
                    clean_frag = re.sub(r"\s*【逐步解释版】\s*", "", clean_frag).strip()
                blocks.append(DocBlock(
                    kind="h2", html=clean_frag, plain=clean_title,
                    ch_idx=ch_counter, code=code, anchor="sec-" + code.replace(".", "-")
                ))
            elif sid == "5":
                h3_counter += 1
                h4_counter = 0
                code = f"{ch_counter:02d}.{h2_counter:03d}.{h3_counter:03d}"
                blocks.append(DocBlock(
                    kind="h3", html=frag, plain=plain,
                    ch_idx=ch_counter, code=code, anchor="sec-" + code.replace(".", "-")
                ))
            elif sid == "6":
                h4_counter += 1
                code = f"{ch_counter:02d}.{h2_counter:03d}.{h3_counter:03d}.{h4_counter:03d}"
                blocks.append(DocBlock(
                    kind="h4", html=frag, plain=plain,
                    ch_idx=ch_counter, code=code, anchor="sec-" + code.replace(".", "-")
                ))
            else:
                if plain == "目录":
                    continue
                numPr = child.find("./w:pPr/w:numPr", NS)
                nid, ilvl, nfmt = None, 0, None
                if numPr is not None:
                    nid_el = numPr.find("./w:numId", NS)
                    ilvl_el = numPr.find("./w:ilvl", NS)
                    if nid_el is not None:
                        nid = nid_el.get(W + "val")
                    if ilvl_el is not None:
                        ilvl = int(ilvl_el.get(W + "val", "0"))
                    if nid and nid != "0":
                        nfmt = num_map.get(nid, {}).get(str(ilvl), "bullet")
                jc_el = child.find("./w:pPr/w:jc", NS)
                jc_val = jc_el.get(W + "val") if jc_el is not None else None
                if jc_val not in ("right", "center"):
                    jc_val = None
                blocks.append(DocBlock(
                    kind="p", html=frag, plain=plain,
                    num_id=nid, ilvl=ilvl, num_fmt=nfmt,
                    starts_sup=starts_sup, align=jc_val, ch_idx=max(0, ch_counter)
                ))

        elif child.tag == W + "tbl":
            if in_cover:
                continue
            tbl_plain = "".join(t.text for t in child.findall(".//w:t", NS) if t.text).strip()
            if "有意留空" in tbl_plain and len(tbl_plain) <= 16:
                continue
            rows_data = []
            for tr in child.findall("./w:tr", NS):
                row_cells = []
                for tc in tr.findall("./w:tc", NS):
                    c_frags, c_plains = [], []
                    for tp in tc.findall("./w:p", NS):
                        f, pl, _ = extract_paragraph_content(tp, ext_rels)
                        if pl:
                            c_frags.append(f)
                            c_plains.append(pl)
                    row_cells.append(("<br>".join(c_frags), "\n".join(c_plains)))
                if any(cp.strip() for _, cp in row_cells) or len(rows_data) > 0:
                    rows_data.append(row_cells)
            if rows_data:
                blocks.append(DocBlock(kind="table", rows=rows_data, ch_idx=max(0, ch_counter)))

    # 兜底合并跨段断裂的空填空方括号（前段以 `[` 结尾、后段以 `]` 开头）
    merged_blocks: List[DocBlock] = []
    bi = 0
    while bi < len(blocks):
        cur_b = blocks[bi]
        if (
            cur_b.kind == "p"
            and cur_b.plain.count("[") > cur_b.plain.count("]")
            and cur_b.plain.rstrip().endswith("[")
            and bi + 1 < len(blocks)
            and blocks[bi + 1].kind == "p"
            and blocks[bi + 1].plain.lstrip().startswith("]")
        ):
            nxt_b = blocks[bi + 1]
            ridx = cur_b.html.rfind("[")
            if ridx != -1:
                cur_b.html = cur_b.html[:ridx + 1] + (" " * 24) + cur_b.html[ridx + 1:] + nxt_b.html.lstrip()
            else:
                cur_b.html = cur_b.html + (" " * 24) + nxt_b.html.lstrip()
            cur_b.plain = cur_b.plain.rstrip() + (" " * 24) + nxt_b.plain.lstrip()
            merged_blocks.append(cur_b)
            bi += 2
            continue
        merged_blocks.append(cur_b)
        bi += 1

    return cover_meta, merged_blocks


def build_thumb_index_css(is_screen: bool) -> str:
    rules = []
    for i in range(11):
        ch_code = f"{i:02d}"
        top_mm = 26 + i * 21
        if is_screen:
            rules.append(f"""
  @page ch{ch_code} {{
    @right-top {{
      content: "{ch_code}";
      font-family: var(--font-mono); font-size: 9pt; font-weight: 700;
      color: #ffffff; background-color: #000000;
      width: 9mm; height: 18mm; margin-top: {top_mm}mm;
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
      width: 10mm; height: 18mm; margin-top: {top_mm}mm;
      margin-left: auto; margin-right: 0; text-align: center; vertical-align: middle;
    }}
  }}
  @page ch{ch_code}:left {{
    @left-top {{
      content: "{ch_code}";
      font-family: var(--font-mono); font-size: 9pt; font-weight: 700;
      color: #ffffff; background-color: #000000;
      width: 10mm; height: 18mm; margin-top: {top_mm}mm;
      margin-left: 0; margin-right: auto; text-align: center; vertical-align: middle;
    }}
  }}
  @page ch{ch_code}:blank {{
    @top-center {{ content: none; }}
    @left-top {{ content: none; }}
    @right-top {{ content: none; }}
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
      content: "PREP // {rev} // SCREEN EDITION";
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
      content: "PREP // {rev} // PRINT EDITION";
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
      content: "PREP // {rev} // PRINT EDITION";
      font-family: var(--font-mono); font-size: 6.5pt; letter-spacing: 0.08em;
      color: #555555; border-top: 0.5pt solid #000000; padding-top: 2mm; vertical-align: top;
    }}
  }}
  @page :blank {{
    @top-center {{ content: none; }}
    @left-top {{ content: none; }}
    @right-top {{ content: none; }}
    background-image: url("{SVG_BLANK_PAGE_BANNER}");
    background-repeat: no-repeat;
    background-position: center center;
    background-size: 156mm auto;
  }}
  @page blank_pad {{
    margin-left: 18mm; margin-right: 26mm;
    @top-center {{ content: none; }}
    @left-top {{ content: none; }}
    @right-top {{ content: none; }}
    background-image: url("{SVG_BLANK_PAGE_BANNER}");
    background-repeat: no-repeat;
    background-position: center center;
    background-size: 156mm auto;
  }}
  .blank-pad-page {{ page: blank_pad; break-before: page; height: 1mm; }}"""

    ch_classes = "\n".join(f"  .ch-{i:02d} {{ page: ch{i:02d}; }}" for i in range(11))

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
  .cover-title {{ font-family: var(--font-head); font-size: 38pt; font-weight: 700; line-height: 1.12; margin-bottom: 6mm; }}
  .cover-rule {{
    height: 4.5mm; background-image: url("{SVG_HATCH_BOLD}"); background-repeat: repeat;
    background-size: 3.5mm 3.5mm; border-top: 1.5pt solid #000000; border-bottom: 1.5pt solid #000000; margin: 6mm 0 8mm 0;
  }}
  .cover-desc {{ font-family: var(--font-kai); font-size: 13pt; line-height: 1.6; color: #111111; max-width: 140mm; }}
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
  .cover-release-bar {{
    border-top: 0.5pt solid #999999; border-bottom: 1.5pt solid #000000;
    margin-top: -1.5pt; background: var(--page-bg); position: relative;
    padding: 3.5mm 0 3.8mm 0;
  }}
  .cover-release-url {{
    font-family: var(--font-mono); font-size: 10.5pt; font-weight: 700;
    letter-spacing: 0.02em; text-decoration: underline; text-underline-offset: 2pt;
  }}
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

  /* ==================== 四级差异化标题体系（含 PDF 侧边栏大纲书签树） ==================== */
  .h1-hero {{
    bookmark-level: 1; bookmark-label: attr(data-bm); bookmark-state: open;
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
    bookmark-level: 2; bookmark-label: attr(data-bm);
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
    break-inside: avoid; page-break-inside: avoid;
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
    line-height: 1.66;
    margin-bottom: 3.5mm;
  }}
  .step-rail p {{ margin-bottom: 0.5em; orphans: 2; widows: 2; }}
  .step-rail .step-li {{ padding-left: 6mm; text-indent: -6mm; margin-bottom: 0.5em; orphans: 2; widows: 2; }}
  .step-rail .step-li-num {{ margin-top: 0.85em; }}
  .step-rail .step-li-num:first-child {{ margin-top: 0; }}
  .summary-section {{ line-height: 1.68; }}
  .summary-section .body-para, .summary-section .body-li {{ margin-bottom: 0.48em; }}

  /* ==================== 正文、列表、双栏键值、复选框 ==================== */
  p, .body-para, .body-li, .step-li {{ orphans: 2; widows: 2; }}
  .body-para {{ margin-bottom: 2.2mm; color: #111111; }}
  .lead-in {{ break-after: avoid; page-break-after: avoid; }}
  .kv-group {{ break-inside: avoid; page-break-inside: avoid; margin-bottom: 2.5mm; }}
  .align-right {{ text-align: right; break-inside: avoid; }}
  .body-para.align-right {{ break-after: avoid; page-break-after: avoid; }}
  .card-outline-hdr rt {{ color: #dddddd; font-weight: 400; }}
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

  /* 物理可勾选复选框 */
  .chk-box {{
    display: inline-block; width: 2.7mm; height: 2.7mm;
    border: 0.8pt solid #000000; vertical-align: -0.3mm;
    margin-right: 2.5mm; text-indent: 0;
  }}
  .chk-li {{ padding-left: 5.5mm; text-indent: -5.5mm; margin-bottom: 1.6mm; }}

  /* 瑞士非对称双栏键值块（详细标准版专用） */
  .kv-row {{
    display: table; width: 100%; margin-bottom: {"2mm" if is_screen else "2.8mm"}; padding-bottom: {"1.6mm" if is_screen else "2.2mm"};
    border-bottom: 0.35pt dotted #aaaaaa; break-inside: avoid; page-break-inside: avoid;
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

  /* 维护 / 使用说明提示条 */
  .meta-strip {{
    display: table; width: 100%; border-top: 0.6pt dashed #555555; border-bottom: 0.6pt dashed #555555;
    padding: 1.8mm 0; margin: 2mm 0 3mm 0; break-inside: avoid;
  }}
  .meta-strip-tag {{
    display: table-cell; width: 16mm; vertical-align: top; padding-right: 2.5mm;
  }}
  .meta-pill {{
    display: inline-block; font-family: var(--font-mono); font-size: 6.5pt; font-weight: 700;
    letter-spacing: 0.06em; border: 0.75pt solid #000000; padding: 0.3mm 1.5mm;
    white-space: nowrap;
  }}
  .meta-strip-body {{
    display: table-cell; font-family: var(--font-body); font-size: 8.4pt;
    line-height: 1.5; color: #333333; vertical-align: top;
  }}

  /* 流程步进链（A → B → C） */
  .flow-chain {{
    margin: 2mm 0 2.5mm 0; line-height: 1.9; break-inside: avoid;
  }}
  .flow-step {{
    display: inline-block; text-indent: 0; border: 0.75pt solid #000000;
    padding: 0.4mm 2mm; font-family: var(--font-body); font-size: 8.8pt; font-weight: 700;
    line-height: 1.3; vertical-align: baseline;
  }}
  .flow-arrow {{
    display: inline-block; text-indent: 0; font-family: var(--font-mono);
    font-size: 9pt; font-weight: 700; margin: 0 1.4mm;
  }}

  /* 逐步解释版情景分支标题条（情况 A / B / C） */
  .case-banner {{
    margin: 3.5mm 0 2mm 0; padding-bottom: 1.2mm; border-bottom: 0.75pt solid #000000;
    break-inside: avoid; break-after: avoid;
  }}
  .case-pill {{
    display: inline-block; background: #000000; color: #ffffff;
    font-family: var(--font-mono); font-size: 7.5pt; font-weight: 700;
    padding: 0.4mm 2mm; margin-right: 2mm; letter-spacing: 0.06em; vertical-align: 0.5pt;
  }}
  .case-title {{
    font-family: var(--font-head); font-size: 11pt; font-weight: 700; color: #000000;
  }}

  .hint-note {{
    font-family: var(--font-body); font-size: 8pt; color: #555555; line-height: 1.45;
    border-left: 1pt solid #999999; padding-left: 2.5mm; margin: -0.8mm 0 2mm 2mm;
    break-before: avoid; page-break-before: avoid; break-inside: avoid;
  }}

  /* 可照念话术引号块 */
  .speech-box {{
    border: 0.85pt solid #000000; border-left: 3.2pt solid #000000;
    padding: 2mm 3.2mm; margin: 2mm 0 2.8mm 0; break-inside: avoid;
  }}
  .speech-tag {{ font-family: var(--font-mono); font-size: 6.5pt; font-weight: 700; letter-spacing: 0.08em; color: #444444; margin-bottom: 0.8mm; }}
  .speech-text {{ font-family: var(--font-kai); font-size: 11.5pt; font-weight: 700; line-height: 1.55; color: #000000; }}

  /* 行内元素：双行注音（WeasyPrint inline-block 基线对齐模型）、填空底线、跨节微标、紧急号码反白 */
  .qrh-ruby {{
    display: inline-block;
    vertical-align: baseline;
    text-align: center;
    text-indent: 0;
    line-height: 1;
    margin: 0 0.3mm;
  }}
  .qrh-rt {{
    display: block;
    font-family: var(--font-body);
    font-size: 0.68em;
    font-weight: 500;
    line-height: 1.15;
    color: #222222;
    white-space: nowrap;
    letter-spacing: 0;
    margin-bottom: 0.12mm;
  }}
  .qrh-rb {{
    display: block;
    line-height: 1.18;
    border-bottom: 0.65pt solid currentColor;
    padding-bottom: 0.12mm;
  }}
  .h2-title-cell .qrh-rt {{ font-size: 0.58em; }}
  table.swiss-table .qrh-rt {{ font-size: 6.8pt; }}
  .card-outline-body .qrh-rt {{ font-size: 6.8pt; }}
  .card-outline-hdr .qrh-rt {{ font-size: 6.8pt; color: #eeeeee; font-weight: 500; }}
  .ext-link {{
    text-decoration: underline;
    text-underline-offset: 1.4pt;
    font-family: var(--font-mono);
    font-size: 0.92em;
  }}
  .pocket-card-line {{ margin-bottom: 1.2mm; line-height: 1.54; font-size: 9.2pt; }}
  .pocket-card-line:last-child {{ margin-bottom: 0; }}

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

  /* ==================== 高危红线警戒框（块级 & 单条） ==================== */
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

  .alert-callout {{
    border: 1pt solid #000000; margin: 2.5mm 0 3.2mm 0; break-inside: avoid;
  }}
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

  .card-outline {{
    border: 0.85pt solid #000000; margin: 2.5mm 0 3.5mm 0; break-inside: avoid;
  }}
  .card-outline-hdr {{
    background: #000000; color: #ffffff; padding: 1.4mm 3mm;
    display: table; width: 100%;
  }}
  .card-outline-id {{ display: table-cell; width: 14mm; font-family: var(--font-mono); font-size: 8.5pt; font-weight: 700; }}
  .card-outline-title {{ display: table-cell; font-family: var(--font-head); font-size: 9.5pt; font-weight: 700; }}
  .card-outline-body {{ padding: 2.2mm 3mm; font-size: 9pt; line-height: 1.52; }}

  /* ==================== 瑞士极简网格表 & 分级徽章 ==================== */
  table.swiss-table .bracket-keep {{ white-space: normal; }}
  table.swiss-table .blank-box {{ white-space: normal; }}
  table.swiss-table .blank-gap {{ min-width: 20mm !important; }}
  table.swiss-table {{
    word-break: break-word; overflow-wrap: anywhere;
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
  .toc-pnum {{
    float: right;
    font-family: var(--font-mono); font-size: 8.2pt; font-weight: 700;
    margin-left: 3mm;
  }}
"""


def _to_roman_num(n: int, upper: bool = True) -> str:
    vals = [
        (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
        (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
        (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
    ]
    n = max(1, n)
    out = []
    for v, sym in vals:
        while n >= v:
            out.append(sym)
            n -= v
    res = "".join(out)
    return res if upper else res.lower()


def _to_alpha_num(n: int, upper: bool = False) -> str:
    n = max(1, n)
    idx = (n - 1) % 26
    rep = (n - 1) // 26 + 1
    ch = chr((ord("A") if upper else ord("a")) + idx)
    return ch * rep


def build_toc_html(blocks: List[DocBlock], anchor_labels: Optional[Dict[str, str]] = None) -> str:
    lines = ['<div class="toc-list">']
    for b in blocks:
        p_lbl = html.escape(anchor_labels.get(b.anchor, "1")) if anchor_labels else "000"
        if b.kind == "h1":
            lines.append(
                f'<div class="toc-item toc-h1"><a href="#{b.anchor}">'
                f'<span class="toc-pnum">{p_lbl}</span>'
                f'<span class="toc-code">{b.code}.</span>{html.escape(b.plain)}</a></div>'
            )
        elif b.kind == "h2":
            lines.append(
                f'<div class="toc-item toc-h2"><a href="#{b.anchor}">'
                f'<span class="toc-pnum">{p_lbl}</span>'
                f'<span class="toc-code">{b.code}</span>{html.escape(b.plain)}</a></div>'
            )
    lines.append("</div>")
    return "\n".join(lines)


def style_table_badge(cell_html: str, plain: str) -> str:
    """将表格中的分级与知情状态关键词升级为瑞士徽章。"""
    t = plain.strip()
    if t == "一级":
        return '<span class="lvl-badge lvl-badge-solid">LVL 1 · 一级</span>'
    if t == "二级":
        return '<span class="lvl-badge">LVL 2 · 二级</span>'
    if t == "三级":
        return '<span class="lvl-badge">LVL 3 · 三级</span>'
    if t == "公共救援":
        return '<span class="lvl-badge lvl-badge-solid">SOS · 公共救援</span>'
    if t in ("完全知情", "一级（完全知情）", "第一梯队"):
        return f'<span class="lvl-badge lvl-badge-solid">{html.escape(t)}</span>'
    if t in ("第二梯队", "第三梯队", "二级（部分知情）"):
        return f'<span class="lvl-badge">{html.escape(t)}</span>'
    if t in ("不知情", "三级（不知情）"):
        return f'<span class="lvl-badge">{html.escape(t)}</span>'
    if t == "知情":
        return '<span class="lvl-badge lvl-badge-solid">知情</span>'
    return cell_html


def render_table_html(rows: List[List[Tuple[str, str]]], valid_anchors: set) -> str:
    if not rows:
        return ""
    out = ['<table class="swiss-table">']
    nowrap_cols = set()
    if len(rows) >= 2:
        out.append("<thead><tr>")
        for c_idx, (frag, plain) in enumerate(rows[0]):
            is_short = len(plain.strip()) <= 4
            if is_short:
                nowrap_cols.add(c_idx)
            cls = ' class="col-nowrap"' if is_short else ""
            out.append(f"<th{cls}>{format_inline_html(frag, valid_anchors, highlight_sos=False)}</th>")
        out.append("</tr></thead><tbody>")
        body_rows = rows[1:]
    else:
        out.append("<tbody>")
        body_rows = rows

    for row in body_rows:
        out.append("<tr>")
        for c_idx, (frag, plain) in enumerate(row):
            if frag:
                cell_html = format_inline_html(frag, valid_anchors)
                cell_html = style_table_badge(cell_html, plain)
            else:
                cell_html = "&nbsp;"
            cls = ' class="col-nowrap"' if (c_idx in nowrap_cols and len(plain.strip()) <= 6) else ""
            out.append(f"<td{cls}>{cell_html}</td>")
        out.append("</tr>")
    out.append("</tbody></table>")
    return "".join(out)


def classify_meta_strip(plain: str) -> Optional[str]:
    """识别括号包裹的维护/使用/说明提示条，返回英文标签。"""
    is_paren = (plain.startswith("（") and plain.endswith("）")) or (plain.startswith("(") and plain.endswith(")"))
    is_sq = plain.startswith("[") and plain.endswith("]")
    if not (is_paren or is_sq):
        return None
    if len(plain) < 12 or plain == "（协议结束）":
        return None
    if any(k in plain[:12] for k in ("此节只面向", "维护者", "清醒状态")):
        return "MAINT"
    if any(k in plain[:10] for k in ("使用说明", "说明：", "精简版本", "排版成品")):
        return "USAGE"
    if any(k in plain[:8] for k in ("提示：", "注：", "提醒：", "图形化引导卡", "若您使用了")):
        return "NOTE"
    return None


def is_redline_callout(plain: str) -> Optional[str]:
    """识别单段高危红线铁律/急症警示，返回警戒标签。"""
    if len(plain) < 14 or len(plain) > 220:
        return None
    if any(k in plain[:12] for k in ("防重服铁律", "存疑处理铁律", "急症红线", "紧急提醒", "就医红线", "绝对禁止")):
        return "REDLINE // 绝对红线"
    if re.match(r"^(?:第[一二三四]阶（强制红线）|如果胸口剧痛|若出现胸口|必须立即拨打)", plain):
        return "SOS // 急症红线"
    return None


def try_render_flow_chain(plain: str, formatted: str) -> Optional[str]:
    """将含 2 个及以上 → 的简短流程链渲染为几何步进胶囊。"""
    if "→" not in plain or len(plain) > 95:
        return None
    # 避免切碎带冒号前缀的长说明或带链接的复杂句
    if plain.count("→") < 2 or "：" in plain or ":" in plain or "blank-box" in formatted:
        return None
    steps = [s.strip() for s in formatted.split("→") if s.strip()]
    if len(steps) < 3 or len(steps) > 7:
        return None
    chips = '<span class="flow-arrow">&rarr;</span>'.join(f'<span class="flow-step">{s}</span>' for s in steps)
    return f'<div class="flow-chain">{chips}</div>'


def try_render_kv_row(plain: str, formatted: str) -> Optional[str]:
    """在详细（标准）版中，将 '短键（<=13字）：说明或填空框' 排成瑞士双栏键值块。"""
    if re.match(r"^(\d+[\.\、]|[（(]\d+[）)]|情况|第[一二三四五])", plain):
        return None
    m = re.match(r"^([^：:\n]{2,13})：(.+)$", plain)
    if not m:
        return None
    key_txt = m.group(1).strip()
    val_txt = m.group(2).strip()
    if not key_txt or key_txt[0] in "[（(【":
        return None
    # 要求右侧要么是 >=12 字的说明，要么是带 `[...]` 的表单填空项
    is_bracket_val = val_txt.startswith("[") and ("[" in val_txt and "]" in val_txt)
    if len(val_txt) < 12 and not is_bracket_val:
        return None
    if key_txt in ("注", "注意", "说明", "提示", "警告", "例如", "比如"):
        return None
    if key_txt.startswith(("例如", "比如", "如果", "若", "注：", "说明", "提示", "警告", "对不知情", "对知情")):
        return None
    # 按第一个中文冒号切分 formatted HTML
    idx = formatted.find("：")
    if idx == -1 or idx > 90:
        return None
    k_html = formatted[:idx].strip()
    v_html = formatted[idx + 1:].strip()
    # 清理残余空 strong 标签
    if k_html.count("<strong>") > k_html.count("</strong>"):
        k_html += "</strong>"
        v_html = "<strong>" + v_html
    return f'<div class="kv-row"><div class="kv-key">{k_html}</div><div class="kv-val">{v_html}</div></div>'


def render_full_html(
    cover_meta: dict,
    blocks: List[DocBlock],
    mode: str,
    rev_override: Optional[str] = None,
    date_override: Optional[str] = None,
    disguise: bool = False,
    disguise_title: Optional[str] = None,
    anchor_labels: Optional[Dict[str, str]] = None,
    extra_page_css: str = "",
    pad_blank_end: bool = False,
) -> str:
    is_screen = (mode == "screen")
    rev = rev_override or cover_meta.get("rev", "REV 01")
    date_str = date_override or cover_meta.get("date", "2026.12.24")
    m_d = re.search(r"(\d{1,2})\.(\d{1,2})$", date_str)
    months = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    short_date = f"{months[int(m_d.group(1))-1]} {int(m_d.group(2)):02d}" if m_d else "DEC 24"

    edition = cover_meta.get("edition", "完整版本")
    is_streamlined = ("精简" in edition)
    is_desens = ("脱敏" in edition)
    rev_tag = rev.replace(" ", "")
    doc_id = f"PREP-{rev_tag}-LITE" if is_streamlined else (f"PREP-{rev_tag}-DESENS" if is_desens else f"PREP-{rev_tag}-FULL")
    edition_tag = "ELECTRONIC SCREEN EDITION // 暖米黄屏读版" if is_screen else "DUPLEX LOOSE-LEAF PRINT EDITION // 纯白活页印刷版"

    valid_anchors = {b.anchor for b in blocks if b.anchor}
    toc_html = build_toc_html(blocks, anchor_labels=anchor_labels)
    css = build_css(mode, rev) + ("\n" + extra_page_css if extra_page_css else "")

    cover_html = f"""
<div class="cover-page">
  <div>
    <div class="cover-topbar">
      <div class="cover-topbar-left">DOC.ID: {doc_id}</div>
      <div class="cover-topbar-right"><span class="cover-topbar-tag">{edition_tag}</span></div>
    </div>
    <div class="cover-hero">
      <div class="cover-kicker">{"STANDARD OPERATING REFERENCE // QRH" if disguise else "PLURAL RESPONSE &amp; EMERGENCY PROTOCOL // QRH"}</div>
      <div class="cover-title-sub">{"" if disguise else "多意识体系统"}</div>
      <div class="cover-title">{html.escape(disguise_title) if (disguise and disguise_title) else (f"PREP // {rev}" if disguise else "危机状态安全协议")}</div>
      <div class="cover-rule"></div>
      <div class="cover-desc">
        {"个人日常事务与应急速查手册。<br>按编号翻至对应页面，逐条核对即可。" if disguise else "在状态不佳、头晕、严重解离或迷茫时使用。<br>无需临场动脑判断，按编号翻至对应页面，逐条照做即可。"}
      </div>
    </div>
    <div class="cover-meta-grid">
      <div class="cover-meta-row">
        <div class="cover-meta-cell">
          <span class="meta-label">EDITION / 分册类型</span>
          <span class="meta-val-zh">{edition}</span>
        </div>
        <div class="cover-meta-cell">
          <span class="meta-label">REVISION / 协议版本</span>
          <span class="meta-val">{rev}</span>
        </div>
        <div class="cover-meta-cell">
          <span class="meta-label">ISSUED / 修订日期</span>
          <span class="meta-val">{date_str}</span>
        </div>
      </div>
      <div class="cover-meta-row">
        <div class="cover-meta-cell">
          <span class="meta-label">AUTHOR / 编者</span>
          <span class="meta-val">@odyy345</span>
        </div>
        <div class="cover-meta-cell">
          <span class="meta-label">LICENSE / 许可协议</span>
          <span class="meta-val">CC BY-NC-SA 4.0</span>
        </div>
        <div class="cover-meta-cell">
          <span class="meta-label">MEDIUM / 输出介质</span>
          <span class="meta-val-zh">{"电子屏读（暖米黄底）" if is_screen else "A4 双面活页（纯白底）"}</span>
        </div>
      </div>
    </div>{"" if disguise else '''
    <div class="cover-release-bar">
      <span class="meta-label">OFFICIAL RELEASE &amp; UPDATES / 协议官方发布与最新版本获取地址</span>
      <a href="https://openlist.odyy345.com/PREP/" class="cover-release-url">https://openlist.odyy345.com/PREP/</a>
    </div>'''}
  </div>
  <a href="#sec-00-007-002" class="cover-emergency">
    <div class="cover-emergency-left">紧急情况：请直接翻至第零章“按症状直达”索引</div>
    <div class="cover-emergency-right"><span class="cover-emergency-btn">GOTO 00.007.002 &rarr;</span></div>
  </a>
</div>
"""

    out_parts = [cover_html]
    current_ch = -1
    current_ch_title = ""
    current_h2_code = ""
    current_h3_mode = "normal"  # "normal" | "quick" | "standard" | "step"
    just_opened_h1 = False
    open_container = None  # None | "quick" | "step" | "warning" | "card" | "card_c"
    ord_counters = {}

    def close_open_container():
        nonlocal open_container
        if open_container in ("quick", "step", "card", "summary"):
            out_parts.append("</div>")
        elif open_container in ("warning", "card_c"):
            out_parts.append("</div></div>")
        open_container = None

    def emit_running_header(ch_idx: int, ch_title: str, sec_code: str):
        ch_code = f"{ch_idx:02d}"
        doc_label = (
            '<a href="#sec-00-007-002">多意识体危机状态安全协议 &uarr;</a>'
            if is_screen else "多意识体危机状态安全协议"
        )
        out_parts.append(
            f'<div class="running-header">'
            f'<div class="hdr-left">'
            f'<div class="hdr-doc">{doc_label}</div>'
            f'<div class="hdr-sec">{ch_code} // {html.escape(ch_title)}</div>'
            f'</div>'
            f'<div class="hdr-right">'
            f'<div class="hdr-meta">{short_date}<br>{rev}</div>'
            f'<div class="hdr-badge">{sec_code}</div>'
            f'</div></div>'
        )

    i = 0
    n_blocks = len(blocks)
    while i < n_blocks:
        b = blocks[i]
        i += 1

        if b.kind == "h1":
            close_open_container()
            if current_ch != -1:
                out_parts.append("</div>")
            current_ch = b.ch_idx
            current_ch_title = b.plain
            current_h2_code = ""
            current_h3_mode = "normal"
            ch_code = f"{current_ch:02d}"
            en_sub = CHAPTER_EN_MAP.get(current_ch, "PROTOCOL CHAPTER")
            out_parts.append(f'<div class="ch-{ch_code} ch-break">')
            emit_running_header(current_ch, current_ch_title, f"{ch_code}.000")
            out_parts.append(
                f'<div class="h1-hero" id="{b.anchor}" data-bm="{ch_code}. {html.escape(b.plain)}">'
                f'<div class="h1-num-cell"><div class="h1-num-box">{ch_code}</div></div>'
                f'<div class="h1-title-cell">'
                f'<div class="h1-en">CHAPTER {ch_code} // {en_sub}</div>'
                f'<div class="h1-zh">{b.html}</div>'
                f'</div></div>'
            )
            just_opened_h1 = True
            ord_counters.clear()

        elif b.kind == "h2":
            close_open_container()
            if not just_opened_h1:
                out_parts.append('<div class="mod-break"></div>')
            just_opened_h1 = False
            current_h2_code = b.code
            current_h3_mode = "normal"
            emit_running_header(current_ch, current_ch_title, b.code)
            out_parts.append(
                f'<div class="h2-section" id="{b.anchor}" data-bm="{b.code} {html.escape(b.plain)}">'
                f'<div class="h2-id-cell"><span class="h2-id-pill">{b.code}</span></div>'
                f'<div class="h2-title-cell">{b.html}</div>'
                f'</div>'
            )
            ord_counters.clear()

            is_summary_ch = ("极简汇总" in current_ch_title or ("汇总" in current_ch_title and "逐步解释版" in current_ch_title))
            if ("汇总" in b.plain and 1 <= current_ch <= 7) or (is_summary_ch and not b.code.endswith(".000")):
                out_parts.append('<div class="summary-section">')
                open_container = "summary"
            elif is_streamlined and 1 <= current_ch <= 7 and not b.code.endswith(".000") and "汇总" not in b.plain:
                if b.code in ("01.007", "05.004"):
                    hdr_en = "HARD REDLINE // DO NOT EXECUTE" if b.code == "01.007" else "OVERDOSE EMERGENCY // CRITICAL"
                    out_parts.append(
                        f'<div class="warning-frame"><div class="warning-hatch"></div>'
                        f'<div class="warning-hdr"><span class="warning-hdr-zh">{html.escape(b.plain)}</span>'
                        f'<span class="warning-hdr-en">{hdr_en}</span></div><div class="warning-body">'
                    )
                    open_container = "warning"
                    current_h3_mode = "step"
                else:
                    out_parts.append('<div class="step-rail">')
                    open_container = "step"
                    current_h3_mode = "step"

        elif b.kind == "h3":
            just_opened_h1 = False
            close_open_container()
            ord_counters.clear()

            if "【简易版】" in b.plain:
                current_h3_mode = "quick"
                out_parts.append(
                    f'<div class="mode-quick" id="{b.anchor}">'
                    f'<div class="mode-bar">'
                    f'<div class="mode-bar-left">简易版（3 秒速查）</div>'
                    f'<div class="mode-bar-right"><span class="mode-tag-outline">QUICK CHECK</span></div>'
                    f'</div>'
                )
                open_container = "quick"
            elif "【逐步解释版】" in b.plain:
                current_h3_mode = "step"
                if current_h2_code == "01.007":
                    out_parts.append(
                        f'<div class="warning-frame" id="{b.anchor}"><div class="warning-hatch"></div>'
                        f'<div class="warning-hdr"><span class="warning-hdr-zh">逐步解释版：绝对禁止的 5 项红线</span>'
                        f'<span class="warning-hdr-en">HARD REDLINE // STEP-BY-STEP</span></div><div class="warning-body">'
                    )
                    open_container = "warning"
                else:
                    out_parts.append(
                        f'<div class="mode-step-header" id="{b.anchor}">'
                        f'<span class="en">STEP-BY-STEP</span>'
                        f'<span class="zh">逐步解释版（头晕、脑雾时只看这里）</span>'
                        f'</div><div class="step-rail">'
                    )
                    open_container = "step"
            else:
                current_h3_mode = "standard" if "【详细（标准）版】" in b.plain else "normal"
                out_parts.append(
                    f'<div class="h3-sub" id="{b.anchor}">'
                    f'<div class="h3-title"><span class="h3-mark"></span>{b.html}</div>'
                    f'<div class="h3-code">{b.code}</div>'
                    f'</div>'
                )
                if b.code == "00.007.001" or "协议编写者提供的全书目录" in b.plain:
                    out_parts.append(toc_html)
                # 完整版 01.007 的详细标准版也套上红线警戒框
                if current_h2_code == "01.007" and current_h3_mode == "standard":
                    out_parts.append(
                        '<div class="warning-frame"><div class="warning-hatch"></div>'
                        '<div class="warning-hdr"><span class="warning-hdr-zh">高危防损红线清单</span>'
                        '<span class="warning-hdr-en">HARD REDLINE // DO NOT EXECUTE</span></div><div class="warning-body">'
                    )
                    open_container = "warning"
                elif ("极简汇总" in current_ch_title or ("汇总" in current_ch_title and "逐步解释版" in current_ch_title)) and not current_h2_code.endswith(".000"):
                    out_parts.append('<div class="step-rail">')
                    open_container = "step"
                    current_h3_mode = "step"

        elif b.kind == "h4":
            just_opened_h1 = False
            if open_container in ("quick", "card", "warning", "card_c"):
                close_open_container()
            # 识别高危红线 H4 子节，自动套用斜线警戒框
            is_danger_h4 = any(
                k in b.plain for k in ("必须立即拨打", "必须立即就医", "绝对禁令", "就医红线", "绝对安全边界", "反诈骗铁律", "防损红线")
            )
            if is_danger_h4 and open_container is None:
                out_parts.append(
                    f'<div class="warning-frame" id="{b.anchor}"><div class="warning-hatch"></div>'
                    f'<div class="warning-hdr"><span class="warning-hdr-zh">{b.html}</span>'
                    f'<span class="warning-hdr-en">{b.code} // REDLINE</span></div><div class="warning-body">'
                )
                open_container = "warning"
            else:
                out_parts.append(
                    f'<div class="h4-item" id="{b.anchor}">'
                    f'<span class="h4-code">{b.code}</span>{b.html}</div>'
                )

        elif b.kind == "table":
            just_opened_h1 = False
            prev_c = open_container
            if prev_c in ("quick", "step", "warning"):
                close_open_container()
            # 识别附录 A / D 封装在 1 列 2 行单格表中的便携虚线剪裁卡
            if (
                ("附录" in current_ch_title)
                and len(b.rows) == 2
                and len(b.rows[0]) == 1
                and len(b.rows[1]) == 1
                and re.match(r"^【卡片.+】$", b.rows[0][0][1].strip())
            ):
                close_open_container()
                hdr_plain = b.rows[0][0][1].strip()
                body_frag = b.rows[1][0][0]
                body_lines = [ln.strip() for ln in body_frag.split("<br>") if ln.strip()]
                rendered_lines = "".join(
                    f'<div class="pocket-card-line">{format_inline_html(ln, valid_anchors)}</div>'
                    for ln in body_lines
                )
                out_parts.append(
                    f'<div class="pocket-card">'
                    f'<div class="pocket-card-hdr">{html.escape(hdr_plain)}</div>'
                    f'<div class="pocket-card-body">{rendered_lines}</div></div>'
                )
                continue
            out_parts.append(render_table_html(b.rows, valid_anchors))
            if prev_c == "step":
                out_parts.append('<div class="step-rail">')
                open_container = "step"

        elif b.kind == "p":
            just_opened_h1 = False

            # A. 附录 A / D 虚线剪裁便携卡
            if ("附录" in current_ch_title) and re.match(r"^【卡片.+】$", b.plain):
                close_open_container()
                out_parts.append(
                    f'<div class="pocket-card">'
                    f'<div class="pocket-card-hdr">{html.escape(b.plain)}</div>'
                )
                open_container = "card"
                continue

            # B. 附录 C 工业图卡规格框（图卡 C-01 ~ C-13，剥离含 <strong> 包裹的前缀避免编号重印）
            m_card_c = re.match(r"^(?:#{1,6}\s*)?(?:图卡\s*)?(C-\d+)[：:](.+)$", b.plain) if ("附录" in current_ch_title) else None
            if m_card_c:
                close_open_container()
                cid = m_card_c.group(1)
                ctitle_html = re.sub(
                    r"^(\s*(?:<strong[^>]*>\s*)?)(?:#{1,6}\s*)?(?:图卡\s*)?C-\d+[：:]\s*",
                    r"\1",
                    b.html,
                    count=1,
                ).strip()
                out_parts.append(
                    f'<div class="card-outline">'
                    f'<div class="card-outline-hdr"><span class="card-outline-id">{cid}</span>'
                    f'<span class="card-outline-title">{ctitle_html}</span></div>'
                    f'<div class="card-outline-body">'
                )
                open_container = "card_c"
                continue

            # C. 旧目录提示句替换
            if "请注意：下方的目录在PDF电子版中" in b.plain:
                out_parts.append(
                    '<div class="meta-strip"><div class="meta-strip-tag"><span class="meta-pill">INDEX</span></div>'
                    '<div class="meta-strip-body">上方目录与正文中带框编号（如 01.004）在电子 PDF 中均可直接点击跳转；点击每页左上角书名可随时返回本索引。</div></div>'
                )
                continue

            # D. 跨行多段引号话术合并（例如 06.004 三行失语提示）
            if b.plain.startswith("“") and not b.plain.endswith("”") and i < n_blocks and blocks[i].kind == "p":
                quote_frags = [format_inline_html(b.html, valid_anchors)]
                merged_ok = False
                look = i
                while look < min(n_blocks, i + 4) and blocks[look].kind == "p":
                    nxt = blocks[look]
                    quote_frags.append(format_inline_html(nxt.html, valid_anchors))
                    look += 1
                    if nxt.plain.endswith("”"):
                        merged_ok = True
                        break
                if merged_ok:
                    i = look
                    out_parts.append(
                        f'<div class="speech-box">'
                        f'<div class="speech-tag">SPEECH SCRIPT // 可直接照念或出示</div>'
                        f'<div class="speech-text">{"<br>".join(quote_frags)}</div>'
                        f'</div>'
                    )
                    continue

            formatted = format_inline_html(b.html, valid_anchors)

            # E. 原伪脚注提示行（兼容首数字已设上标与未设上标两种输入态）
            is_hint_para = (
                (b.starts_sup and re.match(r"^\d+\s*[\[【（(例填描应将非请]", b.plain))
                or (
                    not re.match(r"^\d+[\.\、]", b.plain)
                    and re.match(r"^\d{1,2}\s*(?:\[(?!\s*\])|【|例如[：:]|填写|描述|请在此处|非常具体|应在此处|将上面)", b.plain)
                )
            )
            if is_hint_para:
                hint_html = formatted
                if not re.match(r"^\s*(?:<strong[^>]*>\s*)?<sup>", hint_html):
                    hint_html = re.sub(r"^(\s*(?:<strong[^>]*>\s*)?)(\d{1,2})(\s*)", r"\1<sup>\2</sup> ", hint_html, count=1)
                out_parts.append(f'<div class="hint-note">{hint_html}</div>')
                continue

            # F. 维护 / 使用说明提示条（非卡片内部）
            if open_container not in ("card", "card_c", "warning"):
                meta_tag = classify_meta_strip(b.plain)
                if meta_tag:
                    out_parts.append(
                        f'<div class="meta-strip">'
                        f'<div class="meta-strip-tag"><span class="meta-pill">{meta_tag}</span></div>'
                        f'<div class="meta-strip-body">{formatted}</div>'
                        f'</div>'
                    )
                    continue

            # G. 单段完整引号话术块
            if b.plain.startswith("“") and b.plain.endswith("”") and len(b.plain) >= 12:
                out_parts.append(
                    f'<div class="speech-box">'
                    f'<div class="speech-tag">SPEECH SCRIPT // 可直接照念或出示</div>'
                    f'<div class="speech-text">{formatted}</div>'
                    f'</div>'
                )
                continue

            # H. 逐步解释版中的情景分支标题条（情况 A/B/C 或 一、如果现在...）
            if open_container == "step":
                m_case = re.match(r"^(情况\s*[A-Z]|一、如果|二、如果)[：:]?\s*(.+)$", b.plain)
                if m_case:
                    tag_raw = m_case.group(1)
                    pill = tag_raw.replace("情况", "CASE").replace("一、如果", "ZONE 1").replace("二、如果", "ZONE 2").strip()
                    title_body = b.plain if "如果" in tag_raw else m_case.group(2)
                    out_parts.append(
                        f'<div class="case-banner">'
                        f'<span class="case-pill">{html.escape(pill)}</span>'
                        f'<span class="case-title">{html.escape(title_body)}</span>'
                        f'</div>'
                    )
                    continue

            # I. 单段高危红线警戒框（不在已有 warning-frame 内）
            if open_container not in ("warning", "card", "card_c"):
                rl_tag = is_redline_callout(b.plain)
                if rl_tag:
                    out_parts.append(
                        f'<div class="alert-callout"><div class="alert-hatch"></div>'
                        f'<div class="alert-body"><span class="alert-tag">{rl_tag}</span>{formatted}</div></div>'
                    )
                    continue

            # J. 多步流程步进链（A → B → C）
            if open_container in ("quick", None):
                flow_html = try_render_flow_chain(b.plain, formatted)
                if flow_html:
                    out_parts.append(flow_html)
                    continue

            # K. 列表段落（在简易版中无序项升级为物理可勾选复选框 □；冒号结尾或紧跟底部注释行时自动防孤行断页）
            next_is_hint = (
                i < n_blocks
                and blocks[i].kind == "p"
                and (
                    (blocks[i].starts_sup and bool(re.match(r"^\d+\s*[\[【（(例填描应将非请]", blocks[i].plain)))
                    or (
                        not bool(re.match(r"^\d+[\.\、]", blocks[i].plain))
                        and bool(re.match(r"^\d{1,2}\s*(?:\[(?!\s*\])|【|例如[：:]|填写|描述|请在此处|非常具体|应在此处|将上面)", blocks[i].plain))
                    )
                )
            )
            is_lead_in = b.plain.endswith("：") or b.plain.endswith(":") or next_is_hint
            lead_cls = " lead-in" if is_lead_in else ""

            if b.num_id and b.num_fmt:
                is_ordered = b.num_fmt in ("decimal", "decimalZero")
                indent_cls = " indent-1" if b.ilvl >= 1 else ""
                if is_ordered:
                    key = (b.num_id, b.ilvl)
                    ord_counters[key] = ord_counters.get(key, 0) + 1
                    mark = f"{ord_counters[key]}."
                    cls = "step-li" if open_container == "step" else "body-li"
                    num_cls = " step-li-num" if (open_container == "step" and b.ilvl == 0) else ""
                    out_parts.append(f'<div class="{cls}{indent_cls}{num_cls}{lead_cls}"><span class="li-mark">{mark}</span>{formatted}</div>')
                elif open_container == "quick" and b.ilvl == 0 and not b.plain.startswith("×"):
                    out_parts.append(f'<div class="chk-li{lead_cls}"><span class="chk-box"></span>{formatted}</div>')
                else:
                    mark = "&bull;" if open_container == "step" else "&blacksquare;"
                    cls = "step-li" if open_container == "step" else "body-li"
                    out_parts.append(f'<div class="{cls}{indent_cls}{lead_cls}"><span class="li-mark">{mark}</span>{formatted}</div>')
            else:
                # L. 详细标准版中的瑞士非对称双栏键值块（含紧凑填空组防跨页割裂）
                if current_h3_mode == "standard" and open_container is None and not b.align:
                    kv_html = try_render_kv_row(b.plain, formatted)
                    if kv_html:
                        # 检查后续紧邻的 kv-row 与 hint-note（2-5 项紧凑填空组包裹为 .kv-group）
                        grp = [kv_html]
                        look = i
                        kv_count = 1
                        while look < n_blocks and blocks[look].kind == "p" and kv_count < 5:
                            nb = blocks[look]
                            if nb.num_id and nb.num_fmt:
                                break
                            nb_fmt = format_inline_html(nb.html, valid_anchors)
                            if nb.starts_sup and re.match(r"^\d+\s*[\[【（(例填描应将非]", nb.plain):
                                grp.append(f'<div class="hint-note">{nb_fmt}</div>')
                                look += 1
                                continue
                            nkv = try_render_kv_row(nb.plain, nb_fmt)
                            if nkv:
                                grp.append(nkv)
                                kv_count += 1
                                look += 1
                                continue
                            break
                        if kv_count >= 2:
                            i = look
                            out_parts.append('<div class="kv-group">' + "".join(grp) + '</div>')
                        else:
                            out_parts.append(kv_html)
                        continue

                align_cls = f" align-{b.align}" if b.align else ""
                if open_container == "step":
                    step_num_cls = " step-li-num" if re.match(r"^(?:\d+\.|第[一二三四五六七八九十]+步)", b.plain) else ""
                    cls_str = (align_cls + step_num_cls + lead_cls).strip()
                    cls_attr = f' class="{cls_str}"' if cls_str else ""
                    out_parts.append(f"<p{cls_attr}>{formatted}</p>")
                else:
                    out_parts.append(f'<p class="body-para{align_cls}{lead_cls}">{formatted}</p>')

    close_open_container()
    if current_ch != -1:
        out_parts.append("</div>")
    if pad_blank_end:
        out_parts.append('<div class="blank-pad-page"></div>')

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>{(html.escape(disguise_title) if (disguise and disguise_title) else f"PREP // {rev}") if disguise else f"多意识体危机状态安全协议 | PREP ({edition} · {mode})"}</title>
<style>{css}</style>
</head>
<body>
{"".join(out_parts)}
</body>
</html>"""


def _compute_four_zone_page_labels(doc_obj, blocks: List[DocBlock], is_screen: bool):
    """
    严格对齐 Word 母版的四段式分节页码体系：
      1) 封面 + 前言说明区 (00.000~00.006)：小写字母 a, b, c...（封面为 a 不印页脚）
      2) 快速导航与全书索引区 (00.007)：重置为小写罗马数字 i, ii, iii...
      3) 正文核心区 (01. 第一章 ~ 08. 全书汇总专章)：重置为阿拉伯数字 1, 2, 3...
      4) 附录与后记区 (09. 附录 ~ 10. 后记)：重置为大写罗马数字 I, II, III...
    同时返回：
      - anchor_labels: 每个标题锚点对应的格式化页码（供 00.007.001 动态目录精确打印）
      - nth_page_css: @page :nth(k) 页脚页码覆盖规则（含所有偶数空白留空页与末尾补偶页）
      - page_labels_nums: PDF Catalog /PageLabels 分段定义（使 PDF 阅读器页码栏同步显示 a/i/1/I）
    """
    total_pages = len(doc_obj.pages)
    anchor_to_p0: Dict[str, int] = {}
    for p_idx, page in enumerate(doc_obj.pages):
        for anc in getattr(page, "anchors", {}):
            if anc not in anchor_to_p0:
                anchor_to_p0[anc] = p_idx

    roman_anchor = "sec-00-007"
    back_anchor = "ch-09"
    for b in blocks:
        if b.kind == "h2" and "快速导航与全书索引" in b.plain:
            roman_anchor = b.anchor
        elif b.kind == "h1" and "附录" in b.plain:
            back_anchor = b.anchor

    idx_roman = anchor_to_p0.get(roman_anchor, total_pages)
    idx_body = anchor_to_p0.get("ch-01", total_pages)
    idx_back = anchor_to_p0.get(back_anchor, total_pages)

    def fmt_p0(p0: int) -> str:
        if p0 < idx_roman:
            return _to_alpha_num(p0 + 1, upper=False)
        if p0 < idx_body:
            return _to_roman_num(p0 - idx_roman + 1, upper=False)
        if p0 < idx_back:
            return str(p0 - idx_body + 1)
        return _to_roman_num(p0 - idx_back + 1, upper=True)

    anchor_labels = {anc: fmt_p0(p0) for anc, p0 in anchor_to_p0.items()}

    css_rules = []
    for p0 in range(1, total_pages):  # p0=0 为封面页 a（不显示页脚页码）
        k = p0 + 1
        lbl = fmt_p0(p0)
        if is_screen or (k % 2 == 1):
            css_rules.append(f'  @page :nth({k}) {{ @bottom-right {{ content: "{lbl}"; }} }}')
        else:
            css_rules.append(f'  @page :nth({k}) {{ @bottom-left {{ content: "{lbl}"; }} }}')

    zones = [(0, "/a")]
    if 0 < idx_roman < total_pages:
        zones.append((idx_roman, "/r"))
    if 0 < idx_body < total_pages and idx_body != idx_roman:
        zones.append((idx_body, "/D"))
    if 0 < idx_back < total_pages and idx_back != idx_body:
        zones.append((idx_back, "/R"))
    zones.sort(key=lambda x: x[0])

    return anchor_labels, "\n".join(css_rules), zones


def convert_docx_to_pdf(
    input_docx: str,
    mode: str = "both",
    output_dir: str = ".",
    rev_override: Optional[str] = None,
    date_override: Optional[str] = None,
    save_html: bool = False,
    disguise: bool = False,
    disguise_title: Optional[str] = None,
):
    os.makedirs(output_dir, exist_ok=True)
    is_streamlined_name = "精简" in os.path.basename(input_docx)
    cover_meta, blocks = parse_docx(input_docx, strip_step_suffix=is_streamlined_name)
    edition_label = "精简版" if ("精简" in cover_meta["edition"] or is_streamlined_name) else "完整版"

    modes = ["print", "screen"] if mode == "both" else [mode]
    outputs = []

    for m in modes:
        t0 = time.time()
        is_screen = (m == "screen")
        suffix = "印刷版" if m == "print" else "屏读版"
        out_pdf = os.path.join(output_dir, f"多意识体危机状态安全协议_{edition_label}_QRH_Swiss_{suffix}.pdf")

        # Pass 1: 布局测算各分节锚点物理页与总页数奇偶
        pass1_html = render_full_html(
            cover_meta, blocks, mode=m,
            rev_override=rev_override, date_override=date_override,
            disguise=disguise, disguise_title=disguise_title,
        )
        doc_obj = weasyprint.HTML(string=pass1_html).render()
        need_pad = (m == "print" and len(doc_obj.pages) % 2 == 1)
        if need_pad:
            pass1_pad_html = render_full_html(
                cover_meta, blocks, mode=m,
                rev_override=rev_override, date_override=date_override,
                disguise=disguise, disguise_title=disguise_title,
                pad_blank_end=True,
            )
            doc_obj = weasyprint.HTML(string=pass1_pad_html).render()

        # Pass 2: 注入四段式分节页脚页码 (a.. / i.. / 1.. / I..)、同步动态目录页码与 PDF 阅读器 /PageLabels
        anchor_labels, nth_page_css, label_zones = _compute_four_zone_page_labels(doc_obj, blocks, is_screen)
        final_html = render_full_html(
            cover_meta, blocks, mode=m,
            rev_override=rev_override, date_override=date_override,
            disguise=disguise, disguise_title=disguise_title,
            anchor_labels=anchor_labels,
            extra_page_css=nth_page_css,
            pad_blank_end=need_pad,
        )
        if save_html:
            out_html = out_pdf.replace(".pdf", ".html")
            with open(out_html, "w", encoding="utf-8") as fh:
                fh.write(final_html)

        doc_obj = weasyprint.HTML(string=final_html).render()
        page_count = len(doc_obj.pages)

        def _inject_pdf_page_labels(document, pdf, _zones=label_zones):
            nums_arr = pydyf.Array()
            for start_p0, style_code in _zones:
                nums_arr.append(start_p0)
                nums_arr.append(pydyf.Dictionary({"S": style_code}))
            pdf.catalog["PageLabels"] = pydyf.Dictionary({"Nums": nums_arr})

        doc_obj.write_pdf(out_pdf, finisher=_inject_pdf_page_labels)
        elapsed = time.time() - t0
        print(f"[OK] {out_pdf}  ({page_count} 页, 耗时 {elapsed:.1f}s)")
        outputs.append((out_pdf, page_count))

    return outputs


def main():
    parser = argparse.ArgumentParser(
        description="《多意识体危机状态安全协议》Word (.docx) -> 瑞士/QRH 出版级 PDF 转换器 v8 · PREP 定稿版 (uv ready)"
    )
    parser.add_argument("input_docx", help="输入 .docx 文件路径")
    parser.add_argument(
        "--mode",
        choices=["print", "screen", "both"],
        default="both",
        help="输出模式：print(纯白活页印刷版) / screen(暖米黄屏读版) / both(默认两者均生成)",
    )
    parser.add_argument("--output-dir", default=".", help="输出目录（默认当前目录）")
    parser.add_argument("--rev", default=None, help="覆盖版本号，例如 'REV 01'")
    parser.add_argument("--date", default=None, help="覆盖修订日期，例如 '2026.12.24'")
    parser.add_argument("--save-html", action="store_true", help="同时保留中间 HTML 文件便于调试")
    parser.add_argument("--disguise", action="store_true", help="启用封面防窥伪装模式（仅显示 PREP // REV 01 或自定义伪装标题）")
    parser.add_argument("--disguise-title", default=None, help="配合 --disguise 使用的自定义封面标题，如 '个人事务手册'")
    args = parser.parse_args()

    convert_docx_to_pdf(
        args.input_docx,
        mode=args.mode,
        output_dir=args.output_dir,
        rev_override=args.rev,
        date_override=args.date,
        save_html=args.save_html,
        disguise=args.disguise,
        disguise_title=args.disguise_title,
    )


if __name__ == "__main__":
    main()
