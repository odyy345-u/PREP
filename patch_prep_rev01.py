#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "python-docx>=1.1.0",
# ]
# ///
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。
"""
PREP (多意识体危机状态安全协议) REV 01 定稿内容无损修订脚本
用法:
    uv run --with python-docx python patch_prep_rev01.py 多意识体危机状态安全协议_修订版_2.docx
    # 默认输出: 多意识体危机状态安全协议_修订版_2_已校订.docx
    # 也可指定输出路径:
    uv run --with python-docx python patch_prep_rev01.py 输入.docx -o 输出.docx

特性:
    - 基于底层 OOXML (<w:t> 跨 Run 字符映射切片) 原位替换文本，100% 保留原有的
      EQ 双行注音域、超链接 (<w:hyperlink>)、书签 (_Toc)、上标注释、字体字号与段落边框底纹。
    - 涵盖全部内容硬伤、110/120 门锁安全漏洞、跨节编号偏移、表格错位、章末汇总漏项修复。
    - 自动检测并无损修复多节页眉中重复累加的 "@odyy345yy345..." 及重复 STYLEREF/DOCPROPERTY 域。
"""

import argparse
import copy
import re
import sys
from pathlib import Path
import docx
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def iter_all_paragraphs(doc):
    """遍历正文及所有嵌套表格单元格内的段落 (兼容附录卡片封装在 1x1 表格内的版式)。"""
    for p in doc.paragraphs:
        yield p
    seen_tc = set()

    def walk_tables(tables):
        for tbl in tables:
            for row in tbl.rows:
                for cell in row.cells:
                    tc_id = id(cell._tc)
                    if tc_id in seen_tc:
                        continue
                    seen_tc.add(tc_id)
                    for p in cell.paragraphs:
                        yield p
                    if cell.tables:
                        yield from walk_tables(cell.tables)

    yield from walk_tables(doc.tables)


def get_para_wt_nodes(p_elem, skip_field_results=False):
    """
    获取段落内所有可见 <w:t> 节点（含 <w:hyperlink> 内部，天然跳过 <w:instrText>）。
    若 skip_field_results=True，则同时跳过复杂域 separate..end 之间的缓存文本（如静态 TOC）。
    """
    wt_list = []
    fld_depth = 0
    in_result = []

    for elem in p_elem.iter():
        tag = elem.tag
        if tag == qn("w:fldChar"):
            ftype = elem.get(qn("w:fldCharType"))
            if ftype == "begin":
                fld_depth += 1
                in_result.append(False)
            elif ftype == "separate" and in_result:
                in_result[-1] = True
            elif ftype == "end" and fld_depth > 0:
                fld_depth -= 1
                in_result.pop()
        elif tag == qn("w:t"):
            if skip_field_results and any(in_result):
                continue
            wt_list.append(elem)
    return wt_list


def para_visible_text(p_elem, skip_field_results=False):
    return "".join((wt.text or "") for wt in get_para_wt_nodes(p_elem, skip_field_results))


def replace_in_para_xml(p_elem, old_str, new_str, count=0, skip_field_results=False):
    """
    跨 Run 无损替换段落中的子串，保留每个 Run 的 <w:rPr>、超链接、书签及 EQ 域代码。
    返回实际替换次数。
    """
    replaced = 0
    while True:
        if count and replaced >= count:
            break
        wt_nodes = get_para_wt_nodes(p_elem, skip_field_results=skip_field_results)
        if not wt_nodes:
            break

        full_chars = []
        char_map = []  # [(wt_elem, idx_in_wt), ...]
        for wt in wt_nodes:
            txt = wt.text or ""
            for i, ch in enumerate(txt):
                full_chars.append(ch)
                char_map.append((wt, i))

        full_text = "".join(full_chars)
        if old_str in new_str and new_str in full_text:
            break
        pos = full_text.find(old_str)
        if pos == -1:
            break

        end_pos = pos + len(old_str)
        if len(old_str) == 0:
            break

        start_wt, start_idx = char_map[pos]
        end_wt, end_idx = char_map[end_pos - 1]

        if start_wt is end_wt:
            orig = start_wt.text or ""
            start_wt.text = orig[:start_idx] + new_str + orig[end_idx + 1:]
            start_wt.set(XML_SPACE, "preserve")
        else:
            # 起始节点保留前缀并写入新字符串
            orig_start = start_wt.text or ""
            start_wt.text = orig_start[:start_idx] + new_str
            start_wt.set(XML_SPACE, "preserve")

            # 中间跨越的节点清空文本
            started = False
            for wt in wt_nodes:
                if wt is start_wt:
                    started = True
                    continue
                if wt is end_wt:
                    break
                if started:
                    wt.text = ""

            # 结束节点保留后缀
            orig_end = end_wt.text or ""
            end_wt.text = orig_end[end_idx + 1:]
            end_wt.set(XML_SPACE, "preserve")

        replaced += 1
        # 防止 new_str 包含 old_str 导致死循环
        if old_str in new_str:
            break

    return replaced


