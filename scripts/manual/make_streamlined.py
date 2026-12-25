#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "lxml>=5.0.0",
# ]
# ///
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。

import argparse
import copy
import datetime
import math
import re
import sys
import zipfile
from lxml import etree

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = f"{{{W_NS}}}"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
DCTERMS_NS = "http://purl.org/dc/terms/"
DCTERMS = f"{{{DCTERMS_NS}}}"

# ================= 可按需微调的配置 =================
# 一到七章内，标题命中以下任一关键词即保留（连同其下属子段落和表格）
KEEP_KEYWORDS = [
    "逐步解释版",
    "逐步解释",
    "汇总",
    "总结",
    "小结",
]

# 命中以下关键词的小节（及其下属子节）视作章末汇总，强制原样保留（--no-chapter-summary 时跳过）
PRESERVE_AS_IS_KEYWORDS = [
    "汇总",
    "总结",
    "小结",
]

# 识别每章章首“本章使用说明 / 各版本等级说明”的二级标题关键词
CHAPTER_INTRO_KEYWORDS = [
    "本章使用说明",
    "各版本等级说明",
    "本章等级说明",
]

# 章首使用说明中，识别“逐步解释版”相关段落起始位置的关键词
INTRO_KEEP_START_RE = re.compile(r"^[【\[]?\s*逐步解释版")

# 匹配各章章首说明中关于“排版成品对应粗楷体文本 / 翻到本章最后的 XX.XXX 或第八章 08.00X”的提示段（含幂等匹配已替换文本）
INTRO_KAITI_NOTE_RE = re.compile(
    r"^[（(]?\s*(?:在排版成品中.*?粗楷体.*?(?:本章最后的\s*\d{2}\.\d{3}|第八章\s*08\.00\d)|你现在使用的是(?:极致)?精简版).*?[）)]?$"
)

# 精简版章首说明替换文本（保留汇总 vs 不含汇总）
INTRO_REPLACEMENT_WITH_SUMMARY = (
    "（你现在使用的是精简版，只包含逐步解释版内容；可按目录翻阅本章单节大字页，"
    "找不到页时直接按书口外侧 08 切口标翻到第八章 {target_code} 极简汇总；"
    "若你的状态良好，可查看完整版的标准和简易版本。）"
)
INTRO_REPLACEMENT_NO_SUMMARY = (
    "（你现在使用的是极致精简版，仅保留各节逐步解释版内容，不含第八章极简汇总；"
    "若你的状态良好，可查看完整版的标准和简易版本。）"
)

# 匹配封面上的“（完整版本）”标识并替换为“（精简版本）”
COVER_FULL_RE = re.compile(r"^[（(\[【]?\s*完整版本\s*[）)\]】]?$")
COVER_REPLACEMENT_TEXT = "（精简版本）"

# 仅对命中以下关键词的标题合并原二级主题名
MERGE_L2_KEYWORDS = [
    "逐步解释版",
    "逐步解释",
]

# 原二级标题与新标题之间的连接符
MERGE_SEPARATOR = " "
UNIFIED_STEP_SUFFIX = "【逐步解释版】"

# 精简版保留附录（08. / 附录 A-D）
KEEP_APPENDICES = True

# 从几级标题开始自动上调一级（默认 3：即 3→2、4→3，保留 1 级章标题不动）
MIN_LEVEL_TO_PROMOTE = 3

# 识别章节区域的正则（匹配 1 级标题文本）
CH0_RE = re.compile(r"^(?:00\b|第[零〇0]章|扉页|目录|前言|引言|封面)")
SUMMARY_CH_RE = re.compile(r"(?:极简汇总|全书.*汇总)")
APPENDIX_RE = re.compile(r"^(?:0?9\b|附录)")
POSTSCRIPT_RE = re.compile(r"^(?:10\b|后记|跋)")

# 识别旧版“有意留空”占位行
BLANK_MARKER_RE = re.compile(r"^[（(\[【]?\s*(?:以下)?有意留[空白]\s*[）)\]】]?$")

# 清理可能手写的二级编号前缀（如 "01.001. "），避免与自动编号重复
MANUAL_NUM_PREFIX_RE = re.compile(r"^\d{2}\.\d{3}\.?\s*")

# 提取 EQ 拼音域中的原词，支持跨多个 <w:instrText> 拼接后的文本
EQ_RUBY_RE = re.compile(
    r"^\s*EQ\b.*?\\s\s*\\(?:up|do)\s*\d+\s*\([^)]*\)\s*,\s*([^)]+)\)",
    re.IGNORECASE | re.DOTALL,
)

# 悬空交叉引用替换表（幂等）
DANGLING_REF_REPLACEMENTS = [
    (
        "请看上面的医嘱或问知情联系人",
        "请看药盒上的医嘱标签（或填在此处：[        ]），或问知情联系人",
    ),
    (
        "再按上面表格写的颗数吃",
        "再按药盒医嘱标签（或此处填写的医嘱：[        ]）写的颗数吃",
    ),
    (
        "将上面标准版里的个人医嘱禁忌抄录在此，方便直接查看",
        "填写医生特别交代不能碰的药和食物",
    ),
]

# 00.004.001 第 3 项（精简版本说明）适配文案
CH0_STREAMLINED_DESC_TEXT = (
    "只保留全书的【逐步解释版】和核心急救步骤，去掉所有说明文字、复杂表格和日常维护页；"
    "填写时可根据自身风险情况直接填入完整信息，或参照上方“脱敏版本”规范隐去具体药名、"
    "精确门牌号与证件密码提示，专门应对严重头晕、脑雾或看不懂长句子的情况。"
)

# 00.006.000 版面视觉设计适配文案
CH0_VISUAL_GUIDE_TEXT = (
    "2. 看正文步骤——本书正文已全部精简为大字号粗楷体的【逐步解释版】，"
    "按节翻阅或按书口外侧 08 切口标直接翻到第八章极简汇总专章（08.001–08.007）即可"
    "（本精简版已删去【简易版】与【详细（标准）版】，如需查阅请看《完整版本》）。"
)

# 00.007.000 扉页：阅读模式速选适配说明
CH0_MODE_TABLE_NOTE_TEXT = (
    "（说明：本册为【精简版本】，正文仅保留粗楷体【逐步解释版】、第八章全书极简汇总专章（08.001–08.007）"
    "及书末附录卡片；若状态良好需要查阅【简易版】或完整表格，请查阅《完整版本》。）"
)

# 附录 C 未加注音术语兜底映射表（按长度降序，防止短词截断长词）
APPENDIX_C_RUBY_TERMS = [
    ("强物理与温度接地", "强物理与温度拉回"),
    ("感官接地", "感官拉回"),
    ("温和接地", "温和拉回"),
    ("卡在前台", "暂时换不回去"),
    ("意外切出", "意外换人"),
    ("突然切出", "突然换人"),
    ("前台成员", "当前控制身体的成员"),
    ("刚切出", "刚接管身体"),
    ("已着陆", "已回到当下"),
]

# 底部注释行识别正则
NUMBERED_NOTE_LINE_RE = re.compile(
    r"^(\d{1,2})(\s*(?:\[|填写|例如|请在此处|描述|非常具体|应在此处|将上面).*)$"
)
BARE_NOTE_LINE_RE = re.compile(
    r"^(?:\[填写|填写|例如：|请在此处|描述)"
)
INLINE_NOTE_FOLLOW_RE = re.compile(r"^\s*\[[^\]]*(?:填写|在此处|附近是谁|例如|描述)")

# 精简版正文粗楷体、西文/数字无衬线字体与左侧 3pt 黑轨样式常量
BODY_FONT_NAME = "方正楷体_GBK"
BODY_ASCII_FONT_NAME = "Adwaita Sans"
BODY_COLOR_HEX = "000000"

# 手写列表前缀识别正则（用于对齐 420 dxa 悬挂缩进）
RE_MANUAL_LIST_PREFIX = re.compile(
    r"^(?:\d+[\.\、\s]|\(\d+\)|（\d+）|[一二三四五六七八九十]+、|第[一二三四五六七八九十\d]+[步阶条项]|•|·|×|❌|➤|▶|- )"
)

# OOXML <w:pPr> 子元素标准顺序（确保 sectPr 始终在末尾）
PPR_ORDER = [
    "pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr",
    "widowControl", "numPr", "suppressLineNumbers", "pBdr", "shd",
    "tabs", "suppressAutoHyphens", "kinsoku", "wordWrap", "overflowPunct",
    "topLinePunct", "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd",
    "snapToGrid", "spacing", "ind", "contextualSpacing", "mirrorIndents",
    "suppressOverlap", "jc", "textDirection", "textAlignment", "textboxTightWrap",
    "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr", "pPrChange",
]
PPR_ORDER_IDX = {name: i for i, name in enumerate(PPR_ORDER)}
# ====================================================


def insert_ppr_child(ppr, elem):
    """按 OOXML 规范顺序将子元素插入 <w:pPr>，确保 <w:sectPr> 始终位于末尾"""
    local = elem.tag.split("}")[-1]
    target_rank = PPR_ORDER_IDX.get(local, 999)
    for i, child in enumerate(list(ppr)):
        c_local = child.tag.split("}")[-1]
        if PPR_ORDER_IDX.get(c_local, 999) > target_rank:
            ppr.insert(i, elem)
            return
    ppr.append(elem)


def get_clean_text(elem):
    """提取段落可见文本：正确合并跨节点的 EQ 拼音域并只取原词，跳过其他域代码"""
    parts = []
    in_field = False
    in_result = False
    field_instr_buf = []

    for node in elem.iter():
        if node.tag == f"{W}fldChar":
            ftype = node.get(f"{W}fldCharType")
            if ftype == "begin":
                in_field = True
                in_result = False
                field_instr_buf = []
            elif ftype == "separate":
                in_result = True
            elif ftype == "end":
                if not in_result and field_instr_buf:
                    instr = "".join(field_instr_buf)
                    m = EQ_RUBY_RE.match(instr)
                    if m:
                        parts.append(m.group(1))
                in_field = False
                in_result = False
                field_instr_buf = []
        elif node.tag == f"{W}instrText" and node.text:
            if in_field:
                field_instr_buf.append(node.text)
            else:
                m = EQ_RUBY_RE.match(node.text)
                if m:
                    parts.append(m.group(1))
        elif node.tag == f"{W}t" and node.text:
            if not in_field or in_result:
                parts.append(node.text)

    return "".join(parts).strip()


def replace_substring_in_para(p, old_sub, new_sub):
    """在段落的纯文本 <w:t> 节点中精准替换子串（支持跨多个 <w:r>），不破坏域代码或上标格式"""
    if not old_sub or old_sub == new_sub:
        return False

    t_nodes = []
    in_field = False
    in_result = False
    for node in p.iter():
        if node.tag == f"{W}fldChar":
            ft = node.get(f"{W}fldCharType")
            if ft == "begin":
                in_field = True
                in_result = False
            elif ft == "separate":
                in_result = True
            elif ft == "end":
                in_field = False
                in_result = False
        elif node.tag == f"{W}t" and node.text is not None:
            if not in_field or in_result:
                t_nodes.append(node)

    if not t_nodes:
        return False

    full_text = "".join(n.text for n in t_nodes)
    idx = full_text.find(old_sub)
    if idx == -1:
        return False

    changed = False
    while idx != -1:
        end_idx = idx + len(old_sub)
        pos = 0
        placed = False
        for n in t_nodes:
            ntxt = n.text or ""
            n_start = pos
            n_end = pos + len(ntxt)
            pos = n_end
            if n_end <= idx or n_start >= end_idx:
                continue
            local_s = max(0, idx - n_start)
            local_e = min(len(ntxt), end_idx - n_start)
            if not placed:
                n.text = ntxt[:local_s] + new_sub + ntxt[local_e:]
                n.set(XML_SPACE, "preserve")
                placed = True
            else:
                n.text = ntxt[:local_s] + ntxt[local_e:]
                n.set(XML_SPACE, "preserve")
        changed = True
        full_text = "".join(n.text or "" for n in t_nodes)
        idx = full_text.find(old_sub, idx + len(new_sub))

    return changed


