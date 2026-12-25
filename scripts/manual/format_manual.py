#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "python-docx>=1.1.0",
#     "pdfplumber>=0.11.0",
# ]
# ///
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。
"""
《多意识体危机状态安全协议》技术手册自动化排版与审校修正脚本 v15
同时兼容完整版本、脱敏版本与精简版本，幂等安全，一次性解决以下 6 大类问题：

  1. 严格“奇数页起节、偶数页收尾”与防溢出“（有意留空）”机制：
     - 将所有 oddPage/evenPage 分节符统一转为 nextPage，杜绝 WPS/Word 暗中吐出无标记纯白空壳页；
     - 压缩空白页居中表格高度（留足 76pt 余量）并将紧邻其后的分节符/分页符段落压至 1pt 高度，
       彻底消除表后段落溢出产生纯白空壳页的 Bug（修复完整版 p59/p85/p157 与精简版 p37/p54/p94）；
     - 尾页留白 > 4 行才居中标注“（有意留空）”，并收紧段前距安全上限避免自我挤到下一页；
     - 全书每一个二级内容（0X.00Y，含 0X.000 扉页与文末后记）均严格奇数页起、偶数页收。
  2. 修复偶数页页眉串节 Bug（如完整版 p16 串成 01.005）：
     - 校验并同步全书所有分节的奇数页/偶数页页眉 STYLEREF 域，清除错误开关并标记 dirty="true"；
     - 在 word/settings.xml 写入 <w:updateFields w:val="true"/>，确保打开文档即强制重算页眉。
  3. 修复 03.002 标题层级错位：
     - 自动将 03.002 标准版下被误升为 Heading 3 的子模块降回 Heading 4，使【逐步解释版】恢复为 03.002.002。
  4. 修复脚注上标解析、漏标、跨层串号与孤立上标（03.004 / 05.002 / 05.005 / 04.002 / 04.007 / 06.002 / 06.003 / 07.002）。
  5. 清洗附录 C（08.002）Markdown 残留、网址小写化，并严格克隆正文底层 EQ 域 + 单下划线 XML 结构完成 8 处术语注音白话化。
  6. 批量修补母版正文逻辑与文字错漏（01.004 联系人代号、01.005/01.008 防重服表述、02.005 漏字、00.000/04.006 漏句号）。

用法（Arch Linux / uv）：
  方式 A — WPS 零误差两步模式（推荐）：
      1) 生成待测基准版：
         uv run format_manual-v15.py 多意识体危机状态安全协议.docx --prepare-only
      2) 在 WPS 中打开 `*_待测量.docx` -> 运行文末附带的宏刷新正文+页眉域（或 Ctrl+A -> F9）-> 导出 `ref.pdf`
      3) 依据 `ref.pdf` 生成最终排版成品：
         uv run format_manual-v15.py 多意识体危机状态安全协议.docx --ref-pdf ref.pdf --verbose

  方式 B — 全自动单命令模式（本机已装 LibreOffice `soffice` 时）：
      uv run format_manual-v15.py 多意识体危机状态安全协议.docx --verbose
"""

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from copy import deepcopy
from pathlib import Path

import pdfplumber
from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Pt, RGBColor, Twips


# ---------------------------------------------------------------------------
# 常量配置
# ---------------------------------------------------------------------------

BLANK_LABEL = "（有意留空）"
RE_BLANK_MARKER = re.compile(r"^[（(]\s*(?:以下)?有意留[空白]\s*[）)]$")
RE_EQ_RUBY = re.compile(r"\\s\s*\\up\s*\d+\s*\([^)]*\)\s*,\s*([^)]+)\)")
LINE_HEIGHT_PT = 22.0          # Normal 样式 w:line="440" twips = 22pt
MIN_BLANK_LINES = 4.0          # 仅剩余留白 > 4 行时在末页留白处居中标注
HEADER_SAFE_TOP_PT = 112.0     # WPS 三栏页眉表格实际底边安全阈值
FOOTER_SAFE_BOTTOM_PT = 92.0   # 页脚区域最小安全阈值（运行时与文档下边距取较大值）
HEADING_FONT_MIN_PT = 17.0     # PDF 中识别真实 H1/H2 标题的最小字号（过滤目录项）


# ---------------------------------------------------------------------------
# XML 底层辅助函数
# ---------------------------------------------------------------------------

def get_p_text(el) -> str:
    return "".join(t.text or "" for t in el.findall(f".//{qn('w:t')}")).strip()


def has_sectpr(el) -> bool:
    return el.find(f".//{qn('w:sectPr')}") is not None


def has_page_break(el) -> bool:
    for br in el.findall(f".//{qn('w:br')}"):
        if br.get(qn("w:type")) == "page":
            return True
    return False


def is_empty_or_pb_only_p(el) -> bool:
    if el.tag != qn("w:p"):
        return False
    if has_sectpr(el):
        return False
    return get_p_text(el) == ""


def remove_element(el):
    parent = el.getparent()
    if parent is not None:
        parent.remove(el)


def strip_page_breaks_in_paragraph(p_el) -> bool:
    removed = False
    for br in list(p_el.findall(f".//{qn('w:br')}")):
        if br.get(qn("w:type")) == "page":
            parent = br.getparent()
            if parent is not None:
                parent.remove(br)
                removed = True
    return removed


def collapse_control_paragraph(p_el):
    """将纯分页符或分节符段落压至 1pt 高度，彻底防止表后空段落溢出产生纯白空壳页"""
    pPr = p_el.find(qn("w:pPr"))
    if pPr is None:
        pPr = OxmlElement("w:pPr")
        p_el.insert(0, pPr)
    sp = pPr.find(qn("w:spacing"))
    if sp is not None:
        pPr.remove(sp)
    sp = OxmlElement("w:spacing")
    sp.set(qn("w:before"), "0")
    sp.set(qn("w:after"), "0")
    sp.set(qn("w:line"), "20")
    sp.set(qn("w:lineRule"), "exact")
    pPr.append(sp)

    rPr = pPr.find(qn("w:rPr"))
    if rPr is None:
        rPr = OxmlElement("w:rPr")
        pPr.append(rPr)
    for tag in ("w:sz", "w:szCs"):
        old = rPr.find(qn(tag))
        if old is not None:
            rPr.remove(old)
        el = OxmlElement(tag)
        el.set(qn("w:val"), "2")  # 1pt
        rPr.append(el)


def flatten_eq_ruby_in_paragraph(p_el) -> int:
    """将标题段落内的 EQ 拼音注音域还原为纯基准文本，防止串入目录并被行距裁切"""
    children = list(p_el)
    replaced = 0
    i = 0
    while i < len(children):
        el = children[i]
        if el.tag == qn("w:r"):
            fc = el.find(qn("w:fldChar"))
            if fc is not None and fc.get(qn("w:fldCharType")) == "begin":
                j = i + 1
                depth = 1
                instr_parts = []
                while j < len(children) and depth > 0:
                    c = children[j]
                    if c.tag == qn("w:r"):
                        fc2 = c.find(qn("w:fldChar"))
                        if fc2 is not None:
                            ft = fc2.get(qn("w:fldCharType"))
                            if ft == "begin":
                                depth += 1
                            elif ft == "end":
                                depth -= 1
                        for it in c.findall(qn("w:instrText")):
                            if it.text:
                                instr_parts.append(it.text)
                    j += 1
                instr_full = "".join(instr_parts)
                m = RE_EQ_RUBY.search(instr_full)
                if "EQ" in instr_full and m:
                    base_text = m.group(1).strip()
                    new_r = OxmlElement("w:r")
                    new_t = OxmlElement("w:t")
                    new_t.text = base_text
                    new_r.append(new_t)
                    children[i].addprevious(new_r)
                    for k in range(i, j):
                        p_el.remove(children[k])
                    replaced += 1
                i = j
                continue
        i += 1
    return replaced


def restore_heading_numbering(paragraph):
    pPr = paragraph._p.find(qn("w:pPr"))
    if pPr is None:
        return
    numPr = pPr.find(qn("w:numPr"))
    if numPr is not None:
        pPr.remove(numPr)
    ind = pPr.find(qn("w:ind"))
    if ind is not None:
        pPr.remove(ind)


def strip_prefix_preserve_runs(paragraph, pattern: re.Pattern) -> bool:
    full_text = paragraph.text
    m = pattern.match(full_text)
    if not m:
        return False
    to_remove = len(m.group(0))
    for run in paragraph.runs:
        if to_remove <= 0:
            break
        t_el = run._r.find(qn("w:t"))
        if t_el is None or not t_el.text:
            continue
        txt = t_el.text
        if len(txt) <= to_remove:
            to_remove -= len(txt)
            t_el.text = ""
        else:
            t_el.text = txt[to_remove:]
            to_remove = 0
    return True


def make_paragraph_bold_kaiti(paragraph):
    pPr = paragraph._p.get_or_add_pPr()
    rPr_p = pPr.find(qn("w:rPr"))
    if rPr_p is None:
        rPr_p = OxmlElement("w:rPr")
        pPr.append(rPr_p)
    if rPr_p.find(qn("w:b")) is None:
        rPr_p.append(OxmlElement("w:b"))
    if rPr_p.find(qn("w:bCs")) is None:
        rPr_p.append(OxmlElement("w:bCs"))

    for r in paragraph._p.findall(qn("w:r")):
        if r.find(qn("w:t")) is None:
            continue
        rPr = r.find(qn("w:rPr"))
        if rPr is None:
            rPr = OxmlElement("w:rPr")
            r.insert(0, rPr)
        if rPr.find(qn("w:b")) is None:
            rPr.append(OxmlElement("w:b"))
        if rPr.find(qn("w:bCs")) is None:
            rPr.append(OxmlElement("w:bCs"))


def style_heiti_subheading(paragraph, size_pt=14, space_before_pt=10, space_after_pt=4):
    paragraph.paragraph_format.space_before = Pt(space_before_pt)
    paragraph.paragraph_format.space_after = Pt(space_after_pt)
    paragraph.paragraph_format.keep_with_next = True
    for run in paragraph.runs:
        run.bold = True
        run.font.size = Pt(size_pt)
        run.font.name = "Adwaita Sans"
        rPr = run._r.get_or_add_rPr()
        rStyle = rPr.find(qn("w:rStyle"))
        if rStyle is not None:
            rPr.remove(rStyle)
        rFonts = rPr.find(qn("w:rFonts"))
        if rFonts is None:
            rFonts = OxmlElement("w:rFonts")
            rPr.insert(0, rFonts)
        rFonts.set(qn("w:eastAsia"), "方正黑体_GBK")


def set_cell_shading(cell, fill_hex: str):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = tcPr.find(qn("w:shd"))
    if shd is not None:
        tcPr.remove(shd)
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))


def set_table_borders(table, sz="4", color="000000", outer_sz=None):
    o_sz = outer_sz or sz
    tblPr = table._tbl.tblPr
    old = tblPr.find(qn("w:tblBorders"))
    if old is not None:
        tblPr.remove(old)
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="{o_sz}" w:space="0" w:color="{color}"/>'
        f'  <w:left w:val="single" w:sz="{o_sz}" w:space="0" w:color="{color}"/>'
        f'  <w:bottom w:val="single" w:sz="{o_sz}" w:space="0" w:color="{color}"/>'
        f'  <w:right w:val="single" w:sz="{o_sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def set_table_borderless(table):
    tblPr = table._tbl.tblPr
    old = tblPr.find(qn("w:tblBorders"))
    if old is not None:
        tblPr.remove(old)
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'  <w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'  <w:bottom w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'  <w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'  <w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'  <w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def set_table_cell_margins(table, top=60, bottom=60, left=108, right=108):
    tblPr = table._tbl.tblPr
    old = tblPr.find(qn("w:tblCellMar"))
    if old is not None:
        tblPr.remove(old)
    mar = parse_xml(
        f'<w:tblCellMar {nsdecls("w")}>'
        f'  <w:top w:w="{top}" w:type="dxa"/>'
        f'  <w:left w:w="{left}" w:type="dxa"/>'
        f'  <w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'  <w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tblCellMar>'
    )
    tblPr.append(mar)


def enforce_table_pagination(table, has_header_row=True):
    is_single_col_card = (len(table.columns) == 1)
    for row_idx, row in enumerate(table.rows):
        trPr = row._tr.get_or_add_trPr()
        if trPr.find(qn("w:cantSplit")) is None:
            trPr.append(OxmlElement("w:cantSplit"))
        if has_header_row and not is_single_col_card and row_idx == 0:
            if trPr.find(qn("w:tblHeader")) is None:
                trPr.append(OxmlElement("w:tblHeader"))


def format_existing_blank_marker_p(paragraph):
    paragraph.style = paragraph.part.document.styles["Normal"]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.first_line_indent = Pt(0)
    paragraph.text = ""
    run = paragraph.add_run(BLANK_LABEL)
    run.bold = False
    run.font.name = "Adwaita Sans"
    run.font.size = Pt(14)
    rPr = run._r.get_or_add_rPr()
    rf = rPr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rPr.insert(0, rf)
    rf.set(qn("w:eastAsia"), "方正楷体_GBK")


def make_centered_blank_p(text=BLANK_LABEL, space_before_pt: float = 0.0, page_break_only=False):
    p = OxmlElement("w:p")
    pPr = OxmlElement("w:pPr")
    p.append(pPr)

    if page_break_only:
        collapse_control_paragraph(p)
        r = OxmlElement("w:r")
        br = OxmlElement("w:br")
        br.set(qn("w:type"), "page")
        r.append(br)
        p.append(r)
        return p

    jc = OxmlElement("w:jc")
    jc.set(qn("w:val"), "center")
    pPr.append(jc)

    sp = OxmlElement("w:spacing")
    sp.set(qn("w:before"), str(int(round(max(0.0, space_before_pt) * 20))))
    sp.set(qn("w:after"), "0")
    sp.set(qn("w:line"), str(int(LINE_HEIGHT_PT * 20)))
    sp.set(qn("w:lineRule"), "exact")
    pPr.append(sp)

    r = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    rFonts = OxmlElement("w:rFonts")
    rFonts.set(qn("w:ascii"), "Adwaita Sans")
    rFonts.set(qn("w:hAnsi"), "Adwaita Sans")
    rFonts.set(qn("w:eastAsia"), "方正楷体_GBK")
    rPr.append(rFonts)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "28")
    rPr.append(sz)
    szCs = OxmlElement("w:szCs")
    szCs.set(qn("w:val"), "28")
    rPr.append(szCs)
    r.append(rPr)

    t = OxmlElement("w:t")
    t.text = text
    r.append(t)
    p.append(r)
    return p


def set_page_break_before(p_el):
    """在段落的 w:pPr 中幂等写入 <w:pageBreakBefore/>（天然防页底 1pt 溢出空壳页）"""
    pPr = p_el.find(qn("w:pPr"))
    if pPr is None:
        pPr = OxmlElement("w:pPr")
        p_el.insert(0, pPr)
    pbb = pPr.find(qn("w:pageBreakBefore"))
    if pbb is None:
        pPr.append(OxmlElement("w:pageBreakBefore"))
    else:
        pbb.attrib.pop(qn("w:val"), None)


def remove_page_break_before(p_el):
    """移除段落上的 <w:pageBreakBefore/>（用于分节符紧邻标题时，防止与 nextPage 分节符叠加吐出双分页空白页）"""
    pPr = p_el.find(qn("w:pPr"))
    if pPr is None:
        return
    pbb = pPr.find(qn("w:pageBreakBefore"))
    if pbb is not None:
        pPr.remove(pbb)


def _prev_content_sibling(el):
    """向前查找前一个非书签/校对标记的兄弟节点，防止 body 级 <w:bookmarkEnd> 遮蔽紧邻的 <w:sectPr> 段落"""
    skip_tags = {qn("w:bookmarkStart"), qn("w:bookmarkEnd"), qn("w:proofErr"), qn("w:permStart"), qn("w:permEnd")}
    cur = el.getprevious()
    while cur is not None and cur.tag in skip_tags:
        cur = cur.getprevious()
    return cur


def _default_body_height_pt(doc) -> float:
    """按文档首页尺寸与安全边界计算正文可用高度（pt）"""
    try:
        sec = doc.sections[0]
        page_h = float(sec.page_height.pt)
        bot = max(FOOTER_SAFE_BOTTOM_PT, float(sec.bottom_margin.pt))
    except Exception:
        page_h = 841.89
        bot = FOOTER_SAFE_BOTTOM_PT
    return max(300.0, page_h - HEADER_SAFE_TOP_PT - bot)


