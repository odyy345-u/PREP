#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "lxml>=5.0.0",
# ]
# ///
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。
"""
qrh_swiss_print_formatter.py
《多意识体危机状态安全协议》印刷版 Word (.docx) 清洗 + 瑞士国际主义 / 航空 QRH 视觉升级脚本。

直接通过 uv 运行（无需手动安装依赖）:
  uv run qrh_swiss_print_formatter.py 完整版.docx 完整版_QRH_v2.docx
  uv run qrh_swiss_print_formatter.py 精简版.docx 精简版_QRH_v2.docx --strip-step-suffix

参考设计语言：
  - 瑞士国际主义排版（Swiss International Style）：严格左对齐、强线宽层级、非对称留白、三线/网格表
  - 航空非正常检查单（QRH）：高对比纯黑白、黑底白字反白徽章、连续导引轨、斜线警戒带
  - lid_labels.pdf 工业铭牌规范：方正黑体_GBK（结构）+ Adwaita Mono（编号/元数据）+ 方正楷体_GBK（正文减负）

核心保障：
  - 严格保留印刷活页机制：奇偶镜像边距、装订线、奇数页分节符、（有意留空）表格、页脚与切口标
  - 严格保留所有 EQ 域（拼音/注音）、STYLEREF 域与 TOC 目录域
  - 不强行改大字号/行距，最大程度保持原有相对页码稳定
"""

import argparse
import os
import re
import zipfile
from lxml import etree

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = f"{{{W_NS}}}"
NS = {"w": W_NS}
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"

# 字体规范（对齐 lid_labels.pdf 与系统字库）
FONT_HEI = "方正黑体_GBK"
FONT_KAI = "方正楷体_GBK"
FONT_MONO = "Adwaita Mono"
FONT_SANS = "Adwaita Sans"

# 跨章节错引修复表
CROSS_REF_FIXES = [
    ("见 00.004。", "见 00.005。"),
    ("见00.004。", "见00.005。"),
    ("00.004.001", "00.005.001"),
    ("00.004.005", "00.005.005"),
]

# Wingdings 私有区字符 -> 标准 Unicode 符号映射
WINGDINGS_MAP = {
    "\uf0d8": "▪",   # 原 Wingdings 菱形/箭头 (PDF 中易渲染为 ) -> 瑞士实心方点
    "\uf06e": "▪",
    "\uf075": "◦",
    "\uf06c": "•",
    "\uf0a7": "▪",
    "\uf0b7": "•",
}


def get_or_create(parent, tag_name: str):
    el = parent.find(f"./w:{tag_name}", NS)
    if el is None:
        el = etree.SubElement(parent, W + tag_name)
    return el


def set_fonts(rpr, ascii_font: str, east_asia_font: str):
    rFonts = get_or_create(rpr, "rFonts")
    rFonts.set(W + "ascii", ascii_font)
    rFonts.set(W + "hAnsi", ascii_font)
    rFonts.set(W + "cs", ascii_font)
    rFonts.set(W + "eastAsia", east_asia_font)
    for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        if W + attr in rFonts.attrib:
            del rFonts.attrib[W + attr]


def set_sz(rpr, half_pt: int):
    for tag in ("sz", "szCs"):
        el = get_or_create(rpr, tag)
        el.set(W + "val", str(half_pt))


def set_color(rpr, hex_color: str):
    el = get_or_create(rpr, "color")
    el.set(W + "val", hex_color)
    for attr in ("themeColor", "themeTint", "themeShade"):
        if W + attr in el.attrib:
            del el.attrib[W + attr]


def set_bold(rpr, val: bool = True):
    for tag in ("b", "bCs"):
        el = get_or_create(rpr, tag)
        el.set(W + "val", "1" if val else "0")


def set_shading(parent_pr, val: str, fill: str, color: str = "auto"):
    shd = get_or_create(parent_pr, "shd")
    shd.set(W + "val", val)
    shd.set(W + "color", color)
    shd.set(W + "fill", fill)


def set_border(bdr_el, side: str, val: str, sz: int = 0, color: str = "000000", space: int = 0):
    el = get_or_create(bdr_el, side)
    el.set(W + "val", val)
    if val != "none" and val != "nil":
        el.set(W + "sz", str(sz))
        el.set(W + "color", color)
        el.set(W + "space", str(space))
    else:
        el.set(W + "sz", "0")
        el.set(W + "color", "auto")
        el.set(W + "space", "0")