def replace_para_text(p, new_text):
    """替换整段文本，同时保留段落属性(<w:pPr>)和首个文本 run 的字体样式(<w:rPr>)"""
    saved_rpr = None
    for r in p.findall(f"{W}r"):
        if r.find(f"{W}t") is not None:
            rpr = r.find(f"{W}rPr")
            if rpr is not None:
                saved_rpr = copy.deepcopy(rpr)
            break

    for r in list(p.findall(f"{W}r")):
        p.remove(r)

    new_r = etree.Element(f"{W}r")
    if saved_rpr is not None:
        new_r.append(saved_rpr)
    t = etree.SubElement(new_r, f"{W}t")
    t.set(XML_SPACE, "preserve")
    t.text = new_text
    p.append(new_r)


def normalize_step_heading_suffix(target_p):
    """将目标三级标题文本统一规范化为 '【逐步解释版】'（消除第一章无括号、无空格的不一致）"""
    txt = get_clean_text(target_p).strip()
    if txt in ("逐步解释版", "【逐步解释版】", "[逐步解释版]", "逐步解释"):
        replace_para_text(target_p, UNIFIED_STEP_SUFFIX)
        return True
    if txt.endswith("逐步解释版") and not txt.endswith("【逐步解释版】"):
        m = re.search(r"\s*逐步解释版$", txt)
        if m:
            replace_substring_in_para(target_p, m.group(0), MERGE_SEPARATOR + UNIFIED_STEP_SUFFIX)
            return True
    return False


def prepend_l2_runs(target_p, source_l2_p, separator=" "):
    """将原二级标题的 <w:r>（含 EQ 拼音域及下划线样式）深拷贝并插入目标标题前，确保连接空格规范"""
    l2_runs = []
    for child in source_l2_p:
        if child.tag == f"{W}r":
            if child.find(f"{W}br[@{W}type='page']") is not None and not "".join(child.itertext()):
                continue
            r_copy = copy.deepcopy(child)
            for br in list(r_copy.findall(f"{W}br[@{W}type='page']")):
                r_copy.remove(br)
            l2_runs.append(r_copy)

    if not l2_runs:
        return

    for r in l2_runs:
        t = r.find(f"{W}t")
        if t is not None and t.text:
            cleaned = MANUAL_NUM_PREFIX_RE.sub("", t.text).lstrip()
            if cleaned != t.text:
                t.set(XML_SPACE, "preserve")
                t.text = cleaned
            break

    for r in reversed(l2_runs):
        t = r.find(f"{W}t")
        if t is not None and t.text:
            cleaned = t.text.rstrip()
            if cleaned != t.text:
                t.set(XML_SPACE, "preserve")
                t.text = cleaned
            break

    sep_r = etree.Element(f"{W}r")
    first_target_r = target_p.find(f"{W}r")
    if first_target_r is not None:
        rpr = first_target_r.find(f"{W}rPr")
        if rpr is not None:
            sep_r.append(copy.deepcopy(rpr))
    sep_t = etree.SubElement(sep_r, f"{W}t")
    sep_t.set(XML_SPACE, "preserve")
    sep_t.text = separator

    ppr = target_p.find(f"{W}pPr")
    insert_idx = (list(target_p).index(ppr) + 1) if ppr is not None else 0

    for offset, node in enumerate(l2_runs + [sep_r]):
        target_p.insert(insert_idx + offset, node)


def parse_styles(styles_xml):
    """解析 styles.xml，建立 styleId <-> 大纲级别(1-based) 映射，并识别批注样式与默认正文样式"""
    style_to_level = {}
    level_to_style = {}
    annotation_style_ids = set()
    normal_style_id = None

    if not styles_xml:
        return style_to_level, level_to_style, annotation_style_ids, normal_style_id

    root = etree.fromstring(styles_xml)
    for st in root.findall(f"{W}style"):
        if st.get(f"{W}type") != "paragraph":
            continue
        sid = st.get(f"{W}styleId")
        if not sid:
            continue

        if st.get(f"{W}default") in ("1", "true"):
            normal_style_id = sid

        name_el = st.find(f"{W}name")
        name_val = (name_el.get(f"{W}val") or "").strip() if name_el is not None else ""
        name_lower = name_val.lower()

        if any(k in name_lower for k in ("annotation text", "annotation subject", "批注文本", "批注主题")):
            annotation_style_ids.add(sid)

        lvl = None
        ol = st.find(f"{W}pPr/{W}outlineLvl")
        if ol is not None and ol.get(f"{W}val") is not None:
            val = int(ol.get(f"{W}val"))
            if 0 <= val <= 8:
                lvl = val + 1

        if lvl is None:
            m = re.match(r"^(?:heading|标题)\s*([1-9])$", name_lower)
            if m:
                lvl = int(m.group(1))

        if lvl is not None:
            style_to_level[sid] = lvl
            if lvl not in level_to_style or re.match(r"^(?:Heading)?[1-9]$", sid, re.I):
                level_to_style[lvl] = sid

    return style_to_level, level_to_style, annotation_style_ids, normal_style_id


def get_para_level(p, style_to_level):
    """获取段落的大纲级别（1~9），正文返回 None"""
    ppr = p.find(f"{W}pPr")
    if ppr is None:
        return None

    ol = ppr.find(f"{W}outlineLvl")
    if ol is not None and ol.get(f"{W}val") is not None:
        val = int(ol.get(f"{W}val"))
        return (val + 1) if 0 <= val <= 8 else None

    ps = ppr.find(f"{W}pStyle")
    if ps is not None:
        sid = ps.get(f"{W}val")
        return style_to_level.get(sid)

    return None


def promote_heading(p, old_lvl, level_to_style):
    """将标题段落上调一个级别（保留其余 <w:pPr> 属性）"""
    new_lvl = old_lvl - 1
    if new_lvl < 1:
        return old_lvl

    ppr = p.find(f"{W}pPr")
    if ppr is None:
        ppr = etree.Element(f"{W}pPr")
        p.insert(0, ppr)

    target_sid = level_to_style.get(new_lvl)
    if target_sid:
        ps = ppr.find(f"{W}pStyle")
        if ps is None:
            ps = etree.Element(f"{W}pStyle")
            insert_ppr_child(ppr, ps)
        ps.set(f"{W}val", target_sid)

    ol = ppr.find(f"{W}outlineLvl")
    if ol is not None:
        ol.set(f"{W}val", str(new_lvl - 1))

    return new_lvl


def preserve_sectpr_on_drop(kept_nodes, dropped_p):
    """
    保护五段式 <w:sectPr> 分节符：
    待删除段落若包含 <w:pPr><w:sectPr>，优先迁移到前一个保留段落的 <w:pPr> 中；
    若前一个保留节点不是段落或已自带分节符，则退回使用独立承载段落，绝不丢弃分节符。
    """
    if dropped_p.tag != f"{W}p":
        return False
    sect_pr = dropped_p.find(f"{W}pPr/{W}sectPr")
    if sect_pr is None:
        return False

    sect_copy = copy.deepcopy(sect_pr)
    if kept_nodes and kept_nodes[-1].tag == f"{W}p":
        prev_p = kept_nodes[-1]
        prev_ppr = prev_p.find(f"{W}pPr")
        if prev_ppr is None:
            prev_ppr = etree.Element(f"{W}pPr")
            prev_p.insert(0, prev_ppr)
        if prev_ppr.find(f"{W}sectPr") is None:
            insert_ppr_child(prev_ppr, sect_copy)
            return True

    carrier = etree.Element(f"{W}p")
    new_ppr = etree.SubElement(carrier, f"{W}pPr")
    new_ppr.append(sect_copy)
    kept_nodes.append(carrier)
    return True


def is_standalone_page_break(p):
    """判断段落是否仅为手动分页符（无实质文字、无分节符）"""
    if p.find(f"{W}pPr/{W}sectPr") is not None:
        return False
    if get_clean_text(p):
        return False
    return p.find(f".//{W}br[@{W}type='page']") is not None


def is_empty_para(p):
    """判断段落是否无实质文字、无分页符、无分节符、无绘图"""
    if p.find(f"{W}pPr/{W}sectPr") is not None:
        return False
    if p.find(f".//{W}br[@{W}type='page']") is not None:
        return False
    if p.find(f".//{W}drawing") is not None or p.find(f".//{W}pict") is not None:
        return False
    return get_clean_text(p) == ""


def is_blank_marker_table(elem):
    """判断节点是否为上游排版脚本生成的 1x1 留空单格表（仅含 1 行 1 列且文本匹配 BLANK_MARKER_RE）"""
    if elem.tag != f"{W}tbl":
        return False
    trs = elem.findall(f"{W}tr")
    if len(trs) != 1:
        return False
    tcs = trs[0].findall(f"{W}tc")
    if len(tcs) != 1:
        return False
    cell_text = get_clean_text(tcs[0])
    return bool(BLANK_MARKER_RE.match(cell_text))


def classify_chapter(title_text):
    t = title_text.strip()
    if POSTSCRIPT_RE.search(t):
        return "POSTSCRIPT"
    if CH0_RE.search(t):
        return "CH0"
    if SUMMARY_CH_RE.search(t):
        return "SUMMARY_CH"
    if APPENDIX_RE.search(t):
        return "APPENDIX"
    return "CH1_7"


def find_last_l2_indices(elements, style_to_level):
    """预扫描一到七章，找出每一章最后一个二级标题的索引集合"""
    last_l2_set = set()
    region = "COVER"
    current_ch_last_l2 = None

    for idx, elem in enumerate(elements):
        if elem.tag != f"{W}p":
            continue
        lvl = get_para_level(elem, style_to_level)
        txt = get_clean_text(elem)
        if lvl == 1 and txt:
            if region == "CH1_7" and current_ch_last_l2 is not None:
                last_l2_set.add(current_ch_last_l2)
            region = classify_chapter(txt)
            current_ch_last_l2 = None
        elif region == "CH1_7" and lvl == 2 and txt:
            current_ch_last_l2 = idx

    if region == "CH1_7" and current_ch_last_l2 is not None:
        last_l2_set.add(current_ch_last_l2)

    return last_l2_set


def has_page_break_before(p):
    ppr = p.find(f"{W}pPr")
    if ppr is None:
        return False
    pbb = ppr.find(f"{W}pageBreakBefore")
    if pbb is None:
        return False
    val = (pbb.get(f"{W}val") or "true").lower()
    return val not in ("0", "false")


def set_page_break_before(p):
    ppr = p.find(f"{W}pPr")
    if ppr is None:
        ppr = etree.Element(f"{W}pPr")
        p.insert(0, ppr)
    pbb = ppr.find(f"{W}pageBreakBefore")
    if pbb is None:
        pbb = etree.Element(f"{W}pageBreakBefore")
        insert_ppr_child(ppr, pbb)
    else:
        pbb.attrib.pop(f"{W}val", None)


def append_page_break_to_para(p):
    r = etree.SubElement(p, f"{W}r")
    br = etree.SubElement(r, f"{W}br")
    br.set(f"{W}type", "page")


def strip_leading_page_breaks(p):
    """移除段落开头（首个文字前）的手动分页符，返回是否移除"""
    removed = False
    for child in list(p):
        if child.tag == f"{W}pPr":
            continue
        if child.tag == f"{W}r":
            brs = child.findall(f"{W}br[@{W}type='page']")
            has_text = any((t.text or "").strip() for t in child.findall(f"{W}t"))
            if brs:
                for br in brs:
                    child.remove(br)
                removed = True
                if len(child) == 0 or (len(child) == 1 and child[0].tag == f"{W}rPr"):
                    p.remove(child)
            if has_text:
                break
        else:
            break
    return removed


def has_leading_page_break(p):
    """判断段落自身开头（首个文本前）是否已包含手动分页符"""
    for node in p.iter():
        if node.tag == f"{W}br" and node.get(f"{W}type") == "page":
            return True
        if node.tag == f"{W}t" and node.text and node.text.strip():
            return False
    return False