def insert_full_blank_page_before(doc, ref_el, body_height_pt: float = 0.0):
    """
    在 ref_el 前插入一整页物理空白页，使用 1×1 无边框垂直居中表格将“（有意留空）”精确置于页面正中心：
      - 表格首格段落自带 <w:pageBreakBefore/>，无需表前额外分页段落，彻底杜绝前页满页时连跳两页；
      - 表格固定高度为 body_height_pt - 40pt（在已扣除 112pt 页眉与 >=92pt 页脚的安全版心内再留 40pt 余量），
        既保证“（有意留空）”落在页面绝对正中，又确保表后 1pt 控制/分节段落绝不溢出吐出纯白空壳页。
    """
    eff_body_h = body_height_pt if body_height_pt > 200.0 else _default_body_height_pt(doc)
    safe_h_twips = int(round(max(200.0, eff_body_h - 40.0) * 20))

    # 防止两个 <w:tbl> 零间隔相邻被 WPS/Word 自动合表（如数据表末尾紧跟 1×1 留空表）
    prev_el = _prev_content_sibling(ref_el)
    if prev_el is not None and prev_el.tag == qn("w:tbl"):
        sep_p = OxmlElement("w:p")
        collapse_control_paragraph(sep_p)
        ref_el.addprevious(sep_p)

    tbl = doc.add_table(rows=1, cols=1)
    ref_el.addprevious(tbl._tbl)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borderless(tbl)
    set_table_cell_margins(tbl, top=0, bottom=0, left=0, right=0)

    tr = tbl.rows[0]._tr
    trPr = tr.get_or_add_trPr()
    trHeight = OxmlElement("w:trHeight")
    trHeight.set(qn("w:val"), str(safe_h_twips))
    trHeight.set(qn("w:hRule"), "exact")
    trPr.append(trHeight)
    trPr.append(OxmlElement("w:cantSplit"))

    cell = tbl.rows[0].cells[0]
    cell.width = Twips(10206)
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    set_page_break_before(p._p)

    run = p.add_run(BLANK_LABEL)
    run.bold = False
    run.font.name = "Adwaita Sans"
    run.font.size = Pt(14)
    rPr = run._r.get_or_add_rPr()
    rf = OxmlElement("w:rFonts")
    rf.set(qn("w:eastAsia"), "方正楷体_GBK")
    rPr.insert(0, rf)

    # 若 ref_el 为空壳分节段落，将其压至 1pt（40pt 余量内绝不溢出）；
    # 若 ref_el 为文档末尾 w:body/w:sectPr，OOXML 要求表格后必须跟一个 w:p，插一个 1pt 空段。
    if ref_el.tag == qn("w:p") and (has_sectpr(ref_el) or is_empty_or_pb_only_p(ref_el)):
        collapse_control_paragraph(ref_el)
    elif ref_el.tag == qn("w:sectPr"):
        tail_p = OxmlElement("w:p")
        collapse_control_paragraph(tail_p)
        ref_el.addprevious(tail_p)

    return tbl


# ---------------------------------------------------------------------------
# 新增模块 A：克隆正文原生 EQ 域 + 单下划线 XML 结构（用于附录 C 术语注音白话化）
# ---------------------------------------------------------------------------

def make_ruby_run(base_text: str, ruby_text: str, font_ea: str = "方正楷体_GBK", bold: bool = False):
    r"""
    通用注音辅助函数：严格克隆母版正文（00.002.000 刚切出/刚接管身体）的底层 EQ 域 + 单下划线 XML 结构：
      EQ \* jc0 \* "Font:{font_ea}" \* hps16 \o \ad(\s \up 14(原词),白话词)
      - 上方原词：hps16，颜色 #333333，上移 14pt
      - 下方白话词：底部单下划线 <w:u w:val="single"/>
    """
    return build_eq_ruby_runs(ruby_text, base_text, font_ea=font_ea, bold=bold)


def build_eq_ruby_runs(orig_term: str, plain_term: str, font_ea: str = "方正楷体_GBK", bold: bool = False):
    r"""
    严格克隆母版正文（如 00.002.000 刚切出/刚接管身体）的 EQ 域代码 + 单下划线 XML 节点列表：
      EQ \* jc0 \* "Font:{font_ea}" \* hps16 \o \ad(\s \up 14(原词),白话词)
      - 原词颜色 #333333
      - 白话词单下划线 <w:u w:val="single"/>
    """
    runs = []

    def _make_r(is_bold=False, color=None, underline=False, fld_type=None, instr=None):
        r = OxmlElement("w:r")
        rPr = OxmlElement("w:rPr")
        rf = OxmlElement("w:rFonts")
        rf.set(qn("w:hint"), "default")
        rf.set(qn("w:ascii"), "Adwaita Sans")
        rf.set(qn("w:hAnsi"), "Adwaita Sans")
        rf.set(qn("w:eastAsia"), font_ea)
        rPr.append(rf)
        if is_bold:
            rPr.append(OxmlElement("w:b"))
            rPr.append(OxmlElement("w:bCs"))
        if color:
            c = OxmlElement("w:color")
            c.set(qn("w:val"), color)
            rPr.append(c)
        if underline:
            u = OxmlElement("w:u")
            u.set(qn("w:val"), "single")
            rPr.append(u)
        lang = OxmlElement("w:lang")
        lang.set(qn("w:val"), "en-US")
        lang.set(qn("w:eastAsia"), "zh-CN")
        rPr.append(lang)
        r.append(rPr)

        if fld_type is not None:
            fc = OxmlElement("w:fldChar")
            fc.set(qn("w:fldCharType"), fld_type)
            r.append(fc)
        if instr is not None:
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = instr
            r.append(it)
        return r

    runs.append(_make_r(is_bold=bold, fld_type="begin"))
    runs.append(_make_r(is_bold=bold, instr=f' EQ \\* jc0 \\* "Font:{font_ea}" \\* hps20 \\o \\ad(\\s \\up 15'))
    runs.append(_make_r(is_bold=False, color="222222", instr=f"({orig_term})"))
    runs.append(_make_r(is_bold=bold, instr=","))
    runs.append(_make_r(is_bold=bold, underline=True, instr=plain_term))
    runs.append(_make_r(is_bold=bold, instr=")"))
    runs.append(_make_r(is_bold=bold, fld_type="end"))
    return runs


def set_paragraph_eq_line_spacing(p_el, min_twips: int = 520):
    """确保含 EQ 注音的段落行距至少 25pt（500 twips），防止上方小字原词被裁切"""
    pPr = p_el.find(qn("w:pPr"))
    if pPr is None:
        pPr = OxmlElement("w:pPr")
        p_el.insert(0, pPr)
    sp = pPr.find(qn("w:spacing"))
    if sp is None:
        sp = OxmlElement("w:spacing")
        pPr.append(sp)
    sp.set(qn("w:line"), str(min_twips))
    sp.set(qn("w:lineRule"), "atLeast")


def rebuild_paragraph_with_eq_replacements(
    paragraph,
    replacements: list,
    font_ea: str = "方正楷体_GBK",
    size_pt: float = 14.0,
    bold: bool = False,
) -> int:
    """
    在段落纯文本中执行多组 (targets, base_text, ruby_text, suffix_plain) 替换：
      - targets 可为字符串或候选字符串元组（兼容“原词”与“已替换为白话词”两种输入态，按最长优先匹配）
      - 若段落已包含对应 EQ 域则跳过，保证幂等
      - 调用 make_ruby_run(base_text, ruby_text) 构造原生 EQ 域 + 单下划线节点
    """
    if "EQ" in paragraph._p.xml and "fldChar" in paragraph._p.xml:
        return 0

    full_text = paragraph.text
    # 展开并按 target 长度降序匹配，避免短词抢先截断长词（如 刚接管身体 抢先截断 刚换人/刚接管身体）
    expanded = []
    for targets, base_text, ruby_text, suffix_plain in replacements:
        t_list = (targets,) if isinstance(targets, str) else tuple(targets)
        for tgt in t_list:
            expanded.append((tgt, base_text, ruby_text, suffix_plain))
    expanded.sort(key=lambda x: len(x[0]), reverse=True)

    if not any(tgt in full_text for tgt, *_ in expanded):
        return 0

    tokens = [("text", full_text)]
    hits = 0
    for tgt, base_text, ruby_text, suffix_plain in expanded:
        new_tokens = []
        for kind, *payload in tokens:
            if kind != "text":
                new_tokens.append((kind, *payload))
                continue
            s = payload[0]
            if tgt not in s:
                new_tokens.append(("text", s))
                continue
            parts = s.split(tgt)
            for idx_part, part in enumerate(parts):
                if part:
                    new_tokens.append(("text", part))
                if idx_part < len(parts) - 1:
                    new_tokens.append(("eq", base_text, ruby_text))
                    if suffix_plain:
                        new_tokens.append(("text", suffix_plain))
                    hits += 1
        tokens = new_tokens

    if hits == 0:
        return 0

    p_el = paragraph._p
    for r in list(p_el.findall(qn("w:r"))):
        p_el.remove(r)

    for tok in tokens:
        if tok[0] == "text":
            r = OxmlElement("w:r")
            rPr = OxmlElement("w:rPr")
            rf = OxmlElement("w:rFonts")
            rf.set(qn("w:ascii"), "Adwaita Sans")
            rf.set(qn("w:hAnsi"), "Adwaita Sans")
            rf.set(qn("w:eastAsia"), font_ea)
            rPr.append(rf)
            if bold:
                rPr.append(OxmlElement("w:b"))
                rPr.append(OxmlElement("w:bCs"))
            sz = OxmlElement("w:sz")
            sz.set(qn("w:val"), str(int(size_pt * 2)))
            rPr.append(sz)
            szCs = OxmlElement("w:szCs")
            szCs.set(qn("w:val"), str(int(size_pt * 2)))
            rPr.append(szCs)
            r.append(rPr)
            t = OxmlElement("w:t")
            t.set(qn("xml:space"), "preserve")
            t.text = tok[1]
            r.append(t)
            p_el.append(r)
        else:
            _, base_text, ruby_text = tok
            for eq_r in make_ruby_run(base_text, ruby_text, font_ea=font_ea, bold=bold):
                p_el.append(eq_r)

    set_paragraph_eq_line_spacing(p_el, min_twips=500)
    return hits


# ---------------------------------------------------------------------------
# 新增模块 B：问题 2 — 奇偶页眉防串节校验与自动刷新标记
# ---------------------------------------------------------------------------

def repair_headers_and_settings(doc) -> int:
    """
    1. 在 word/settings.xml 启用 <w:updateFields w:val="true"/>，打开时自动重算域；
    2. 检查全书所有分节的奇数/偶数页眉（含 header / even_page_header），
       清除 STYLEREF 中可能导致底向错抓的 \\l 开关，并标记 w:dirty="true"；
    3. 确保各分节分节符均采用 nextPage（杜绝 oddPage 分节符暗中插入无标记纯白空壳页）。
    """
    fixed = 0

    # 1) settings.xml -> updateFields=true
    settings_el = doc.settings.element
    if settings_el.find(qn("w:updateFields")) is None:
        uf = OxmlElement("w:updateFields")
        uf.set(qn("w:val"), "true")
        settings_el.append(uf)
        fixed += 1

    # 2) 所有分节的 oddPage / evenPage 分节符统一转为 nextPage
    for sectPr in doc.element.body.findall(f".//{qn('w:sectPr')}"):
        st = sectPr.find(qn("w:type"))
        if st is not None and st.get(qn("w:val")) in ("oddPage", "evenPage"):
            st.set(qn("w:val"), "nextPage")
            fixed += 1

    # 2.5) 提取封面日期与版本类型，同步页眉缓存日期并在精简版中收敛页眉中栏字号防截断
    header_short_date = None
    is_streamlined_doc = False
    months_en = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    for p in doc.paragraphs[:25]:
        ptxt = p.text.strip()
        if "精简版本" in ptxt:
            is_streamlined_doc = True
        m_cov_d = re.search(r"修订时间[：:]\s*(\d{4})[/-](\d{1,2})[/-](\d{1,2})", ptxt)
        if m_cov_d:
            m_idx = int(m_cov_d.group(2))
            d_idx = int(m_cov_d.group(3))
            if 1 <= m_idx <= 12:
                header_short_date = f"{months_en[m_idx - 1]} {d_idx:02d}"

    # 2.6) 为 00.007.002“按症状直达”快速索引写入标准书签 PREP_00_007_002，并修复封面应急跳转域代码（兼容 Word/WPS/LibreOffice）
    target_bm_name = "PREP_00_007_002"
    for p in doc.paragraphs:
        if p.style and p.style.name in ("Heading 3", "标题 3") and "按症状直达" in p.text:
            existing_bms = [b.get(qn("w:name")) for b in p._p.findall(qn("w:bookmarkStart"))]
            if target_bm_name not in existing_bms:
                bm_id = "900072"
                bm_s = OxmlElement("w:bookmarkStart")
                bm_s.set(qn("w:id"), bm_id)
                bm_s.set(qn("w:name"), target_bm_name)
                bm_e = OxmlElement("w:bookmarkEnd")
                bm_e.set(qn("w:id"), bm_id)
                pPr = p._p.find(qn("w:pPr"))
                if pPr is not None:
                    pPr.addnext(bm_s)
                else:
                    p._p.insert(0, bm_s)
                p._p.append(bm_e)
                fixed += 1
            break

    for p in doc.paragraphs[:25]:
        if "00.007.002" in p.text or "紧急情况下请点击此处" in p.text:
            for it in p._p.findall(f".//{qn('w:instrText')}"):
                if it.text and "HYPERLINK" in it.text and target_bm_name not in it.text:
                    it.text = f' HYPERLINK \\l "{target_bm_name}" '
                    fixed += 1
            for hl in p._p.findall(f".//{qn('w:hyperlink')}"):
                if hl.get(qn("w:anchor")) != target_bm_name:
                    hl.set(qn("w:anchor"), target_bm_name)
                    fixed += 1

    # 3) 校验并修复全部页眉（主/偶/首页）中的 STYLEREF 域与缓存日期
    seen_parts = set()
    for sec in doc.sections:
        for hdr in (sec.header, sec.even_page_header, sec.first_page_header):
            if hdr is None or hdr.is_linked_to_previous:
                continue
            part = hdr.part
            if id(part) in seen_parts:
                continue
            seen_parts.add(id(part))
            hdr_el = hdr._element
            for instr in hdr_el.findall(f".//{qn('w:instrText')}"):
                if instr.text and "STYLEREF" in instr.text:
                    # 去掉可能误加的 \l（从页底向上搜索）
                    cleaned = re.sub(r"\s+\\l\b", "", instr.text)
                    if cleaned != instr.text:
                        instr.text = cleaned
                        fixed += 1
            if header_short_date:
                for wt in hdr_el.findall(f".//{qn('w:t')}"):
                    if wt.text and re.fullmatch(r"\s*(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\s+\d{1,2}\s*", wt.text, re.I):
                        if wt.text.strip().upper() != header_short_date:
                            wt.text = header_short_date
                            fixed += 1
            if is_streamlined_doc:
                for tc in hdr_el.findall(f".//{qn('w:tc')}"):
                    instr_all = "".join(it.text or "" for it in tc.findall(f".//{qn('w:instrText')}"))
                    if "STYLEREF" in instr_all and ("标题 2" in instr_all or "Heading 2" in instr_all) and "\\n" not in instr_all:
                        for rpr in tc.findall(f".//{qn('w:rPr')}"):
                            for stag in ("w:sz", "w:szCs"):
                                sz_el = rpr.find(qn(stag))
                                if sz_el is None:
                                    sz_el = OxmlElement(stag)
                                    rpr.append(sz_el)
                                if sz_el.get(qn("w:val")) != "18":
                                    sz_el.set(qn("w:val"), "18")
                                    fixed += 1
            for fc in hdr_el.findall(f".//{qn('w:fldChar')}"):
                if fc.get(qn("w:fldCharType")) == "begin":
                    fc.set(qn("w:dirty"), "true")
                    fixed += 1

    return fixed


# ---------------------------------------------------------------------------
# 新增模块 C：问题 3 — 修复 03.002 标题层级错位
# ---------------------------------------------------------------------------

def fix_03002_heading_hierarchy(doc) -> int:
    """
    将 03.002【详细（标准）版】下被误升为 Heading 3 的子模块降回 Heading 4，
    使【逐步解释版】恢复为标准的 03.002.002。
    """
    fixed = 0
    in_03002 = False
    for p in doc.paragraphs:
        t = p.text.strip()
        if p.style.name == "Heading 2":
            in_03002 = ("与减少刺激" in t or "强感官拉回" in t)
            continue
        if not in_03002:
            continue
        if p.style.name == "Heading 3":
            if "工具箱" in t or "Frontstuck" in t or "Blurry" in t or "暂时换不回去" in t:
                p.style = doc.styles["Heading 4"]
                fixed += 1

    # 同步清理 05.001.000 等标准层标题中残留的错位 `】` 或错位 `_Toc` 书签（防目录出现 `05.001.000】 . 【简易版`）
    for p in doc.paragraphs:
        if p.style.name != "Heading 3":
            continue
        t = p.text.strip()
        core = re.sub(r"[【】\[\]\s]+", "", t)
        canonical_map = {
            "简易版": "【简易版】",
            "详细（标准）版": "【详细（标准）版】",
            "详细(标准)版": "【详细（标准）版】",
            "逐步解释版": "【逐步解释版】",
        }
        if core in canonical_map:
            target_label = canonical_map[core]
            p_el = p._p
            has_toc_bm = any(
                (el.get(qn("w:name")) or "").startswith("_Toc")
                for el in p_el.findall(qn("w:bookmarkStart"))
            )
            multi_runs = len(p_el.findall(qn("w:r"))) > 1
            if t != target_label or multi_runs or has_toc_bm:
                # 清除旧 _Toc 书签与碎片 run，重建单一干净 run，刷新目录时 WPS 会重新生成正确书签
                for tag in ("w:bookmarkStart", "w:bookmarkEnd", "w:r"):
                    for el in list(p_el.findall(qn(tag))):
                        p_el.remove(el)
                r = OxmlElement("w:r")
                t_el = OxmlElement("w:t")
                t_el.text = target_label
                r.append(t_el)
                p_el.append(r)
                fixed += 1

    return fixed