def clear_p_bdr(pPr):
    old = pPr.find("./w:pBdr", NS)
    if old is not None:
        pPr.remove(old)
    return etree.SubElement(pPr, W + "pBdr")


def fix_header_xml(xml_bytes: bytes, stats: dict) -> bytes:
    """
    瑞士工业铭牌 + 航空 QRH 页眉：
    - 列宽 3200 / 5500 / 1359 (总宽保持 10059 dxa)，解决长标题溢出重叠
    - 外框 2.25pt (sz=18) 纯黑，内部格线 0.75pt (sz=6) 纯黑
    - 右上角编号格 (01.001) 黑底白字反白徽章 + Adwaita Mono 等宽加粗
    - 右下角 DEC 19 / REV 01 使用 Adwaita Mono 等宽居中
    - 左栏书名方正黑体加粗，次行作者与 CC 协议缩至 8pt 降噪
    - 中栏章标题 10pt 黑体加粗，节标题 9.5pt 黑体左对齐
    """
    root = etree.fromstring(xml_bytes)
    tbls = root.findall(".//w:tbl", NS)
    if not tbls:
        return xml_bytes

    new_widths = ["3200", "5500", "1359"]

    for tbl in tbls:
        grid_cols = tbl.findall("./w:tblGrid/w:gridCol", NS)
        if len(grid_cols) != 3:
            continue

        for col, w_val in zip(grid_cols, new_widths):
            col.set(W + "w", w_val)

        tblPr = get_or_create(tbl, "tblPr")
        layout = get_or_create(tblPr, "tblLayout")
        layout.set(W + "type", "fixed")

        # 统一外框与内边距
        tblCellMar = get_or_create(tblPr, "tblCellMar")
        for side, w_mar in (("top", "35"), ("bottom", "35"), ("left", "100"), ("right", "100")):
            m = get_or_create(tblCellMar, side)
            m.set(W + "w", w_mar)
            m.set(W + "type", "dxa")

        trs = tbl.findall("./w:tr", NS)
        for r_idx, tr in enumerate(trs):
            tcs = tr.findall("./w:tc", NS)
            if len(tcs) != 3:
                continue
            for c_idx, (tc, w_val) in enumerate(zip(tcs, new_widths)):
                tcPr = get_or_create(tc, "tcPr")
                tcW = get_or_create(tcPr, "tcW")
                tcW.set(W + "w", w_val)
                tcW.set(W + "type", "dxa")

                vAlign = get_or_create(tcPr, "vAlign")
                vAlign.set(W + "val", "center")

                # 铭牌边框权重：外框 18 (2.25pt)，内部 6 (0.75pt)
                tcBorders = get_or_create(tcPr, "tcBorders")
                top_sz = 18 if r_idx == 0 else 6
                bot_sz = 18 if r_idx == len(trs) - 1 else 6
                left_sz = 18 if c_idx == 0 else 6
                right_sz = 18 if c_idx == 2 else 6
                set_border(tcBorders, "top", "single", top_sz, "000000")
                set_border(tcBorders, "bottom", "single", bot_sz, "000000")
                set_border(tcBorders, "left", "single", left_sz, "000000")
                set_border(tcBorders, "right", "single", right_sz, "000000")

                # 右上角 (r_idx==0, c_idx==2) 反白黑底徽章
                is_badge = (r_idx == 0 and c_idx == 2)
                if is_badge:
                    set_shading(tcPr, "clear", "000000", "auto")
                else:
                    shd = tcPr.find("./w:shd", NS)
                    if shd is not None:
                        tcPr.remove(shd)

                for p in tc.findall("./w:p", NS):
                    pPr = get_or_create(p, "pPr")
                    jc = get_or_create(pPr, "jc")
                    sp = get_or_create(pPr, "spacing")
                    sp.set(W + "before", "0")
                    sp.set(W + "after", "0")

                    if c_idx == 0:
                        jc.set(W + "val", "left")
                        sz = 20 if r_idx == 0 else 16
                        af, ef = (FONT_SANS, FONT_HEI) if r_idx == 0 else (FONT_MONO, FONT_HEI)
                        bold_flag = (r_idx == 0)
                        txt_col = "000000"
                    elif c_idx == 1:
                        jc.set(W + "val", "left")
                        sz = 20 if r_idx == 0 else 19
                        af, ef = FONT_SANS, FONT_HEI
                        bold_flag = (r_idx == 0)
                        txt_col = "000000"
                    else:
                        jc.set(W + "val", "center")
                        sz = 22 if is_badge else 18
                        af, ef = FONT_MONO, FONT_HEI
                        bold_flag = True
                        txt_col = "FFFFFF" if is_badge else "000000"

                    p_rpr = get_or_create(pPr, "rPr")
                    set_fonts(p_rpr, af, ef)
                    set_sz(p_rpr, sz)
                    set_color(p_rpr, txt_col)
                    set_bold(p_rpr, bold_flag)

                    for r in p.findall("./w:r", NS):
                        rPr = get_or_create(r, "rPr")
                        set_fonts(rPr, af, ef)
                        set_sz(rPr, sz)
                        set_color(rPr, txt_col)
                        set_bold(rPr, bold_flag)

        stats["headers_styled"] += 1

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def fix_numbering_xml(xml_bytes: bytes, stats: dict) -> bytes:
    """清洗 Wingdings 私有区项目符号为瑞士几何标准 Unicode 符号，并改用等宽/黑体。"""
    root = etree.fromstring(xml_bytes)
    for lvl in root.findall(".//w:lvl", NS):
        numFmt = lvl.find("./w:numFmt", NS)
        if numFmt is None:
            continue
        fmt_val = numFmt.get(W + "val", "")
        lvlText = lvl.find("./w:lvlText", NS)
        if fmt_val == "bullet" and lvlText is not None:
            val = lvlText.get(W + "val", "")
            if val in WINGDINGS_MAP or any(0xE000 <= ord(c) <= 0xF8FF for c in val):
                lvlText.set(W + "val", WINGDINGS_MAP.get(val, "▪"))
                rPr = get_or_create(lvl, "rPr")
                set_fonts(rPr, FONT_MONO, FONT_HEI)
                stats["bullets_fixed"] += 1
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def fix_styles_xml(xml_bytes: bytes, stats: dict) -> bytes:
    """
    升级样式定义（不改变原字号与行距，最大程度保持相对页码）：
    - Normal (id=1): 严格左对齐，保留 方正楷体_GBK + Adwaita Sans
    - Heading 1 (id=2): 瑞士黑底白字全宽反白章标题条（对齐 lid_labels.pdf 模块头）
    - Heading 2 (id=4): 上 1.5pt 粗黑线 + 下 0.5pt 细黑线 + 极细斜线警戒底纹 (thinDiagStripe)
    - Heading 3 (id=5): 左侧 3pt 黑块 + 下 0.5pt 细线（具体模式头在 document.xml 中进一步精细化）
    - Heading 4 (id=6): 左侧 1.5pt 黑色标记线
    """
    root = etree.fromstring(xml_bytes)
    for st in root.findall(".//w:style", NS):
        sid = st.get(W + "styleId")
        name_el = st.find("./w:name", NS)
        sname = name_el.get(W + "val", "").lower() if name_el is not None else ""

        # Normal 样式 -> 左对齐
        if sid == "1" or sname == "normal":
            pPr = get_or_create(st, "pPr")
            jc = get_or_create(pPr, "jc")
            jc.set(W + "val", "left")
            stats["styles_updated"] += 1

        # Heading 1 -> 黑底白字全宽反白铭牌条
        elif sid == "2" or sname == "heading 1":
            pPr = get_or_create(st, "pPr")
            jc = get_or_create(pPr, "jc")
            jc.set(W + "val", "left")
            set_shading(pPr, "clear", "000000", "auto")
            pBdr = clear_p_bdr(pPr)
            set_border(pBdr, "top", "single", 12, "000000", space=4)
            set_border(pBdr, "bottom", "single", 12, "000000", space=4)
            set_border(pBdr, "left", "single", 18, "000000", space=6)
            set_border(pBdr, "right", "single", 12, "000000", space=6)
            rPr = get_or_create(st, "rPr")
            set_fonts(rPr, FONT_MONO, FONT_HEI)
            set_color(rPr, "FFFFFF")
            set_bold(rPr, True)
            stats["styles_updated"] += 1

        # Heading 2 -> 粗顶线 + 细底线 + 极淡细斜线底纹 (黑白激光打印极锐利)
        elif sid == "4" or sname == "heading 2":
            pPr = get_or_create(st, "pPr")
            jc = get_or_create(pPr, "jc")
            jc.set(W + "val", "left")
            set_shading(pPr, "thinDiagStripe", "FFFFFF", "D9D9D9")
            pBdr = clear_p_bdr(pPr)
            set_border(pBdr, "top", "single", 16, "000000", space=3)
            set_border(pBdr, "bottom", "single", 6, "000000", space=3)
            set_border(pBdr, "left", "single", 24, "000000", space=6)
            rPr = get_or_create(st, "rPr")
            set_fonts(rPr, FONT_MONO, FONT_HEI)
            set_color(rPr, "000000")
            set_bold(rPr, True)
            stats["styles_updated"] += 1

        # Heading 3 -> 左侧粗黑块 + 底细线
        elif sid == "5" or sname == "heading 3":
            pPr = get_or_create(st, "pPr")
            jc = get_or_create(pPr, "jc")
            jc.set(W + "val", "left")
            pBdr = clear_p_bdr(pPr)
            set_border(pBdr, "left", "single", 24, "000000", space=6)
            set_border(pBdr, "bottom", "single", 4, "000000", space=2)
            rPr = get_or_create(st, "rPr")
            set_fonts(rPr, FONT_MONO, FONT_HEI)
            set_color(rPr, "000000")
            set_bold(rPr, True)
            stats["styles_updated"] += 1

        # Heading 4 -> 左侧细竖线标记
        elif sid == "6" or sname == "heading 4":
            pPr = get_or_create(st, "pPr")
            jc = get_or_create(pPr, "jc")
            jc.set(W + "val", "left")
            pBdr = clear_p_bdr(pPr)
            set_border(pBdr, "left", "single", 12, "000000", space=5)
            rPr = get_or_create(st, "rPr")
            set_fonts(rPr, FONT_MONO, FONT_HEI)
            set_color(rPr, "000000")
            set_bold(rPr, True)
            stats["styles_updated"] += 1

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def fix_brackets_nbsp(text: str, stats: dict) -> str:
    """将长度 <= 24 字符的 [ ... ] 填空框内部空格转为 NBSP，防止跨行断裂。"""
    def repl(m):
        inner = m.group(1)
        if len(inner) <= 24 and " " in inner:
            stats["brackets_protected"] += 1
            return "[" + inner.replace(" ", "\u00A0") + "]"
        return m.group(0)
    return re.sub(r"\[([^\[\]\n]{1,24})\]", repl, text)