def set_cell_text_preserve_style(cell, new_text):
    """在保留单元格首段与首 Run 样式的前提下重写纯文本单元格（不用于含 EQ 域的单元格）。"""
    if not cell.paragraphs:
        cell.text = new_text
        return
    p0 = cell.paragraphs[0]
    sample_rPr = None
    for r in p0._p.iter(qn("w:r")):
        rPr = r.find(qn("w:rPr"))
        if rPr is not None:
            sample_rPr = copy.deepcopy(rPr)
            break

    # 删除多余段落，仅保留首段结构（或按换行拆分多段）
    lines = new_text.split("\n")
    p0_pPr = copy.deepcopy(p0._p.find(qn("w:pPr")))
    tc = cell._tc
    for p in list(tc.findall(qn("w:p"))):
        tc.remove(p)

    for line in lines:
        new_p = OxmlElement("w:p")
        if p0_pPr is not None:
            new_p.append(copy.deepcopy(p0_pPr))
        new_r = OxmlElement("w:r")
        if sample_rPr is not None:
            new_r.append(copy.deepcopy(sample_rPr))
        new_t = OxmlElement("w:t")
        new_t.text = line
        new_t.set(XML_SPACE, "preserve")
        new_r.append(new_t)
        new_p.append(new_r)
        tc.append(new_p)


def clone_paragraph_after(p_elem, new_text):
    """在指定段落 <w:p> 后插入一个继承其段落属性与首非上标 Run 样式的新段落。"""
    new_p = OxmlElement("w:p")
    pPr = p_elem.find(qn("w:pPr"))
    if pPr is not None:
        new_pPr = copy.deepcopy(pPr)
        # 移除段前分页等一次性控制属性
        for tag_name in ("w:pageBreakBefore", "w:sectPr"):
            el = new_pPr.find(qn(tag_name))
            if el is not None:
                new_pPr.remove(el)
        new_p.append(new_pPr)

    sample_rPr = None
    for r in p_elem.findall(qn("w:r")):
        rPr = r.find(qn("w:rPr"))
        if rPr is not None:
            va = rPr.find(qn("w:vertAlign"))
            if va is not None and va.get(qn("w:val")) in ("superscript", "subscript"):
                continue
            sample_rPr = copy.deepcopy(rPr)
            break

    new_r = OxmlElement("w:r")
    if sample_rPr is not None:
        new_r.append(sample_rPr)
    new_t = OxmlElement("w:t")
    new_t.text = new_text
    new_t.set(XML_SPACE, "preserve")
    new_r.append(new_t)
    new_p.append(new_r)

    p_elem.addnext(new_p)
    return new_p


def deduplicate_header_xml(hdr_elem):
    """
    修复多节页眉因脚本重复注入导致的:
      1. '@odyy345yy345yy345...' 叠字
      2. 同一单元格内重复累加的 STYLEREF / DOCPROPERTY 复杂域
    完全保留原有的单元格边框、列宽与外部切口标锚点对象。
    """
    fixes = 0
    # 1. 修复 @odyy345yy345... 及页眉缓存日期统一为 DEC 21
    for wt in hdr_elem.iter(qn("w:t")):
        if wt.text and "yy345yy345" in wt.text:
            cleaned = re.sub(r"@odyy345(?:yy345)+", "@odyy345", wt.text)
            if cleaned != wt.text:
                wt.text = cleaned
                fixes += 1
        if wt.text and wt.text.strip() == "DEC 19":
            wt.text = "DEC 21"
            fixes += 1

    # 2. 对页眉表格每个段落内的复杂域按 instrText 去重
    for tbl in hdr_elem.findall(qn("w:tbl")):
        for p in tbl.iter(qn("w:p")):
            children = list(p)
            seen_instr = set()
            i = 0
            while i < len(children):
                ch = children[i]
                if ch.tag == qn("w:r"):
                    fc = ch.find(qn("w:fldChar"))
                    if fc is not None and fc.get(qn("w:fldCharType")) == "begin":
                        # 寻找匹配的 end
                        depth = 1
                        j = i + 1
                        instr_parts = []
                        while j < len(children) and depth > 0:
                            c2 = children[j]
                            if c2.tag == qn("w:r"):
                                fc2 = c2.find(qn("w:fldChar"))
                                if fc2 is not None:
                                    ft2 = fc2.get(qn("w:fldCharType"))
                                    if ft2 == "begin":
                                        depth += 1
                                    elif ft2 == "end":
                                        depth -= 1
                                for it in c2.findall(qn("w:instrText")):
                                    instr_parts.append((it.text or "").strip())
                            j += 1
                        instr_key = " ".join(instr_parts).strip()
                        if instr_key and any(k in instr_key for k in ("STYLEREF", "DOCPROPERTY")):
                            if instr_key in seen_instr:
                                # 删除该重复域 [i : j]，以及紧邻的前置纯空格 Run
                                if i > 0 and children[i - 1].tag == qn("w:r"):
                                    prev_txt = "".join((t.text or "") for t in children[i - 1].findall(qn("w:t")))
                                    if prev_txt != "" and prev_txt.strip() == "":
                                        p.remove(children[i - 1])
                                for k in range(i, j):
                                    p.remove(children[k])
                                fixes += 1
                            else:
                                seen_instr.add(instr_key)
                        i = j
                        continue
                i += 1
    return fixes


