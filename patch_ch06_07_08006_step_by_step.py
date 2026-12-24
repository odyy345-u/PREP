#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "lxml>=5.0.0",
# ]
# ///
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。
"""
修复《多意识体危机状态安全协议》第 06、07 章【逐步解释版】及 08.006 汇总节的“电报体碎句”与编号缺失问题。

核心保证：
1. 严格限定修改范围：仅替换 06.001.002–06.005.002、07.001.002–07.003.002 及 08.006.000–08.006.004 的正文段落；
   保留各节 Heading 3 标题段落（含原有 _Toc 书签）与小节末尾的分页控制段不动；其余章节与【简易版】/【详细（标准）版】零改动。
2. 样式与控件 100% 对齐第 01–05 章【逐步解释版】：
   - 每个独立有序列表分配独立的 decimal w:abstractNum + w:num（克隆自 abstractNumId=129），确保 Word/WPS/PDF 从 1. 起始并具备悬挂缩进；
   - 子项挂载与 04.004.002 相同的 bullet numId=106 (ilvl=0)，在 QRH PDF 中自动渲染为 • 悬挂缩进子项；
   - 独立引号段、一/二情景段、（提醒：...）段、上标 1/2 注释段、01.004 与 110/120 自动触发 SPEECH SCRIPT、ZONE 1/2、NOTE、hint-note 及徽标控件。
"""

import argparse
import copy
import shutil
import tempfile
import zipfile
from pathlib import Path
from lxml import etree

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = f"{{{W_NS}}}"
NS = {"w": W_NS}
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"

BULLET_NUM_ID = "106"  # 复用 04.004.002 的标准 bullet 列表定义 (abstractNumId=141)


def make_run(text: str, *, superscript: bool = False) -> etree._Element:
    r = etree.Element(W + "r")
    rpr = etree.SubElement(r, W + "rPr")
    rf = etree.SubElement(rpr, W + "rFonts")
    rf.set(W + "ascii", "Adwaita Sans")
    rf.set(W + "hAnsi", "Adwaita Sans")
    rf.set(W + "eastAsia", "方正楷体_GBK")
    etree.SubElement(rpr, W + "b")
    etree.SubElement(rpr, W + "bCs")
    col = etree.SubElement(rpr, W + "color")
    col.set(W + "val", "000000")
    if superscript:
        va = etree.SubElement(rpr, W + "vertAlign")
        va.set(W + "val", "superscript")
    t = etree.SubElement(r, W + "t")
    if text.startswith(" ") or text.endswith(" ") or "  " in text:
        t.set(XML_SPACE, "preserve")
    t.text = text
    return r


def make_para(runs_spec: list[tuple[str, bool]] | str, *, num_id: str | None = None) -> etree._Element:
    p = etree.Element(W + "p")
    ppr = etree.SubElement(p, W + "pPr")

    if num_id is not None:
        num_pr = etree.SubElement(ppr, W + "numPr")
        ilvl = etree.SubElement(num_pr, W + "ilvl")
        ilvl.set(W + "val", "0")
        nid = etree.SubElement(num_pr, W + "numId")
        nid.set(W + "val", str(num_id))

    pbdr = etree.SubElement(ppr, W + "pBdr")
    left = etree.SubElement(pbdr, W + "left")
    left.set(W + "val", "single")
    left.set(W + "sz", "24")
    left.set(W + "space", "10")
    left.set(W + "color", "000000")

    ind = etree.SubElement(ppr, W + "ind")
    if num_id is not None:
        ind.set(W + "left", "420")
        ind.set(W + "hanging", "420")
    else:
        ind.set(W + "left", "0")
        ind.set(W + "firstLine", "0")

    rpr_p = etree.SubElement(ppr, W + "rPr")
    rf_p = etree.SubElement(rpr_p, W + "rFonts")
    rf_p.set(W + "ascii", "Adwaita Sans")
    rf_p.set(W + "hAnsi", "Adwaita Sans")
    rf_p.set(W + "eastAsia", "方正楷体_GBK")
    etree.SubElement(rpr_p, W + "b")
    etree.SubElement(rpr_p, W + "bCs")
    col_p = etree.SubElement(rpr_p, W + "color")
    col_p.set(W + "val", "000000")

    if isinstance(runs_spec, str):
        p.append(make_run(runs_spec, superscript=False))
    else:
        for seg_txt, is_sup in runs_spec:
            p.append(make_run(seg_txt, superscript=is_sup))
    return p