# ---------------------------------------------------------------------------
# 新增模块 D：问题 4 — 脚注上标解析、漏标、跨层串号与孤立上标修复
# ---------------------------------------------------------------------------

def _make_sup_run(num_str: str, bold: bool = False, font_ea: str = "方正楷体_GBK"):
    r = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    rf = OxmlElement("w:rFonts")
    rf.set(qn("w:hint"), "default")
    rf.set(qn("w:eastAsia"), font_ea)
    rPr.append(rf)
    if bold:
        rPr.append(OxmlElement("w:b"))
        rPr.append(OxmlElement("w:bCs"))
    va = OxmlElement("w:vertAlign")
    va.set(qn("w:val"), "superscript")
    rPr.append(va)
    r.append(rPr)
    t = OxmlElement("w:t")
    t.text = num_str
    r.append(t)
    return r


def _is_bold_para(p) -> bool:
    text_runs = [r for r in p.runs if (r.text or "").strip()]
    if not text_runs:
        return False
    return all(bool(r.font.bold) for r in text_runs)


def _prepend_sup_number_to_comment(p, num_str: str) -> bool:
    """为行首缺失序号（或残留星号/错误序号）的注释行设置干净的顶部上标序号，保留原非上标字体样式"""
    t = p.text.strip()
    is_b = _is_bold_para(p)
    if t.startswith(num_str + " ") or t.startswith(num_str + "["):
        first_runs = [r for r in p._p.findall(qn("w:r")) if r.find(qn("w:t")) is not None and (r.find(qn("w:t")).text or "").strip()]
        if first_runs:
            va = first_runs[0].find(f"{qn('w:rPr')}/{qn('w:vertAlign')}")
            if va is not None and va.get(qn("w:val")) == "superscript" and first_runs[0].find(qn("w:t")).text.strip() == num_str:
                return False

    sample_rpr = None
    for r in p._p.findall(qn("w:r")):
        rPr_c = r.find(qn("w:rPr"))
        if rPr_c is not None:
            va_c = rPr_c.find(qn("w:vertAlign"))
            if va_c is None or va_c.get(qn("w:val")) != "superscript":
                sample_rpr = deepcopy(rPr_c)
                break

    clean_body = re.sub(r"^(?:\*+|\d+)\s*", "", t)
    p_el = p._p
    for r in list(p_el.findall(qn("w:r"))):
        p_el.remove(r)

    r_sup = _make_sup_run(num_str, bold=is_b)
    if sample_rpr is not None:
        sup_rpr = deepcopy(sample_rpr)
        va = sup_rpr.find(qn("w:vertAlign"))
        if va is None:
            va = OxmlElement("w:vertAlign")
            sup_rpr.append(va)
        va.set(qn("w:val"), "superscript")
        old_rpr = r_sup.find(qn("w:rPr"))
        if old_rpr is not None:
            r_sup.remove(old_rpr)
        r_sup.insert(0, sup_rpr)
    p_el.append(r_sup)

    r_txt = OxmlElement("w:r")
    if sample_rpr is not None:
        r_txt.append(sample_rpr)
    else:
        rPr = OxmlElement("w:rPr")
        if is_b:
            rPr.append(OxmlElement("w:b"))
            rPr.append(OxmlElement("w:bCs"))
        r_txt.append(rPr)
    t_el = OxmlElement("w:t")
    t_el.set(qn("xml:space"), "preserve")
    t_el.text = " " + clean_body
    r_txt.append(t_el)
    p_el.append(r_txt)
    return True


def _set_inline_bracket_sups(p, nums: list) -> bool:
    """
    将段落中每个 `[...]` 后的星号/旧上标数字（或空缺位置）按顺序设置为 nums 中的上标数字，
    逐字符保留原段落各 Run 的 <w:rPr>（防止段首小标题加粗扩散至整段正文）。
    """
    if "fldChar" in p._p.xml:
        return False

    p_el = p._p
    orig_runs = list(p_el.findall(qn("w:r")))
    chars = []
    char_rprs = []
    fallback_rpr = None

    for r in orig_runs:
        rpr = r.find(qn("w:rPr"))
        clean_rpr = None
        if rpr is not None:
            clean_rpr = deepcopy(rpr)
            va = clean_rpr.find(qn("w:vertAlign"))
            if va is not None:
                clean_rpr.remove(va)
            if fallback_rpr is None:
                fallback_rpr = deepcopy(clean_rpr)
        txt = "".join(t.text or "" for t in r.findall(qn("w:t")))
        for ch in txt:
            chars.append(ch)
            char_rprs.append(clean_rpr)

    full = "".join(chars)
    pat = re.compile(r"(\[[^\]]*\])(\*+|\d+)?")
    matches = list(pat.finditer(full))
    if not matches:
        return False

    for r in orig_runs:
        p_el.remove(r)

    def _rpr_key(rpr_el):
        return rpr_el.xml if rpr_el is not None else ""

    def _emit_slice(s_idx: int, e_idx: int):
        if s_idx >= e_idx:
            return
        cur_start = s_idx
        cur_rpr = char_rprs[s_idx]
        cur_key = _rpr_key(cur_rpr)
        for k in range(s_idx + 1, e_idx):
            k_key = _rpr_key(char_rprs[k])
            if k_key != cur_key:
                r = OxmlElement("w:r")
                if cur_rpr is not None:
                    r.append(deepcopy(cur_rpr))
                t = OxmlElement("w:t")
                t.set(qn("xml:space"), "preserve")
                t.text = full[cur_start:k]
                r.append(t)
                p_el.append(r)
                cur_start = k
                cur_rpr = char_rprs[k]
                cur_key = k_key
        r = OxmlElement("w:r")
        if cur_rpr is not None:
            r.append(deepcopy(cur_rpr))
        t = OxmlElement("w:t")
        t.set(qn("xml:space"), "preserve")
        t.text = full[cur_start:e_idx]
        r.append(t)
        p_el.append(r)

    def _emit_sup(num_s: str, ref_pos: int):
        base_rpr = char_rprs[min(max(0, ref_pos), len(char_rprs) - 1)] if char_rprs else fallback_rpr
        sup_r = OxmlElement("w:r")
        sup_rpr = deepcopy(base_rpr) if base_rpr is not None else OxmlElement("w:rPr")
        va = sup_rpr.find(qn("w:vertAlign"))
        if va is None:
            va = OxmlElement("w:vertAlign")
            sup_rpr.append(va)
        va.set(qn("w:val"), "superscript")
        sup_r.append(sup_rpr)
        t = OxmlElement("w:t")
        t.text = num_s
        sup_r.append(t)
        p_el.append(sup_r)

    pos = 0
    for idx, m in enumerate(matches):
        _emit_slice(pos, m.start())
        _emit_slice(m.start(1), m.end(1))
        if idx < len(nums) and nums[idx] is not None:
            _emit_sup(str(nums[idx]), m.end(1) - 1)
        elif m.group(2):
            _emit_slice(m.start(2), m.end(2))
        pos = m.end()
    _emit_slice(pos, len(full))
    return True


def merge_torn_fillin_brackets(doc) -> int:
    """
    合并母版中被硬回车拆裂到相邻段落的空填空方括号（如段尾 `[` + 0~4 个空段 + 段首 `]5` / `]1。`），
    中间填入 24 个不折行空白位并完整保留右括号后的上标与句末标点。
    """
    merged = 0
    paras = list(doc.paragraphs)
    i = 0
    while i < len(paras) - 1:
        p_open = paras[i]
        p_el = p_open._p
        if p_el.getparent() is None or has_sectpr(p_el):
            i += 1
            continue
        sname = p_open.style.name if p_open.style else ""
        if sname.startswith(("Heading", "标题")):
            i += 1
            continue
        txt = get_p_text(p_el)
        if txt.count("[") > txt.count("]") and re.search(r"\[\s*$", p_open.text):
            # 向前扫描最多 4 个中间空段落寻找配对的 `]` 段
            empty_mids = []
            close_idx = None
            for look in range(i + 1, min(len(paras), i + 6)):
                p_cand = paras[look]
                c_el = p_cand._p
                if c_el.getparent() is None or has_sectpr(c_el):
                    break
                c_sname = p_cand.style.name if p_cand.style else ""
                if c_sname.startswith(("Heading", "标题")):
                    break
                c_txt = p_cand.text.strip()
                if c_txt == "":
                    empty_mids.append(c_el)
                    continue
                if c_txt.startswith("]") and c_txt.count("]") > c_txt.count("["):
                    close_idx = look
                break

            if close_idx is not None:
                p_close = paras[close_idx]
                close_el = p_close._p

                # 取 p_open 最后一个非上标 Run 的 rPr 作为填空空白样式
                gap_rpr = None
                for r in reversed(p_el.findall(qn("w:r"))):
                    rPr_c = r.find(qn("w:rPr"))
                    if rPr_c is not None:
                        va_c = rPr_c.find(qn("w:vertAlign"))
                        if va_c is None or va_c.get(qn("w:val")) != "superscript":
                            gap_rpr = deepcopy(rPr_c)
                            break

                # 裁掉 p_open 末尾 `[` 后的残余空白，统一补 24 个标准空格
                for r in reversed(p_el.findall(qn("w:r"))):
                    t_el = r.find(qn("w:t"))
                    if t_el is not None and t_el.text:
                        if "[" in t_el.text:
                            idx_b = t_el.text.rfind("[")
                            t_el.text = t_el.text[:idx_b + 1] + (" " * 24)
                            t_el.set(qn("xml:space"), "preserve")
                            break
                        elif not t_el.text.strip():
                            t_el.text = ""

                # 裁掉 p_close 开头 `]` 前的前导空白，并将所有非 pPr 子节点迁入 p_open
                stripped_lead = False
                for child in list(close_el):
                    if child.tag == qn("w:pPr"):
                        continue
                    if not stripped_lead and child.tag == qn("w:r"):
                        for t_el in child.findall(qn("w:t")):
                            if t_el.text:
                                s_t = t_el.text.lstrip()
                                if s_t:
                                    t_el.text = s_t
                                    t_el.set(qn("xml:space"), "preserve")
                                    stripped_lead = True
                                    break
                                else:
                                    t_el.text = ""
                    close_el.remove(child)
                    p_el.append(child)

                for mid_el in empty_mids:
                    remove_element(mid_el)
                remove_element(close_el)
                merged += 1
                i = close_idx + 1
                continue
        i += 1
    return merged


def expand_tab_and_zero_width_brackets(doc) -> int:
    """
    将正文中以 `[<w:tab/>]` 或零宽 `[]` 形式存在的空填空框统一展开为显式空格留白，
    防止直接从 Word/WPS 打印时因制表位距离过近而坍缩成无法手写的 2mm 窄缝；
    同时补齐 02.002 简易版 `[ ]（ ）：` 冒号后的职责填写横线。
    """
    expanded = 0
    for p in doc.paragraphs:
        p_el = p._p
        sname = p.style.name if p.style else ""
        if sname.startswith(("Heading", "标题")) or "TOC" in p_el.xml or "PAGEREF" in p_el.xml:
            continue

        raw_wt = "".join(t.text or "" for t in p_el.findall(f".//{qn('w:t')}")).strip()
        # 特判 02.002 简易版 5 行速查模板：`[<tab>]（<tab>）：`
        if raw_wt == "[]（）：":
            sample_rpr = None
            for r in p_el.findall(qn("w:r")):
                if r.find(qn("w:rPr")) is not None:
                    sample_rpr = deepcopy(r.find(qn("w:rPr")))
                    break
            for r in list(p_el.findall(qn("w:r"))):
                p_el.remove(r)
            nr = OxmlElement("w:r")
            if sample_rpr is not None:
                nr.append(sample_rpr)
            nt = OxmlElement("w:t")
            nt.set(qn("xml:space"), "preserve")
            nt.text = "[       ]（     ）：[             ]"
            nr.append(nt)
            p_el.append(nr)
            expanded += 1
            continue

        # 情况 A：`<w:r>` 中在 `[` 与 `]` 之间使用 1~N 个 `<w:tab/>` 充当留白 -> 合并替换为 18 个标准空格（防止多制表符膨胀跨行）
        if p_el.find(f".//{qn('w:tab')}") is not None and "[" in raw_wt and "]" in raw_wt:
            in_sq = False
            tab_inserted_in_cur_sq = False
            changed_tab = False
            for r in p_el.findall(qn("w:r")):
                for sub in list(r):
                    if sub.tag == qn("w:t") and sub.text:
                        for ch in sub.text:
                            if ch == "[":
                                in_sq = True
                                tab_inserted_in_cur_sq = False
                            elif ch == "]":
                                in_sq = False
                                tab_inserted_in_cur_sq = False
                    elif sub.tag == qn("w:tab") and in_sq:
                        if not tab_inserted_in_cur_sq:
                            t_rep = OxmlElement("w:t")
                            t_rep.set(qn("xml:space"), "preserve")
                            t_rep.text = " " * 18
                            sub.addprevious(t_rep)
                            tab_inserted_in_cur_sq = True
                        r.remove(sub)
                        changed_tab = True
            if changed_tab:
                expanded += 1
                raw_wt = "".join(t.text or "" for t in p_el.findall(f".//{qn('w:t')}")).strip()

        # 情况 B：纯零宽 `[]`（不含空格也不含 tab）-> 展开为 `[                ]`
        if "[]" in raw_wt:
            for r in p_el.findall(qn("w:r")):
                for t_el in r.findall(qn("w:t")):
                    if t_el.text and "[]" in t_el.text:
                        t_el.text = t_el.text.replace("[]", "[" + (" " * 16) + "]")
                        t_el.set(qn("xml:space"), "preserve")
                        expanded += 1
            # 若 `[` 与 `]` 分属相邻两个 `<w:r>`
            runs = p_el.findall(qn("w:r"))
            for ri in range(len(runs) - 1):
                t1 = runs[ri].findall(qn("w:t"))
                t2 = runs[ri + 1].findall(qn("w:t"))
                if t1 and t2 and (t1[-1].text or "").endswith("[") and (t2[0].text or "").startswith("]"):
                    t1[-1].text = (t1[-1].text or "") + (" " * 16)
                    t1[-1].set(qn("xml:space"), "preserve")
                    expanded += 1

    return expanded


def cleanup_orphan_bookmarks(doc) -> int:
    """移除没有配对 bookmarkStart 的孤立 bookmarkEnd（以及无 bookmarkEnd 的孤立 bookmarkStart）"""
    body = doc.element.body
    starts = {el.get(qn("w:id")) for el in body.findall(f".//{qn('w:bookmarkStart')}")}
    ends = {el.get(qn("w:id")) for el in body.findall(f".//{qn('w:bookmarkEnd')}")}
    valid_ids = starts & ends
    removed = 0
    for el in list(body.findall(f".//{qn('w:bookmarkStart')}")) + list(body.findall(f".//{qn('w:bookmarkEnd')}")):
        if el.get(qn("w:id")) not in valid_ids:
            remove_element(el)
            removed += 1
    return removed


RE_FN_NUM_LINE = re.compile(
    r"^\s*(\d{1,2})\s*((?:\[(?!\s*\])|【|例如[：:]|填写|描述|请在此处|非常具体|应在此处|将上面).+)$",
    re.DOTALL,
)
RE_FN_BARE_LINE = re.compile(r"^\s*(?:\[填写|填写|例如[：:]|请在此处|描述)")


def _is_sup_digit_run_el(r_el) -> str | None:
    va = r_el.find(f"{qn('w:rPr')}/{qn('w:vertAlign')}")
    if va is None or va.get(qn("w:val")) != "superscript":
        return None
    txt = "".join(t.text or "" for t in r_el.findall(qn("w:t"))).strip()
    if re.fullmatch(r"\d{1,2}", txt):
        return txt
    return None