def patch_document(doc, fix_headers=True):
    log = []

    def record(msg):
        log.append(msg)

    all_paras = list(iter_all_paragraphs(doc))

    # =========================================================================
    # 1. 第零章扩充导致的跨节引用偏移 & 常规精确文本替换
    # =========================================================================
    exact_replacements = [
        # 统一 REV 01 正式发布日期为 2026/12/21
        ("修订时间：2026/12/19", "修订时间：2026/12/21", "封面修订时间统一为 2026/12/21"),
        ("2026/12/19：REV01 定稿", "2026/12/21：REV01 定稿", "00.005 修订记录日期统一为 2026/12/21"),

        # 跨节引用修正
        ("紧急情况下请点击此处翻到00.002", "紧急情况下请点击此处翻到 00.007.002", "封面底部应急跳转节号 -> 00.007.002"),
        ("（三个分册和阅读模式的具体选用与裁剪方法，见 00.005。）", "（三个分册和阅读模式的具体选用与裁剪方法，见 00.004。）", "00.002.001 编者的话跨节引用 -> 00.004"),
        ("返回 00.002“按症状直达”索引", "返回 00.007.002“按症状直达”索引", "00.006.000 版面速查跨节引用 -> 00.007.002"),
        ("按 00.005.001 规范", "按 00.004.001 规范", "05.000 / 06.000 脱敏规范引用 -> 00.004.001"),
        ("（同 00.005.005）", "（同 00.004.005）", "07.003 简易版定期核对引用 -> 00.004.005"),
        ("以及 00.005.005 中的维护记录栏", "以及 00.004.005 中的维护记录栏", "07.003 详细版维护记录栏引用 -> 00.004.005"),

        # 01.006 HALTS 逐步解释版误粘药盒的注释修正
        ("非常具体的食物存放位置，如：书桌左手边第一个抽屉里的白色塑料盒",
         "非常具体的食物存放位置，如：书桌下层塑料零食箱或床头柜第二格",
         "01.006 逐步解释版食物位置示例修正"),
        ("非常具体的降噪耳机/耳塞位置，如：书桌左手边第一个抽屉里的白色塑料盒",
         "非常具体的降噪耳机/耳塞位置，如：书桌右侧挂钩或随身书包外侧口袋",
         "01.006 逐步解释版降噪耳机位置示例修正"),

        # 04 章心理热线提示、幻觉镜头兜底、失语卡跳转、躁狂线下消费汇总
        ("12356 / 希望24热线 400-161-9995",
         "12356（部分地区或外地卡需加拨长途区号）/ 希望24热线 400-161-9995",
         "04.003 12356 心理热线拨号区号提示"),
        ("如果手机里没有，说明那是大脑太累发出的错误信号，不是真的，它伤害不到你。",
         "如果手机里没有，说明那是大脑太累发出的错误信号，不是真的，它伤害不到你；如果看屏幕或听录音还是拿不准，不要一直盯着分辨，直接按第 4 步发给知情联系人帮你看。",
         "04.006 逐步解释版补充手机屏幕拿不准时的防恐慌兜底"),
        ("（对应图卡见附录C）",
         "（也可直接翻到本书末尾附录 D-2，或出示随身实体图卡 C-13）",
         "04.007 逐步解释版失语话术补充附录 D-2 与 C-13 指引"),
        ("关掉购物软件（想买的东西先放购物车等 3 天）；",
         "关掉购物软件，也不要去线下商场刷大钱或办卡（想买的东西先放购物车或记下来等 3 天）；",
         "04.009.003 躁狂章末汇总同步补齐线下大额消费禁令"),
        ("手机里没有，就是大脑太累发出的假信号，伤害不到你。",
         "手机里没有，就是大脑太累发出的假信号，伤害不到你；如果看手机还是拿不准，别盯着分辨，直接找知情联系人确认。",
         "04.009.005 幻觉章末汇总同步补齐镜头核对兜底"),

        # 05.003 体位性低血压慢起身与测血糖提示
        ("立即坐下或平躺，防止晕倒磕伤头部。",
         "立即坐下或平躺，防止晕倒磕伤头部。（若平时服用易引起体位性低血压的精神科药物，日常起身遵循“平躺 30 秒 → 坐床沿 30 秒 → 扶稳再走”；若本身患有糖尿病，有条件时先测指尖血糖。）",
         "05.003 详细版补充精神科药物体位性低血压与糖尿病提示"),

        # 06.005 & 06.006.004 门锁安全漏洞修复 (严格剥离 110 与 120 开锁逻辑)
        ("居家门锁：平时进门反锁；但若拨打了 120 等待救援，须反向提前解锁门锁！",
         "居家门锁：平时进门反锁（若因门外危险或尾随拨打 110，必须锁死房门直至警察核实身份！）；仅在因突发急病或过量服药拨打 120 且门外安全时，提前解锁房门防昏迷！",
         "06.005 简易版门锁规则明确区分 110 锁门与 120 开门"),
        ("例外红线：若发生 05.004 过量服药、严重身体急症或已拨打 120/110 等待救援，须第一时间解锁防盗门并留缝，防止昏迷后救援无法进入。",
         "例外红线：仅限发生 05.004 过量服药或严重躯体急症、已拨打 120 等待急救且确认门外无危险人员时，须第一时间解锁防盗门（或留缝），防止昏迷后医护无法进入；但若因遭遇尾随、门外骚扰或人身威胁拨打 110，必须全程锁死房门，待警方到场核实身份后再开门。",
         "06.005 详细版修复拨打 110 提前开门锁的安全漏洞"),
        ("例外：刚打了 120 等医生，要把门锁打开。",
         "例外：遇到坏人打 110 必须锁死房门；仅在生急病或吃错药刚打了 120 等医生、且门外安全时，才把门锁打开。",
         "06.005 逐步解释版同步门锁安全边界"),
        ("平时进门反锁；打了 120 等医生时，把门锁打开。",
         "平时进门反锁（遇坏人打 110 必须锁死门）；仅在生急病或吃错药打了 120 等医生且门外安全时，提前把门锁打开。",
         "06.006.004 章末汇总同步门锁安全边界"),

        # 08.002 附录 C URL 精确化 & 08.003 附录 D-1 低暴露填写指引
        ("https://openlist.odyy345.com/",
         "https://openlist.odyy345.com/PREP",
         "08.002 附录 C 引导卡下载链接精确至 /PREP"),
        ("既往基础病史（含躯体病史与精神科诊断，按需填写）：",
         "既往基础病史（含高危躯体病史；综合医院看躯体急症时优先填清躯体病史与上方在服药名，精神科诊断名称可按需选填）：",
         "08.003 附录 D-1 增加综合医院躯体急症低暴露填写提示"),
    ]

    for old_s, new_s, desc in exact_replacements:
        hit = 0
        for p in all_paras:
            # 跳过静态 TOC 域结果，避免破坏域结构（目录可在 Word/WPS 中按 F9 一键刷新）
            hit += replace_in_para_xml(p._p, old_s, new_s, skip_field_results=True)
        if hit:
            record(f"[已修复 x{hit}] {desc}")

    # 同步更新超链接关系中的 https://openlist.odyy345.com/ 目标地址
    for rel in doc.part.rels.values():
        if getattr(rel, "is_external", False) and rel._target.rstrip("/") == "https://openlist.odyy345.com":
            rel._target = "https://openlist.odyy345.com/PREP"
            record("[已修复] 更新超链接关系 Target -> https://openlist.odyy345.com/PREP")

    # =========================================================================
    # 2. 标题格式与大纲层级统一 (01章【】、05/06章扉页前缀、03.002四级标题降级)
    # =========================================================================
    h1_bracket_count = 0
    h2_front_count = 0
    h4_demote_count = 0
    h4_style = None
    for sname in ("Heading 4", "标题 4"):
        if sname in doc.styles:
            h4_style = doc.styles[sname]
            break

    for p in doc.paragraphs:
        sname = p.style.name if p.style else ""
        vis = para_visible_text(p._p, skip_field_results=True).strip()

        # 01 章三级标题补齐【】
        if sname in ("Heading 3", "标题 3") and vis in ("简易版", "详细（标准）版", "逐步解释版"):
            replace_in_para_xml(p._p, vis, f"【{vis}】", count=1)
            h1_bracket_count += 1

        # 05、06 章首节二级标题补齐“扉页：”
        elif sname in ("Heading 2", "标题 2") and vis == "本章使用说明":
            replace_in_para_xml(p._p, "本章使用说明", "扉页：本章使用说明", count=1)
            h2_front_count += 1

        # 03.002 下属两处误设为三级标题的模块降为四级标题（保留内部 EQ 域）
        elif sname in ("Heading 3", "标题 3") and h4_style is not None:
            if "工具箱（Grounding" in vis or ("Frontstuck" in vis and "Blurry" in vis):
                p.style = h4_style
                h4_demote_count += 1

    if h1_bracket_count:
        record(f"[已修复 x{h1_bracket_count}] 第 01 章三级标题统一补齐【 】括号")
    if h2_front_count:
        record(f"[已修复 x{h2_front_count}] 第 05/06 章首节二级标题统一为“扉页：本章使用说明”")
    if h4_demote_count:
        record(f"[已修复 x{h4_demote_count}] 03.002 详细版下属子标题降级为 Heading 4（保留原 EQ 注音域）")

    # =========================================================================
    # 3. 03.005.000 突然断片汇总第一条补齐序号 "1. " 并移除残留自动编号 numPr
    # =========================================================================
    for p in doc.paragraphs:
        vis = para_visible_text(p._p, skip_field_results=True).strip()
        if vis.startswith("如果旁边有人在跟你说话、你听不懂："):
            pPr = p._p.find(qn("w:pPr"))
            if pPr is not None:
                numPr = pPr.find(qn("w:numPr"))
                if numPr is not None:
                    pPr.remove(numPr)
            replace_in_para_xml(p._p, "如果旁边有人在跟你说话", "1. 如果旁边有人在跟你说话", count=1)
            record("[已修复] 03.005.000 章末汇总第一段补齐序号 '1. '（与 2. / 3. 对齐）")

    # =========================================================================
    # 4. 01.008.004 第一章汇总补齐特殊急症保命药条目
    # =========================================================================
    in_ch1_summary = False
    for p in doc.paragraphs:
        vis = para_visible_text(p._p, skip_field_results=True).strip()
        if "吃药与过敏红线（对应 01.005）" in vis:
            in_ch1_summary = True
            continue
        if in_ch1_summary and (p.style and p.style.name.startswith(("Heading", "标题"))):
            in_ch1_summary = False
        if in_ch1_summary and vis.startswith("手抖、心慌、出冷汗、眼前发黑（可能是低血糖）：去"):
            # 检查下一段是否已经补过
            nxt = p._p.getnext()
            nxt_txt = para_visible_text(nxt) if nxt is not None and nxt.tag == qn("w:p") else ""
            if "特殊急症保命药" not in nxt_txt:
                clone_paragraph_after(
                    p._p,
                    "特殊急症保命药（如无则填“无”）：如果出现 [如：喘不上气 / 胸闷心绞痛]，立刻去 [具体位置] 拿 [药物名称与外观]，按 [具体操作步骤] 使用；若未缓解或拿不准，立刻打 120。"
                )
                record("[已修复] 01.008.004 章末汇总补齐特殊急症保命药位置与操作条目")
            in_ch1_summary = False

    # =========================================================================
    # 5. 05.002 逐步解释版 "1. 找到药箱：]2。" 残缺文本与串位上标注释修复
    # =========================================================================
    paras = doc.paragraphs
    for idx, p in enumerate(paras):
        vis = para_visible_text(p._p, skip_field_results=True).strip()
        if vis == "1. 找到药箱：":
            # 查找紧随其后的位置行与注释行
            window = [k for k in range(idx + 1, min(len(paras), idx + 6)) if para_visible_text(paras[k]._p).strip()]
            if len(window) >= 2:
                p_loc = paras[window[0]]
                p_note = paras[window[1]]
                loc_txt = para_visible_text(p_loc._p).strip()
                note_txt = para_visible_text(p_note._p).strip()

                if loc_txt.startswith("]") or "药箱放在" not in loc_txt or "个人医嘱禁忌" in note_txt:
                    # 提取原有非上标与上标样式模板
                    normal_rPr, sup_rPr = None, None
                    for r in p_loc._p.findall(qn("w:r")) + p._p.findall(qn("w:r")):
                        rPr = r.find(qn("w:rPr"))
                        if rPr is not None:
                            va = rPr.find(qn("w:vertAlign"))
                            if va is not None and va.get(qn("w:val")) == "superscript":
                                if sup_rPr is None:
                                    sup_rPr = copy.deepcopy(rPr)
                            else:
                                if normal_rPr is None:
                                    normal_rPr = copy.deepcopy(rPr)

                    if sup_rPr is None:
                        sup_rPr = copy.deepcopy(normal_rPr) if normal_rPr is not None else OxmlElement("w:rPr")
                        va = OxmlElement("w:vertAlign")
                        va.set(qn("w:val"), "superscript")
                        sup_rPr.append(va)

                    # 重建 p_loc: "药箱放在 [                        ]" + 上标 "1" + "。"
                    for r in list(p_loc._p.findall(qn("w:r"))):
                        p_loc._p.remove(r)
                    for seg_txt, rpr_tpl in (
                        ("药箱放在 [                        ]", normal_rPr),
                        ("1", sup_rPr),
                        ("。", normal_rPr),
                    ):
                        nr = OxmlElement("w:r")
                        if rpr_tpl is not None:
                            nr.append(copy.deepcopy(rpr_tpl))
                        nt = OxmlElement("w:t")
                        nt.text = seg_txt
                        nt.set(XML_SPACE, "preserve")
                        nr.append(nt)
                        p_loc._p.append(nr)

                    # 重建 p_note: 上标 "1" + " 填写药箱非常具体的存放位置"
                    note_rPr = None
                    for r in p_note._p.findall(qn("w:r")):
                        rPr_cand = r.find(qn("w:rPr"))
                        if rPr_cand is not None:
                            va_c = rPr_cand.find(qn("w:vertAlign"))
                            if va_c is None or va_c.get(qn("w:val")) != "superscript":
                                note_rPr = copy.deepcopy(rPr_cand)
                                break
                    if note_rPr is None and normal_rPr is not None:
                        note_rPr = copy.deepcopy(normal_rPr)
                    for r in list(p_note._p.findall(qn("w:r"))):
                        p_note._p.remove(r)
                    nr_sup = OxmlElement("w:r")
                    nr_sup.append(copy.deepcopy(sup_rPr))
                    nt_sup = OxmlElement("w:t")
                    nt_sup.text = "1"
                    nr_sup.append(nt_sup)
                    p_note._p.append(nr_sup)

                    nr_n = OxmlElement("w:r")
                    if note_rPr is not None:
                        nr_n.append(note_rPr)
                    nt_n = OxmlElement("w:t")
                    nt_n.text = " 填写药箱非常具体的存放位置"
                    nt_n.set(XML_SPACE, "preserve")
                    nr_n.append(nt_n)
                    p_note._p.append(nr_n)

                    # 同步将第 4 步 "医生特别交代过不能碰的药和食物" 的注释编号顺延为 2
                    for m in range(window[1] + 1, min(len(paras), idx + 35)):
                        m_txt = para_visible_text(paras[m]._p)
                        if "医生特别交代过不能碰的药和食物" in m_txt:
                            # 可能跨段 (如 `]1。` 在下一段)
                            for sub_m in range(m, min(len(paras), m + 4)):
                                sub_t = para_visible_text(paras[sub_m]._p).strip()
                                if "1。" in sub_t:
                                    replace_in_para_xml(paras[sub_m]._p, "1。", "2。", count=1)
                                elif sub_t.startswith("1 将上面标准版里的个人医嘱禁忌"):
                                    replace_in_para_xml(paras[sub_m]._p, "1 将上面标准版", "2 将上面标准版", count=1)
                            break

                    record("[已修复] 05.002 逐步解释版恢复 '药箱放在 [ ]1。' 残缺文本并校准注释 1/2 编号")
            break

    # 5B. 01.004.002 情况 C 行内残留注释 "[在此处输入...备注]" 拆分为独立上标注释行
    for p in doc.paragraphs:
        vis = para_visible_text(p._p, skip_field_results=True)
        if "发消息或打电话" in vis and "绝对不要提" in vis:
            for inline_tag in ("[在此处输入不知情室友或附近熟人的备注]", "[在此处输入名字A的备注]"):
                if inline_tag in vis:
                    replace_in_para_xml(p._p, inline_tag, "")
                    nxt = p._p.getnext()
                    nxt_vis = para_visible_text(nxt) if nxt is not None and nxt.tag == qn("w:p") else ""
                    if "不知情室友或附近熟人的备注" not in nxt_vis:
                        note_p = clone_paragraph_after(p._p, " [在此处输入不知情室友或附近熟人的备注]")
                        # 移除段首的项目符号编号并补上标 1（后续排版脚本按节重排为 6）
                        npPr = note_p.find(qn("w:pPr"))
                        if npPr is not None:
                            numPr = npPr.find(qn("w:numPr"))
                            if numPr is not None:
                                npPr.remove(numPr)
                        base_r = note_p.find(qn("w:r"))
                        sup_r = OxmlElement("w:r")
                        srPr = copy.deepcopy(base_r.find(qn("w:rPr"))) if (base_r is not None and base_r.find(qn("w:rPr")) is not None) else OxmlElement("w:rPr")
                        va = OxmlElement("w:vertAlign")
                        va.set(qn("w:val"), "superscript")
                        srPr.append(va)
                        sup_r.append(srPr)
                        st = OxmlElement("w:t")
                        st.text = "1"
                        sup_r.append(st)
                        if base_r is not None:
                            base_r.addprevious(sup_r)
                        else:
                            note_p.append(sup_r)
                    record("[已修复] 01.004.002 情况 C 行内注释拆分为独立底部上标注释行")
                    break

    # =========================================================================
    # 6. 表格修复: 01.004 紧急联系人表 & 05.002 非处方药清单表
    # =========================================================================
    for tbl in doc.tables:
        if len(tbl.columns) == 6 and len(tbl.rows) >= 7:
            hdr_cells = [c.text.strip().replace("\n", "") for c in tbl.rows[0].cells]

            # 6A. 01.004 紧急联系人表 (保留 Row 1 Cell 5 中的 EQ 双行注音域！)
            if hdr_cells[0] in ("级别", "求助梯队") and "称呼" in hdr_cells[1] and "知情程度" in hdr_cells[4]:
                set_cell_text_preserve_style(tbl.rows[0].cells[0], "求助梯队")
                for r_idx, row in enumerate(tbl.rows[1:], start=1):
                    c0 = row.cells[0].text.strip()
                    c1 = row.cells[1].text.strip()
                    c2 = row.cells[2].text.strip()
                    c3 = row.cells[3].text.strip()
                    c4 = row.cells[4].text.strip()

                    if c0 in ("一级", "第一梯队"):
                        set_cell_text_preserve_style(row.cells[0], "第一梯队")
                        if not c2:
                            default_rel = "[挚友/伴侣]" if "A" in c1 else "[知情朋友]"
                            set_cell_text_preserve_style(row.cells[2], default_rel)
                        if c3 in ("电话微信", "电话\n微信") or "电话" in c3 and "[" not in c3:
                            set_cell_text_preserve_style(row.cells[3], "电话：[ ]\n微信：[ ]")
                        set_cell_text_preserve_style(row.cells[4], "一级（完全知情）")
                        # 注意: 绝不触碰 row.cells[5]，以无损保留“前台/控制身体” EQ 域！

                    elif c0 in ("二级", "第二梯队"):
                        set_cell_text_preserve_style(row.cells[0], "第二梯队")
                        if c3 in ("电话微信", "电话\n微信") or ("电话" in c3 and "[" not in c3):
                            set_cell_text_preserve_style(row.cells[3], "电话：[ ]\n微信：[ ]")
                        set_cell_text_preserve_style(row.cells[4], "三级（不知情）")

                    elif c0 in ("三级", "第三梯队"):
                        set_cell_text_preserve_style(row.cells[0], "第三梯队")
                        if "咨询师" in c1:
                            if c3 == "联系方式":
                                set_cell_text_preserve_style(row.cells[3], "[预约电话/工作微信]")
                        elif "心理热线" in c1:
                            if not c2:
                                set_cell_text_preserve_style(row.cells[2], "公共危机干预")
                            set_cell_text_preserve_style(
                                row.cells[3],
                                "[当地热线，如：12356（部分地区或外地卡需加拨区号）/ 希望24热线 400-161-9995]"
                            )
                            if not c4:
                                set_cell_text_preserve_style(row.cells[4], "按需沟通")
                        elif "公共救援" in c1:
                            set_cell_text_preserve_style(row.cells[2], "国家应急救援")
                            set_cell_text_preserve_style(row.cells[3], "急救 120\n报警 110\n火警 119")
                            if not c4:
                                set_cell_text_preserve_style(row.cells[4], "仅陈述急症或险情")

                record("[已修复] 01.004 联系人表：区分“求助梯队”与“知情等级”，补齐缺列并保留 EQ 注音域")

            # 6B. 05.002 常备非处方药（OTC）表
            elif "类别" in hdr_cells[0] and "特殊注意与有效期" in hdr_cells[4]:
                set_cell_text_preserve_style(tbl.rows[0].cells[4], "特殊注意")
                last_row = tbl.rows[-1]
                if "其他个人常备" in last_row.cells[0].text and "有效期" in last_row.cells[4].text and not last_row.cells[5].text.strip():
                    set_cell_text_preserve_style(last_row.cells[4], "[按说明书或医嘱填写]")
                    set_cell_text_preserve_style(last_row.cells[5], "有效期：")
                record("[已修复] 05.002 非处方药清单表：去除重复“有效期”表头并对齐末行单元格")

    # =========================================================================
    # 7. 08.000 附录 A 急救卡背面补充“当前长期服药”行 (兼容正文段落或 1x1 表格卡片)
    # =========================================================================
    for p in all_paras:
        vis = para_visible_text(p._p, skip_field_results=True).strip()
        if "基础病史/常备急救物：" in vis and "当前长期服药：" not in vis:
            # 情况 1: 该条目为独立段落（常见于表格单元格内的多段结构）
            if vis.startswith("基础病史/常备急救物："):
                nxt = p._p.getnext()
                nxt_txt = para_visible_text(nxt) if nxt is not None and nxt.tag == qn("w:p") else ""
                if "当前长期服药：" not in nxt_txt:
                    clone_paragraph_after(
                        p._p,
                        "当前长期服药：[                    ]（脱敏版填“详见随身药袋或联系紧急联系人”）"
                    )
                    record("[已修复] 08.000 附录 A 背面补充“当前长期服药”防配伍禁忌提示行")
            # 情况 2: 单元格内采用软回车 (<w:br/>) 合并在单一段落中
            elif "紧急联系人（现实事务）：" in vis:
                replace_in_para_xml(
                    p._p,
                    "紧急联系人（现实事务）：",
                    "当前长期服药：[ ]（脱敏版填“详见随身药袋或联系紧急联系人”）\n紧急联系人（现实事务）：",
                    count=1,
                )
                record("[已修复] 08.000 附录 A 背面补充“当前长期服药”防配伍禁忌提示行")

    # =========================================================================
    # 8. 自动修复多节页眉重复叠字 (@odyy345yy345... 与重复 STYLEREF 域)
    # =========================================================================
    if fix_headers:
        seen_hdr_parts = set()
        hdr_fix_total = 0
        for sec in doc.sections:
            for hdr in (sec.header, sec.first_page_header, sec.even_page_header):
                if hdr is None or hdr.is_linked_to_previous:
                    continue
                part_id = id(hdr.part)
                if part_id in seen_hdr_parts:
                    continue
                seen_hdr_parts.add(part_id)
                hdr_fix_total += deduplicate_header_xml(hdr._element)
        if hdr_fix_total:
            record(f"[已修复 x{hdr_fix_total}] 清理多节页眉中重复累加的 @odyy345yy345 与重复 STYLEREF/DOCPROPERTY 域")

    return log