# ================= 修复 1：00.007 目录区末尾罗马数字偶数（有意留空）补白 =================
def estimate_toc_section_pages(nodes, style_to_level, ch1_idx):
    """
    根据精简版目录条目数与 00.007 表格行数，估算目录+快速索引区（罗马数字节）占用的总页数。
    按二级标题文本（包含“快速导航与全书索引”或“00.007”）精准定位目录区起点，避免误计 00.000~00.006 表格。
    """
    toc_entries = 0
    for elem in nodes:
        if elem.tag != f"{W}p":
            continue
        lvl = get_para_level(elem, style_to_level)
        if lvl in (1, 2, 3) and get_clean_text(elem):
            toc_entries += 1

    # 按二级标题文本定位 00.007 目录区起点
    toc_start_idx = -1
    for i in range(ch1_idx):
        if nodes[i].tag != f"{W}p":
            continue
        lvl = get_para_level(nodes[i], style_to_level)
        txt = get_clean_text(nodes[i])
        if lvl == 2 and ("快速导航与全书索引" in txt or "00.007" in txt):
            toc_start_idx = i
            break

    # 若未命中则回退到第一章前最近的分节符（跳过封面分节符）
    if toc_start_idx == -1:
        sect_positions = [
            i for i in range(ch1_idx)
            if nodes[i].tag == f"{W}p" and nodes[i].find(f"{W}pPr/{W}sectPr") is not None
        ]
        if len(sect_positions) >= 2:
            toc_start_idx = sect_positions[-2]
        elif sect_positions:
            toc_start_idx = sect_positions[0]

    index_table_pages = 0
    tbls = [
        nodes[i]
        for i in range(toc_start_idx + 1, ch1_idx)
        if nodes[i].tag == f"{W}tbl" and not is_blank_marker_table(nodes[i])
    ]
    # 排除第一张阅读模式速选表，统计后续速查表行数
    for tbl in tbls[1:]:
        rows = len(tbl.findall(f"{W}tr"))
        index_table_pages += max(1, math.ceil(rows / 6.5))
    if index_table_pages == 0:
        index_table_pages = 3

    toc_pages = max(1, math.ceil((toc_entries + 10) / 22.0))
    return toc_pages + index_table_pages, toc_entries, index_table_pages


def pad_toc_section_even_page(nodes, style_to_level, toc_pad_mode, stats):
    """
    在 00.007 节末尾（最后一张速查表 </w:tbl> 之后、进入第一章 01. 快速定位与安全确认 之前）：
    若显式开启 --toc-pad-blank auto（且目录区估算为奇数页）或 always，补入两个相邻段落：
    1. 前一段：<w:pageBreakBefore/> + 居中“（有意留空）”（不含 sectPr，防止被上游脚本压成 1pt 控制段）；
    2. 后一段：无可见文字的纯 <w:p><w:pPr><w:sectPr>...</w:sectPr></w:pPr></w:p> 分节控制段。
    """
    if toc_pad_mode == "never":
        return nodes

    ch1_idx = None
    for i, el in enumerate(nodes):
        if el.tag == f"{W}p":
            lvl = get_para_level(el, style_to_level)
            txt = get_clean_text(el)
            if lvl == 1 and txt and classify_chapter(txt) == "CH1_7":
                ch1_idx = i
                break
    if ch1_idx is None:
        return nodes

    last_tbl_idx = None
    for i in range(ch1_idx - 1, -1, -1):
        if nodes[i].tag == f"{W}tbl":
            last_tbl_idx = i
            break
    if last_tbl_idx is None:
        return nodes

    between = nodes[last_tbl_idx + 1 : ch1_idx]
    has_blank_p = any(
        b.tag == f"{W}p" and BLANK_MARKER_RE.match(get_clean_text(b)) and b.find(f"{W}pPr/{W}sectPr") is None
        for b in between
    )
    has_pure_sect_p = any(
        b.tag == f"{W}p" and get_clean_text(b) == "" and b.find(f"{W}pPr/{W}sectPr") is not None
        for b in between
    )
    if has_blank_p and has_pure_sect_p:
        return nodes

    saved_sect_pr = None
    for b in between:
        if b.tag == f"{W}p":
            sp = b.find(f"{W}pPr/{W}sectPr")
            if sp is not None:
                saved_sect_pr = copy.deepcopy(sp)
                break
    if saved_sect_pr is None:
        return nodes

    est_pages, toc_entries, idx_pages = estimate_toc_section_pages(nodes, style_to_level, ch1_idx)
    need_pad = (toc_pad_mode == "always") or (est_pages % 2 == 1)

    if not need_pad:
        print(f"  [目录区奇偶核算] 约 {est_pages} 页（目录条目 {toc_entries}，速查表约 {idx_pages} 页），为偶数页，无需补白")
        return nodes

    # 段落 1：段前分页 + 居中（有意留空），不含 sectPr
    blank_p = etree.Element(f"{W}p")
    ppr = etree.SubElement(blank_p, f"{W}pPr")
    etree.SubElement(ppr, f"{W}pageBreakBefore")
    jc = etree.SubElement(ppr, f"{W}jc")
    jc.set(f"{W}val", "center")
    ppr_rpr = etree.SubElement(ppr, f"{W}rPr")
    rf = etree.SubElement(ppr_rpr, f"{W}rFonts")
    rf.set(f"{W}hint", "eastAsia")
    lg = etree.SubElement(ppr_rpr, f"{W}lang")
    lg.set(f"{W}eastAsia", "zh-CN")

    r_txt = etree.SubElement(blank_p, f"{W}r")
    rpr = etree.SubElement(r_txt, f"{W}rPr")
    rf2 = etree.SubElement(rpr, f"{W}rFonts")
    rf2.set(f"{W}hint", "eastAsia")
    lg2 = etree.SubElement(rpr, f"{W}lang")
    lg2.set(f"{W}eastAsia", "zh-CN")
    t = etree.SubElement(r_txt, f"{W}t")
    t.text = "（有意留空）"

    # 段落 2：无可见文字的纯分节控制段
    sect_p = etree.Element(f"{W}p")
    sect_ppr = etree.SubElement(sect_p, f"{W}pPr")
    sect_ppr.append(saved_sect_pr)

    new_nodes = nodes[: last_tbl_idx + 1] + [blank_p, sect_p] + nodes[ch1_idx:]
    stats["toc_blank_padded"] += 1
    print(
        f"  [补齐目录区偶数页] 目录条目 {toc_entries}，速查表约 {idx_pages} 页，核算约 {est_pages} 页（奇数），"
        f"已在 00.007 末表后补入居中（有意留空）段 + 独立分节控制段"
    )
    return new_nodes


# ================= 修复 2：保护并统一兜底 01~07 章正文粗楷体 + 3pt 左黑轨 =================
def style_single_run_kaiti(r):
    """将普通正文 run 设为中文 方正楷体_GBK + 西文/数字 Adwaita Sans + 加粗 + 纯黑 000000，保留上标/下划线/字号"""
    rpr = r.find(f"{W}rPr")
    if rpr is None:
        rpr = etree.Element(f"{W}rPr")
        r.insert(0, rpr)

    # 字体：东亚字符用方正楷体_GBK，西文与数字用 Adwaita Sans（不强改 w:cs）
    rfonts = rpr.find(f"{W}rFonts")
    if rfonts is None:
        rfonts = etree.Element(f"{W}rFonts")
        rpr.insert(0, rfonts)
    for attr in ("asciiTheme", "eastAsiaTheme", "hAnsiTheme"):
        rfonts.attrib.pop(f"{W}{attr}", None)
    rfonts.set(f"{W}ascii", BODY_ASCII_FONT_NAME)
    rfonts.set(f"{W}eastAsia", BODY_FONT_NAME)
    rfonts.set(f"{W}hAnsi", BODY_ASCII_FONT_NAME)

    # 加粗：<w:b/> 与 <w:bCs/>
    for b_tag in ("b", "bCs"):
        b_el = rpr.find(f"{W}{b_tag}")
        if b_el is None:
            b_el = etree.SubElement(rpr, f"{W}{b_tag}")
        else:
            b_el.attrib.pop(f"{W}val", None)

    # 纯黑：000000（移除主题色覆盖）
    color_el = rpr.find(f"{W}color")
    if color_el is None:
        color_el = etree.SubElement(rpr, f"{W}color")
    for attr in ("themeColor", "themeTint", "themeShade"):
        color_el.attrib.pop(f"{W}{attr}", None)
    color_el.set(f"{W}val", BODY_COLOR_HEX)


def style_streamlined_body_paragraphs(nodes, style_to_level, annotation_style_ids, stats):
    """
    遍历第 01~07 章所有 0X.00Y 小节（跳过 0X.000 使用说明）标题下方的全部正文段落（跳过所有三级/四级等子标题）：
    1. 重置 annotation text / 批注文本 等批注样式为普通正文；
    2. 正文文字 Run 统一设为中文 方正楷体_GBK + 西文/数字 Adwaita Sans + 加粗 + 纯黑 000000（保留上标与 EQ/w:ruby 注音小字字号）；
    3. 统一写入 3pt 黑色左竖线 <w:pBdr><w:left w:val="single" w:sz="24" w:space="10" w:color="000000"/></w:pBdr>；
    4. 统一对齐左边界：普通段 left="0" firstLine="0"，列表/手写列表/悬挂段 left="420" hanging="420"，清除 *Chars。
    """
    region = "COVER"
    in_target_l2 = False

    for elem in nodes:
        if elem.tag != f"{W}p":
            continue

        lvl = get_para_level(elem, style_to_level)
        txt = get_clean_text(elem)

        if lvl == 1 and txt:
            region = classify_chapter(txt)
            in_target_l2 = False
            continue

        if region not in ("CH1_7", "SUMMARY_CH"):
            continue

        if lvl == 2 and txt:
            # 跳过 0X.000 章首使用说明，其余 0X.00Y（含第八章极简汇总 08.001-08.007）均进入样式兜底
            is_intro = any(kw in txt for kw in CHAPTER_INTRO_KEYWORDS)
            in_target_l2 = not is_intro
            continue

        if lvl is not None:
            continue

        if not in_target_l2:
            continue

        # 跳过（有意留空）、独立分页符段落，以及 08.004 顶部的括号边界提示条
        if BLANK_MARKER_RE.match(txt) or is_standalone_page_break(elem) or txt.startswith("（提示：多意识体体验本身不等同于精神疾病"):
            continue

        # 内部空行保留左侧 3pt 黑轨并归零缩进，防止连续导引竖线在空行处断裂
        if not txt:
            if elem.find(f"{W}pPr/{W}sectPr") is not None:
                continue
            ppr_e = elem.find(f"{W}pPr")
            if ppr_e is None:
                ppr_e = etree.Element(f"{W}pPr")
                elem.insert(0, ppr_e)
            pbdr_e = ppr_e.find(f"{W}pBdr")
            if pbdr_e is None:
                pbdr_e = etree.Element(f"{W}pBdr")
                insert_ppr_child(ppr_e, pbdr_e)
            lb_e = pbdr_e.find(f"{W}left")
            if lb_e is None:
                lb_e = etree.SubElement(pbdr_e, f"{W}left")
            lb_e.set(f"{W}val", "single")
            lb_e.set(f"{W}sz", "24")
            lb_e.set(f"{W}space", "10")
            lb_e.set(f"{W}color", BODY_COLOR_HEX)
            ind_e = ppr_e.find(f"{W}ind")
            if ind_e is None:
                ind_e = etree.Element(f"{W}ind")
                insert_ppr_child(ppr_e, ind_e)
            for ca in ("leftChars", "rightChars", "firstLineChars", "hangingChars", "hanging"):
                ind_e.attrib.pop(f"{W}{ca}", None)
            ind_e.set(f"{W}left", "0")
            ind_e.set(f"{W}firstLine", "0")
            continue

        ppr = elem.find(f"{W}pPr")
        if ppr is None:
            ppr = etree.Element(f"{W}pPr")
            elem.insert(0, ppr)

        # 1. 若为批注样式（annotation text / annotation subject），重置为普通正文
        ps = ppr.find(f"{W}pStyle")
        if ps is not None and ps.get(f"{W}val") in annotation_style_ids:
            ppr.remove(ps)
            stats["annotation_styles_reset"] += 1

        # 2. 统一写入左侧 3pt 黑色导引竖线
        pbdr = ppr.find(f"{W}pBdr")
        if pbdr is None:
            pbdr = etree.Element(f"{W}pBdr")
            insert_ppr_child(ppr, pbdr)
        left_bdr = pbdr.find(f"{W}left")
        if left_bdr is None:
            left_bdr = etree.SubElement(pbdr, f"{W}left")
        left_bdr.set(f"{W}val", "single")
        left_bdr.set(f"{W}sz", "24")
        left_bdr.set(f"{W}space", "10")
        left_bdr.set(f"{W}color", BODY_COLOR_HEX)

        # 3. 统一缩进并清除 *Chars，保证外侧左边界严格对齐在 0pt
        ind = ppr.find(f"{W}ind")
        num_pr = ppr.find(f"{W}numPr")
        has_num = False
        if num_pr is not None:
            num_id_el = num_pr.find(f"{W}numId")
            if num_id_el is None or num_id_el.get(f"{W}val") != "0":
                has_num = True

        existing_hanging = False
        if ind is not None:
            h_val = ind.get(f"{W}hanging")
            if h_val and h_val.isdigit() and int(h_val) > 0:
                existing_hanging = True
        else:
            ind = etree.Element(f"{W}ind")
            insert_ppr_child(ppr, ind)

        for char_attr in ("leftChars", "rightChars", "firstLineChars", "hangingChars"):
            ind.attrib.pop(f"{W}{char_attr}", None)

        is_list_or_hanging = has_num or existing_hanging or bool(RE_MANUAL_LIST_PREFIX.match(txt))
        if is_list_or_hanging:
            ind.set(f"{W}left", "420")
            ind.set(f"{W}hanging", "420")
            ind.attrib.pop(f"{W}firstLine", None)
        else:
            ind.set(f"{W}left", "0")
            ind.set(f"{W}firstLine", "0")
            ind.attrib.pop(f"{W}hanging", None)

        # 4. 统一正文文字 Run 为 方正楷体_GBK + 加粗 + 纯黑（保护 EQ 域指令与 w:ruby 上方小字）
        in_field = False
        in_result = False
        for child in elem:
            if child.tag != f"{W}r":
                continue

            fc = child.find(f"{W}fldChar")
            if fc is not None:
                ft = fc.get(f"{W}fldCharType")
                if ft == "begin":
                    in_field = True
                    in_result = False
                elif ft == "separate":
                    in_result = True
                elif ft == "end":
                    in_field = False
                    in_result = False
                continue

            # 跳过域代码指令区（如 EQ 注音域内部），保持注音上方小字字号与单下划线完整不动
            if in_field and not in_result:
                continue

            # 若包含 <w:ruby>，仅美化 rubyBase 内的 run，绝不改动 <w:rt> 上方注音小字
            ruby_el = child.find(f"{W}ruby")
            if ruby_el is not None:
                for base_r in ruby_el.findall(f"{W}rubyBase/{W}r"):
                    if base_r.find(f"{W}t") is not None:
                        style_single_run_kaiti(base_r)
                continue

            if child.find(f"{W}t") is not None:
                style_single_run_kaiti(child)

        stats["body_paras_styled"] += 1