def normalize_and_renumber_all_footnotes(doc) -> int:
    """
    全书（01~07 章）伪脚注统一规范化与按三级小节连续重编号：
      1) 兜底拆分 01.004.002 情况 C 行内残留的 `[在此处输入...备注]` 为独立底部注释行；
      2) 将所有底部注释行的行首数字强制规范为 `<w:vertAlign w:val="superscript"/>` 独立上标 Run
         （彻底解决 PDF 中 50+ 处注释因缺上标被误渲染成 12.5pt 大字号正文的问题）；
      3) 在每个 H1/H2/H3 作用域内，将行内上标与底部注释行从 1 开始连续配对重排，并清理孤立悬空上标。
    """
    fixed = 0

    # 1) 兜底处理 01.004.002 情况 C 行内注释
    for p in list(doc.paragraphs):
        t = p.text
        if "发消息或打电话" in t and "绝对不要提" in t:
            for tag_s in ("[在此处输入不知情室友或附近熟人的备注]", "[在此处输入名字A的备注]"):
                if tag_s in t:
                    _replace_text_in_runs_preserve_fmt(p, tag_s, "")
                    nxt = p._p.getnext()
                    nxt_txt = get_p_text(nxt) if nxt is not None and nxt.tag == qn("w:p") else ""
                    if "不知情室友或附近熟人的备注" not in nxt_txt:
                        np = OxmlElement("w:p")
                        np.append(_make_sup_run("1", bold=True))
                        nr = OxmlElement("w:r")
                        nt = OxmlElement("w:t")
                        nt.set(qn("xml:space"), "preserve")
                        nt.text = " [在此处输入不知情室友或附近熟人的备注]"
                        nr.append(nt)
                        np.append(nr)
                        p._p.addnext(np)
                        fixed += 1
                    break

    # 2) 按 H1 / H2 / H3 分作用域配对重排
    def _process_scope(scope_paras):
        nonlocal fixed
        if not scope_paras:
            return
        next_num = 0
        active_refs = {}
        active_order = []
        orphan_runs = []

        for p_idx, p in enumerate(scope_paras):
            txt = p.text.strip()
            if not txt:
                continue
            is_numbered_item = bool(re.match(r"^\d+[\.\、]", txt))
            m_note = None if is_numbered_item else RE_FN_NUM_LINE.match(txt)
            is_bare = (m_note is None) and (not is_numbered_item) and bool(RE_FN_BARE_LINE.match(txt))

            runs = p._p.findall(qn("w:r"))
            nonempty_runs = [r for r in runs if "".join(t.text or "" for t in r.findall(qn("w:t"))).strip()]
            body_sups = []
            for r_i, r in enumerate(nonempty_runs):
                d = _is_sup_digit_run_el(r)
                if d is not None:
                    if r_i == 0 and m_note is not None:
                        continue
                    body_sups.append((r_i, r, d))

            if m_note is not None and not body_sups:
                old_num = m_note.group(1)
                match_key = None
                if old_num in active_refs and active_refs[old_num]:
                    match_key = old_num
                elif len(active_order) == 1 and active_refs.get(active_order[0]):
                    if p_idx - active_refs[active_order[0]][-1][0] <= 2:
                        match_key = active_order[0]

                if match_key is not None:
                    next_num += 1
                    new_s = str(next_num)
                    for _, ref_r in active_refs.pop(match_key):
                        for t_el in ref_r.findall(qn("w:t")):
                            if t_el.text and t_el.text.strip():
                                if t_el.text.strip() != new_s:
                                    t_el.text = new_s
                                    fixed += 1
                                break
                    if match_key in active_order:
                        active_order.remove(match_key)
                    if _prepend_sup_number_to_comment(p, new_s):
                        fixed += 1
                else:
                    # 即使无匹配上标，也确保注释行首数字具备标准上标属性
                    if _prepend_sup_number_to_comment(p, old_num):
                        fixed += 1
                continue

            if is_bare and not body_sups:
                match_key = None
                for k in active_order:
                    rlist = active_refs.get(k, [])
                    if rlist and (p_idx - rlist[-1][0] <= 2):
                        match_key = k
                        break
                if match_key is not None:
                    next_num += 1
                    new_s = str(next_num)
                    for _, ref_r in active_refs.pop(match_key):
                        for t_el in ref_r.findall(qn("w:t")):
                            if t_el.text and t_el.text.strip():
                                if t_el.text.strip() != new_s:
                                    t_el.text = new_s
                                    fixed += 1
                                break
                    active_order.remove(match_key)
                    if _prepend_sup_number_to_comment(p, new_s):
                        fixed += 1
                continue

            for _, r, d in body_sups:
                if d in active_refs and active_refs[d]:
                    if p_idx - active_refs[d][-1][0] > 3:
                        for _, stale_r in active_refs[d]:
                            sp_p = stale_r.getparent()
                            if sp_p is not None:
                                orphan_runs.append((sp_p, stale_r))
                        active_refs[d] = []
                else:
                    active_refs[d] = []
                    if d not in active_order:
                        active_order.append(d)
                active_refs[d].append((p_idx, r))

        for k in list(active_refs.keys()):
            for _, ref_r in active_refs[k]:
                sp_p = ref_r.getparent()
                if sp_p is not None:
                    orphan_runs.append((sp_p, ref_r))

        for parent_p, bad_r in orphan_runs:
            if bad_r.getparent() is parent_p:
                parent_p.remove(bad_r)
                fixed += 1

    chapter_idx = -1
    cur_scope = []
    for p in doc.paragraphs:
        sname = p.style.name if p.style else ""
        t = p.text.strip()
        if sname == "Heading 1":
            _process_scope(cur_scope)
            cur_scope = []
            if "扉页" in t or "前言" in t:
                chapter_idx = 0
            elif "附录" in t:
                chapter_idx = 90
            elif "后记" in t:
                chapter_idx = 91
            else:
                chapter_idx = 1 if chapter_idx < 1 else (chapter_idx + 1)
            continue
        if not (1 <= chapter_idx <= 8):
            continue
        if sname in ("Heading 2", "Heading 3"):
            _process_scope(cur_scope)
            cur_scope = []
            continue
        if sname == "Heading 4":
            continue
        cur_scope.append(p)
    _process_scope(cur_scope)

    return fixed


def fix_footnote_superscript_issues(doc) -> int:
    """定向修复全部 4 类脚注上标解析、漏标、跨层串号与孤立上标问题（幂等）"""
    fixed = 0
    paras = list(doc.paragraphs)

    for idx, p in enumerate(paras):
        t = p.text.strip()
        if not t:
            continue

        # 4.1) 03.004.001.004 多星号残留与漏标
        if "寻求外部知情者安抚" in t and "联系知情联系人" in t:
            if _set_inline_bracket_sups(p, ["2", "3"]):
                fixed += 1
        elif "填写知情联系人备注名" in t and t.startswith("*"):
            if _prepend_sup_number_to_comment(p, "2"):
                fixed += 1
        elif "描述头像特征，如：一只黑猫" in t and t.startswith("*"):
            if _prepend_sup_number_to_comment(p, "3"):
                fixed += 1

        # 4.2) 05.002【逐步解释版】跨层串号未重置（从 4 改回 1，第 4 步顺延为 2）
        elif t.startswith("药箱放在 [") and ("]4" in t or "]*" in t):
            if _set_inline_bracket_sups(p, ["1"]):
                fixed += 1
            if idx + 1 < len(paras) and "填写非常具体的位置" in paras[idx + 1].text:
                if _prepend_sup_number_to_comment(paras[idx + 1], "1"):
                    fixed += 1
        # 03.002.001.002 第 2 条：修复旧上标 2 未删净叠成 23 的残留 -> 单一上标 3
        elif "佩戴降噪耳机或耳塞" in t and ("脱掉束缚感强" in t or "降低环境刺激" in t):
            if _set_inline_bracket_sups(p, ["3"]):
                fixed += 1

        # 05.002.002 第 4 步：兼容单段与跨段 `[\n...\n]1。`，统一改为上标 2
        elif "医生特别交代过不能碰的药和食物" in t:
            if _set_inline_bracket_sups(p, ["2"]):
                fixed += 1
            # 若右括号 `]` 落在后续 1~3 段内（如 `]1。`），定向修正其右侧上标为 2
            for off in range(1, 5):
                if idx + off >= len(paras):
                    break
                p_sub = paras[idx + off]
                ts = p_sub.text.strip()
                if ts.startswith("]") and "fldChar" not in p_sub._p.xml:
                    m_close = re.match(r"^(\])(\*+|\d+)?(.*)$", ts)
                    if m_close:
                        is_b = _is_bold_para(p_sub)
                        p_el = p_sub._p
                        for r in list(p_el.findall(qn("w:r"))):
                            p_el.remove(r)
                        r1 = OxmlElement("w:r")
                        if is_b:
                            rPr1 = OxmlElement("w:rPr")
                            rPr1.append(OxmlElement("w:b"))
                            rPr1.append(OxmlElement("w:bCs"))
                            r1.append(rPr1)
                        t1 = OxmlElement("w:t")
                        t1.text = "]"
                        r1.append(t1)
                        p_el.append(r1)
                        p_el.append(_make_sup_run("2", bold=is_b))
                        if m_close.group(3):
                            r2 = OxmlElement("w:r")
                            if is_b:
                                rPr2 = OxmlElement("w:rPr")
                                rPr2.append(OxmlElement("w:b"))
                                rPr2.append(OxmlElement("w:bCs"))
                                r2.append(rPr2)
                            t2 = OxmlElement("w:t")
                            t2.text = m_close.group(3)
                            r2.append(t2)
                            p_el.append(r2)
                        fixed += 1
                elif "将上面标准版里的个人医嘱禁忌抄录在此" in ts:
                    if _prepend_sup_number_to_comment(p_sub, "2"):
                        fixed += 1
                    break

        # 4.3) 05.005【逐步解释版】第 1 步孤立上标补注释，第 2 步顺延为 2、3
        elif "第一样：身份证和医保卡（位置在 [" in t:
            if _set_inline_bracket_sups(p, ["1"]):
                fixed += 1
            # 若下一段尚未有对应注释，则插入 `1 填写身份证和医保卡存放位置`
            nxt_t = paras[idx + 1].text.strip() if idx + 1 < len(paras) else ""
            if "填写身份证和医保卡存放位置" not in nxt_t:
                new_p = OxmlElement("w:p")
                new_p.append(_make_sup_run("1", bold=True))
                r = OxmlElement("w:r")
                rPr = OxmlElement("w:rPr")
                rPr.append(OxmlElement("w:b"))
                rPr.append(OxmlElement("w:bCs"))
                r.append(rPr)
                t_el = OxmlElement("w:t")
                t_el.set(qn("xml:space"), "preserve")
                t_el.text = " 填写身份证和医保卡存放位置"
                r.append(t_el)
                new_p.append(r)
                p._p.addnext(new_p)
                fixed += 1
        elif "如果还能走路，打车直接去 [" in t and "看身体急病" in t:
            if _set_inline_bracket_sups(p, ["2", "3"]):
                fixed += 1
            for off in (1, 2):
                if idx + off < len(paras):
                    nt = paras[idx + off].text.strip()
                    if "填写最近综合医院名称" in nt:
                        if _prepend_sup_number_to_comment(paras[idx + off], "2"):
                            fixed += 1
                    elif "填写最近精神专科医院名称" in nt:
                        if _prepend_sup_number_to_comment(paras[idx + off], "3"):
                            fixed += 1

        # 4.4) 6 处注释行行首漏印序号及对应上标
        elif t == "填写当前安全居住地或房间名称":
            if _prepend_sup_number_to_comment(p, "1"):
                fixed += 1
        elif "听觉降噪：立即佩戴降噪耳机或耳塞（位置：[" in t:
            if _set_inline_bracket_sups(p, ["2"]):
                fixed += 1
            if idx + 1 < len(paras) and "填写降噪耳机或耳塞存放位置" in paras[idx + 1].text:
                if _prepend_sup_number_to_comment(paras[idx + 1], "2"):
                    fixed += 1
        elif t == "填写具体联系人备注或系统入口":
            if _prepend_sup_number_to_comment(p, "1"):
                fixed += 1
        elif t == "填写证件具体存放位置":
            if _prepend_sup_number_to_comment(p, "1"):
                fixed += 1
        elif t == "填写备用现金位置":
            if _prepend_sup_number_to_comment(p, "1"):
                fixed += 1
        elif "（手机没电或看屏幕晕，就拿 [" in t and "的纸质本" in t:
            if _set_inline_bracket_sups(p, ["2"]):
                fixed += 1
        elif t == "填写纸质本存放位置":
            if _prepend_sup_number_to_comment(p, "2"):
                fixed += 1
        elif "写入手机系统日志" in t and "或纸质本" in t:
            if _set_inline_bracket_sups(p, ["1", "2"]):
                fixed += 1

    return fixed


# ---------------------------------------------------------------------------
# 新增模块 E：问题 5 — 清洗附录 C（08.002）Markdown + 克隆 EQ 域术语注音白话化
# ---------------------------------------------------------------------------