def style_content_table(tbl, stats: dict):
    """
    将普通正文表格升级为瑞士网格 + lid_labels 工业铭牌风格：
    - 跳过（有意留空）专用占位表格
    - 表头行黑底白字 + 跨页自动重复表头 (tblHeader)
    - 上下 1.5pt (sz=12) 粗黑外框，内部 0.5pt (sz=4) 精细实线
    - 行禁止跨页劈裂 (cantSplit)
    """
    full_txt = "".join(t.text for t in tbl.findall(".//w:t", NS) if t.text).strip()
    if "有意留空" in full_txt:
        return

    trs = tbl.findall("./w:tr", NS)
    if len(trs) < 2:
        return

    tblPr = get_or_create(tbl, "tblPr")
    tblBorders = get_or_create(tblPr, "tblBorders")
    set_border(tblBorders, "top", "single", 14, "000000")
    set_border(tblBorders, "bottom", "single", 14, "000000")
    set_border(tblBorders, "left", "single", 6, "000000")
    set_border(tblBorders, "right", "single", 6, "000000")
    set_border(tblBorders, "insideH", "single", 4, "000000")
    set_border(tblBorders, "insideV", "single", 4, "888888")

    tblCellMar = get_or_create(tblPr, "tblCellMar")
    for side, w_mar in (("top", "55"), ("bottom", "55"), ("left", "90"), ("right", "90")):
        m = get_or_create(tblCellMar, side)
        m.set(W + "w", w_mar)
        m.set(W + "type", "dxa")

    for r_idx, tr in enumerate(trs):
        trPr = get_or_create(tr, "trPr")
        get_or_create(trPr, "cantSplit")
        if r_idx == 0:
            get_or_create(trPr, "tblHeader")

        for tc in tr.findall("./w:tc", NS):
            tcPr = get_or_create(tc, "tcPr")
            vAlign = get_or_create(tcPr, "vAlign")
            vAlign.set(W + "val", "center")

            if r_idx == 0:
                set_shading(tcPr, "clear", "000000", "auto")
                for p in tc.findall("./w:p", NS):
                    pPr = get_or_create(p, "pPr")
                    jc = get_or_create(pPr, "jc")
                    jc.set(W + "val", "left")
                    for r in p.findall("./w:r", NS):
                        rPr = get_or_create(r, "rPr")
                        set_fonts(rPr, FONT_MONO, FONT_HEI)
                        set_color(rPr, "FFFFFF")
                        set_bold(rPr, True)
            else:
                shd = tcPr.find("./w:shd", NS)
                if shd is not None:
                    tcPr.remove(shd)

    stats["tables_styled"] += 1