# ================= 修复 3：移除非封面节的 <w:titlePg/> =================
def sanitize_section_breaks(doc_root, stats):
    """检查全书所有 <w:sectPr>：除第 1 节（封面节）外，删除其余所有节中的 <w:titlePg/>"""
    body = doc_root.find(f"{W}body")
    all_sectprs = []
    for child in body:
        if child.tag == f"{W}p":
            sp = child.find(f"{W}pPr/{W}sectPr")
            if sp is not None:
                all_sectprs.append(sp)
        elif child.tag == f"{W}sectPr":
            all_sectprs.append(child)

    for idx, sp in enumerate(all_sectprs):
        if idx == 0:
            # 保留第 1 节（封面节）的首页不同设置
            continue
        for tp in list(sp.findall(f"{W}titlePg")):
            sp.remove(tp)
            stats["titlepg_removed"] += 1

    return len(all_sectprs)


# ================= 第零章导览适配 =================
def adapt_ch0_guides(nodes, style_to_level, stats):
    """适配 00.000 句号、00.004.001 精简版说明、00.006.000 版面视觉设计、00.007.000 阅读模式速选"""
    region = "COVER"
    in_00_000 = False
    last_00_000_para = None
    in_visual_design = False
    visual_anchor_idx = None
    visual_sample_p = None
    visual_already_adapted = False
    drop_indices = set()
    inserts = []

    for idx, elem in enumerate(nodes):
        if elem.tag == f"{W}p":
            lvl = get_para_level(elem, style_to_level)
            txt = get_clean_text(elem)

            if lvl == 1 and txt:
                region = classify_chapter(txt)
                in_00_000 = False
                in_visual_design = False
                continue

            if region != "CH0":
                continue

            if lvl == 2 and "意见" in txt and "建议" in txt:
                in_00_000 = True
                last_00_000_para = None
                continue
            elif in_00_000:
                if lvl in (1, 2) and txt:
                    in_00_000 = False
                    if last_00_000_para is not None:
                        lt = get_clean_text(last_00_000_para)
                        if "心理援助热线" in lt and not lt.endswith("。"):
                            replace_substring_in_para(last_00_000_para, "心理援助热线", "心理援助热线。")
                            stats["upstream_fixes"] += 1
                elif txt and not BLANK_MARKER_RE.match(txt):
                    last_00_000_para = elem

            if "01.001.002" in txt:
                if replace_substring_in_para(elem, "01.001.002", "00.007.002"):
                    stats["ch0_adapted"] += 1
                    print("  [适配 00.002.000] 示例编号 01.001.002 -> 00.007.002（精简版有效三级节号）")

            if "只保留全书的【逐步解释版】" in txt and "默认采用脱敏标准" in txt:
                replace_para_text(elem, CH0_STREAMLINED_DESC_TEXT)
                stats["ch0_adapted"] += 1
                print("  [适配 00.004.001] 已更新精简版本脱敏与填写说明")

            if lvl == 3 and "版面视觉设计" in txt and "特性" not in txt:
                in_visual_design = True
                visual_anchor_idx = None
                visual_sample_p = None
                visual_already_adapted = False
                continue
            elif in_visual_design:
                if lvl is not None and txt:
                    if not visual_already_adapted and visual_anchor_idx is not None:
                        new_p = copy.deepcopy(visual_sample_p)
                        replace_para_text(new_p, CH0_VISUAL_GUIDE_TEXT)
                        inserts.append((visual_anchor_idx, new_p))
                        stats["ch0_adapted"] += 1
                        print("  [适配 00.006.000] 已移除简易/标准版寻址条目并补充精简版说明")
                    in_visual_design = False
                else:
                    if "本书正文已全部精简为大字号粗楷体" in txt:
                        visual_already_adapted = True
                    elif any(
                        k in txt
                        for k in (
                            "上下横线夹住的【简易版】",
                            "用醒目横线框出来的短块就是【简易版】",
                            "普通字体的【详细（标准）版】",
                            "普通字体的【详细(标准)版】",
                            "平时状态稳定时填写信息、查药物表格",
                        )
                    ):
                        drop_indices.add(idx)
                    elif txt:
                        visual_anchor_idx = idx
                        if visual_sample_p is None:
                            visual_sample_p = elem

            if lvl in (2, 3) and "阅读模式速选" in txt:
                next_p = nodes[idx + 1] if idx + 1 < len(nodes) else None
                already_has_note = (
                    next_p is not None
                    and next_p.tag == f"{W}p"
                    and "本册为【精简版本】" in get_clean_text(next_p)
                )
                if not already_has_note:
                    note_p = etree.Element(f"{W}p")
                    r = etree.SubElement(note_p, f"{W}r")
                    t = etree.SubElement(r, f"{W}t")
                    t.set(XML_SPACE, "preserve")
                    t.text = CH0_MODE_TABLE_NOTE_TEXT
                    inserts.append((idx, note_p))
                    stats["ch0_adapted"] += 1
                    print("  [适配 00.007.000] 已在阅读模式速选表上方插入精简版本说明")
                for look_i in range(idx + 1, min(len(nodes), idx + 4)):
                    if nodes[look_i].tag == f"{W}tbl":
                        tbl = nodes[look_i]
                        for cell_p in tbl.findall(f".//{W}p"):
                            ct = get_clean_text(cell_p)
                            if "看【简易版】" in ct and "完整版本" not in ct:
                                replace_substring_in_para(
                                    cell_p,
                                    "看【简易版】",
                                    "请查阅《完整版本》中的【简易版】（本精简版已省略）",
                                )
                            elif "看【详细（标准）版】" in ct and "完整版本" not in ct:
                                replace_substring_in_para(
                                    cell_p,
                                    "看【详细（标准）版】",
                                    "请查阅《完整版本》中的【详细（标准）版】（本精简版已省略）",
                                )
                        break

    insert_map = {}
    for after_idx, new_elem in inserts:
        insert_map.setdefault(after_idx, []).append(new_elem)

    new_nodes = []
    for idx, elem in enumerate(nodes):
        if idx in drop_indices:
            preserve_sectpr_on_drop(new_nodes, elem)
        else:
            new_nodes.append(elem)
        if idx in insert_map:
            new_nodes.extend(insert_map[idx])

    return new_nodes


# ================= 小节内填空脚注上标重编号 =================
def is_superscript_digit_run(r):
    va = r.find(f"{W}rPr/{W}vertAlign")
    if va is None or va.get(f"{W}val") != "superscript":
        return None
    txt = "".join(t.text for t in r.findall(f"{W}t") if t.text).strip()
    if re.fullmatch(r"\d{1,2}", txt):
        return txt
    return None


def _rebuild_note_para_with_sup(p, new_num_str, body_text):
    """将底部注释行统一拆分为 [上标数字 Run] + [正文 Run]，确保 Word 与 PDF 均识别为上标提示行"""
    sample_rpr = None
    for r in p.findall(f"{W}r"):
        rpr = r.find(f"{W}rPr")
        if rpr is not None:
            va = rpr.find(f"{W}vertAlign")
            if va is None or va.get(f"{W}val") != "superscript":
                sample_rpr = copy.deepcopy(rpr)
                break
    if sample_rpr is None:
        first_r = p.find(f"{W}r")
        if first_r is not None and first_r.find(f"{W}rPr") is not None:
            sample_rpr = copy.deepcopy(first_r.find(f"{W}rPr"))
            va_old = sample_rpr.find(f"{W}vertAlign")
            if va_old is not None:
                sample_rpr.remove(va_old)

    sup_rpr = copy.deepcopy(sample_rpr) if sample_rpr is not None else etree.Element(f"{W}rPr")
    va_el = sup_rpr.find(f"{W}vertAlign")
    if va_el is None:
        va_el = etree.SubElement(sup_rpr, f"{W}vertAlign")
    va_el.set(f"{W}val", "superscript")

    for r in list(p.findall(f"{W}r")):
        p.remove(r)

    r_sup = etree.SubElement(p, f"{W}r")
    r_sup.append(sup_rpr)
    t_sup = etree.SubElement(r_sup, f"{W}t")
    t_sup.text = new_num_str

    clean_body = body_text.lstrip()
    sep = "" if clean_body.startswith("[") else " "
    r_body = etree.SubElement(p, f"{W}r")
    if sample_rpr is not None:
        r_body.append(sample_rpr)
    t_body = etree.SubElement(r_body, f"{W}t")
    t_body.set(XML_SPACE, "preserve")
    t_body.text = sep + clean_body
    return True


def update_note_line_number(p, new_num_str):
    full_txt = get_clean_text(p)
    m = re.match(r"^\s*\d{1,2}\s*(.*)$", full_txt, re.DOTALL)
    if not m:
        return False
    return _rebuild_note_para_with_sup(p, new_num_str, m.group(1))


def prepend_note_line_number(p, new_num_str):
    full_txt = get_clean_text(p)
    if not full_txt:
        return False
    return _rebuild_note_para_with_sup(p, new_num_str, full_txt)