def clean_and_annotate_appendix_c(doc) -> dict:
    """
    定位附录 C（08.002），完成：
      1) 网址小写化（清除 caps / rStyle 37 强制大写）；
      2) `#### 图卡 C-XX` 转为黑体 14pt 正式子标题；
      3) `* 格 X` / `* 上区` / `* 下区` 转为标准列表项（• 前缀 + 悬挂缩进）；
      4) 去除反引号 `` ` `` 与转义反斜杠 `\\[` `\\]`；
      5) 严格按 8 处映射表克隆正文原生 EQ 域 + 单下划线结构完成术语注音白话化。
    """
    stats = {"md_cleaned": 0, "url_fixed": 0, "eq_annotated": 0}
    in_app_c = False

    # 兼容“母版仍是原词”与“母版已被替换成白话词”两种输入状态
    APP_C_HEADING_MAP = [
        (("感官接地", "感官拉回"), "感官拉回", "感官接地", ""),
        (("温和接地", "温和拉回"), "温和拉回", "温和接地", ""),
        (("强物理与温度接地", "强物理与温度拉回"), "强物理与温度拉回", "强物理与温度接地", ""),
    ]
    APP_C_BODY_EXACT = [
        (("刚换人/刚接管身体", "刚接管身体", "刚切出"), "刚接管身体", "刚切出", ""),
        (("已回到当下", "已着陆"), "已回到当下", "已着陆", ""),
        (("卡在前台撑不住", "暂时换不回去撑不住"), "暂时换不回去", "卡在前台", "、撑不住"),
        (("卡在前台", "暂时换不回去"), "暂时换不回去", "卡在前台", ""),
        (("意外切出", "意外换人"), "意外换人", "意外切出", ""),
        (("突然切出", "突然换人"), "突然换人", "突然切出", ""),
        (("前台成员", "当前控制身体的成员"), "当前控制身体的成员", "前台成员", ""),
    ]

    for p in doc.paragraphs:
        t = p.text.strip()
        if p.style.name == "Heading 2":
            if "附录" in t and "C" in t:
                in_app_c = True
            else:
                in_app_c = False
            continue
        if p.style.name == "Heading 1":
            in_app_c = False
            continue
        if not in_app_c or not t:
            continue

        # 1) 网址小写化 + 清除强制大写样式
        if "openlist.odyy345.com" in t.lower():
            p.style = doc.styles["Normal"]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Pt(0)
            p.text = ""
            r = p.add_run("https://openlist.odyy345.com/PREP/")
            r.font.name = "Adwaita Mono"
            r.font.size = Pt(12)
            rPr = r._r.get_or_add_rPr()
            caps = OxmlElement("w:caps")
            caps.set(qn("w:val"), "0")
            rPr.append(caps)
            stats["url_fixed"] += 1
            continue

        def _normalize_existing_eq_para_runs(p_el, font_ea: str, size_pt: float, bold: bool):
            """
            对已含 EQ/fldChar 的附录 C 段落执行无损样式归一化：
              - 清理段落级与 Run 级残留 rStyle（如 12pt Body Text 字符样式）
              - 统一非域正文 Run 为目标字体/字号/加粗
              - 域内仅更新 Font 声明与带单下划线的基底词 Run，保护上方小字原词指令不被破坏
            """
            sz_val = str(int(size_pt * 2))
            pPr = p_el.find(qn("w:pPr"))
            if pPr is not None:
                rPr_p = pPr.find(qn("w:rPr"))
                if rPr_p is not None:
                    rs_p = rPr_p.find(qn("w:rStyle"))
                    if rs_p is not None:
                        rPr_p.remove(rs_p)
                    rf_p = rPr_p.find(qn("w:rFonts"))
                    if rf_p is None:
                        rf_p = OxmlElement("w:rFonts")
                        rPr_p.insert(0, rf_p)
                    rf_p.set(qn("w:ascii"), "Adwaita Sans")
                    rf_p.set(qn("w:hAnsi"), "Adwaita Sans")
                    rf_p.set(qn("w:eastAsia"), font_ea)
                    for tag in ("w:sz", "w:szCs"):
                        old_sz = rPr_p.find(qn(tag))
                        if old_sz is not None:
                            rPr_p.remove(old_sz)
                        el_sz = OxmlElement(tag)
                        el_sz.set(qn("w:val"), sz_val)
                        rPr_p.append(el_sz)

            in_fld = 0
            for child in p_el:
                if child.tag != qn("w:r"):
                    continue
                fc = child.find(qn("w:fldChar"))
                if fc is not None:
                    ft = fc.get(qn("w:fldCharType"))
                    if ft == "begin":
                        in_fld += 1
                    elif ft == "end" and in_fld > 0:
                        in_fld -= 1
                    continue

                if in_fld > 0:
                    # 域内：更新 Font 声明与带单下划线的基底词 Run，不动上方小字原词
                    it = child.find(qn("w:instrText"))
                    if it is not None and it.text and "Font:" in it.text:
                        it.text = re.sub(r'Font:[^"]+', f"Font:{font_ea}", it.text)
                    rPr = child.find(qn("w:rPr"))
                    is_base_word = rPr is not None and rPr.find(qn("w:u")) is not None
                    if is_base_word:
                        rs = rPr.find(qn("w:rStyle"))
                        if rs is not None:
                            rPr.remove(rs)
                        rf = rPr.find(qn("w:rFonts"))
                        if rf is None:
                            rf = OxmlElement("w:rFonts")
                            rPr.insert(0, rf)
                        rf.set(qn("w:ascii"), "Adwaita Sans")
                        rf.set(qn("w:hAnsi"), "Adwaita Sans")
                        rf.set(qn("w:eastAsia"), font_ea)
                        if bold:
                            for bt in ("w:b", "w:bCs"):
                                if rPr.find(qn(bt)) is None:
                                    rPr.append(OxmlElement(bt))
                        for tag in ("w:sz", "w:szCs"):
                            old_sz = rPr.find(qn(tag))
                            if old_sz is not None:
                                rPr.remove(old_sz)
                            el_sz = OxmlElement(tag)
                            el_sz.set(qn("w:val"), sz_val)
                            rPr.append(el_sz)
                    continue

                if child.find(qn("w:t")) is None:
                    continue
                rPr = child.find(qn("w:rPr"))
                if rPr is None:
                    rPr = OxmlElement("w:rPr")
                    child.insert(0, rPr)
                rs = rPr.find(qn("w:rStyle"))
                if rs is not None:
                    rPr.remove(rs)
                rf = rPr.find(qn("w:rFonts"))
                if rf is None:
                    rf = OxmlElement("w:rFonts")
                    rPr.insert(0, rf)
                rf.set(qn("w:ascii"), "Adwaita Sans")
                rf.set(qn("w:hAnsi"), "Adwaita Sans")
                rf.set(qn("w:eastAsia"), font_ea)
                if bold:
                    for bt in ("w:b", "w:bCs"):
                        b_el = rPr.find(qn(bt))
                        if b_el is None:
                            rPr.append(OxmlElement(bt))
                        else:
                            b_el.attrib.pop(qn("w:val"), None)
                for tag in ("w:sz", "w:szCs"):
                    old_sz = rPr.find(qn(tag))
                    if old_sz is not None:
                        rPr.remove(old_sz)
                    el_sz = OxmlElement(tag)
                    el_sz.set(qn("w:val"), sz_val)
                    rPr.append(el_sz)

        has_fld = ("fldChar" in p._p.xml)

        # 2) `#### 图卡 C-XX` 转为正式黑体子标题
        is_card_heading = False
        if t.startswith("#### ") or t.startswith("图卡 C-") or re.match(r"^C-\d+[：:]", t):
            is_card_heading = True
            p.style = doc.styles["Normal"]
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.left_indent = Pt(0)
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.keep_with_next = True
            if has_fld:
                # 已有 EQ 注音域：保留域结构，剥离首部残留 #### 后直接统一为 14pt 方正黑体_GBK 加粗 + 500 twips 行距
                if t.startswith("#### "):
                    strip_prefix_preserve_runs(p, re.compile(r"^#{1,6}\s*"))
                    stats["md_cleaned"] += 1
                set_paragraph_eq_line_spacing(p._p, min_twips=500)
                _normalize_existing_eq_para_runs(p._p, font_ea="方正黑体_GBK", size_pt=14.0, bold=True)
                continue
            clean_t = re.sub(r"^#{1,6}\s*", "", t)
            p.text = clean_t
            style_heiti_subheading(p, size_pt=14, space_before_pt=10, space_after_pt=4)
            if t.startswith("#### "):
                stats["md_cleaned"] += 1
            # 对图卡 C-02 / C-03 标题执行 EQ 术语注音白话化
            n_eq = rebuild_paragraph_with_eq_replacements(
                p, APP_C_HEADING_MAP, font_ea="方正黑体_GBK", size_pt=14.0, bold=True
            )
            stats["eq_annotated"] += n_eq
            continue

        # 3) 清洗 Markdown 列表符号 `* `、反引号 `` ` ``、转义方括号 `\[` `\]`
        if has_fld:
            # 已有 EQ 注音域的正文段：跳过文本重建与注音替换，但照常执行样式与行距归一化
            p.style = doc.styles["Normal"]
            p.paragraph_format.first_line_indent = Pt(0)
            if t.startswith("* ") or t.startswith("• "):
                if t.startswith("* "):
                    for r in p.runs:
                        if r.text.startswith("* "):
                            r.text = "• " + r.text[2:]
                            stats["md_cleaned"] += 1
                            break
                p.paragraph_format.left_indent = Twips(360)
                p.paragraph_format.first_line_indent = Twips(-240)
            set_paragraph_eq_line_spacing(p._p, min_twips=500)
            _normalize_existing_eq_para_runs(p._p, font_ea="方正楷体_GBK", size_pt=14.0, bold=False)
            continue

        cleaned = t
        is_bullet = False
        if cleaned.startswith("* "):
            cleaned = "• " + cleaned[2:]
            is_bullet = True
        if "`" in cleaned:
            cleaned = cleaned.replace("`", "")
        if r"\[" in cleaned or r"\]" in cleaned:
            cleaned = cleaned.replace(r"\[", "[").replace(r"\]", "]")

        if cleaned != t or p.style.name == "Body Text":
            p.style = doc.styles["Normal"]
            p.paragraph_format.first_line_indent = Pt(0)
            if is_bullet or cleaned.startswith("• "):
                p.paragraph_format.left_indent = Twips(360)
                p.paragraph_format.first_line_indent = Twips(-240)
            p.text = cleaned
            for run in p.runs:
                run.font.name = "Adwaita Sans"
                run.font.size = Pt(14)
                rPr = run._r.get_or_add_rPr()
                rs = rPr.find(qn("w:rStyle"))
                if rs is not None:
                    rPr.remove(rs)
                rf = rPr.find(qn("w:rFonts"))
                if rf is None:
                    rf = OxmlElement("w:rFonts")
                    rPr.insert(0, rf)
                rf.set(qn("w:eastAsia"), "方正楷体_GBK")
            if cleaned != t:
                stats["md_cleaned"] += 1

        # 4) 正文术语注音白话化（克隆正文原生 EQ 域 + 单下划线）
        if not is_card_heading:
            n_eq = rebuild_paragraph_with_eq_replacements(
                p, APP_C_BODY_EXACT, font_ea="方正楷体_GBK", size_pt=14.0, bold=False
            )
            stats["eq_annotated"] += n_eq

    return stats


# ---------------------------------------------------------------------------
# 新增模块 F：问题 6 — 母版正文逻辑与文字错漏批量修正（幂等）
# ---------------------------------------------------------------------------

def _replace_text_in_runs_preserve_fmt(paragraph, old: str, new: str) -> bool:
    """在保留原有 run 格式的前提下做文本替换（优先单 run 内替换，跨 run 时兜底合并）"""
    if old not in paragraph.text:
        return False
    # 尝试单 run 内直接替换（不破坏任何 EQ 域与上标）
    for r in paragraph.runs:
        if old in r.text:
            r.text = r.text.replace(old, new)
            return True
    # 若跨 run 且不含域代码，回退合并替换
    if "fldChar" not in paragraph._p.xml:
        is_b = _is_bold_para(paragraph)
        new_full = paragraph.text.replace(old, new)
        paragraph.text = ""
        run = paragraph.add_run(new_full)
        if is_b:
            run.bold = True
        return True
    return False


def fix_master_text_issues(doc) -> int:
    fixed = 0
    for p in doc.paragraphs:
        t = p.text
        if not t.strip():
            continue

        # 6.1) 01.004.002 情况 C 联系人代号冲突
        if "在此处输入名字A的备注" in t and ("绝对不要提" in t or "发消息或打电话" in t):
            if _replace_text_in_runs_preserve_fmt(p, "在此处输入名字A的备注", "在此处输入不知情室友或附近熟人的备注"):
                fixed += 1

        # 6.1) 01.004.000 简易版 [室友/家人名字C] -> [室友/家人名字D/E]
        if "室友/家人名字C" in t:
            if _replace_text_in_runs_preserve_fmt(p, "室友/家人名字C", "室友/家人名字D/E"):
                fixed += 1

        # 6.2) 01.005.002 & 01.008.004 防重服等待时间表述统一
        if "等明天再吃" in t:
            if _replace_text_in_runs_preserve_fmt(p, "等明天再吃", "等下一顿再正常吃"):
                fixed += 1
        if "直接等明天" in t:
            if _replace_text_in_runs_preserve_fmt(p, "直接等明天", "等下一顿再正常吃"):
                fixed += 1

        # 6.3) 02.005.002 漏字与异形左括号修补（兼容跨 Run 及 `【成员或成员B]`）
        if "喜欢的歌" in t and "成员" in t:
            m_typo = re.search(r"[\[【]\s*成员\s*A?\s*或\s*成员\s*B\s*[\]】]", t)
            if m_typo and m_typo.group(0) != "[成员A或成员B]":
                if _replace_text_in_runs_preserve_fmt(p, m_typo.group(0), "[成员A或成员B]"):
                    fixed += 1

        # 6.3) 00.000 结尾补句号
        ts = t.strip()
        if "不提供实时危机干预" in ts and ts.endswith("心理援助热线"):
            p.add_run("。")
            fixed += 1

        # 6.3) 04.006.001.001 第 1 条结尾补句号
        if ts.endswith("直接以知情联系人的回复为准"):
            p.add_run("。")
            fixed += 1

    return fixed


# ---------------------------------------------------------------------------
# 二级内容块（Heading 2 单元）边界解析与基准归一化
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# 新增模块 G（v9）：【逐步解释版】左竖线导引轨、缩进归一化与粗楷体纯黑字色
# ---------------------------------------------------------------------------

RE_MANUAL_LIST_PREFIX = re.compile(
    r"^(?:\d+[\.\、\s]|\(\d+\)|（\d+）|[一二三四五六七八九十]+、|第[一二三四五六七八九十\d]+[步阶条项]|•|·|×|❌|➤|▶|- )"
)


def _is_list_paragraph(p_el, text: str) -> bool:
    pPr = p_el.find(qn("w:pPr"))
    if pPr is not None:
        numPr = pPr.find(qn("w:numPr"))
        if numPr is not None:
            numId = numPr.find(qn("w:numId"))
            if numId is not None and numId.get(qn("w:val")) not in (None, "0"):
                return True
    if text and RE_MANUAL_LIST_PREFIX.match(text):
        return True
    return False


def _apply_step_rail_and_kaiti_to_paragraph(paragraph, normal_style):
    """
    对【逐步解释版】或章末汇总内的单个正文段落：
      1) 若为批注/Body Text 等非正文样式，重置为 Normal；
      2) 所有正文文本 Run 统一设为 方正楷体_GBK、加粗、纯黑 #000000，
         保留上标 vertAlign="superscript" 及 EQ/w:ruby 注音小字原有字号与结构；
      3) 挂载统一左竖线导引轨（3pt 实线，距正文 10pt，纯黑）；
      4) 归一化 w:ind，清除 *Chars，令外侧左边界严格为 0（普通段 left=0/firstLine=0，列表段 left=420/hanging=420）。
    """
    sname = paragraph.style.name if paragraph.style else ""
    if sname in ("annotation text", "annotation subject", "Body Text") or "批注" in sname:
        paragraph.style = normal_style

    p_el = paragraph._p
    pPr = p_el.find(qn("w:pPr"))
    if pPr is None:
        pPr = OxmlElement("w:pPr")
        p_el.insert(0, pPr)

    # 1) 段落级 rPr：方正楷体_GBK + 加粗 + 纯黑
    rPr_p = pPr.find(qn("w:rPr"))
    if rPr_p is None:
        rPr_p = OxmlElement("w:rPr")
        pPr.append(rPr_p)
    rf_p = rPr_p.find(qn("w:rFonts"))
    if rf_p is None:
        rf_p = OxmlElement("w:rFonts")
        rPr_p.insert(0, rf_p)
    rf_p.set(qn("w:ascii"), "Adwaita Sans")
    rf_p.set(qn("w:hAnsi"), "Adwaita Sans")
    rf_p.set(qn("w:eastAsia"), "方正楷体_GBK")
    for theme_attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme"):
        rf_p.attrib.pop(qn(theme_attr), None)
    for b_tag in ("w:b", "w:bCs"):
        if rPr_p.find(qn(b_tag)) is None:
            rPr_p.append(OxmlElement(b_tag))
    col_p = rPr_p.find(qn("w:color"))
    if col_p is None:
        col_p = OxmlElement("w:color")
        rPr_p.append(col_p)
    col_p.set(qn("w:val"), "000000")

    # 2) Run 级字体/加粗/纯黑（跳过 EQ 域内的 instrText 与 fldChar，保留上标与注音结构）
    in_field = 0
    for child in p_el:
        if child.tag != qn("w:r"):
            continue
        fc = child.find(qn("w:fldChar"))
        if fc is not None:
            ft = fc.get(qn("w:fldCharType"))
            if ft == "begin":
                in_field += 1
            elif ft == "end" and in_field > 0:
                in_field -= 1
            continue
        if in_field > 0 or child.find(qn("w:instrText")) is not None:
            continue
        if child.find(qn("w:t")) is None:
            continue

        rPr = child.find(qn("w:rPr"))
        if rPr is None:
            rPr = OxmlElement("w:rPr")
            child.insert(0, rPr)
        # 移除残留的批注字符样式
        rStyle = rPr.find(qn("w:rStyle"))
        if rStyle is not None:
            rPr.remove(rStyle)
        rf = rPr.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts")
            rPr.insert(0, rf)
        rf.set(qn("w:ascii"), "Adwaita Sans")
        rf.set(qn("w:hAnsi"), "Adwaita Sans")
        rf.set(qn("w:eastAsia"), "方正楷体_GBK")
        for theme_attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme"):
            rf.attrib.pop(qn(theme_attr), None)
        for b_tag in ("w:b", "w:bCs"):
            b_el = rPr.find(qn(b_tag))
            if b_el is None:
                rPr.append(OxmlElement(b_tag))
            else:
                b_el.attrib.pop(qn("w:val"), None)
        col = rPr.find(qn("w:color"))
        if col is None:
            col = OxmlElement("w:color")
            rPr.append(col)
        col.set(qn("w:val"), "000000")
        col.attrib.pop(qn("w:themeColor"), None)
        col.attrib.pop(qn("w:themeTint"), None)
        col.attrib.pop(qn("w:themeShade"), None)

    # 3) 统一左竖线导引轨（w:pBdr -> w:left 3pt 实线，距正文 10pt，纯黑）
    pBdr = pPr.find(qn("w:pBdr"))
    if pBdr is None:
        pBdr = OxmlElement("w:pBdr")
        pPr.append(pBdr)
    left_bdr = pBdr.find(qn("w:left"))
    if left_bdr is None:
        left_bdr = OxmlElement("w:left")
        pBdr.append(left_bdr)
    left_bdr.set(qn("w:val"), "single")
    left_bdr.set(qn("w:sz"), "24")
    left_bdr.set(qn("w:space"), "10")
    left_bdr.set(qn("w:color"), "000000")

    # 4) 归一化 w:ind（清除 *Chars，令最外侧左边界严格归零，确保相邻段落竖线合并不断裂）
    ind = pPr.find(qn("w:ind"))
    if ind is not None:
        pPr.remove(ind)
    ind = OxmlElement("w:ind")
    txt = get_p_text(p_el)
    if _is_list_paragraph(p_el, txt):
        ind.set(qn("w:left"), "420")
        ind.set(qn("w:hanging"), "420")
    else:
        ind.set(qn("w:left"), "0")
        ind.set(qn("w:firstLine"), "0")
    pPr.append(ind)


def format_step_by_step_rail_and_font(doc) -> int:
    """
    扫描第 01～07 章内所有【逐步解释版】正文块及第八章极简汇总专章（或旧版每章末尾“本章【逐步解释版】汇总”）下的所有子块，
    统一粗楷体纯黑字色 + 连续左竖线导引轨 + 外侧左边界归零。
    """
    normal_style = doc.styles["Normal"]
    chapter_idx = -1  # 0=前言, 1..8=正文第01~07章+第08章极简汇总, 90=附录, 91=后记
    is_summary_chapter = False
    in_step_block = False
    in_l2_step_block = False
    in_summary_block = False
    styled_count = 0

    for p in doc.paragraphs:
        t = p.text.strip()
        sname = p.style.name if p.style else ""

        if has_sectpr(p._p):
            in_step_block = False
            in_l2_step_block = False
            in_summary_block = False
            continue

        if sname == "Heading 1":
            in_step_block = False
            in_l2_step_block = False
            in_summary_block = False
            is_summary_chapter = ("极简汇总" in t or ("汇总" in t and "逐步解释版" in t))
            if "扉页" in t or "前言" in t:
                chapter_idx = 0
            elif "附录" in t:
                chapter_idx = 90
            elif "后记" in t:
                chapter_idx = 91
            else:
                if chapter_idx < 1:
                    chapter_idx = 1
                else:
                    chapter_idx += 1
            continue

        if not (1 <= chapter_idx <= 8):
            in_step_block = False
            in_l2_step_block = False
            in_summary_block = False
            continue

        if sname == "Heading 2":
            in_summary_block = ("本章【逐步解释版】汇总" in t) or (is_summary_chapter and "汇总：" in t)
            in_l2_step_block = (not in_summary_block) and ("逐步解释版" in t)
            in_step_block = in_l2_step_block
            continue

        if sname == "Heading 3":
            if in_summary_block or in_l2_step_block:
                continue
            in_step_block = ("逐步解释版" in t)
            continue

        if sname == "Heading 4":
            continue

        if in_step_block or in_summary_block:
            if t.startswith("（提示：多意识体体验本身不等同于精神疾病"):
                continue
            if RE_BLANK_MARKER.match(t) or (t == "" and has_page_break(p._p)):
                in_step_block = False
                if RE_BLANK_MARKER.match(t):
                    in_summary_block = False
                    in_l2_step_block = False
                continue
            _apply_step_rail_and_kaiti_to_paragraph(p, normal_style)
            styled_count += 1
            if has_page_break(p._p):
                in_step_block = False
                in_l2_step_block = False

    return styled_count