class DecimalNumAllocator:
    """在 word/numbering.xml 中克隆 decimal abstractNum (129)，为每个独立步骤序列分配从 1 起始的专属 numId。"""

    def __init__(self, num_root: etree._Element):
        self.num_root = num_root
        abs_els = num_root.findall("./w:abstractNum", NS)
        num_els = num_root.findall("./w:num", NS)
        self.max_abs_id = max(int(el.get(W + "abstractNumId")) for el in abs_els)
        self.max_num_id = max(int(el.get(W + "numId")) for el in num_els)
        tpl = None
        for el in abs_els:
            if el.get(W + "abstractNumId") == "129":
                tpl = el
                break
        if tpl is None:
            for el in abs_els:
                nf = el.find("./w:lvl[@w:ilvl='0']/w:numFmt", NS)
                if nf is not None and nf.get(W + "val") == "decimal":
                    tpl = el
                    break
        if tpl is None:
            raise RuntimeError("numbering.xml 中未找到 decimal abstractNum 模板！")
        self.tpl_abs = tpl
        self.first_num_el = num_els[0]

    def alloc(self) -> str:
        self.max_abs_id += 1
        self.max_num_id += 1
        aid = str(self.max_abs_id)
        nid = str(self.max_num_id)

        new_abs = copy.deepcopy(self.tpl_abs)
        new_abs.set(W + "abstractNumId", aid)
        nsid = new_abs.find("./w:nsid", NS)
        if nsid is not None:
            nsid.set(W + "val", f"6708{self.max_abs_id:04X}")
        # 插入到第一个 w:num 之前（符合 OOXML schema 顺序：所有 abstractNum 在前，所有 num 在后）
        idx = list(self.num_root).index(self.first_num_el)
        self.num_root.insert(idx, new_abs)

        new_num = etree.SubElement(self.num_root, W + "num")
        new_num.set(W + "numId", nid)
        ab_ref = etree.SubElement(new_num, W + "abstractNumId")
        ab_ref.set(W + "val", aid)
        lvl_ov = etree.SubElement(new_num, W + "lvlOverride")
        lvl_ov.set(W + "ilvl", "0")
        st_ov = etree.SubElement(lvl_ov, W + "startOverride")
        st_ov.set(W + "val", "1")
        return nid