def renumber_footnotes_in_sections(nodes, style_to_level, stats):
    """遍历一到七章内每个保留的二级小节，对填空上标与底部注释行从 1 重新连续编号，移除悬空孤立上标"""
    region = "COVER"
    current_sec_paras = []

    def process_section(paras):
        if not paras:
            return
        next_num = 0
        active_refs = {}
        active_order = []
        orphan_runs = []

        for p_idx, p in enumerate(paras):
            txt = get_clean_text(p)
            if not txt:
                continue

            m_num_note = NUMBERED_NOTE_LINE_RE.match(txt)
            is_bare_note = (not m_num_note) and bool(BARE_NOTE_LINE_RE.match(txt))

            runs = p.findall(f"{W}r")
            body_sups = []
            for r_i, r in enumerate(runs):
                d = is_superscript_digit_run(r)
                if d is not None:
                    if r_i == 0 and m_num_note:
                        continue
                    body_sups.append((r_i, r, d))

            if m_num_note and not body_sups:
                old_num = m_num_note.group(1)
                if old_num in active_refs:
                    next_num += 1
                    new_s = str(next_num)
                    for _, ref_r in active_refs.pop(old_num):
                        for t in ref_r.findall(f"{W}t"):
                            if t.text and t.text.strip():
                                t.text = new_s
                                break
                    if old_num in active_order:
                        active_order.remove(old_num)
                    update_note_line_number(p, new_s)
                    stats["footnotes_renumbered"] += 1
                continue

            if is_bare_note and not body_sups:
                matched_key = None
                for k in active_order:
                    ref_list = active_refs.get(k, [])
                    if ref_list and (p_idx - ref_list[-1][0] <= 2):
                        matched_key = k
                        break
                if matched_key is not None:
                    next_num += 1
                    new_s = str(next_num)
                    for _, ref_r in active_refs.pop(matched_key):
                        for t in ref_r.findall(f"{W}t"):
                            if t.text and t.text.strip():
                                t.text = new_s
                                break
                    active_order.remove(matched_key)
                    prepend_note_line_number(p, new_s)
                    stats["footnotes_renumbered"] += 1
                continue

            for r_i, r, d in body_sups:
                following_txt = "".join(
                    "".join(t.text for t in nr.findall(f"{W}t") if t.text)
                    for nr in runs[r_i + 1 : r_i + 3]
                )
                if INLINE_NOTE_FOLLOW_RE.match(following_txt):
                    orphan_runs.append((p, r))
                    continue

                if d in active_refs and active_refs[d]:
                    if p_idx - active_refs[d][-1][0] > 2:
                        for _, stale_r in active_refs[d]:
                            sp = stale_r.getparent()
                            if sp is not None:
                                orphan_runs.append((sp, stale_r))
                        active_refs[d] = []
                else:
                    active_refs[d] = []
                    active_order.append(d)
                active_refs[d].append((p_idx, r))

        for k in list(active_refs.keys()):
            for _, ref_r in active_refs[k]:
                parent = ref_r.getparent()
                if parent is not None:
                    orphan_runs.append((parent, ref_r))

        for parent_p, bad_r in orphan_runs:
            if bad_r.getparent() is parent_p:
                parent_p.remove(bad_r)
                stats["orphan_sups_removed"] += 1

    for elem in nodes:
        if elem.tag != f"{W}p":
            continue
        lvl = get_para_level(elem, style_to_level)
        txt = get_clean_text(elem)

        if lvl == 1 and txt:
            process_section(current_sec_paras)
            current_sec_paras = []
            region = classify_chapter(txt)
            continue

        if region in ("CH1_7", "SUMMARY_CH"):
            if lvl in (2, 3) and txt:
                process_section(current_sec_paras)
                current_sec_paras = []
            else:
                current_sec_paras.append(elem)

    process_section(current_sec_paras)


# ================= 附录 C 保护与兜底 =================
def extract_sample_eq_runs(elements):
    """从正文现有段落提取一组标准的 EQ 注音域 + 单下划线模板，用于附录 C 兜底克隆"""
    for el in elements:
        if el.tag != f"{W}p":
            continue
        runs = el.findall(f"{W}r")
        i = 0
        while i < len(runs):
            fc = runs[i].find(f"{W}fldChar")
            if fc is not None and fc.get(f"{W}fldCharType") == "begin":
                j = i + 1
                field_runs = [runs[i]]
                while j < len(runs):
                    field_runs.append(runs[j])
                    fc2 = runs[j].find(f"{W}fldChar")
                    if fc2 is not None and fc2.get(f"{W}fldCharType") == "end":
                        break
                    j += 1
                instr = "".join(
                    it.text for r in field_runs for it in r.findall(f"{W}instrText") if it.text
                )
                if EQ_RUBY_RE.match(instr):
                    return [copy.deepcopy(r) for r in field_runs]
                i = j + 1
            else:
                i += 1
    return None


def build_eq_ruby_runs(template_runs, ruby_term, plain_term, base_rpr=None):
    """克隆正文 EQ 注音域结构，生成“单下划线白话 + 上方原词注音”的 runs"""
    if template_runs:
        cloned = [copy.deepcopy(r) for r in template_runs]
        instr_runs = [r for r in cloned if r.find(f"{W}instrText") is not None]
        if len(instr_runs) >= 5:
            instr_runs[1].find(f"{W}instrText").text = f"({ruby_term})"
            instr_runs[3].find(f"{W}instrText").text = plain_term
            rpr3 = instr_runs[3].find(f"{W}rPr")
            if rpr3 is None:
                rpr3 = etree.Element(f"{W}rPr")
                instr_runs[3].insert(0, rpr3)
            if rpr3.find(f"{W}u") is None:
                u = etree.SubElement(rpr3, f"{W}u")
                u.set(f"{W}val", "single")
            return cloned

    def mk_r(child_tag, text=None, fld_type=None, underline=False):
        r = etree.Element(f"{W}r")
        rpr = copy.deepcopy(base_rpr) if base_rpr is not None else etree.Element(f"{W}rPr")
        if underline:
            if rpr.find(f"{W}u") is None:
                u = etree.SubElement(rpr, f"{W}u")
                u.set(f"{W}val", "single")
        if len(rpr):
            r.append(rpr)
        if fld_type:
            fc = etree.SubElement(r, f"{W}fldChar")
            fc.set(f"{W}fldCharType", fld_type)
        else:
            el = etree.SubElement(r, child_tag)
            el.set(XML_SPACE, "preserve")
            el.text = text
        return r

    return [
        mk_r(None, fld_type="begin"),
        mk_r(f"{W}instrText", ' EQ \\* jc0 \\* "Font:方正楷体_GBK" \\* hps20 \\o \\ad(\\s \\up 15'),
        mk_r(f"{W}instrText", f"({ruby_term})"),
        mk_r(f"{W}instrText", ","),
        mk_r(f"{W}instrText", plain_term, underline=True),
        mk_r(f"{W}instrText", ")"),
        mk_r(None, fld_type="end"),
    ]


def _split_appendix_c_soft_breaks_and_runs(p_elem):
    """
    附录 C 段落规范化：
    1. 若段落内含软回车 <w:br/>（非分页符，type 为空或 'textWrapping'）或 <w:t> 内含 '\n'，
       在软回车处拆分为多个独立的 <w:p>（保留原 pPr 与各自 rPr，sectPr 仅保留在最后一段）；
    2. 将含多个 <w:t> 子节点的普通 <w:r> 拆分为每个 <w:r> 仅含单个 <w:t>，防止漏处理后续文本。
    """
    orig_ppr = p_elem.find(f"{W}pPr")
    orig_sectpr = None
    base_ppr = None
    if orig_ppr is not None:
        base_ppr = copy.deepcopy(orig_ppr)
        sp = base_ppr.find(f"{W}sectPr")
        if sp is not None:
            orig_sectpr = copy.deepcopy(sp)
            base_ppr.remove(sp)

    def _new_p():
        np = etree.Element(f"{W}p")
        if base_ppr is not None:
            np.append(copy.deepcopy(base_ppr))
        return np

    def _make_text_r(rpr, text_str):
        nr = etree.Element(f"{W}r")
        if rpr is not None:
            nr.append(copy.deepcopy(rpr))
        nt = etree.SubElement(nr, f"{W}t")
        nt.set(XML_SPACE, "preserve")
        nt.text = text_str
        return nr

    paragraphs = []
    cur_p = _new_p()
    in_field = False

    for child in list(p_elem):
        if child.tag == f"{W}pPr":
            continue
        if child.tag != f"{W}r":
            cur_p.append(copy.deepcopy(child))
            continue

        fc = child.find(f"{W}fldChar")
        if fc is not None:
            ft = fc.get(f"{W}fldCharType")
            if ft == "begin":
                in_field = True
            elif ft == "end":
                in_field = False
            cur_p.append(copy.deepcopy(child))
            continue

        if in_field or child.find(f"{W}ruby") is not None or child.find(f"{W}instrText") is not None:
            cur_p.append(copy.deepcopy(child))
            continue

        rpr = child.find(f"{W}rPr")
        r_children = [c for c in child if c.tag != f"{W}rPr"]
        if not r_children:
            cur_p.append(copy.deepcopy(child))
            continue

        for rc in r_children:
            if rc.tag == f"{W}br":
                br_type = (rc.get(f"{W}type") or "").strip()
                if br_type in ("", "textWrapping"):
                    # 软回车：结束当前段落并开启新段落
                    paragraphs.append(cur_p)
                    cur_p = _new_p()
                else:
                    # 分页符/分栏符原样保留在独立 run 中
                    nr = etree.Element(f"{W}r")
                    if rpr is not None:
                        nr.append(copy.deepcopy(rpr))
                    nr.append(copy.deepcopy(rc))
                    cur_p.append(nr)
            elif rc.tag == f"{W}t":
                txt_val = rc.text or ""
                if "\n" in txt_val:
                    parts = txt_val.split("\n")
                    for idx_part, part in enumerate(parts):
                        if part:
                            cur_p.append(_make_text_r(rpr, part))
                        if idx_part < len(parts) - 1:
                            paragraphs.append(cur_p)
                            cur_p = _new_p()
                else:
                    cur_p.append(_make_text_r(rpr, txt_val))
            else:
                nr = etree.Element(f"{W}r")
                if rpr is not None:
                    nr.append(copy.deepcopy(rpr))
                nr.append(copy.deepcopy(rc))
                cur_p.append(nr)

    paragraphs.append(cur_p)

    # 若原段落带有 sectPr，仅挂载在拆分后的最后一个段落上
    if orig_sectpr is not None:
        last_p = paragraphs[-1]
        lppr = last_p.find(f"{W}pPr")
        if lppr is None:
            lppr = etree.Element(f"{W}pPr")
            last_p.insert(0, lppr)
        insert_ppr_child(lppr, orig_sectpr)

    return paragraphs