# ---------------------------------------------------------------------------
# 新增模块 H（v9）：封面严格占 1 页（a 页）+ 仅封面节保留 <w:titlePg/>
# ---------------------------------------------------------------------------

def tighten_cover_and_fix_titlepg(doc) -> dict:
    """
    1. 遍历全书所有 <w:sectPr>：
       - 第 1 个分节（封面节，index == 0）：保留/启用 <w:titlePg/>，并清空其首页页眉，
         防止顶部三栏页眉表占用封面空间；
       - 从第 2 个分节起（index >= 1）：一律移除 <w:titlePg/>，确保各章首页正常显示三栏页眉表。
    2. 收紧封面内部空段落行距，确保封面全部内容（含底部“修订时间”）稳稳落在物理第 1 页（a 页），
       紧接着在物理第 2 页（b 页）放置居中“（有意留空）”，使 00.000 严格从物理第 3 页（c 页）起节。
    """
    stats = {"titlepg_removed": 0, "cover_spacers_tightened": 0}

    # 1) 全书 <w:sectPr> 处理（含段落内 sectPr 与 body 末尾 sectPr）
    all_sectprs = doc.element.body.findall(f".//{qn('w:sectPr')}")
    for idx, sp in enumerate(all_sectprs):
        tp = sp.find(qn("w:titlePg"))
        if idx == 0:
            if tp is None:
                sp.append(OxmlElement("w:titlePg"))
        else:
            if tp is not None:
                sp.remove(tp)
                stats["titlepg_removed"] += 1

    # 清空第 1 节首页页眉（隐藏封面第 1 页顶部三栏页眉表）
    if len(doc.sections) > 0:
        sec0 = doc.sections[0]
        sec0.different_first_page_header_footer = True
        fh = sec0.first_page_header
        fh.is_linked_to_previous = False
        fh_el = fh._element
        for child in list(fh_el):
            fh_el.remove(child)
        empty_hp = OxmlElement("w:p")
        collapse_control_paragraph(empty_hp)
        fh_el.append(empty_hp)

    # 2) 收紧封面内空段落 + 幂等重建唯一封面背面（b 页，物理第 2 页）
    # 适配新架构封面：自动定位封面最后一段有效正文（含“修订时间”及其下方“紧急情况下请点击此处翻到00.002”等提示行）
    first_h1_idx = None
    cover_last_text_idx = None
    for idx, p in enumerate(doc.paragraphs):
        if p.style.name == "Heading 1":
            first_h1_idx = idx
            break
        t = p.text.strip()
        if t and not RE_BLANK_MARKER.match(t):
            cover_last_text_idx = idx

    if first_h1_idx is not None and cover_last_text_idx is not None:
        # 压缩封面正文区（0..cover_last_text_idx）内所有空段落，并剥离封面正文内误嵌的分页符，确保全部封面内容稳稳落在第 1 页（a 页）
        for idx in range(0, cover_last_text_idx + 1):
            p = doc.paragraphs[idx]
            strip_page_breaks_in_paragraph(p._p)
            remove_page_break_before(p._p)
            if not p.text.strip():
                pPr = p._p.get_or_add_pPr()
                sp = pPr.find(qn("w:spacing"))
                if sp is not None:
                    pPr.remove(sp)
                sp = OxmlElement("w:spacing")
                sp.set(qn("w:before"), "0")
                sp.set(qn("w:after"), "0")
                sp.set(qn("w:line"), "200")  # 10pt
                sp.set(qn("w:lineRule"), "exact")
                pPr.append(sp)
                stats["cover_spacers_tightened"] += 1

        cover_end_p = doc.paragraphs[cover_last_text_idx]
        first_h1_p = doc.paragraphs[first_h1_idx]

        # 扫描 cover_end_p 之后、first_h1 之前的所有节点，保存封面 <w:sectPr> 副本并清理全部旧空段/分页符/旧留空
        saved_cover_sectPr = None
        cur = cover_end_p._p.getnext()
        while cur is not None and cur is not first_h1_p._p:
            nxt = cur.getnext()
            if cur.tag == qn("w:p") and has_sectpr(cur):
                sp_node = cur.find(f"{qn('w:pPr')}/{qn('w:sectPr')}")
                if sp_node is not None:
                    saved_cover_sectPr = deepcopy(sp_node)
                remove_element(cur)
            elif cur.tag == qn("w:p"):
                txt = get_p_text(cur)
                if txt == "" or RE_BLANK_MARKER.match(txt):
                    remove_element(cur)
            elif cur.tag == qn("w:tbl"):
                t_txt = get_p_text(cur)
                rows = cur.findall(qn("w:tr"))
                if len(rows) == 1 and RE_BLANK_MARKER.match(t_txt):
                    remove_element(cur)
            cur = nxt

        # 重建唯一一页封面背面（b 页，物理第 2 页）：1×1 无边框垂直居中表格，确保“（有意留空）”精确居于页面正中
        cover_body_h = _default_body_height_pt(doc)
        if saved_cover_sectPr is not None:
            # 先在 first_h1 前放一个 1pt 封面分节符段落，再将 1×1 居中表格插在该分节符段落之前
            sect_p = OxmlElement("w:p")
            pPr_s = OxmlElement("w:pPr")
            pPr_s.append(saved_cover_sectPr)
            sect_p.append(pPr_s)
            collapse_control_paragraph(sect_p)
            first_h1_p._p.addprevious(sect_p)
            insert_full_blank_page_before(doc, sect_p, body_height_pt=cover_body_h)
        else:
            # 若封面与前言共用同一节，则在首个 Heading 1 上设置 pageBreakBefore，确保 00.000 从物理第 3 页（c 页）起节
            set_page_break_before(first_h1_p._p)
            insert_full_blank_page_before(doc, first_h1_p._p, body_height_pt=cover_body_h)

    return stats


def sync_rev_date_and_c09_punct(doc) -> int:
    """
    1) 从封面提取 `修订时间：YYYY/MM/DD`，同步统一 `00.005` 修订记录中的日期；
    2) 在 `08.002` 图卡 C-09 适用状态的 `暂时换不回去` 与 `撑不住` 之间补一个顿号 `、`。
    """
    fixed = 0
    cover_date = None
    for p in doc.paragraphs[:25]:
        m = re.search(r"修订时间[：:]\s*(\d{4}/\d{1,2}/\d{1,2})", p.text)
        if m:
            cover_date = m.group(1)
            break

    in_00005 = False
    for p in doc.paragraphs:
        t = p.text.strip()
        if p.style.name == "Heading 2":
            in_00005 = ("修订记录" in t)
            continue
        if in_00005 and cover_date and "REV01" in t:
            m_old = re.search(r"(<未定>\s*)?(\d{4}/\d{1,2}/\d{1,2}|\?{4}/\?{2}/\?{2})", t)
            if m_old and m_old.group(2) != cover_date:
                _replace_text_in_runs_preserve_fmt(p, m_old.group(0), cover_date)
                fixed += 1

        # 图卡 C-09：若“撑不住”紧跟在“暂时换不回去”（或 EQ 域）后且前面缺少顿号，则补“、”
        if "撑不住" in t and "呼叫日常成员或保护者" in t:
            for r in p.runs:
                if r.text.startswith("撑不住"):
                    r.text = "、" + r.text
                    fixed += 1
                    break
                elif "暂时换不回去撑不住" in r.text:
                    r.text = r.text.replace("暂时换不回去撑不住", "暂时换不回去、撑不住")
                    fixed += 1
                    break

    return fixed


def collect_h2_units(doc):
    paras = list(doc.paragraphs)
    h2_indices = [i for i, p in enumerate(paras) if p.style.name == "Heading 2" and p.text.strip()]

    units = []
    for k, idx in enumerate(h2_indices):
        h2_p = paras[idx]
        start_el = h2_p._p
        h1_title = None
        for b in range(idx - 1, max(-1, idx - 6), -1):
            pb = paras[b]
            if has_sectpr(pb._p):
                break
            if pb.style.name == "Heading 1":
                start_el = pb._p
                h1_title = pb.text.strip()
                break
            if pb.text.strip():
                break

        units.append({
            "index": k,
            "h2_p": h2_p,
            "title": h2_p.text.strip().replace("\n", " "),
            "h1_title": h1_title,
            "start_el": start_el,
            "end_before_el": None,
            "has_sect_break_after": False,
        })

    for k in range(len(units) - 1):
        next_start = units[k + 1]["start_el"]
        prev = _prev_content_sibling(next_start)
        if prev is not None and prev.tag == qn("w:p") and has_sectpr(prev):
            units[k]["end_before_el"] = prev
            units[k]["has_sect_break_after"] = True
        else:
            units[k]["end_before_el"] = next_start
            units[k]["has_sect_break_after"] = False

    return units


def normalize_existing_blank_markers_and_h2_breaks(doc):
    stats = {
        "stripped_h2_end_markers": 0,
        "stripped_old_blank_pages": 0,
        "stripped_glued_tbl_rows": 0,
        "stripped_empty_headings": 0,
        "split_nonempty_sectpr": 0,
        "stripped_embedded_pb": 0,
        "normalized_other_markers": 0,
    }

    # 兜底清洗：遍历全书多行 <w:tbl>（行数 > 1），若末行纯文本匹配“（有意留空）”则移除粘连行，恢复干净数据表
    for tbl_el in list(doc.element.body.findall(qn("w:tbl"))):
        rows = tbl_el.findall(qn("w:tr"))
        while len(rows) > 1:
            last_tr = rows[-1]
            if RE_BLANK_MARKER.match(get_p_text(last_tr)):
                tbl_el.remove(last_tr)
                stats["stripped_glued_tbl_rows"] += 1
                rows = tbl_el.findall(qn("w:tr"))
            else:
                break

    # 剥离所有 <w:sectPr> 段落内残留的 <w:br w:type="page"/>，并将挂载在非空正文段落上的 <w:sectPr> 拆分为独立 1pt 空分节段
    # （彻底根除“非空末段+sectPr+分页符”被压成 1pt 或双分页吐出空白页的问题，如新架构 00.007 末段与 07 末段）
    for p_el in list(doc.element.body.findall(qn("w:p"))):
        if not has_sectpr(p_el):
            continue
        if strip_page_breaks_in_paragraph(p_el):
            stats["stripped_embedded_pb"] += 1
        txt = get_p_text(p_el)
        if txt and not RE_BLANK_MARKER.match(txt):
            pPr = p_el.find(qn("w:pPr"))
            sp_node = pPr.find(qn("w:sectPr")) if pPr is not None else None
            if sp_node is not None:
                pPr.remove(sp_node)
                sect_p = OxmlElement("w:p")
                pPr_s = OxmlElement("w:pPr")
                pPr_s.append(sp_node)
                sect_p.append(pPr_s)
                collapse_control_paragraph(sect_p)
                p_el.addnext(sect_p)
                stats["split_nonempty_sectpr"] += 1

    # 清理误套了 Heading 1-4 样式的空段落（防止产生无字空页或导致 PDF 定位标题崩溃）
    for p in list(doc.paragraphs):
        if p.style.name in ("Heading 1", "Heading 2", "Heading 3", "Heading 4"):
            if not p.text.strip():
                if has_sectpr(p._p):
                    p.style = doc.styles["Normal"]
                    collapse_control_paragraph(p._p)
                else:
                    remove_element(p._p)
                stats["stripped_empty_headings"] += 1
                continue
        if p.style.name in ("Heading 1", "Heading 2"):
            strip_page_breaks_in_paragraph(p._p)

    units = collect_h2_units(doc)
    body = doc.element.body
    body_sectPr = body.find(qn("w:sectPr"))

    for k, u in enumerate(units):
        anchor = u["end_before_el"] if u["end_before_el"] is not None else body_sectPr
        if anchor is None:
            continue

        cur = _prev_content_sibling(anchor)
        while cur is not None and cur is not u["start_el"]:
            if cur.tag == qn("w:tbl"):
                t_txt = get_p_text(cur)
                rows = cur.findall(qn("w:tr"))
                if len(rows) == 1 and RE_BLANK_MARKER.match(t_txt):
                    nxt = cur.getprevious()
                    remove_element(cur)
                    stats["stripped_old_blank_pages"] += 1
                    cur = nxt
                    continue
                break
            if cur.tag != qn("w:p") or has_sectpr(cur):
                break
            txt = get_p_text(cur)
            if txt == "" or RE_BLANK_MARKER.match(txt):
                nxt = cur.getprevious()
                if RE_BLANK_MARKER.match(txt):
                    stats["stripped_h2_end_markers"] += 1
                remove_element(cur)
                cur = nxt
            else:
                if strip_page_breaks_in_paragraph(cur):
                    stats["stripped_embedded_pb"] += 1
                break

        if k < len(units) - 1:
            if u["has_sect_break_after"]:
                # 若分节符挂载在旧的“（有意留空）”段落上，先清空文字并还原为空分节段，留待 Pass 2 按实测奇偶决定是否补空白页
                if RE_BLANK_MARKER.match(get_p_text(anchor)):
                    for r in list(anchor.findall(qn("w:r"))):
                        anchor.remove(r)
                    pPr_a = anchor.find(qn("w:pPr"))
                    if pPr_a is not None:
                        pbb_a = pPr_a.find(qn("w:pageBreakBefore"))
                        if pbb_a is not None:
                            pPr_a.remove(pbb_a)
                    stats["stripped_h2_end_markers"] += 1
                collapse_control_paragraph(anchor)
                # 严禁分节符后的下一标题同时带 <w:pageBreakBefore/>，防止双分页吐出空白页
                remove_page_break_before(units[k + 1]["start_el"])
            else:
                # 直接在下一二级块的起始标题（Heading 1 或 Heading 2）上写入 <w:pageBreakBefore/>，杜绝独立 1pt 分页段落溢出
                set_page_break_before(units[k + 1]["start_el"])

    for p in doc.paragraphs:
        t = p.text.strip()
        if RE_BLANK_MARKER.match(t):
            format_existing_blank_marker_p(p)
            stats["normalized_other_markers"] += 1

    return stats


# ---------------------------------------------------------------------------
# PDF 精确版面测算
# ---------------------------------------------------------------------------

def _norm_key(s: str) -> str:
    return re.sub(r"[\s·•：:（）()【】\[\]、/—\-]+", "", s)


def _extract_large_heading_text(page, footer_safe_bottom_pt: float = FOOTER_SAFE_BOTTOM_PT) -> str:
    h = float(page.height)
    chars = [
        c for c in page.chars
        if HEADER_SAFE_TOP_PT <= float(c["top"]) <= (h - footer_safe_bottom_pt)
        and float(c.get("size", 0)) >= HEADING_FONT_MIN_PT
    ]
    return _norm_key("".join(c["text"] for c in chars))


def _measure_page_body_bottom_pt(page, footer_safe_bottom_pt: float = FOOTER_SAFE_BOTTOM_PT) -> float:
    h = float(page.height)
    top_bound = HEADER_SAFE_TOP_PT
    bot_bound = h - footer_safe_bottom_pt
    max_y = top_bound

    for c in page.chars:
        if not c.get("text", "").strip():
            continue
        ct = float(c["top"])
        cb = float(c["bottom"])
        if ct >= top_bound and cb <= bot_bound:
            if cb > max_y:
                max_y = cb

    for obj_list in (page.lines, page.rects):
        for o in obj_list:
            ot = float(o["top"])
            ob = float(o["bottom"])
            if ot >= top_bound and ob <= bot_bound:
                if ob > max_y:
                    max_y = ob

    return max_y