def build_replacement_paragraphs(alloc: DecimalNumAllocator) -> dict[str, list[etree._Element]]:
    B = BULLET_NUM_ID
    out: dict[str, list[etree._Element]] = {}

    # 1. 06.001 【逐步解释版】
    n = alloc.alloc()
    out["06.001.002"] = [
        make_para("有人找你说话或发消息，但你不知道能不能说实话、或者认不出对方是谁时，请照着下面 5 条做："),
        make_para("默认对方不知道我们的秘密：", num_id=n),
        make_para("绝对不要随便提“多意识体”、“系统”、“切出”、“前台”这些词。", num_id=B),
        make_para("只看 01.004 的一级知情名单；只要不在名单里，就绝口不提。", num_id=B),
        make_para("线下遇到熟人，但完全认不出来：", num_id=n),
        make_para("别慌，也千万别问“你是谁”。", num_id=B),
        make_para("微笑着点个头说“你好”，然后直接说：“不好意思，我急着去办点事，回头微信上聊。”说完立刻走开。", num_id=B),
        make_para("有人问你“今天怎么怪怪的 / 一直在发呆”：", num_id=n),
        make_para("不要多做解释，直接说：“我今天没睡好，有点头晕。”或者说：“我有点低血糖，脑子转不动。”", num_id=B),
        make_para("手机突然打来语音电话或视频：", num_id=n),
        make_para("脑子乱的时候不要勉强接听。直接挂断或者等它响完，然后发文字过去：“现在不方便接电话，有事请打字。”", num_id=B),
        make_para("收到看不懂的消息，或者遇到群里吵架：", num_id=n),
        make_para("收到看不懂的消息：不要猜着回，也不要冲动拉黑人，直接回一句“我现在忙，晚点看”，发完立刻关掉屏幕。", num_id=B),
        make_para("遇到群里吵架或有人攻击你：绝对不要回怼！（如果被陌生人或吵架群持续刺激受不了，可以开免打扰、退掉那个吵架群或拉黑骚扰者来保护自己，但千万别乱删正常好友和工作、班级群。）", num_id=B),
    ]

    # 2. 06.002 【逐步解释版】
    n = alloc.alloc()
    out["06.002.002"] = [
        make_para("今天如果难受得动不了，千万不要硬撑，也不要一声不吭直接失联。照着下面 3 步做完就能安心休息："),
        make_para("先发一句话请假（发完就把手机放一边）：", num_id=n),
        make_para("需要去上课或上班，直接发这句：", num_id=B),
        make_para("“您好，我今天突然头晕不舒服，想请假休息，后面的事缓过来再补。”"),
        make_para("原本约了朋友出门，直接发这句：", num_id=B),
        make_para("“不好意思，我今天身体不舒服，改天再约好吗？”"),
        make_para("看看家里有没有宠物要照顾（没养宠物直接跳过这一步）：", num_id=n),
        make_para("如果养了宠物，检查一下水碗和粮碗。宠物粮放在 [          ]。", num_id=B),
        make_para("如果需要去医院住院，记得发消息给 [          ] 请对方帮忙照顾。", num_id=B),
        make_para("扫一眼有没有必须处理的急事：", num_id=n),
        make_para("住宿舍的看一眼门禁时间：[          ]。", num_id=B),
        make_para("门口如果有买好的生鲜外卖，记得拿进屋里。", num_id=B),
        make_para("其他所有不急的事，全都放到明天再说。今天好好活着，就是满分。", num_id=B),
    ]

    # 3. 06.003 【逐步解释版】
    n = alloc.alloc()
    out["06.003.002"] = [
        make_para("脑子发晕的时候，先守住钱包和手机。记住下面 5 条，就不会吃大亏："),
        make_para("今天捂住钱包，不花大钱：", num_id=n),
        make_para("不网购、不去线下实体店刷大钱或办卡、不充游戏、不打赏、也不借钱给别人。", num_id=B),
        make_para("今天最多只花一点钱买水、买饭或打车回家（不超过 [50元]）。", num_id=B),
        make_para("绝不给任何人短信验证码，严防诈骗：", num_id=n),
        make_para("手机收到的验证码绝不告诉任何人。", num_id=B),
        make_para("凡是自称警察、客服、快递，让你“关闭扣费”、开“屏幕共享”或者点链接转钱的，全是骗子，立刻挂断并拉黑。", num_id=B),
        make_para("熟人发消息借钱，一律先别转：", num_id=n),
        make_para("哪怕头像是爸妈或好朋友，突然发消息借钱或让代付也先不转。直接关掉聊天界面，等脑子清醒了再打电话核实。", num_id=B),
        make_para("不删手机里的东西，也不公开发动态：", num_id=n),
        make_para("不删聊天记录、不删照片、不删备忘录。", num_id=B),
        make_para("不发朋友圈，也不发微博和小红书。想骂人或想倾诉，只写在手机本地备忘录里。", num_id=B),
        make_para("需要找证件和备用现金时看这里：", num_id=n),
        make_para("身份证和医保卡在：[                    ]。", num_id=B),
        make_para("备用现金在：[                    ]。", num_id=B),
        make_para("（如果你手头拿的是脱敏版没写位置，就直接问 01.004 的知情联系人。）", num_id=B),
    ]

    # 4. 06.004 【逐步解释版】
    n = alloc.alloc()
    out["06.004.002"] = [
        make_para("在外面突然很慌、头晕、撑不住的时候，千万不要硬扛，按顺序照着下面 5 步做："),
        make_para("立刻停下来，拿好手机和钥匙撤离：", num_id=n),
        make_para("抓好手机和钥匙（大件东西如果拿不动就先放那儿，保住人最重要）。", num_id=B),
        make_para("对身边的熟人说一句简短的话：“我有点低血糖，去趟洗手间。”说完转身就走，别等别人多问。", num_id=B),
        make_para("找最近的隐蔽地方躲起来稳住身体：", num_id=n),
        make_para("首选带锁的洗手间隔间。进了隔间锁上门坐下来，戴上耳机，用冷水冲冲手腕，慢慢吹气。", num_id=B),
        make_para("如果在地铁或公交车上撑不住：下一站立刻下车，在站台找椅子坐下或去站内洗手间，缓过来再走，或者直接出站打车。", num_id=B),
        make_para("如果在超市排队或吃饭时撑不住：购物车直接停路边不买了；饭吃不下就直接走或让服务员打包，不要怕丢人。", num_id=B),
        make_para("腿软、眼前发黑快晕倒时的保命动作：", num_id=n),
        make_para("千万不要硬站着！立刻就地蹲下，或者靠墙坐到地上，防止摔倒磕伤脑袋。", num_id=B),
        make_para("如果张不开嘴、说不出话，直接把下面这句话指给旁边的人看：", num_id=n),
        make_para("“我突发头晕，暂时说不出话。只需要安静坐 10 分钟。谢谢，不用担心。”"),
        make_para("歇完 10 分钟还是难受，直接打车回家：", num_id=n),
        make_para("发消息给同行的人：“头晕厉害，先打车回去了。”", num_id=B),
        make_para("打开打车软件，直接点收藏好的 [家/宿舍] 回家，绝对不要自己骑车或开车。", num_id=B),
    ]

    # 5. 06.005 【逐步解释版】（含 ZONE 1 与 ZONE 2 两个独立起始编号序列）
    n_z1 = alloc.alloc()
    n_z2 = alloc.alloc()
    out["06.005.002"] = [
        make_para("不管在家还是在外面，只要守住下面这些安全小事，就能保护好这具身体："),
        make_para("一、如果现在在家里或宿舍："),
        make_para("管好房门门锁：", num_id=n_z1),
        make_para("平时进门随手把门反锁；陌生人敲门绝不直接开，外卖和快递让放门口，等外面安静了再去拿。", num_id=B),
        make_para("例外情况：如果是遇到坏人打 110，必须锁死房门等警察核实；只有在突发急病或吃错药刚打了 120 等医生、且门外安全时，才提前把门锁打开。", num_id=B),
        make_para("小心水电火气：", num_id=n_z1),
        make_para("脑子晕的时候绝不开火做饭，改吃面包、饼干或者点外卖；睡前看一眼水龙头和电器关没关。", num_id=B),
        make_para("如果闻到煤气味：千万别开灯！别碰任何开关，也别在屋里打电话。屏气关总阀、开窗，立刻跑出门外再求救。", num_id=B),
        make_para("防跌倒与防坠落：", num_id=n_z1),
        make_para("住宿舍上铺：头晕时绝不摸黑爬梯子。腿软就先坐着，或者留在床上别下来；等缓稳了、开亮小灯、抓紧扶手再走。", num_id=B),
        make_para("忘带钥匙被锁在门外：绝对不翻窗、不爬阳台！找宿管、室友、房东拿备用钥匙，或者叫正规备案开锁。", num_id=B),
        make_para("二、如果现在在外面："),
        make_para("交通与手机电量安全：", num_id=n_z2),
        make_para("头晕、解离或吃了犯困的药，绝不骑车或开车；过马路前先把降噪耳机摘下来。", num_id=B),
        make_para("手机电量低于 20% 时，立刻开启省电模式，马上进附近的便利店租充电宝。", num_id=B),
        make_para("迷路、走夜路与防尾随：", num_id=n_z2),
        make_para("迷路了不要乱跑，找最近的便利店、商场或快餐店进去坐着。", num_id=B),
        make_para("天黑只走有路灯、人多的大路；打车先核对车牌、坐后排，并把行程分享发给 01.004 的知情联系人。", num_id=B),
        make_para("如果觉得有人尾随或骚扰：千万别直接往偏僻的住处跑，立刻冲进亮堂、人多的商店或警务站向店员求助，并立刻打 110。", num_id=B),
    ]

    # 6. 07.001 【逐步解释版】
    n = alloc.alloc()
    out["07.001.002"] = [
        make_para("最难受的劲儿已经过去了。你刚才撑下来了，非常不容易。现在请照着下面 5 步，好好照顾这具身体："),
        make_para("喝口温水，吃点热乎的东西：", num_id=n),
        make_para("倒半杯温水，一小口一小口慢慢喝下去。", num_id=B),
        make_para("如果觉得肚子空，吃点温热、好消化的东西（比如面包、热牛奶或者热粥）。", num_id=B),
        make_para("注意保暖，换上舒服的衣服：", num_id=n),
        make_para("脱掉勒人的外套、袜子和眼镜，钻进被子里或者披上厚毯子；如果觉得发冷，就抱个热水袋。", num_id=B),
        make_para("别骂自己，也别急着回想刚才的事：", num_id=n),
        make_para("现在不要逼自己去回想刚才的细节，也不要责怪自己刚才没撑住。只要保住了身体安全，就已经赢了。", num_id=B),
        make_para("给刚才帮过你的人报个平安：", num_id=n),
        make_para("如果刚才找过知情联系人，就发下面这一句话，发完把手机调成静音：", num_id=B),
        make_para("“我缓过来了，准备休息，谢谢你，放心吧。”"),
        make_para("安心睡一觉：", num_id=n),
        make_para("现在不用学习、不用工作、也不用回复杂的消息。闭上眼睛好好睡一觉，其他事等睡醒了再说。", num_id=B),
    ]

    # 7. 07.002 【逐步解释版】（含上标 1、2 与对应注释行）
    n = alloc.alloc()
    out["07.002.002"] = [
        make_para("如果你已经快撑不住了或者准备去睡觉，怕下一位接手身体的成员一头雾水，请花半分钟按下面 3 步留个话："),
        make_para("打开平时留话的地方：", num_id=n),
        make_para(
            [
                ("打开手机里的 [          ]", False),
                ("1", True),
                ("。（如果手机没电或者看屏幕头晕，就去拿 [          ]", False),
                ("2", True),
                (" 的纸质本。）", False),
            ],
            num_id=B,
        ),
        make_para([("1", True), (" 填写留言软件或备忘录名称", False)]),
        make_para([("2", True), (" 填写纸质本存放位置", False)]),
        make_para("照着抄下面 4 行字，填上真实情况就行：", num_id=n),
        make_para("时间：现在是 [     ] 点。", num_id=B),
        make_para("安全：我现在在 [房间/安全地方]，没事了。", num_id=B),
        make_para("吃药：今天的药我 [吃了 / 没吃 / 不知道]。", num_id=B),
        make_para("急事：我刚才 [请过假了 / 没请假]，还有 [          ] 没办。", num_id=B),
        make_para("写完点保存，去休息：", num_id=n),
        make_para("字写得乱一点也没关系，留完话就放心去休息吧。", num_id=B),
    ]

    # 8. 07.003 【逐步解释版】（顶部 NOTE 提示栏 + 引导语 + 1~4 步）
    n = alloc.alloc()
    out["07.003.002"] = [
        make_para("（提醒：这一节只在脑子完全清醒、心情平静的时候看。现在难受就跳过。）"),
        make_para("手册里的信息如果变了要记得改，不然下次出事可能会帮倒忙。挑一个轻松的周末，按顺序检查这 4 件事："),
        make_para("查地址和联系人：", num_id=n),
        make_para("看看住的地方、室友、老师或领导换了没有，紧急联系人的电话和微信头像变了没有；如果变了就立刻改掉。", num_id=B),
        make_para("查药品和随身物资：", num_id=n),
        make_para("看看医生调药了没有、药箱里的药过期了没有，随身包里的糖、备用现金和充电宝还在不在；过期的扔掉，缺的及时补上。", num_id=B),
        make_para("查手册好不好用：", num_id=n),
        make_para("回想上次出事时，哪一招最管用就留着；哪一句话太长看不懂就改短；哪样东西翻半天找不到就把具体位置写清楚。", num_id=B),
        make_para("改完把所有版本一起同步：", num_id=n),
        make_para("手机里的电子版、打印出来的纸质版、钱包里的急救卡片，一起换成最新的；把过期的旧纸质页收走或撕掉，别拿混了。", num_id=B),
    ]

    # 9. 08.006 汇总节（08.006.000 – 08.006.004）
    n = alloc.alloc()
    out["08.006.000"] = [
        make_para("只要对方不在 01.004 一级知情名单里，绝不提“多意识体”、“系统”、“切出”、“前台”。", num_id=n),
        make_para("遇到熟人认不出：微笑点头说“你好”，绝不问“你是谁”，立刻说“急着办事，回头微信聊”，说完就走。", num_id=n),
        make_para("被问“你怎么了”：只说“没睡好”或“低血糖，有点晕”。", num_id=n),
        make_para("来电话不想接：直接挂断，发文字“现在不方便接电话，有事请打字”。", num_id=n),
        make_para("看不懂的消息只回“我现在忙，晚点看”，发完关屏；遇到群里吵架或被攻击，绝对不要回怼！（持续伤害你的单一骚扰源可开免打扰、退群或拉黑脱离应激，但别批量乱删正常好友和工作、班级群。）", num_id=n),
    ]

    n = alloc.alloc()
    out["08.006.001"] = [
        make_para("上课/上班请假：打开 [          ] 找 [          ]，直接发：", num_id=n),
        make_para("“您好，我今天突然头晕不舒服，想请假休息，后面的事缓过来再补。”"),
        make_para("取消朋友约会：发“不好意思，今天身体不舒服，改天再约好吗？”", num_id=n),
        make_para("家里有宠物（[          ]）：检查水碗和粮碗（粮在 [          ]）；要住院就找 [          ] 帮忙照顾。", num_id=n),
        make_para("留意门禁时间：[          ]，门口有生鲜外卖记得拿进屋；其余不急的事全放明天。", num_id=n),
    ]

    n = alloc.alloc()
    out["08.006.002"] = [
        make_para("不网购、不在线下实体店刷大钱或办卡、不充游戏、不转账、不借钱；今天买水买饭打车最多花 [50元]。", num_id=n),
        make_para("绝不给任何人 6 位短信验证码；凡是自称警察、客服、快递让你转钱、关扣费或开“屏幕共享”的 → 全是骗子，立刻挂断拉黑。", num_id=n),
        make_para("熟人发消息借钱一律先不转，等清醒后打电话核实。", num_id=n),
        make_para("不删聊天记录、照片、备忘录；不发朋友圈或公开社交动态。", num_id=n),
        make_para("证件放在 [               ]，备用现金放在 [               ]。", num_id=n),
    ]

    n = alloc.alloc()
    out["08.006.003"] = [
        make_para("拿好手机和钥匙，对旁边人说“我有点低血糖，去趟洗手间”，说完立刻走开。", num_id=n),
        make_para("躲进带锁洗手间隔间坐下，戴耳机、冷水冲手腕、慢吹气；地铁/公交下一站立刻下车；超市排队把车放路边直接走。", num_id=n),
        make_para("腿软快晕倒立刻就地蹲下或坐地上，别硬撑；说不出话就把这句指给旁边人看：", num_id=n),
        make_para("“我突发头晕，暂时说不出话。只需要安静坐 10 分钟。谢谢。”"),
        make_para("歇完 10 分钟还是难受，发消息说先回去了，直接点打车软件收藏的 [家/宿舍] 回家，绝不自己骑车或开车。", num_id=n),
    ]

    n = alloc.alloc()
    out["08.006.004"] = [
        make_para("平时进门反锁（遇坏人打 110 必须锁死门）；仅在生急病或吃错药打了 120 等医生且门外安全时，提前把门锁打开。陌生人敲门不开，外卖放门口。", num_id=n),
        make_para("头晕绝不开火做饭；闻到煤气味不开灯、不碰开关、不在屋里打电话，屏气关总阀开窗，跑出门外再求助。", num_id=n),
        make_para("住宿舍上铺头晕绝不摸黑爬梯子；忘带钥匙绝不翻窗爬阳台。", num_id=n),
        make_para("外出绝不骑车或开车，过马路摘降噪耳机；电量低于 20% 立刻借充电宝；迷路进亮堂便利店或商场。", num_id=n),
        make_para("天黑走大路，打车核对车牌、坐后排并分享行程给 01.004；遇尾随骚扰立刻冲进人多亮堂的商店求助，直接打 110。", num_id=n),
    ]

    return out