def sanitize_appendix_c(nodes, style_to_level, eq_template, stats):
    """附录 C（08.002）保护与兜底：先规范化软回车与多文本 Run，再保留既有 EQ/w:ruby/w:u，清洗 Markdown、大写网址及未加注音术语"""
    in_app_c = False
    term_pattern = re.compile("|".join(re.escape(k) for k, _ in APPENDIX_C_RUBY_TERMS))
    term_map = dict(APPENDIX_C_RUBY_TERMS)

    # 第 1 步：对附录 C 段落执行软回车拆段与多 <w:t> Run 归一化
    expanded_nodes = []
    for elem in nodes:
        if elem.tag != f"{W}p":
            expanded_nodes.append(elem)
            continue
        lvl = get_para_level(elem, style_to_level)
        txt = get_clean_text(elem)

        if lvl in (1, 2) and txt:
            if "附录 C" in txt or "附录C" in txt or "图形化引导卡" in txt:
                in_app_c = True
            else:
                in_app_c = False
            expanded_nodes.append(elem)
            continue

        if not in_app_c:
            expanded_nodes.append(elem)
            continue

        split_ps = _split_appendix_c_soft_breaks_and_runs(elem)
        if len(split_ps) > 1:
            stats["appendix_c_softbreaks_split"] = stats.get("appendix_c_softbreaks_split", 0) + (len(split_ps) - 1)
        expanded_nodes.extend(split_ps)

    # 第 2 步：逐段执行 Markdown 清洗、网址小写化与术语注音替换
    in_app_c = False
    for elem in expanded_nodes:
        if elem.tag != f"{W}p":
            continue
        lvl = get_para_level(elem, style_to_level)
        txt = get_clean_text(elem)

        if lvl in (1, 2) and txt:
            if "附录 C" in txt or "附录C" in txt or "图形化引导卡" in txt:
                in_app_c = True
            else:
                in_app_c = False
            continue

        if not in_app_c:
            continue

        in_field = False
        first_plain_handled = False
        for child in list(elem):
            if child.tag != f"{W}r":
                continue
            fc = child.find(f"{W}fldChar")
            if fc is not None:
                ft = fc.get(f"{W}fldCharType")
                if ft == "begin":
                    in_field = True
                elif ft == "end":
                    in_field = False
                continue
            if in_field or child.find(f"{W}ruby") is not None:
                continue

            t = child.find(f"{W}t")
            if t is None or not t.text:
                continue

            orig_t = t.text
            cur_t = orig_t

            if not first_plain_handled and cur_t.strip():
                first_plain_handled = True
                if re.match(r"^\s*#{1,6}\s+", cur_t):
                    cur_t = re.sub(r"^\s*#{1,6}\s+", "", cur_t)
                    rpr = child.find(f"{W}rPr")
                    if rpr is None:
                        rpr = etree.Element(f"{W}rPr")
                        child.insert(0, rpr)
                    if rpr.find(f"{W}b") is None:
                        etree.SubElement(rpr, f"{W}b")
                elif re.match(r"^\s*\*\s+", cur_t):
                    cur_t = re.sub(r"^\s*\*\s+", "• ", cur_t)

            cur_t = cur_t.replace("`", "").replace("\\[", "[").replace("\\]", "]")

            if "OPENLIST.ODYY345.COM" in cur_t.upper():
                cur_t = re.sub(
                    r"https?://openlist\.odyy345\.com/?",
                    lambda m: m.group(0).lower(),
                    cur_t,
                    flags=re.IGNORECASE,
                )
                rpr = child.find(f"{W}rPr")
                if rpr is not None:
                    caps = rpr.find(f"{W}caps")
                    if caps is not None:
                        rpr.remove(caps)

            if cur_t != orig_t:
                t.text = cur_t
                t.set(XML_SPACE, "preserve")
                stats["appendix_c_cleaned"] += 1

        in_field = False
        new_children = []
        para_changed = False
        children_list = list(elem)
        for ch_idx, child in enumerate(children_list):
            if child.tag != f"{W}r":
                new_children.append(child)
                continue
            fc = child.find(f"{W}fldChar")
            if fc is not None:
                ft = fc.get(f"{W}fldCharType")
                if ft == "begin":
                    in_field = True
                elif ft == "end":
                    in_field = False
                new_children.append(child)
                continue
            if in_field or child.find(f"{W}ruby") is not None:
                new_children.append(child)
                continue

            t = child.find(f"{W}t")
            if t is None or not t.text or not term_pattern.search(t.text):
                new_children.append(child)
                continue

            rpr = child.find(f"{W}rPr")
            pos = 0
            text_val = t.text
            for m in term_pattern.finditer(text_val):
                if m.start() > pos:
                    pre_r = copy.deepcopy(child)
                    pt = pre_r.find(f"{W}t")
                    pt.text = text_val[pos : m.start()]
                    pt.set(XML_SPACE, "preserve")
                    new_children.append(pre_r)
                ruby_term = m.group(0)
                plain_term = term_map[ruby_term]
                new_children.extend(build_eq_ruby_runs(eq_template, ruby_term, plain_term, rpr))

                # 若匹配到“卡在前台”且紧随其后的文本以“撑不住”开头，自动在注音域后补普通文本顿号“、”
                if ruby_term == "卡在前台":
                    tail_str = text_val[m.end() :]
                    if not tail_str:
                        for nxt_ch in children_list[ch_idx + 1 :]:
                            if nxt_ch.tag == f"{W}r":
                                nt_el = nxt_ch.find(f"{W}t")
                                if nt_el is not None and nt_el.text:
                                    tail_str = nt_el.text
                                    break
                    if tail_str.startswith("撑不住"):
                        comma_r = etree.Element(f"{W}r")
                        if rpr is not None:
                            comma_r.append(copy.deepcopy(rpr))
                        ct = etree.SubElement(comma_r, f"{W}t")
                        ct.set(XML_SPACE, "preserve")
                        ct.text = "、"
                        new_children.append(comma_r)

                stats["appendix_c_ruby_added"] += 1
                para_changed = True
                pos = m.end()
            if pos < len(text_val):
                post_r = copy.deepcopy(child)
                pt = post_r.find(f"{W}t")
                pt.text = text_val[pos:]
                pt.set(XML_SPACE, "preserve")
                new_children.append(post_r)

        if para_changed:
            for ch in list(elem):
                elem.remove(ch)
            for ch in new_children:
                elem.append(ch)

    return expanded_nodes


# ================= 日期同步与 TOC 更新 =================
def parse_build_date(date_arg, cover_nodes, core_xml):
    if date_arg:
        m = re.match(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$", date_arg.strip())
        if not m:
            raise ValueError(f"日期格式应为 YYYY/MM/DD 或 YYYY-MM-DD，当前输入：{date_arg}")
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))

    for p in cover_nodes[:30]:
        if p.tag != f"{W}p":
            continue
        txt = get_clean_text(p)
        m = re.search(r"修订时间[：:]\s*(\d{4})[/-](\d{1,2})[/-](\d{1,2})", txt)
        if m:
            return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))

    if core_xml:
        try:
            croot = etree.fromstring(core_xml)
            mod = croot.find(f"{DCTERMS}modified")
            if mod is not None and mod.text:
                m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", mod.text.strip())
                if m:
                    return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except Exception:
            pass

    return datetime.date.today()


def sync_dates_in_doc(nodes, style_to_level, build_date, stats):
    date_slash = build_date.strftime("%Y/%m/%d")
    in_00_005 = False

    for elem in nodes:
        if elem.tag != f"{W}p":
            continue
        lvl = get_para_level(elem, style_to_level)
        txt = get_clean_text(elem)

        if "修订时间" in txt:
            m = re.search(r"\d{4}[/-]\d{1,2}[/-]\d{1,2}", txt)
            if m and m.group(0) != date_slash:
                replace_substring_in_para(elem, m.group(0), date_slash)
                stats["dates_synced"] += 1

        if lvl == 2 and "修订记录" in txt:
            in_00_005 = True
            continue
        elif in_00_005:
            if lvl in (1, 2) and txt:
                in_00_005 = False
            elif txt and ("REV" in txt or "定稿" in txt):
                m_q = re.search(r"<未定>\s*\?{4}/\?{2}/\?{2}", txt)
                m_d = re.search(r"\d{4}[/-]\d{1,2}[/-]\d{1,2}", txt)
                if m_q:
                    replace_substring_in_para(elem, m_q.group(0), date_slash)
                    stats["dates_synced"] += 1
                elif m_d and m_d.group(0) != date_slash:
                    replace_substring_in_para(elem, m_d.group(0), date_slash)
                    stats["dates_synced"] += 1


def sync_header_xml(header_raw, build_date):
    month_abbr = build_date.strftime("%b").upper()
    day_str = build_date.strftime("%d")
    header_date = f"{month_abbr} {day_str}"

    root = etree.fromstring(header_raw)
    changed = False
    for t in root.findall(f".//{W}t"):
        if t.text and re.fullmatch(r"\s*(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\s+\d{1,2}\s*", t.text, re.I):
            if t.text.strip().upper() != header_date:
                t.text = header_date
                changed = True

    # 精简版二级标题合并了“【逐步解释版】”后缀较长，将页眉中栏 STYLEREF "标题 2" 字号收敛至 9pt (sz=18) 防横向截断
    for tc in root.findall(f".//{W}tc"):
        instr_all = "".join(it.text or "" for it in tc.findall(f".//{W}instrText"))
        if "STYLEREF" in instr_all and ("标题 2" in instr_all or "Heading 2" in instr_all) and "\\n" not in instr_all:
            for rpr in tc.findall(f".//{W}rPr"):
                for stag in ("sz", "szCs"):
                    sz_el = rpr.find(f"{W}{stag}")
                    if sz_el is None:
                        sz_el = etree.SubElement(rpr, f"{W}{stag}")
                    if sz_el.get(f"{W}val") != "18":
                        sz_el.set(f"{W}val", "18")
                        changed = True

    if not changed:
        return header_raw
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def sync_core_xml(core_raw, build_date):
    root = etree.fromstring(core_raw)
    mod = root.find(f"{DCTERMS}modified")
    if mod is not None:
        mod.text = f"{build_date.strftime('%Y-%m-%d')}T12:00:00Z"
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def rebuild_streamlined_toc_sdt(doc_root, style_to_level):
    """重建精简版 <w:sdt> 静态目录缓存并清理孤立书签，消除指向已裁剪标准版/简易版标题的失效 _Toc 链接"""
    body = doc_root.find(f"{W}body")
    if body is None:
        return 0
    sdt = body.find(f"{W}sdt")
    if sdt is None:
        return 0
    sdt_content = sdt.find(f"{W}sdtContent")
    if sdt_content is None:
        return 0

    toc_style_map = {1: "22", 2: "25", 3: "15"}
    ch_cnt = -1
    h2_cnt = -1
    h3_cnt = -1
    next_bm_id = 880000
    entries = []

    for child in body:
        if child.tag != f"{W}p":
            continue
        lvl = get_para_level(child, style_to_level)
        if lvl not in (1, 2, 3):
            continue
        txt = get_clean_text(child)
        if not txt or txt == "目录":
            continue
        if lvl == 1:
            ch_cnt += 1
            h2_cnt = -1
            h3_cnt = -1
            prefix = f"{ch_cnt:02d}. "
        elif lvl == 2:
            h2_cnt += 1
            h3_cnt = -1
            prefix = f"{ch_cnt:02d}.{h2_cnt:03d}. "
        else:
            h3_cnt += 1
            prefix = f"{ch_cnt:02d}.{h2_cnt:03d}.{h3_cnt:03d}. "

        bm_name = None
        for bm in child.findall(f"{W}bookmarkStart"):
            nm = bm.get(f"{W}name") or ""
            if nm.startswith("_Toc"):
                bm_name = nm
                break
        if not bm_name:
            next_bm_id += 1
            bm_name = f"_TocLITE{next_bm_id}"
            bms = etree.Element(f"{W}bookmarkStart")
            bms.set(f"{W}id", str(next_bm_id))
            bms.set(f"{W}name", bm_name)
            bme = etree.Element(f"{W}bookmarkEnd")
            bme.set(f"{W}id", str(next_bm_id))
            ppr = child.find(f"{W}pPr")
            if ppr is not None:
                ppr.addnext(bms)
            else:
                child.insert(0, bms)
            child.append(bme)
        entries.append((lvl, prefix, txt, bm_name))

    old_ps = sdt_content.findall(f"{W}p")
    if not old_ps or not entries:
        return 0
    header_p = copy.deepcopy(old_ps[0])
    for c in list(sdt_content):
        sdt_content.remove(c)
    sdt_content.append(header_p)

    def _mono_rpr():
        rpr = etree.Element(f"{W}rPr")
        rf = etree.SubElement(rpr, f"{W}rFonts")
        rf.set(f"{W}hint", "default")
        rf.set(f"{W}ascii", "Adwaita Mono")
        rf.set(f"{W}hAnsi", "Adwaita Mono")
        rf.set(f"{W}cs", "Adwaita Mono")
        return rpr

    def _fld_r(ft):
        r = etree.Element(f"{W}r")
        r.append(_mono_rpr())
        fc = etree.SubElement(r, f"{W}fldChar")
        fc.set(f"{W}fldCharType", ft)
        return r

    def _instr_r(itxt):
        r = etree.Element(f"{W}r")
        r.append(_mono_rpr())
        it = etree.SubElement(r, f"{W}instrText")
        it.set(XML_SPACE, "preserve")
        it.text = itxt
        return r

    def _txt_r(ttxt):
        r = etree.Element(f"{W}r")
        r.append(_mono_rpr())
        t = etree.SubElement(r, f"{W}t")
        t.set(XML_SPACE, "preserve")
        t.text = ttxt
        return r

    for idx_e, (lvl, prefix, title_txt, bm_name) in enumerate(entries):
        p = etree.Element(f"{W}p")
        ppr = etree.SubElement(p, f"{W}pPr")
        ps = etree.SubElement(ppr, f"{W}pStyle")
        ps.set(f"{W}val", toc_style_map[lvl])
        tabs = etree.SubElement(ppr, f"{W}tabs")
        tab = etree.SubElement(tabs, f"{W}tab")
        tab.set(f"{W}val", "right")
        tab.set(f"{W}leader", "dot")
        tab.set(f"{W}pos", "9356")
        ppr.append(_mono_rpr())

        p.append(_fld_r("begin"))
        p.append(_instr_r(f" HYPERLINK \\l {bm_name} "))
        p.append(_fld_r("separate"))
        p.append(_txt_r(prefix))
        p.append(_txt_r(title_txt))

        r_tab = etree.Element(f"{W}r")
        r_tab.append(_mono_rpr())
        etree.SubElement(r_tab, f"{W}tab")
        p.append(r_tab)

        p.append(_fld_r("begin"))
        p.append(_instr_r(f" PAGEREF {bm_name} \\h "))
        p.append(_fld_r("separate"))
        p.append(_txt_r("1"))
        p.append(_fld_r("end"))

        p.append(_fld_r("end"))
        if idx_e == len(entries) - 1:
            p.append(_fld_r("end"))
        sdt_content.append(p)

    # 清理全书无配对的孤立书签端点
    starts = {el.get(f"{W}id") for el in body.findall(f".//{W}bookmarkStart")}
    ends = {el.get(f"{W}id") for el in body.findall(f".//{W}bookmarkEnd")}
    valid = starts & ends
    for el in list(body.findall(f".//{W}bookmarkStart")) + list(body.findall(f".//{W}bookmarkEnd")):
        if el.get(f"{W}id") not in valid:
            parent = el.getparent()
            if parent is not None:
                parent.remove(el)
    return len(entries)