def main():
    parser = argparse.ArgumentParser(description="PREP REV 01 Word 母版内容无损校订脚本")
    parser.add_argument("input", help="输入的 .docx 文件路径（如：多意识体危机状态安全协议_修订版_2.docx）")
    parser.add_argument("-o", "--output", help="输出的 .docx 文件路径（默认添加 _已校订 后缀）")
    parser.add_argument("--no-fix-headers", action="store_true", help="跳过页眉重复域与叠字清理")
    args = parser.parse_args()

    in_path = Path(args.input)
    if not in_path.exists():
        print(f"错误：找不到输入文件 {in_path}", file=sys.stderr)
        sys.exit(1)

    out_path = Path(args.output) if args.output else in_path.with_name(f"{in_path.stem}_已校订{in_path.suffix}")

    doc = docx.Document(str(in_path))
    logs = patch_document(doc, fix_headers=not args.no_fix_headers)
    doc.save(str(out_path))

    print(f"=== 校订完成，共执行 {len(logs)} 类修改 ===")
    for item in logs:
        print(" ", item)
    print(f"\n已保存至: {out_path}")
    print("提示：用 Word / WPS 打开后，可按 Ctrl+A -> F9 刷新一次目录页码与域缓存。")


if __name__ == "__main__":
    main()