def has_page_break_or_sect(el: etree._Element) -> bool:
    if el.find(".//w:sectPr", NS) is not None:
        return True
    if el.find("./w:pPr/w:pageBreakBefore", NS) is not None:
        return True
    return any(br.get(W + "type") == "page" for br in el.findall(".//w:br", NS))


def collect_section_text_map(doc_root: etree._Element) -> dict[str, list[str]]:
    """按 H3/H2 代码收集全书所有非空段落文本，用于严格审计非目标章节是否 100% 零改动。"""
    body = doc_root.find("./w:body", NS)
    ch = -1
    h2 = -1
    h3 = -1
    code = "COVER"
    res: dict[str, list[str]] = {}
    for el in body:
        if el.tag == W + "p":
            ps = el.find("./w:pPr/w:pStyle", NS)
            sid = ps.get(W + "val") if ps is not None else None
            txt = "".join(t.text for t in el.findall(".//w:t", NS) if t.text).strip()
            if sid == "2":
                ch += 1
                h2 = -1
                h3 = -1
                code = f"{ch:02d}"
            elif sid == "4":
                h2 += 1
                h3 = -1
                code = f"{ch:02d}.{h2:03d}"
            elif sid == "5":
                h3 += 1
                code = f"{ch:02d}.{h2:03d}.{h3:03d}"
            if txt:
                res.setdefault(code, []).append(txt)
        elif el.tag == W + "tbl":
            txt = "".join(t.text for t in el.findall(".//w:t", NS) if t.text).strip()
            res.setdefault(code, []).append(f"[TABLE:{txt}]")
    return res