def mark_toc_dirty(doc_root):
    """仅为文档中的 TOC 目录域起始 fldChar 设置 w:dirty='true'，提示 Word/WPS 打开时刷新目录"""
    count = 0
    for p in doc_root.findall(f".//{W}p"):
        runs = p.findall(f"{W}r")
        i = 0
        while i < len(runs):
            fc = runs[i].find(f"{W}fldChar[@{W}fldCharType='begin']")
            if fc is not None:
                instr_parts = []
                j = i + 1
                while j < len(runs):
                    if runs[j].find(f"{W}fldChar[@{W}fldCharType='separate']") is not None or runs[j].find(f"{W}fldChar[@{W}fldCharType='end']") is not None:
                        break
                    for it in runs[j].findall(f"{W}instrText"):
                        if it.text:
                            instr_parts.append(it.text)
                    j += 1
                instr = "".join(instr_parts).strip().upper()
                if re.match(r"^TOC\b", instr):
                    fc.set(f"{W}dirty", "true")
                    count += 1
                i = j + 1
            else:
                i += 1
    return count


def enable_update_fields_in_settings(settings_raw):
    root = etree.fromstring(settings_raw)
    uf = root.find(f"{W}updateFields")
    if uf is None:
        uf = etree.SubElement(root, f"{W}updateFields")
    uf.set(f"{W}val", "true")
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


# ================= 清理多余分页/空白页与补插二级分页符 =================
def cleanup_and_ensure_page_breaks(nodes, style_to_level):
    """
    1. 清理一到七章裁剪或章末汇总残留的独立空壳分页段与 L1/L2 段首内嵌分页符；
    2. 仅在一到七章（CH1_7）的二级段落结束处补插分页符（不改动第零章、附录与后记）。
    """
    cleaned = []
    region = "COVER"
    removed_extra_breaks = 0

    for idx, elem in enumerate(nodes):
        if elem.tag == f"{W}p":
            lvl = get_para_level(elem, style_to_level)
            txt = get_clean_text(elem)

            if lvl == 1 and txt:
                new_region = classify_chapter(txt)
                if (region in ("CH1_7", "SUMMARY_CH") or new_region in ("CH1_7", "SUMMARY_CH")) and has_leading_page_break(elem):
                    strip_leading_page_breaks(elem)
                    removed_extra_breaks += 1
                region = new_region
                cleaned.append(elem)
                continue

            if region in ("CH1_7", "SUMMARY_CH"):
                if lvl == 2 and txt and has_leading_page_break(elem):
                    strip_leading_page_breaks(elem)
                    removed_extra_breaks += 1
                if is_standalone_page_break(elem):
                    removed_extra_breaks += 1
                    continue

        cleaned.append(elem)

    region = "COVER"
    in_level2 = False
    inserted = 0
    skipped = 0

    for idx, elem in enumerate(cleaned):
        if elem.tag != f"{W}p":
            continue

        lvl = get_para_level(elem, style_to_level)
        txt = get_clean_text(elem)

        if lvl in (1, 2) and txt:
            if region in ("CH1_7", "SUMMARY_CH") and in_level2:
                if has_page_break_before(elem) or has_leading_page_break(elem):
                    skipped += 1
                else:
                    has_break = False
                    for prev_idx in range(idx - 1, max(-1, idx - 4), -1):
                        prev_node = cleaned[prev_idx]
                        if prev_node.tag != f"{W}p":
                            break
                        if (
                            prev_node.find(f"{W}pPr/{W}sectPr") is not None
                            or prev_node.find(f".//{W}br[@{W}type='page']") is not None
                        ):
                            has_break = True
                            break
                        if get_clean_text(prev_node):
                            break

                    if has_break:
                        skipped += 1
                    else:
                        # 统一对下一节标题设置段前分页，避免在带左黑轨的正文段尾内嵌分页符导致跨页残留左边框
                        set_page_break_before(elem)
                        inserted += 1

            if lvl == 1:
                region = classify_chapter(txt)
                in_level2 = False
            else:
                in_level2 = (region in ("CH1_7", "SUMMARY_CH"))

    return cleaned, inserted, skipped, removed_extra_breaks


def apply_upstream_and_dangling_fixes(elem, current_l2_title, stats):
    """对保留段落执行悬空引用替换与上游文本兜底校验（幂等）"""
    txt = get_clean_text(elem)
    if not txt:
        return

    for old_s, new_s in DANGLING_REF_REPLACEMENTS:
        if old_s in txt:
            if replace_substring_in_para(elem, old_s, new_s):
                stats["dangling_refs_fixed"] += 1

    if "[在此处输入名字A的备注]" in txt and ("绝对不要提" in txt or "室友" in txt or "发消息或打电话" in txt):
        if replace_substring_in_para(
            elem,
            "[在此处输入名字A的备注]",
            "[在此处输入不知情室友或附近熟人的备注]",
        ):
            stats["upstream_fixes"] += 1

    if "等明天再吃" in txt:
        if replace_substring_in_para(elem, "等明天再吃", "等下一顿再正常吃"):
            stats["upstream_fixes"] += 1
    if "直接等明天" in txt:
        if replace_substring_in_para(elem, "直接等明天", "等下一顿再正常吃"):
            stats["upstream_fixes"] += 1