def style_cover(body, stats: dict):
    """在不增减段落数的前提下，为封面注入瑞士国际主义铭牌线条与等宽元数据风格。"""
    children = list(body)[:12]
    for child in children:
        if not child.tag.endswith("}p"):
            continue
        txt = "".join(t.text for t in child.findall(".//w:t", NS) if t.text).strip()
        if not txt:
            continue
        pPr = get_or_create(child, "pPr")

        if txt == "危机状态安全协议":
            pBdr = clear_p_bdr(pPr)
            set_border(pBdr, "top", "single", 24, "000000", space=6)
            set_border(pBdr, "bottom", "single", 12, "000000", space=6)
            for r in child.findall("./w:r", NS):
                rPr = get_or_create(r, "rPr")
                set_fonts(rPr, FONT_SANS, FONT_HEI)
                set_bold(rPr, True)
            stats["cover_styled"] += 1

        elif "协议版本" in txt or "修订时间" in txt:
            pBdr = clear_p_bdr(pPr)
            set_border(pBdr, "top", "single", 6, "000000", space=4)
            set_border(pBdr, "bottom", "single", 6, "000000", space=4)
            set_shading(pPr, "thinDiagStripe", "FFFFFF", "E0E0E0")
            for r in child.findall("./w:r", NS):
                rPr = get_or_create(r, "rPr")
                set_fonts(rPr, FONT_MONO, FONT_HEI)
            stats["cover_styled"] += 1

        elif "紧急情况下请点击此处" in txt:
            pBdr = clear_p_bdr(pPr)
            set_border(pBdr, "top", "single", 12, "000000", space=4)
            set_border(pBdr, "bottom", "single", 12, "000000", space=4)
            set_border(pBdr, "left", "single", 12, "000000", space=6)
            set_border(pBdr, "right", "single", 12, "000000", space=6)
            set_shading(pPr, "clear", "000000", "auto")
            for r in child.findall(".//w:r", NS):
                rPr = get_or_create(r, "rPr")
                set_fonts(rPr, FONT_MONO, FONT_HEI)
                set_color(rPr, "FFFFFF")
                set_bold(rPr, True)
            stats["cover_styled"] += 1