def measure_h2_layout_from_pdf(pdf_path: Path, units: list, footer_safe_bottom_pt: float = FOOTER_SAFE_BOTTOM_PT) -> dict:
    with pdfplumber.open(str(pdf_path)) as pdf:
        total_pages = len(pdf.pages)
        if total_pages == 0:
            raise RuntimeError("参考 PDF 为空，无法测算分页。")

        page_h = float(pdf.pages[0].height)
        body_bottom_pt = page_h - footer_safe_bottom_pt
        body_height_pt = body_bottom_pt - HEADER_SAFE_TOP_PT

        heading_texts = [_extract_large_heading_text(p, footer_safe_bottom_pt) for p in pdf.pages]
        page_norm_texts = [_norm_key(p.extract_text() or "") for p in pdf.pages]

        # 先尝试严格单调顺序扫描（适用于由当前版本 *_待测量.docx 最新导出的 WPS ref.pdf）
        start_pages = []
        cursor = 0
        monotonic_ok = True
        for u in units:
            keys = []
            if u["h1_title"]:
                k1 = _norm_key(u["h1_title"])
                if len(k1) >= 4:
                    keys.append(k1[:10])
            k2 = _norm_key(u["title"])
            if k2:
                keys.append(k2[:10])
                if len(k2) >= 5:
                    keys.append(k2[:5])

            found = None
            for p_idx in range(cursor, total_pages):
                ht = heading_texts[p_idx]
                if any(key and key in ht for key in keys):
                    found = p_idx
                    break

            if found is None:
                for p_idx in range(cursor, total_pages):
                    ft = page_norm_texts[p_idx]
                    if any(key and key in ft for key in keys):
                        found = p_idx
                        break

            if found is None:
                monotonic_ok = False
                break

            start_pages.append(found)
            cursor = found + 1

        # 收集每个 H2 单元内部下属的 Heading 3 段落，以便在参考 PDF 中定位相对页偏移（用于精确重建静态目录页码）
        unit_h3_map = {k: [] for k in range(len(units))}
        cur_u_idx = -1
        h2_el_to_k = {id(u["h2_p"]._p): k for k, u in enumerate(units)}
        for p in units[0]["h2_p"].part.document.paragraphs if units else []:
            if id(p._p) in h2_el_to_k:
                cur_u_idx = h2_el_to_k[id(p._p)]
            elif cur_u_idx >= 0 and p.style and p.style.name == "Heading 3":
                t3 = p.text.strip()
                if t3 and t3 != "目录":
                    unit_h3_map[cur_u_idx].append(p)

        h3_rel_offsets = {}
        results = []

        if monotonic_ok:
            for k, u in enumerate(units):
                sp = start_pages[k]
                raw_ep = (start_pages[k + 1] - 1) if k + 1 < len(units) else (total_pages - 1)
                ep = max(sp, raw_ep)
                while ep > sp and not page_norm_texts[ep]:
                    ep -= 1
                content_pages = ep - sp + 1
                content_bottom = _measure_page_body_bottom_pt(pdf.pages[ep], footer_safe_bottom_pt)
                remaining_pt = max(0.0, body_bottom_pt - content_bottom)

                h3_cursor = sp
                for h3_p in unit_h3_map.get(k, []):
                    k3 = _norm_key(h3_p.text.strip())
                    search_keys = [k3[:12], k3[:6]] if len(k3) >= 6 else [k3]
                    found_h3 = h3_cursor
                    for p_i in range(h3_cursor, ep + 1):
                        if any(sk and sk in page_norm_texts[p_i] for sk in search_keys):
                            found_h3 = p_i
                            break
                    h3_rel_offsets[id(h3_p._p)] = max(0, min(content_pages - 1, found_h3 - sp))
                    h3_cursor = found_h3

                results.append({
                    "index": k,
                    "title": u["title"],
                    "start_page_0": sp,
                    "end_page_0": ep,
                    "raw_end_page_0": raw_ep,
                    "content_pages": content_pages,
                    "remaining_pt": remaining_pt,
                    "remaining_lines": remaining_pt / LINE_HEIGHT_PT,
                })
        else:
            # 兼容章节重组后的跨页查找模式（例如将原 01..07 各章章末汇总独立为第 08 章时复用既有 WPS 参考 PDF）：
            # 先按参考 PDF 中所有真实 H2 起始页切出独立块 (sp, ep)，再按标题/序号一对一映射并核算微调增量。
            pdf_h2_starts = []
            for p_idx in range(2, total_pages):
                ht = heading_texts[p_idx]
                if not ht:
                    continue
                # 识别含 0X.00Y 二级标题特征的起始页
                raw_txt = pdf.pages[p_idx].extract_text() or ""
                if re.search(r"(?:^|\n)\s*(?:0[0-9]|10)\.\d{3}\.", raw_txt):
                    pdf_h2_starts.append(p_idx)

            pdf_blocks = []
            for b_i, sp in enumerate(pdf_h2_starts):
                raw_ep = (pdf_h2_starts[b_i + 1] - 1) if b_i + 1 < len(pdf_h2_starts) else (total_pages - 1)
                ep = max(sp, raw_ep)
                while ep > sp and not page_norm_texts[ep]:
                    ep -= 1
                c_bot = _measure_page_body_bottom_pt(pdf.pages[ep], footer_safe_bottom_pt)
                rem_pt = max(0.0, body_bottom_pt - c_bot)
                pdf_blocks.append({
                    "sp": sp,
                    "ep": ep,
                    "raw_ep": raw_ep,
                    "ht": heading_texts[sp],
                    "ft": page_norm_texts[sp],
                    "content_pages": ep - sp + 1,
                    "remaining_pt": rem_pt,
                    "used": False,
                })

            summary_pdf_blocks = [b for b in pdf_blocks if "本章逐步解释版汇总" in b["ht"] or "本章逐步解释版汇总" in b["ft"]]
            summary_cn_map = {"一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "七": 6}

            for k, u in enumerate(units):
                t_raw = u["title"]
                k2 = _norm_key(t_raw)
                matched_blk = None

                # 1) 新增的 08.000 专章一页式使用说明与导航
                if "本章使用说明与速查导航" in t_raw:
                    sp_val = 2 if k == 0 else results[-1]["end_page_0"] + 1
                    rem_pt = 6.5 * LINE_HEIGHT_PT
                    results.append({
                        "index": k,
                        "title": t_raw,
                        "start_page_0": sp_val,
                        "end_page_0": sp_val,
                        "raw_end_page_0": sp_val,
                        "content_pages": 1,
                        "remaining_pt": rem_pt,
                        "remaining_lines": rem_pt / LINE_HEIGHT_PT,
                    })
                    for h3_p in unit_h3_map.get(k, []):
                        h3_rel_offsets[id(h3_p._p)] = 0
                    continue

                # 2) 独立第 08 章中的第 X 章汇总 -> 对应旧版参考 PDF 第 X 个章末汇总块
                m_sum = re.match(r"^第([一二三四五六七])章汇总[：:]", t_raw)
                if m_sum and summary_cn_map[m_sum.group(1)] < len(summary_pdf_blocks):
                    matched_blk = summary_pdf_blocks[summary_cn_map[m_sum.group(1)]]
                    matched_blk["used"] = True
                else:
                    # 3) 常规 H2 按标题前缀匹配未使用的 PDF 块
                    s_keys = [k2[:10]] + ([k2[:5]] if len(k2) >= 5 else [])
                    for blk in pdf_blocks:
                        if blk["used"]:
                            continue
                        if any(sk and (sk in blk["ht"] or sk in blk["ft"]) for sk in s_keys):
                            matched_blk = blk
                            blk["used"] = True
                            break

                if matched_blk is None:
                    raise RuntimeError(f"无法在参考 PDF 中匹配二级标题 [{u['index']}]：{t_raw}")

                sp = matched_blk["sp"]
                ep = matched_blk["ep"]
                cp = matched_blk["content_pages"]
                rem_pt = matched_blk["remaining_pt"]

                # 核算本次直接修改修订版新增文本的版面高度增量
                if "意见" in t_raw and "建议" in t_raw:
                    rem_pt = max(0.0, rem_pt - 2.0 * LINE_HEIGHT_PT)
                elif "法律声明" in t_raw:
                    rem_pt = max(0.0, rem_pt - 3.3 * LINE_HEIGHT_PT)
                elif "本协议使用与裁剪说明" in t_raw:
                    rem_pt = max(0.0, rem_pt - 1.0 * LINE_HEIGHT_PT)
                elif "修订记录与发行说明" in t_raw:
                    rem_pt = max(0.0, rem_pt - 1.0 * LINE_HEIGHT_PT)
                elif m_sum and m_sum.group(1) == "四":
                    rem_pt = max(0.0, rem_pt - 2.2 * LINE_HEIGHT_PT)
                elif u["h1_title"] and "并发精神与心理" in u["h1_title"] and "本章使用说明" in t_raw:
                    # 04.000 新增“重要前提与适用边界说明”（H3 + 两段正文 ≈ 196pt）
                    if rem_pt >= 196.0:
                        rem_pt = rem_pt - 196.0
                    else:
                        cp += 1
                        rem_pt = max(0.0, body_height_pt - (196.0 - rem_pt))
                elif "快速导航与全书索引" in t_raw:
                    # 00.007.002 标准速查表新增“第八章（08）”入口行（约 88pt），将末页推入新页（15->16 / 11->12）
                    if rem_pt < 88.0:
                        cp += 1
                        rem_pt = max(0.0, body_height_pt - (88.0 - rem_pt))
                    else:
                        rem_pt -= 88.0

                h3_cursor = sp
                for h3_p in unit_h3_map.get(k, []):
                    k3 = _norm_key(h3_p.text.strip())
                    search_keys = [k3[:12], k3[:6]] if len(k3) >= 6 else [k3]
                    found_h3 = h3_cursor
                    for p_i in range(h3_cursor, ep + 1):
                        if any(sk and sk in page_norm_texts[p_i] for sk in search_keys):
                            found_h3 = p_i
                            break
                    h3_rel_offsets[id(h3_p._p)] = max(0, min(cp - 1, found_h3 - sp))
                    h3_cursor = found_h3

                results.append({
                    "index": k,
                    "title": t_raw,
                    "start_page_0": (2 if k == 0 else sp),
                    "end_page_0": ep,
                    "raw_end_page_0": matched_blk["raw_ep"],
                    "content_pages": cp,
                    "remaining_pt": rem_pt,
                    "remaining_lines": rem_pt / LINE_HEIGHT_PT,
                })

        return {
            "total_pages": total_pages,
            "page_height_pt": page_h,
            "body_height_pt": body_height_pt,
            "units": results,
            "h3_rel_offsets": h3_rel_offsets,
        }


def _to_roman(n: int, upper: bool = True) -> str:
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


def _to_alpha(n: int, upper: bool = False) -> str:
    n = max(1, n)
    idx = (n - 1) % 26
    rep = (n - 1) // 26 + 1
    ch = chr((ord("A") if upper else ord("a")) + idx)
    return ch * rep


def _format_sect_page_num(local_num: int, fmt: str) -> str:
    if fmt == "lowerLetter":
        return _to_alpha(local_num, upper=False)
    if fmt == "upperLetter":
        return _to_alpha(local_num, upper=True)
    if fmt == "lowerRoman":
        return _to_roman(local_num, upper=False)
    if fmt == "upperRoman":
        return _to_roman(local_num, upper=True)
    return str(max(1, local_num))


def rebuild_cached_toc_sdt(doc, unit_phys_starts: dict, h3_rel_offsets: dict) -> int:
    """
    根据 Pass 2 补齐偶数空白页后的最终物理页码与各分节页码格式（a..z / i..xii / 1..N / I..XX），
    重建 <w:sdt> 内置静态目录缓存（H1~H3）并绑定标准 _Toc 书签，确保无需手动 F9 即可在任何阅读器中显示精确目录。
    """
    body = doc.element.body
    sdt = body.find(qn("w:sdt"))
    if sdt is None:
        return 0
    sdt_content = sdt.find(qn("w:sdtContent"))
    if sdt_content is None:
        return 0

    # 1) 解析文档各分节的 pgNumType（fmt 与 start）
    sect_defs = []
    for child in body:
        if child.tag == qn("w:p"):
            sp = child.find(f"{qn('w:pPr')}/{qn('w:sectPr')}")
            if sp is not None:
                sect_defs.append(sp)
        elif child.tag == qn("w:sectPr"):
            sect_defs.append(child)

    sect_fmt_list = []
    cur_fmt = "decimal"
    for sp in sect_defs:
        pgn = sp.find(qn("w:pgNumType"))
        fmt = cur_fmt
        start_val = None
        if pgn is not None:
            if pgn.get(qn("w:fmt")):
                fmt = pgn.get(qn("w:fmt"))
            if pgn.get(qn("w:start")) is not None:
                start_val = int(pgn.get(qn("w:start")))
        cur_fmt = fmt
        sect_fmt_list.append((fmt, start_val))

    # 2) 遍历 body 顶层段落，收集全部实际 H1/H2/H3 标题、编号、书签与格式化页码
    toc_style_map = {1: "22", 2: "25", 3: "15"}
    sec_idx = 0
    sec_anchor_phys = 1
    sec_anchor_num = sect_fmt_list[0][1] if (sect_fmt_list and sect_fmt_list[0][1] is not None) else 1
    pending_reset_start = None

    ch_cnt = -1
    h2_cnt = -1
    h3_cnt = -1
    cur_h2_phys = 3
    next_bm_id = 810000
    entries = []

    # 映射每个 H1 起始元素到紧随其后的首 H2 物理起始页
    for child in body:
        if child.tag != qn("w:p"):
            continue
        ps = child.find(f"{qn('w:pPr')}/{qn('w:pStyle')}")
        sid = ps.get(qn("w:val")) if ps is not None else ""

        if sid in ("2", "4", "5"):
            txt = get_p_text(child)
            if txt and txt != "目录":
                if sid == "2":
                    ch_cnt += 1
                    h2_cnt = -1
                    h3_cnt = -1
                    lvl = 1
                    code_prefix = f"{ch_cnt:02d}. "
                    phys_p = unit_phys_starts.get(id(child), cur_h2_phys)
                    cur_h2_phys = phys_p
                elif sid == "4":
                    h2_cnt += 1
                    h3_cnt = -1
                    lvl = 2
                    code_prefix = f"{ch_cnt:02d}.{h2_cnt:03d}. "
                    phys_p = unit_phys_starts.get(id(child), cur_h2_phys)
                    cur_h2_phys = phys_p
                else:
                    h3_cnt += 1
                    lvl = 3
                    code_prefix = f"{ch_cnt:02d}.{h2_cnt:03d}.{h3_cnt:03d}. "
                    phys_p = cur_h2_phys + h3_rel_offsets.get(id(child), 0)

                if pending_reset_start is not None:
                    sec_anchor_phys = phys_p
                    sec_anchor_num = pending_reset_start
                    pending_reset_start = None

                cur_sec_fmt = sect_fmt_list[min(sec_idx, len(sect_fmt_list) - 1)][0] if sect_fmt_list else "decimal"
                local_p = sec_anchor_num + max(0, phys_p - sec_anchor_phys)
                page_label = _format_sect_page_num(local_p, cur_sec_fmt)

                # 确保标题上有干净唯一的 _Toc 书签
                bm_name = None
                for bm in child.findall(qn("w:bookmarkStart")):
                    nm = bm.get(qn("w:name")) or ""
                    if nm.startswith("_Toc"):
                        bm_name = nm
                        break
                if not bm_name:
                    next_bm_id += 1
                    bm_name = f"_TocPREP{next_bm_id}"
                    bms = OxmlElement("w:bookmarkStart")
                    bms.set(qn("w:id"), str(next_bm_id))
                    bms.set(qn("w:name"), bm_name)
                    bme = OxmlElement("w:bookmarkEnd")
                    bme.set(qn("w:id"), str(next_bm_id))
                    pPr = child.find(qn("w:pPr"))
                    if pPr is not None:
                        pPr.addnext(bms)
                    else:
                        child.insert(0, bms)
                    child.append(bme)

                entries.append((lvl, code_prefix, txt, bm_name, page_label))

        if has_sectpr(child):
            sec_idx += 1
            if sec_idx < len(sect_fmt_list):
                _, st_val = sect_fmt_list[sec_idx]
                if st_val is not None:
                    pending_reset_start = st_val

    if not entries:
        return 0

    # 3) 保留 sdtContent 首段（“目录” + TOC 域起始与 separate），重建所有目录条目段落并在末段闭合 TOC 域
    old_ps = sdt_content.findall(qn("w:p"))
    if not old_ps:
        return 0
    header_p = deepcopy(old_ps[0])
    # 确保 header_p 内含 TOC begin..separate
    if "TOC" not in "".join(it.text or "" for it in header_p.findall(f".//{qn('w:instrText')}")):
        for ft, itxt in (("begin", None), (None, 'TOC \\o "1-3" \\h \\u '), ("separate", None)):
            r = OxmlElement("w:r")
            if ft:
                fc = OxmlElement("w:fldChar")
                fc.set(qn("w:fldCharType"), ft)
                r.append(fc)
            else:
                it = OxmlElement("w:instrText")
                it.set(qn("xml:space"), "preserve")
                it.text = itxt
                r.append(it)
            header_p.append(r)

    for child in list(sdt_content):
        sdt_content.remove(child)
    sdt_content.append(header_p)

    def _mono_rpr():
        rPr = OxmlElement("w:rPr")
        rf = OxmlElement("w:rFonts")
        rf.set(qn("w:hint"), "default")
        rf.set(qn("w:ascii"), "Adwaita Mono")
        rf.set(qn("w:hAnsi"), "Adwaita Mono")
        rf.set(qn("w:cs"), "Adwaita Mono")
        rPr.append(rf)
        return rPr

    def _fld_r(ftype: str):
        r = OxmlElement("w:r")
        r.append(_mono_rpr())
        fc = OxmlElement("w:fldChar")
        fc.set(qn("w:fldCharType"), ftype)
        r.append(fc)
        return r

    def _instr_r(text: str):
        r = OxmlElement("w:r")
        r.append(_mono_rpr())
        it = OxmlElement("w:instrText")
        it.set(qn("xml:space"), "preserve")
        it.text = text
        r.append(it)
        return r

    def _txt_r(text: str):
        r = OxmlElement("w:r")
        r.append(_mono_rpr())
        t = OxmlElement("w:t")
        t.set(qn("xml:space"), "preserve")
        t.text = text
        r.append(t)
        return r

    for idx_e, (lvl, code_prefix, title_txt, bm_name, page_label) in enumerate(entries):
        p = OxmlElement("w:p")
        pPr = OxmlElement("w:pPr")
        ps = OxmlElement("w:pStyle")
        ps.set(qn("w:val"), toc_style_map[lvl])
        pPr.append(ps)
        tabs = OxmlElement("w:tabs")
        tab = OxmlElement("w:tab")
        tab.set(qn("w:val"), "right")
        tab.set(qn("w:leader"), "dot")
        tab.set(qn("w:pos"), "9356")
        tabs.append(tab)
        pPr.append(tabs)
        pPr.append(_mono_rpr())
        p.append(pPr)

        # 外层 HYPERLINK \l _Toc...
        p.append(_fld_r("begin"))
        p.append(_instr_r(f" HYPERLINK \\l {bm_name} "))
        p.append(_fld_r("separate"))
        p.append(_txt_r(code_prefix))
        p.append(_txt_r(title_txt))

        r_tab = OxmlElement("w:r")
        r_tab.append(_mono_rpr())
        r_tab.append(OxmlElement("w:tab"))
        p.append(r_tab)

        # 内层 PAGEREF _Toc... \h
        p.append(_fld_r("begin"))
        p.append(_instr_r(f" PAGEREF {bm_name} \\h "))
        p.append(_fld_r("separate"))
        p.append(_txt_r(page_label))
        p.append(_fld_r("end"))

        # 闭合 HYPERLINK
        p.append(_fld_r("end"))

        # 最后一个条目闭合外层 TOC 域
        if idx_e == len(entries) - 1:
            p.append(_fld_r("end"))

        sdt_content.append(p)

    return len(entries)


# ---------------------------------------------------------------------------
# Pass 2：严格“奇数页起节、偶数页收尾”与防溢出“（有意留空）”注入
# ---------------------------------------------------------------------------

def apply_intentional_blank_mechanism(doc, layout_info: dict):
    units = collect_h2_units(doc)
    body = doc.element.body
    body_sectPr = body.find(qn("w:sectPr"))
    body_height_pt = layout_info["body_height_pt"]

    cursor_page = (layout_info["units"][0]["start_page_0"] + 1) if layout_info["units"] else 3
    trailing_labels_added = 0
    blank_pages_added = 0
    audit_log = []
    unit_phys_starts = {}

    for k, (u, m) in enumerate(zip(units, layout_info["units"])):
        content_pages = m.get("content_pages", m["end_page_0"] - m["start_page_0"] + 1)
        phys_start = cursor_page
        phys_end = phys_start + content_pages - 1
        unit_phys_starts[id(u["h2_p"]._p)] = phys_start
        if u["start_el"] is not None:
            unit_phys_starts[id(u["start_el"])] = phys_start
        rem_lines = m["remaining_lines"]
        rem_pt = m["remaining_pt"]

        anchor = u["end_before_el"] if u["end_before_el"] is not None else body_sectPr
        insert_point = anchor
        if insert_point is not None:
            prev = _prev_content_sibling(insert_point)
            if prev is not None and is_empty_or_pb_only_p(prev) and has_page_break(prev):
                insert_point = prev

        # 规则 1：末页剩余留白 > 4 行（留足 48pt 底部安全余量，防止 EQ 注音撑高行距把留空顶到裁切线）
        added_tail = False
        if rem_lines > MIN_BLANK_LINES and (rem_pt - LINE_HEIGHT_PT) > 54.0 and insert_point is not None:
            sb_pt = max(6.0, (rem_pt - LINE_HEIGHT_PT) / 2.0 - 8.0)
            sb_pt = min(sb_pt, max(6.0, rem_pt - LINE_HEIGHT_PT - 48.0))
            insert_point.addprevious(make_centered_blank_p(BLANK_LABEL, space_before_pt=sb_pt))
            trailing_labels_added += 1
            added_tail = True

        # 规则 2：双面打印防同纸（包含最后一个二级块在内，凡结束于物理奇数页均补一整页带“（有意留空）”的偶数页）
        added_page = False
        if (phys_end % 2 == 1) and insert_point is not None:
            insert_full_blank_page_before(doc, insert_point, body_height_pt)
            blank_pages_added += 1
            added_page = True

        final_end = phys_end + (1 if added_page else 0)
        cursor_page = final_end + 1
        h1_warn = ""
        if u["h1_title"] and (phys_start % 2 != 1):
            h1_warn = f" [⚠️ 奇偶错位警告：一级章「{u['h1_title']}」落在物理偶数页 P{phys_start}！]"
            print(f"警告：{h1_warn.strip()}", file=sys.stderr)
        audit_log.append(
            f"  [{k:02d}] P{phys_start:03d}-P{final_end:03d} ({'OK' if phys_start%2==1 and final_end%2==0 else 'WARN'}) "
            f"| 末页留白 {rem_lines:4.1f} 行 | 页尾留空={'是' if added_tail else '否'} "
            f"| 补偶数空白页={'是' if added_page else '否'} | {u['title'][:26]}{h1_warn}"
        )

    toc_rebuilt = rebuild_cached_toc_sdt(doc, unit_phys_starts, layout_info.get("h3_rel_offsets", {}))

    return {
        "trailing_labels_added": trailing_labels_added,
        "blank_pages_added": blank_pages_added,
        "final_total_pages": cursor_page - 1,
        "toc_rebuilt": toc_rebuilt,
        "audit_log": audit_log,
    }


# ---------------------------------------------------------------------------
# Pass 1：全量整合预处理（幂等）
# ---------------------------------------------------------------------------

def run_base_formatting(doc, keep_heading_ruby: bool = False):
    # 1) 修复 03.002 标题层级错位
    fixed_03002 = fix_03002_heading_hierarchy(doc)

    # 2) 母版正文逻辑与文字错漏批量修正
    fixed_text = fix_master_text_issues(doc)

    # 2.5) 合并跨段撕裂的空填空括号 `[ ... \n ... ]N`，并将零宽 `[<w:tab/>]` 展开为显式手写留白空格
    merged_brackets = merge_torn_fillin_brackets(doc)
    merged_brackets += expand_tab_and_zero_width_brackets(doc)
    fixed_text += merged_brackets

    # 2.6) 清理孤立无配对的 bookmarkStart / bookmarkEnd（如母版残留的孤立 bookmarkEnd id=8）
    cleanup_orphan_bookmarks(doc)

    # 3) 修复脚注上标解析、漏标、跨层串号与孤立上标，并按三级小节统一上标属性与连续编号
    fixed_footnotes = fix_footnote_superscript_issues(doc)
    fixed_footnotes += normalize_and_renumber_all_footnotes(doc)

    # 4) 清洗附录 C（08.002）Markdown 残留 + 克隆 EQ 域术语注音白话化
    app_c_stats = clean_and_annotate_appendix_c(doc)

    # 5) 恢复附录标题自动编号（08. / 08.000.）
    for p in doc.paragraphs:
        t = p.text.strip()
        if p.style.name in ("Heading 1", "Heading 2") and t.startswith("附录"):
            restore_heading_numbering(p)

    # 6) 统一第 01～07 章【逐步解释版】及章末汇总：粗楷体纯黑 + 连续左竖线导引轨 + 外侧左边界归零
    bolded_paras = format_step_by_step_rail_and_font(doc)

    # 6.2) 同步 00.005 修订日期与封面日期 + 补齐图卡 C-09 顿号
    fixed_text += sync_rev_date_and_c09_punct(doc)

    # 6.5) 封面严格占 1 页（隐藏封面首页页眉、收紧空行）+ 移除非封面节 <w:titlePg/>
    cover_stats = tighten_cover_and_fix_titlepg(doc)

    # 7) 全书表格统一防断行，多列表格启用跨页重复标题行
    for tbl in doc.tables:
        enforce_table_pagination(tbl, has_header_row=True)

    # 8) 清理 Heading 1-4 中的 EQ 拼音域（防串入目录），正文与附录 C 拼音完整保留
    flattened_heading_ruby = 0
    if not keep_heading_ruby:
        for p in doc.paragraphs:
            if p.style.name in ("Heading 1", "Heading 2", "Heading 3", "Heading 4"):
                flattened_heading_ruby += flatten_eq_ruby_in_paragraph(p._p)

    # 9) 页眉 STYLEREF 校验、分节符转 nextPage、settings.xml 启用自动更新域
    header_fixes = repair_headers_and_settings(doc)

    # 10) 统一清理旧“有意留空/白”标记与末段内嵌分页符，建立干净基准分页，并在最后清理残余孤立书签端点
    norm_stats = normalize_existing_blank_markers_and_h2_breaks(doc)
    cleanup_orphan_bookmarks(doc)

    return {
        "fixed_03002": fixed_03002,
        "fixed_text": fixed_text,
        "fixed_footnotes": fixed_footnotes,
        "app_c_md_cleaned": app_c_stats["md_cleaned"],
        "app_c_url_fixed": app_c_stats["url_fixed"],
        "app_c_eq_annotated": app_c_stats["eq_annotated"],
        "bolded_paras": bolded_paras,
        "flattened_heading_ruby": flattened_heading_ruby,
        "header_fixes": header_fixes,
        "titlepg_removed": cover_stats["titlepg_removed"],
        "cover_spacers_tightened": cover_stats["cover_spacers_tightened"],
        **norm_stats,
    }


def render_pdf_with_libreoffice(docx_path: Path, out_dir: Path) -> Path:
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise FileNotFoundError("未找到 soffice / libreoffice")
    lo_prof = out_dir / "lo_user_profile"
    cmd = [
        soffice,
        f"-env:UserInstallation={lo_prof.resolve().as_uri()}",
        "--headless",
        "--convert-to",
        "pdf",
        "--outdir",
        str(out_dir),
        str(docx_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"LibreOffice 转换 PDF 失败：\n{proc.stderr}")
    pdf_path = out_dir / (docx_path.stem + ".pdf")
    if not pdf_path.exists():
        raise RuntimeError(f"未生成预期的 PDF 文件：{pdf_path}")
    return pdf_path


def print_base_summary(stats: dict, indent: str = "  "):
    print(f"{indent}- 修复 03.002 标题层级错位：{stats['fixed_03002']} 处")
    print(f"{indent}- 修正母版正文逻辑与文字错漏：{stats['fixed_text']} 处")
    print(f"{indent}- 修复脚注上标/串号/漏标：{stats['fixed_footnotes']} 处")
    print(f"{indent}- 附录 C Markdown 清洗：{stats['app_c_md_cleaned']} 处，网址小写化：{stats['app_c_url_fixed']} 处，EQ 注音白话化：{stats['app_c_eq_annotated']} 处")
    print(f"{indent}- 清理标题 EQ 拼音域（防串入目录）：{stats['flattened_heading_ruby']} 处")
    print(f"{indent}- 【逐步解释版】左竖轨与粗楷体统一：{stats['bolded_paras']} 段")
    print(f"{indent}- 封面空行收紧：{stats['cover_spacers_tightened']} 处，移除非封面节 titlePg：{stats['titlepg_removed']} 处")
    print(f"{indent}- 页眉 STYLEREF / 分节符 / 域刷新配置修复：{stats['header_fixes']} 处")
    print(f"{indent}- 清理旧二级末尾留空标记：{stats['stripped_h2_end_markers']} 处，旧空白页表格：{stats['stripped_old_blank_pages']} 页，粘连留空表行：{stats['stripped_glued_tbl_rows']} 行，空标题段落：{stats['stripped_empty_headings']} 处，拆分非空分节段：{stats['split_nonempty_sectpr']} 处，剥离末段内嵌分页符：{stats['stripped_embedded_pb']} 处")


def main():
    parser = argparse.ArgumentParser(
        description="《多意识体危机状态安全协议》技术手册排版与全书审校修正工具 v15"
    )
    parser.add_argument("input_docx", type=Path, help="输入的 .docx 文件")
    parser.add_argument("output_docx", type=Path, nargs="?", default=None, help="输出的 .docx 文件（可选）")
    parser.add_argument(
        "--prepare-only",
        action="store_true",
        help="仅执行 Pass 1 文本/脚注/附录 C 修正与基准分页归一化，输出 *_待测量.docx 供 WPS 导出参考 PDF",
    )
    parser.add_argument(
        "--ref-pdf",
        type=Path,
        default=None,
        help="指定由 WPS 从 *_待测量.docx 导出的参考 PDF，用于零误差测算留白与双面补页",
    )
    parser.add_argument(
        "--use-libreoffice",
        action="store_true",
        help="显式启用 LibreOffice (soffice) 自动导出参考 PDF（注意：LibreOffice 不渲染 EQ 注音且不重算 TOC，可能存在页数偏差，默认禁用）",
    )
    parser.add_argument(
        "--keep-heading-ruby",
        action="store_true",
        help="保留标题中的 EQ 拼音域（默认清理标题拼音域以防串入目录，正文与附录 C 拼音始终保留）",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="打印每个二级内容块的物理起止页码、奇偶校验、末页留白行数与补页明细",
    )
    args = parser.parse_args()

    in_path: Path = args.input_docx
    if not in_path.exists():
        print(f"错误：找不到输入文件 {in_path}", file=sys.stderr)
        sys.exit(1)

    doc = Document(str(in_path))
    base_stats = run_base_formatting(doc, keep_heading_ruby=args.keep_heading_ruby)

    if args.prepare_only or (args.ref_pdf is None and not args.use_libreoffice):
        prep_out = args.output_docx or in_path.with_stem(in_path.stem + "_待测量")
        prep_out.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(prep_out))
        if not args.prepare_only:
            print("提示：为避免 LibreOffice 字体/EQ/TOC 度量偏差导致奇偶页错位，默认采用 WPS 零误差两步闭环。")
        print(f"[Pass 1 完成] 已生成待测基准文件：{prep_out}")
        print_base_summary(base_stats, indent="  ")
        print("\n下一步（请严格按顺序操作，确保测算 PDF 与被注入留空页的 docx 目录完全一致）：")
        print(f"  1) 在 WPS 中打开 `{prep_out}` -> Ctrl+A -> F9 刷新目录与域（或运行 RefreshAllFieldsIncludingHeaders 宏）-> 保存该 docx；")
        print("  2) 在 WPS 中将刚保存的文件导出为 `ref.pdf`；")
        print("  3) 传入【保存后的待测量 docx】与 `--ref-pdf ref.pdf` 执行第 2 步：")
        print(f"     uv run {Path(__file__).name} {prep_out} --ref-pdf ref.pdf --verbose")
        return

    out_path = args.output_docx or in_path.with_stem(in_path.stem + "_排版完成")

    if args.ref_pdf is not None:
        if not args.ref_pdf.exists():
            print(f"错误：找不到参考 PDF {args.ref_pdf}", file=sys.stderr)
            sys.exit(1)
        pdf_path = args.ref_pdf
        tmp_ctx = None
    else:
        tmp_ctx = tempfile.TemporaryDirectory(prefix="manual_layout_")
        tmp_dir = Path(tmp_ctx.name)
        tmp_docx = tmp_dir / "pass1_baseline.docx"
        doc.save(str(tmp_docx))
        pdf_path = render_pdf_with_libreoffice(tmp_docx, tmp_dir)

    try:
        units = collect_h2_units(doc)
        dyn_footer_pt = max(FOOTER_SAFE_BOTTOM_PT, float(doc.sections[-1].bottom_margin.pt))
        layout_info = measure_h2_layout_from_pdf(pdf_path, units, footer_safe_bottom_pt=dyn_footer_pt)
        blank_stats = apply_intentional_blank_mechanism(doc, layout_info)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(out_path))
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()

    print(f"排版完成：{out_path}")
    print_base_summary(base_stats, indent="  ")
    print(f"  - 二级内容块总数：{len(units)} 个")
    print(f"  - 末页留白 > 4 行居中标注“（有意留空）”：{blank_stats['trailing_labels_added']} 处")
    print(f"  - 双面防同纸补全空白偶数页（页面中心标注）：{blank_stats['blank_pages_added']} 页")
    print(f"  - 预计总页数：{layout_info['total_pages']} 页 -> {blank_stats['final_total_pages']} 页")
    if args.verbose:
        print("\n--- 各二级内容块分页与留空审计明细 ---")
        for line in blank_stats["audit_log"]:
            print(line)


if __name__ == "__main__":
    main()