def build_streamlined(
    src_path,
    dst_path=None,
    date_arg=None,
    no_chapter_summary=False,
    toc_pad_mode="never",
):
    with zipfile.ZipFile(src_path, "r") as zin:
        styles_raw = zin.read("word/styles.xml") if "word/styles.xml" in zin.namelist() else None
        style_to_level, level_to_style, annotation_style_ids, _ = parse_styles(styles_raw)

        doc_raw = zin.read("word/document.xml")
        doc_root = etree.fromstring(doc_raw)
        body = doc_root.find(f"{W}body")
        elements = list(body)

        core_raw = zin.read("docProps/core.xml") if "docProps/core.xml" in zin.namelist() else None
        build_date = parse_build_date(date_arg, elements, core_raw)
        eq_template = extract_sample_eq_runs(elements)

        last_l2_indices = find_last_l2_indices(elements, style_to_level)

        intro_replacement = (
            INTRO_REPLACEMENT_NO_SUMMARY if no_chapter_summary else INTRO_REPLACEMENT_WITH_SUMMARY
        )

        region = "COVER"
        keep_until_lvl = None
        preserve_as_is = False
        skip_summary_block = False
        in_chapter_intro = False
        intro_keep_active = False
        current_l2_elem = None
        current_l2_title = ""
        kept_nodes = []
        stats = {
            "kept_headings": 0,
            "promoted": 0,
            "merged_l2": 0,
            "preserved_as_is": 0,
            "kept_intros": 0,
            "replaced_intro_notes": 0,
            "replaced_cover": 0,
            "dropped_elems": 0,
            "stripped_blanks": 0,
            "dangling_refs_fixed": 0,
            "ch0_adapted": 0,
            "footnotes_renumbered": 0,
            "orphan_sups_removed": 0,
            "dates_synced": 0,
            "upstream_fixes": 0,
            "appendix_c_cleaned": 0,
            "appendix_c_ruby_added": 0,
            "toc_blank_padded": 0,
            "body_paras_styled": 0,
            "annotation_styles_reset": 0,
            "titlepg_removed": 0,
        }

        print(
            f"=== 结构扫描与筛选预览（构建日期：{build_date.strftime('%Y/%m/%d')}，"
            f"保留章末汇总：{not no_chapter_summary}，目录补白：{toc_pad_mode}） ==="
        )
        for idx, elem in enumerate(elements):
            tag = elem.tag

            if tag == f"{W}sectPr":
                kept_nodes.append(elem)
                continue

            if tag == f"{W}p":
                lvl = get_para_level(elem, style_to_level)
                txt = get_clean_text(elem)

                if lvl == 1 and txt:
                    region = classify_chapter(txt)
                    keep_until_lvl = None
                    preserve_as_is = False
                    skip_summary_block = False
                    in_chapter_intro = False
                    intro_keep_active = False
                    current_l2_elem = None
                    current_l2_title = ""
                    if region == "APPENDIX" and not KEEP_APPENDICES:
                        print(f"[跳过章节] L1: {txt}")
                        preserve_sectpr_on_drop(kept_nodes, elem)
                        stats["dropped_elems"] += 1
                        continue
                    elif region == "SUMMARY_CH" and no_chapter_summary:
                        print(f"[跳过汇总专章(--no-chapter-summary)] L1: {txt}")
                        preserve_sectpr_on_drop(kept_nodes, elem)
                        stats["dropped_elems"] += 1
                        continue
                    else:
                        print(f"[保留章节] L1 ({region}): {txt}")
                        kept_nodes.append(elem)
                        stats["kept_headings"] += 1
                        continue

                if region == "SUMMARY_CH":
                    if no_chapter_summary:
                        preserve_sectpr_on_drop(kept_nodes, elem)
                        stats["dropped_elems"] += 1
                        continue
                    if BLANK_MARKER_RE.match(txt) or is_standalone_page_break(elem):
                        preserve_sectpr_on_drop(kept_nodes, elem)
                        stats["stripped_blanks"] += 1
                        continue
                    if lvl is not None and txt:
                        stats["preserved_as_is"] += 1
                        stats["kept_headings"] += 1
                    else:
                        apply_upstream_and_dangling_fixes(elem, txt, stats)
                    kept_nodes.append(elem)
                    continue

                if region in ("COVER", "CH0", "POSTSCRIPT"):
                    if region == "COVER" and COVER_FULL_RE.match(txt):
                        replace_para_text(elem, COVER_REPLACEMENT_TEXT)
                        stats["replaced_cover"] += 1
                        print(f"[替换封面标识] -> {COVER_REPLACEMENT_TEXT}")
                    if region == "COVER" and "PREP-REV01-FULL" in txt:
                        replace_substring_in_para(elem, "PREP-REV01-FULL", "PREP-REV01-LITE")
                    # 保留 COVER 封面区背面 b 页原有的（有意留空），清理 CH0/POSTSCRIPT 的旧留空段并保护分节符
                    if region in ("CH0", "POSTSCRIPT") and BLANK_MARKER_RE.match(txt):
                        preserve_sectpr_on_drop(kept_nodes, elem)
                        stats["stripped_blanks"] += 1
                        continue
                    kept_nodes.append(elem)
                    continue

                if region == "APPENDIX":
                    if KEEP_APPENDICES:
                        if BLANK_MARKER_RE.match(txt):
                            preserve_sectpr_on_drop(kept_nodes, elem)
                            stats["stripped_blanks"] += 1
                            continue
                        kept_nodes.append(elem)
                    else:
                        preserve_sectpr_on_drop(kept_nodes, elem)
                        stats["dropped_elems"] += 1
                    continue

                if region == "CH1_7":
                    if skip_summary_block:
                        if lvl is not None and txt and lvl <= 2:
                            skip_summary_block = False
                        else:
                            preserve_sectpr_on_drop(kept_nodes, elem)
                            stats["dropped_elems"] += 1
                            continue

                    if in_chapter_intro:
                        if lvl is not None and txt and lvl <= 2:
                            in_chapter_intro = False
                            intro_keep_active = False
                        else:
                            if lvl is not None and txt:
                                print(f"  [保留说明子标题] L{lvl}: {txt}")
                                intro_keep_active = ("前提" in txt or "边界" in txt)
                                kept_nodes.append(elem)
                                stats["kept_headings"] += 1
                            elif BLANK_MARKER_RE.match(txt):
                                preserve_sectpr_on_drop(kept_nodes, elem)
                                stats["stripped_blanks"] += 1
                            elif is_standalone_page_break(elem):
                                kept_nodes.append(elem)
                            elif INTRO_KEEP_START_RE.match(txt):
                                intro_keep_active = True
                                kept_nodes.append(elem)
                            elif intro_keep_active:
                                if INTRO_KAITI_NOTE_RE.match(txt):
                                    m_code = re.search(r"08\.00\d", txt)
                                    target_code = m_code.group(0) if m_code else "08.001–08.007"
                                    rep_txt = (
                                        INTRO_REPLACEMENT_NO_SUMMARY
                                        if no_chapter_summary
                                        else INTRO_REPLACEMENT_WITH_SUMMARY.format(target_code=target_code)
                                    )
                                    replace_para_text(elem, rep_txt)
                                    stats["replaced_intro_notes"] += 1
                                    print(f"  [替换章首提示] -> {rep_txt}")
                                kept_nodes.append(elem)
                            else:
                                preserve_sectpr_on_drop(kept_nodes, elem)
                                stats["dropped_elems"] += 1
                            continue

                    if preserve_as_is:
                        if lvl is not None and txt and keep_until_lvl is not None and lvl <= keep_until_lvl:
                            keep_until_lvl = None
                            preserve_as_is = False
                        else:
                            if BLANK_MARKER_RE.match(txt):
                                preserve_sectpr_on_drop(kept_nodes, elem)
                                stats["stripped_blanks"] += 1
                                continue
                            if lvl is not None and txt:
                                print(f"  [原样保留(子节)] L{lvl}: {txt}")
                                stats["preserved_as_is"] += 1
                                stats["kept_headings"] += 1
                            else:
                                apply_upstream_and_dangling_fixes(elem, current_l2_title, stats)
                            kept_nodes.append(elem)
                            continue

                    if BLANK_MARKER_RE.match(txt) or is_standalone_page_break(elem):
                        preserve_sectpr_on_drop(kept_nodes, elem)
                        stats["stripped_blanks"] += 1
                        continue

                    if lvl is not None and txt:
                        if lvl == 2 and any(kw in txt for kw in CHAPTER_INTRO_KEYWORDS):
                            in_chapter_intro = True
                            intro_keep_active = False
                            keep_until_lvl = None
                            print(f"  [保留章首说明(仅留逐步解释版)] L{lvl}: {txt}")
                            kept_nodes.append(elem)
                            stats["kept_headings"] += 1
                            stats["kept_intros"] += 1
                            continue

                        if lvl == 2:
                            current_l2_elem = elem
                            current_l2_title = MANUAL_NUM_PREFIX_RE.sub("", txt).strip()

                        if keep_until_lvl is not None and lvl <= keep_until_lvl:
                            keep_until_lvl = None

                        is_preserve_kw = any(kw in txt for kw in PRESERVE_AS_IS_KEYWORDS)

                        if keep_until_lvl is None and is_preserve_kw:
                            if no_chapter_summary:
                                skip_summary_block = True
                                print(f"  [跳过章末汇总(--no-chapter-summary)] L{lvl}: {txt}")
                                preserve_sectpr_on_drop(kept_nodes, elem)
                                stats["dropped_elems"] += 1
                                continue
                            keep_until_lvl = lvl
                            preserve_as_is = True
                            print(f"  [原样保留] L{lvl}: {txt}")
                            stats["preserved_as_is"] += 1
                            stats["kept_headings"] += 1
                            kept_nodes.append(elem)
                            continue

                        matched = any(kw in txt for kw in KEEP_KEYWORDS)
                        if keep_until_lvl is not None or matched:
                            if keep_until_lvl is None:
                                keep_until_lvl = lvl

                            if any(kw in txt for kw in MERGE_L2_KEYWORDS):
                                normalize_step_heading_suffix(elem)
                                txt = get_clean_text(elem)

                            merged_flag = False
                            if (
                                lvl >= MIN_LEVEL_TO_PROMOTE
                                and current_l2_elem is not None
                                and current_l2_title
                                and any(kw in txt for kw in MERGE_L2_KEYWORDS)
                                and current_l2_title not in txt
                            ):
                                prepend_l2_runs(elem, current_l2_elem, MERGE_SEPARATOR)
                                txt = current_l2_title + MERGE_SEPARATOR + txt
                                stats["merged_l2"] += 1
                                merged_flag = True

                            if keep_until_lvl >= MIN_LEVEL_TO_PROMOTE and lvl >= MIN_LEVEL_TO_PROMOTE:
                                new_lvl = promote_heading(elem, lvl, level_to_style)
                                stats["promoted"] += 1
                                tag_str = "保留+合并+上调" if merged_flag else "保留并上调"
                                print(f"  [{tag_str}] L{lvl} -> L{new_lvl}: {txt}")
                            else:
                                print(f"  [保留] L{lvl}: {txt}")

                            kept_nodes.append(elem)
                            stats["kept_headings"] += 1
                        else:
                            preserve_sectpr_on_drop(kept_nodes, elem)
                            stats["dropped_elems"] += 1
                    else:
                        if keep_until_lvl is not None:
                            apply_upstream_and_dangling_fixes(elem, current_l2_title, stats)
                            kept_nodes.append(elem)
                        else:
                            preserve_sectpr_on_drop(kept_nodes, elem)
                            stats["dropped_elems"] += 1
            else:
                # 丢弃上游排版脚本生成的 1x1 留空单格表（全书任意区域）
                if is_blank_marker_table(elem):
                    stats["stripped_blanks"] += 1
                    continue
                if region in ("COVER", "CH0", "POSTSCRIPT"):
                    kept_nodes.append(elem)
                elif region == "SUMMARY_CH" and not no_chapter_summary:
                    kept_nodes.append(elem)
                elif region == "APPENDIX" and KEEP_APPENDICES:
                    kept_nodes.append(elem)
                elif region == "CH1_7" and not skip_summary_block and (
                    preserve_as_is
                    or keep_until_lvl is not None
                    or (in_chapter_intro and intro_keep_active)
                ):
                    kept_nodes.append(elem)
                else:
                    stats["dropped_elems"] += 1

        # 后处理 1：适配第零章导览说明与 00.000 句号
        kept_nodes = adapt_ch0_guides(kept_nodes, style_to_level, stats)

        # 后处理 2：核验 00.007 目录区奇偶页，必要时补入罗马数字偶数（有意留空）页并挂载目录区分节符
        kept_nodes = pad_toc_section_even_page(kept_nodes, style_to_level, toc_pad_mode, stats)

        # 后处理 3：对保留小节内的填空脚注上标重新从 1 顺序编号并清理孤立上标
        renumber_footnotes_in_sections(kept_nodes, style_to_level, stats)

        # 后处理 4：保护并统一兜底 01~07 章正文粗楷体 + 3pt 左黑轨 + 左边界对齐
        style_streamlined_body_paragraphs(kept_nodes, style_to_level, annotation_style_ids, stats)

        # 后处理 5：同步封面与 00.005 日期
        sync_dates_in_doc(kept_nodes, style_to_level, build_date, stats)

        # 后处理 6：附录 C 保护与兜底清洗/注音（含软回车拆段）
        kept_nodes = sanitize_appendix_c(kept_nodes, style_to_level, eq_template, stats)

        # 后处理 7：清理冗余分页并仅在一到七章新二级段落末尾补插分页符
        kept_nodes, pb_inserted, pb_skipped, pb_removed = cleanup_and_ensure_page_breaks(
            kept_nodes, style_to_level
        )

        # 重建 body，执行五段分节符与 titlePg 校验，并标记 TOC 域需要刷新
        for child in list(body):
            body.remove(child)
        for node in kept_nodes:
            body.append(node)
        total_sects = sanitize_section_breaks(doc_root, stats)
        rebuild_streamlined_toc_sdt(doc_root, style_to_level)
        toc_dirty_count = mark_toc_dirty(doc_root)

        print("\n=== 统计 ===")
        print(
            f"保留标题数：{stats['kept_headings']}"
            f"（封面替换：{stats['replaced_cover']}，章首说明：{stats['kept_intros']}，"
            f"章首提示替换：{stats['replaced_intro_notes']}，上调级别：{stats['promoted']}，"
            f"合并二级主题名：{stats['merged_l2']}，原样保留：{stats['preserved_as_is']}）"
        )
        print(
            f"内容适配与修复：悬空引用 {stats['dangling_refs_fixed']} 处，"
            f"第零章导览 {stats['ch0_adapted']} 处，上游文本兜底 {stats['upstream_fixes']} 处，"
            f"日期同步 {stats['dates_synced']} 处"
        )
        print(
            f"正文样式兜底（01~07 章）：统一粗楷体+3pt左黑轨 {stats['body_paras_styled']} 段，"
            f"重置批注样式 {stats['annotation_styles_reset']} 段"
        )
        print(
            f"脚注重排：重编号 {stats['footnotes_renumbered']} 组，"
            f"清理悬空孤立上标 {stats['orphan_sups_removed']} 处"
        )
        print(
            f"附录 C 兜底：软回车拆段 {stats.get('appendix_c_softbreaks_split', 0)} 处，"
            f"Markdown/网址清洗 {stats['appendix_c_cleaned']} 处，"
            f"术语补注音 {stats['appendix_c_ruby_added']} 处"
        )
        print(
            f"分节与分页：保留分节符 {total_sects} 个，清除非封面 titlePg {stats['titlepg_removed']} 处，"
            f"目录区补白 {stats['toc_blank_padded']} 处，清旧留空/分页 {stats['stripped_blanks']} 处，"
            f"去重多余分页 {pb_removed} 处，新补二级分页 {pb_inserted} 处（跳过 {pb_skipped} 处），"
            f"TOC 脏标记 {toc_dirty_count} 处"
        )

        if not dst_path:
            print("\n（当前为预览模式，未写入文件。确认无误后传入输出路径即可生成精简版。）")
            return

        new_doc_raw = etree.tostring(
            doc_root, xml_declaration=True, encoding="UTF-8", standalone=True
        )

        with zipfile.ZipFile(dst_path, "w", zipfile.ZIP_DEFLATED) as zout:
            for name in zin.namelist():
                if name == "word/document.xml":
                    zout.writestr(name, new_doc_raw)
                elif name == "word/settings.xml":
                    zout.writestr(name, enable_update_fields_in_settings(zin.read(name)))
                elif re.match(r"^word/header\d+\.xml$", name):
                    zout.writestr(name, sync_header_xml(zin.read(name), build_date))
                elif name == "docProps/core.xml":
                    zout.writestr(name, sync_core_xml(zin.read(name), build_date))
                else:
                    zout.writestr(name, zin.read(name))

        print(f"\n已生成精简版：{dst_path}")


def main():
    parser = argparse.ArgumentParser(
        description="从《多意识体危机状态安全协议》母版自动生成精简版（幂等、兼容新旧母版）"
    )
    parser.add_argument("src", help="输入母版 .docx 路径")
    parser.add_argument("dst", nargs="?", default=None, help="输出精简版 .docx 路径（省略则仅预览）")
    parser.add_argument(
        "--date",
        default=None,
        help="统一构建日期，格式 YYYY/MM/DD 或 YYYY-MM-DD（默认对齐母版封面日期）",
    )
    parser.add_argument(
        "--no-chapter-summary",
        action="store_true",
        help="不保留各章末尾的【本章逐步解释版汇总】，导出极致轻薄版本",
    )
    parser.add_argument(
        "--toc-pad-blank",
        choices=["auto", "always", "never"],
        default="never",
        help="00.007 目录区末尾补罗马数字偶数（有意留空）页策略（默认 never：交由上游排版脚本配合 ref.pdf 精确补白）",
    )
    args = parser.parse_args()
    build_streamlined(
        args.src,
        args.dst,
        date_arg=args.date,
        no_chapter_summary=args.no_chapter_summary,
        toc_pad_mode=args.toc_pad_blank,
    )


if __name__ == "__main__":
    main()