def fix_document_xml(
    xml_bytes: bytes,
    stats: dict,
    strip_step_suffix: bool = False,
    postscript_roman: bool = False,
) -> bytes:
    """
    正文清洗 + 瑞士/QRH 视觉升级：
    - 封面铭牌化
    - 表格瑞士网格 + 黑底表头化
    - 【简易版】横线夹板 / 【详细版】左黑块 / 【逐步解释版】反白感标头 + 连续左侧导引轨
    - 文本清洗（左对齐、emoji -> 纯黑 ×、NBSP 防断行、错引修正）
    - 后记页码去重
    """
    root = etree.fromstring(xml_bytes)
    body = root.find("./w:body", NS)
    if body is None:
        return xml_bytes

    # 1. 封面视觉升级
    style_cover(body, stats)

    # 2. 正文表格升级
    for tbl in body.findall("./w:tbl", NS):
        style_content_table(tbl, stats)

    # 3. 逐段处理（追踪是否处于【逐步解释版】/【章末汇总】区域以施加左侧连续导引轨）
    in_step_zone = False
    is_streamlined_mode = strip_step_suffix

    for child in list(body):
        if child.tag.endswith("}tbl"):
            tbl_txt = "".join(t.text for t in child.findall(".//w:t", NS) if t.text).strip()
            if "有意留空" in tbl_txt:
                in_step_zone = False
            continue

        if not child.tag.endswith("}p"):
            continue

        p = child
        pPr = p.find("./w:pPr", NS)
        pStyle_id = None
        if pPr is not None:
            ps = pPr.find("./w:pStyle", NS)
            if ps is not None:
                pStyle_id = ps.get(W + "val")

        full_text = "".join(t.text for t in p.findall(".//w:t", NS) if t.text).strip()

        # 追踪模式区域（用于给【逐步解释版】正文加左侧连续导引轨）
        if pStyle_id == "2":  # Heading 1
            in_step_zone = False
        elif pStyle_id == "4":  # Heading 2
            if "汇总" in full_text or (is_streamlined_mode and "【逐步解释版】" in full_text):
                in_step_zone = True
            else:
                in_step_zone = False
        elif pStyle_id == "5":  # Heading 3
            if "【简易版】" in full_text:
                in_step_zone = False
                pPr = get_or_create(p, "pPr")
                pBdr = clear_p_bdr(pPr)
                set_border(pBdr, "top", "single", 12, "000000", space=3)
                set_border(pBdr, "bottom", "single", 6, "000000", space=3)
                set_shading(pPr, "thinDiagStripe", "FFFFFF", "E5E5E5")
                stats["mode_headers_styled"] += 1
            elif "【详细（标准）版】" in full_text or "【详细(标准)版】" in full_text:
                in_step_zone = False
                pPr = get_or_create(p, "pPr")
                pBdr = clear_p_bdr(pPr)
                set_border(pBdr, "left", "single", 24, "000000", space=6)
                set_border(pBdr, "bottom", "single", 6, "000000", space=2)
                stats["mode_headers_styled"] += 1
            elif "【逐步解释版】" in full_text:
                in_step_zone = True
                pPr = get_or_create(p, "pPr")
                pBdr = clear_p_bdr(pPr)
                set_border(pBdr, "left", "single", 36, "000000", space=6)
                set_border(pBdr, "top", "single", 6, "000000", space=3)
                set_border(pBdr, "bottom", "single", 12, "000000", space=3)
                set_shading(pPr, "clear", "000000", "auto")
                for r in p.findall("./w:r", NS):
                    rPr = get_or_create(r, "rPr")
                    set_color(rPr, "FFFFFF")
                    set_bold(rPr, True)
                stats["mode_headers_styled"] += 1
        elif "有意留空" in full_text:
            in_step_zone = False

        # 给【逐步解释版】区域内的正文段落加上左侧连续纯黑导引轨（不改动空行、标题、居中提示）
        if (
            in_step_zone
            and pStyle_id not in ("2", "4", "5", "6", "27")
            and full_text
            and "有意留空" not in full_text
            and "脑子转不动直接看这里" not in full_text
        ):
            pPr = get_or_create(p, "pPr")
            jc_el = pPr.find("./w:jc", NS)
            jc_val = jc_el.get(W + "val") if jc_el is not None else "left"
            if jc_val not in ("center", "right"):
                pBdr = clear_p_bdr(pPr)
                # 红线禁令条目用双线导引轨，普通步骤用 2.25pt 单实线连续导引轨
                is_redline = full_text.startswith("×") or full_text.startswith("❌")
                if is_redline:
                    set_border(pBdr, "left", "double", 12, "000000", space=8)
                else:
                    set_border(pBdr, "left", "single", 18, "000000", space=8)
                stats["guide_rails_added"] += 1

        # 精简版移除 Heading 2 末尾冗余的【逐步解释版】
        if strip_step_suffix and pStyle_id == "4":
            if "【逐步解释版】" in full_text and "汇总" not in full_text:
                for t in p.findall(".//w:t", NS):
                    if t.text and "【逐步解释版】" in t.text:
                        t.text = re.sub(r"\s*【逐步解释版】\s*", "", t.text)
                        stats["h2_suffix_stripped"] += 1

    # 4. 全局段落文本清洗（含表格内段落）
    for p in root.findall(".//w:p", NS):
        pPr = p.find("./w:pPr", NS)
        if pPr is not None:
            jc = pPr.find("./w:jc", NS)
            if jc is not None and jc.get(W + "val") == "both":
                jc.set(W + "val", "left")
                stats["paras_left_aligned"] += 1

        for t in p.findall(".//w:t", NS):
            if not t.text:
                continue
            orig = t.text

            if "❌" in t.text:
                cnt = t.text.count("❌")
                t.text = t.text.replace("❌", "×")
                stats["emoji_replaced"] += cnt

            for pua, rep in WINGDINGS_MAP.items():
                if pua in t.text:
                    t.text = t.text.replace(pua, rep)
                    stats["pua_text_replaced"] += 1

            for bad, good in CROSS_REF_FIXES:
                if bad in t.text:
                    t.text = t.text.replace(bad, good)
                    stats["cross_refs_fixed"] += 1

            if "[" in t.text and "]" in t.text:
                t.text = fix_brackets_nbsp(t.text, stats)

            if t.text != orig:
                t.set(XML_SPACE, "preserve")

    # 5. 修复后记 (最后一个 sectPr) 页码与附录重复的问题
    sectPrs = root.findall(".//w:sectPr", NS)
    if len(sectPrs) >= 2:
        last_pg = sectPrs[-1].find("./w:pgNumType", NS)
        prev_pg = sectPrs[-2].find("./w:pgNumType", NS)
        if (
            last_pg is not None
            and prev_pg is not None
            and last_pg.get(W + "fmt") == "upperLetter"
            and prev_pg.get(W + "fmt") == "upperLetter"
            and last_pg.get(W + "start") == "1"
        ):
            if postscript_roman:
                last_pg.set(W + "fmt", "lowerRoman")
                last_pg.set(W + "start", "1")
            else:
                del last_pg.attrib[W + "start"]
            stats["postscript_pgnum_fixed"] += 1

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def fix_settings_xml(xml_bytes: bytes) -> bytes:
    """启用 updateFields，在 Word/WPS 打开时自动刷新目录与 STYLEREF 域。"""
    root = etree.fromstring(xml_bytes)
    uf = get_or_create(root, "updateFields")
    uf.set(W + "val", "true")
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def process_docx(
    input_path: str,
    output_path: str,
    strip_step_suffix: bool = False,
    postscript_roman: bool = False,
):
    stats = {
        "headers_styled": 0,
        "bullets_fixed": 0,
        "styles_updated": 0,
        "cover_styled": 0,
        "tables_styled": 0,
        "mode_headers_styled": 0,
        "guide_rails_added": 0,
        "paras_left_aligned": 0,
        "h2_suffix_stripped": 0,
        "emoji_replaced": 0,
        "pua_text_replaced": 0,
        "cross_refs_fixed": 0,
        "brackets_protected": 0,
        "postscript_pgnum_fixed": 0,
    }

    with zipfile.ZipFile(input_path, "r") as zin, zipfile.ZipFile(
        output_path, "w", compression=zipfile.ZIP_DEFLATED
    ) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if re.match(r"^word/header\d+\.xml$", item.filename):
                data = fix_header_xml(data, stats)
            elif item.filename == "word/numbering.xml":
                data = fix_numbering_xml(data, stats)
            elif item.filename == "word/styles.xml":
                data = fix_styles_xml(data, stats)
            elif item.filename == "word/document.xml":
                data = fix_document_xml(
                    data,
                    stats,
                    strip_step_suffix=strip_step_suffix,
                    postscript_roman=postscript_roman,
                )
            elif item.filename == "word/settings.xml":
                data = fix_settings_xml(data)
            zout.writestr(item, data)

    return stats


def main():
    parser = argparse.ArgumentParser(
        description="《多意识体危机状态安全协议》印刷版清洗 + 瑞士/航空QRH视觉升级脚本 (uv ready)"
    )
    parser.add_argument("input_docx", help="输入 .docx 文件路径")
    parser.add_argument("output_docx", nargs="?", help="输出 .docx 文件路径（默认加 _QRH_Swiss 后缀）")
    parser.add_argument(
        "--strip-step-suffix",
        action="store_true",
        help="移除 Heading 2 末尾冗余的【逐步解释版】后缀（精简版必加）",
    )
    parser.add_argument(
        "--postscript-roman",
        action="store_true",
        help="将 09 后记页码改为小写罗马数字 i, ii...（默认接续 08 附录字母页码）",
    )
    args = parser.parse_args()

    out = args.output_docx
    if not out:
        base, ext = os.path.splitext(args.input_docx)
        out = f"{base}_QRH_Swiss{ext}"

    stats = process_docx(
        args.input_docx,
        out,
        strip_step_suffix=args.strip_step_suffix,
        postscript_roman=args.postscript_roman,
    )
    print(f"处理完成: {out}")
    for k, v in stats.items():
        print(f"  - {k}: {v}")


if __name__ == "__main__":
    main()