def patch_docx(in_docx: Path, out_docx: Path) -> None:
    with zipfile.ZipFile(in_docx, "r") as zin:
        doc_bytes = zin.read("word/document.xml")
        num_bytes = zin.read("word/numbering.xml")
        other_entries = {name: zin.read(name) for name in zin.namelist() if name not in ("word/document.xml", "word/numbering.xml")}

    doc_root = etree.fromstring(doc_bytes)
    num_root = etree.fromstring(num_bytes)
    before_map = collect_section_text_map(doc_root)

    alloc = DecimalNumAllocator(num_root)
    replacements = build_replacement_paragraphs(alloc)
    target_codes = set(replacements.keys())

    body = doc_root.find("./w:body", NS)
    children = list(body)

    # 定位所有目标 Heading 3 节点及其所属正文范围 [h3_idx + 1, end_idx)
    ch = -1
    h2 = -1
    h3 = -1
    spans: dict[str, tuple[int, int]] = {}
    cur_target: str | None = None
    cur_start: int = -1

    for idx, el in enumerate(children):
        if el.tag == W + "p":
            ps = el.find("./w:pPr/w:pStyle", NS)
            sid = ps.get(W + "val") if ps is not None else None
            if sid in ("2", "4", "5"):
                if cur_target is not None:
                    spans[cur_target] = (cur_start, idx)
                    cur_target = None
                if sid == "2":
                    ch += 1
                    h2 = -1
                    h3 = -1
                elif sid == "4":
                    h2 += 1
                    h3 = -1
                elif sid == "5":
                    h3 += 1
                    code = f"{ch:02d}.{h2:03d}.{h3:03d}"
                    if code in target_codes:
                        cur_target = code
                        cur_start = idx + 1
        elif el.tag == W + "sectPr":
            if cur_target is not None:
                spans[cur_target] = (cur_start, idx)
                cur_target = None

    if cur_target is not None:
        spans[cur_target] = (cur_start, len(children))

    missing = sorted(target_codes - set(spans.keys()))
    if missing:
        raise RuntimeError(f"未在文档中定位到以下目标小节：{missing}")

    # 从后往前原位替换，保留末尾带分页符/分节符的控制空段不删
    for code, (s_idx, e_idx) in sorted(spans.items(), key=lambda kv: kv[1][0], reverse=True):
        # 若区间末尾存在纯分页控制空段，将替换终点回退以完整保留原分页符
        actual_end = e_idx
        while actual_end > s_idx:
            tail_el = children[actual_end - 1]
            tail_txt = "".join(t.text for t in tail_el.findall(".//w:t", NS) if t.text).strip()
            if tail_txt == "" and has_page_break_or_sect(tail_el):
                actual_end -= 1
            else:
                break

        anchor_el = children[s_idx - 1]  # Heading 3 标题自身（保留其 _Toc 书签不动）
        for old_el in children[s_idx:actual_end]:
            if has_page_break_or_sect(old_el):
                raise RuntimeError(f"安全中止：{code} 内部正文段包含意外的分页/分节控制符！")
            body.remove(old_el)

        insert_pos = list(body).index(anchor_el) + 1
        for offset, new_p in enumerate(replacements[code]):
            body.insert(insert_pos + offset, new_p)
        print(f"[已替换] {code}: 移除旧碎句 {actual_end - s_idx} 段 -> 注入标准结构 {len(replacements[code])} 段")

    # 严格零误改审计：除 13 个目标 code 外，其余所有章节/小节的文本与表格必须 100% 完全一致！
    after_map = collect_section_text_map(doc_root)
    all_keys = set(before_map.keys()) | set(after_map.keys())
    for k in sorted(all_keys):
        if k in target_codes:
            continue
        if before_map.get(k) != after_map.get(k):
            raise RuntimeError(f"严格范围校验失败：非目标小节 {k} 发生了意外变动！")
    print(f"[零误改审计通过] 除 13 个目标小节外，其余全部 {len(all_keys) - len(target_codes)} 个章节/小节内容与表格 100% 零变动。")

    new_doc_bytes = etree.tostring(doc_root, xml_declaration=True, encoding="UTF-8", standalone=True)
    new_num_bytes = etree.tostring(num_root, xml_declaration=True, encoding="UTF-8", standalone=True)

    with tempfile.NamedTemporaryFile(delete=False, suffix=".docx", dir=str(out_docx.parent)) as tmp:
        tmp_path = Path(tmp.name)

    with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        for name, data in other_entries.items():
            zout.writestr(name, data)
        zout.writestr("word/document.xml", new_doc_bytes)
        zout.writestr("word/numbering.xml", new_num_bytes)

    shutil.move(str(tmp_path), str(out_docx))
    print(f"[完成] 已写入：{out_docx}")


def main() -> None:
    parser = argparse.ArgumentParser(description="修复第 06、07 章【逐步解释版】及 08.006 汇总节电报体碎句与列表编号")
    parser.add_argument(
        "input_docx",
        type=Path,
        nargs="?",
        default=Path("多意识体危机状态安全协议_修订版_已校订.docx"),
        help="输入母版 .docx 路径",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="输出 .docx 路径（默认原位更新 input_docx）",
    )
    args = parser.parse_args()
    out_path = args.output or args.input_docx
    patch_docx(args.input_docx, out_path)


if __name__ == "__main__":
    main()
