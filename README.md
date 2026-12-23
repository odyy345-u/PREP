# PREP 开源实体发布版工程（全量原始设计与自动化印前源码）

本目录（`99_发布版工程`）是开源项目 **《多意识体危机状态安全协议》（PREP, Plural Response & Emergency Protocol）** 的**完整独立可复现工程包**。  
你可以将本目录**单独复制或打包到任意机器上独立运行**——无需依赖外部父目录，即可从原始 `.docx` 文稿、厂家原始矢量 CAD 刀模 PDF、原始 `.svg` 引导卡矢量图、HTML 模板与手写签名扫描原件，一键从零编译出 `dist` 中的全部印刷厂上机原稿与自家打印物料。

---

## 一、运行环境依赖

1. **Python 与包管理器**：`Python >= 3.11` + [`uv`](https://docs.astral.sh/uv/)（所有脚本均内嵌 PEP 723 依赖头，并附带标准 `pyproject.toml`，`uv run` 会自动解析隔离环境）。
2. **系统命令行工具**：
   - `ghostscript`（提供 `gs` 命令，用于纸箱印前字体 100% 矢量转曲 `-dNoOutputFonts` 与高清预览图渲染）
   - WeasyPrint 系统运行时库（`pango`、`cairo`、`gdk-pixbuf2`，常见 Linux 发行版均预装）
3. **推荐安装字体（确保与官方定稿视觉 100% 一致）**：
   - **中文黑体（首选）**：`Sarasa Gothic SC`（更纱黑体 SC / `ttf-sarasa-gothic`；未安装时自动无损回退至 `Source Han Sans SC` 思源黑体或 `Noto Sans CJK SC`）
   - **等宽英文与编号字体**：`JetBrainsMono Nerd Font` 或 `JetBrains Mono`

---

## 二、快速上手（独立运行命令）

在 `99_发布版工程/` 目录下直接终端执行：

```bash
# 1. 默认模式：一键生成 06 定稿量产包（纸箱厂1:1双黑CMYK印前稿 + 全套不干胶贴纸 + 白卡签名信/说明页/A6硬卡 + 工程指引）
./build_dist_print.sh

# 2. 完整量产模式：从原始 Word 母版全量重编 01 协议手册正文（完整版+精简版 印刷/屏读 PDF）+ 06 定稿量产包
./build_dist_print.sh --with-manual

# 3. 附录 C 防水 PVC 图卡印前编译：从原始 SVG 生成 104×144mm InDesign CMYK 印前标记稿 + A4 四拼双面打印稿
./build_dist_print.sh --pvc-cards

# 4. 全量归档模式：一次性编译 01 手册 + 02~05 备选归档 + 06 定稿量产包 + 07 附录C PVC图卡
./build_dist_print.sh --all

# 5. 快速微调纸箱：仅重编纸箱厂 1:1 印前原稿与工程指引（约 6 秒）
./build_dist_print.sh --box-only
```

### 常用参数说明
- `--out-root DIR`：指定输出根目录（默认输出到当前目录下的 `./dist`；若在 `dist/99_发布版工程` 原位执行并希望直接刷新外层 `dist/`，可传 `./build_dist_print.sh --out-root ..`）。
- `--rev "REV 02"`：一键升级版本号（纸箱母盒本身永久免改版，脚本会自动重生成新版本号补丁贴、封箱签、信函与手册页眉）。
- `--count 20`：修改批次配额连号总数（默认 `15`，即自动生成 `NO. 01/15` ~ `NO. 15/15`）。
- `--pvc-year "2027"`：指定附录 C `C-04` 现实时间锚定卡上的年份（默认 `2027`）。
- `--offline`：纯离线构建（直接使用本机 `uv` 缓存，不联网）。

---

## 三、原始设计母版与源素材清单

| 原始文件 / 目录 | 用途说明 |
| :--- | :--- |
| `多意识体危机状态安全协议_修订版_已校订.docx` | **协议手册定稿母版 Word 源文件**（`format_manual-v15.py` 输入源） |
| `多意识体危机状态安全协议.docx` | 协议手册早期初版原始 Word 源稿（留档溯源） |
| `飞机盒 内径 330×250×78mm 双E坑 5层.pdf` | **纸箱厂原始 1:1 矢量 CAD 刀模图**（`3140.720 × 2752.000 pt`，含 `/MC0` 刀线、4 个底锁扣槽与 `/MC1` 压痕线，严禁手改缩放） |
| `lid_label.html` | 盒盖内侧 A4 满幅技术铭牌 HTML + CSS 瑞士网格原始设计母版 |
| `16601.jpeg` | 编写组成员（`odyy345` / `SUNDEC` / `龙井茶`）原始竖排手写签名扫描件（供脚本自动去白底切分合成） |
| `appendix_c_cards_svg-v2.3/` | 附录 C 离线图形引导卡（`C-01` 至 `C-13`）**13 张正面原始矢量 SVG** 与预览页 |
| `appendix_c_backs/` | 附录 C 离线图形引导卡（`C-01` 至 `C-13`）**13 张背面原始矢量 SVG** 与预览页 |
| `appendix_c_4up_a4_duplex.html` | 附录 C 引导卡 A4 四拼长边翻转双面打印 HTML 母版 |
| `附录 C：图形化引导卡设计规范与内容大纲.pdf` | 附录 C 卡片视觉交互与危机降负荷原始设计规范大纲 |

---

## 四、生成脚本架构与模块职责

### 1. 协议手册排版与 QRH PDF 编译管线（`01_协议手册正文`）
- `patch_prep_rev01.py`：底层 OOXML 跨 Run 原位文本无损修订脚本（保留全部 EQ 双行注音域、书签与超链接）。
- `format_manual-v15.py`：全书标题层级修复、脚注重排、附录 C 术语注音白话化及双面印刷“有意留白页”排版器。
- `make_streamlined-v8.py`：从完整版 `.docx` 自动按“逐步解释版 + 章末汇总”规则裁剪派生精简版 `.docx`。
- `docx_to_qrh_pdf-v8.1.py`：将 `.docx` 编译为瑞士国际主义网格 × 航空 QRH 快速检查单 PDF（支持双面 30 孔活页镜像装订边距与右侧章节阶梯切口标，同步输出印刷版与屏读版）。
- `build_qrh_full_specimen.py` / `qrh_swiss_print_formatter.py`：QRH 控件全样张测试与打印格式辅助模块。

### 2. 五层双 E 瓦定制档案箱与盒内套组管线（`06_双本盒_商家定制刀图_360x257x85_5层E瓦`）
- `build_vendor_769x724_box.py`：直接解析厂家原始 CAD PDF 几何边界，输出 `(0, 0)` 像素级套准的 **下厂净版 `plate_only`**、**带刀线校对版 `dieline`** 与 **六面正立审阅稿 `six_faces`**（默认输出大徽标 `C40 M20 Y0 K100` 冷四色黑 + 正文线条 `C0 M0 Y0 K100` 纯单黑版；加 `--pure-k100` 则输出全幅 100% 纯单通道黑 `C0 M0 Y0 K100` 版；`build_dist_print.sh` 会自动同时生成两套）。
- `build_vendor_engineering_guide.py`：生成 3 页 A4 横版《总装工程图、1m×1m 珍珠棉 10 套排样图与标准装箱 SOP》。
- `build_vendor_cwrap_seal.py`：生成 `90×200mm`（顶盖 `55mm` + 前立面 `85mm` + 盒底锁口 `60mm`）三面跨底缝 C 型防拆封箱贴（发货年份留空可手填）。
- `build_evergreen_box.py`：通过 `--patches-only` 生成 `96×66mm` 顶盖版本配额补丁贴与 `80×42mm` 背脊补丁贴（同时支持生成 `04` 公版通版母盒）。
- `make_lid_label.py`：读取 `lid_label.html` 批量生成带独立编号与矢量二维码的盒盖内侧满幅 A4 技术铭牌。
- `build_vendor_sub_labels.py`：生成盒内子件核验封口签与 **2 条 `20×186mm`（`VOL.01` / `VOL.02`）26mm 活页夹书脊贴**。
- `build_first_batch_letter_with_sigs-v6.py`：读取 `16601.jpeg` 自动抠取手写签名并叠合 `RS-485` 矢量机械签名，输出 230g A4 白卡连号致持有者信。
- `build_design_notes.py`：生成 A4 竖版单页《实体设计意图与档案盒留存说明》（左侧预留 `24mm` 30 孔装订边距）。
- `build_a6_cards.py`：生成 350g A6 双面硬卡（`A6-01` 开箱装订与现实锚定立卡、`A6-02` 图卡舱症状分流与随身钱包双联急救卡）。

### 3. 附录 C 防水 PVC 引导卡管线（`07_附录C_PVC防水引导卡_100x140mm`）
- `build_pvc_cards_pdf-v2.py`：从原始 SVG 生成带 Adobe InDesign 原生 CMYK 裁切线、套准十字线与阶梯灰卡的 `104×144mm`（含 2mm 出血，成品 `100×140mm`）全转曲印前 PDF（支持 `--split` 拆分正反面）。
- `generate_appendix_c_backs.py`：批量生成 13 张背面引导矢量 SVG。
- `make_4up_a4.py`：生成 A4 四拼长边翻转镜像双面打印 HTML 与矢量 PDF，方便家用打印裁切塑封。

### 4. 共享图元库、历史备选方案与硬件打印工具
- `build_std36x26x8_full_print.py`：提供全工程共享的 Code39 矢量条码、45° 警示斜纹、十字靶标、套准线与字体常量，同时可生成 `04` 公版直印方案。
- `build_std_dual_box_36x26x8.py` / `build_dual_binder_box.py` / `build_sub_labels.py` / `build_seal_labels_vertical-v2.py` / `build_packing_card.py`：用于 `--all` 模式下完整重现 `03` 单本盒、`04` 公版免开模双本盒、`05` 非标开模备选盒全部设计稿。
- `mp2014-duplex.sh`：针对黑白激光复合机（如理光 MP-2014）的手送台奇偶页分批双面打印脚本。

---

## 五、开源许可协议（代码与内容分立双协议）

本项目采用**代码与非代码资产分立授权**（详见 [LICENSE.md](./LICENSE.md) 与 [LICENSE-GPL-3.0.txt](./LICENSE-GPL-3.0.txt)）：

- **所有代码部分（`*.py`、`*.sh`、`pyproject.toml` 等构建与排版程序代码）**：采用 **`GNU General Public License v3.0`（`GPL-3.0`）** 协议授权。
- **其余全部内容（文稿 `*.docx`、图片 `*.jpeg/*.png`、引导卡 `*.svg`、HTML 版式母版及全部包装/卡纸/手册视觉设计成品）**：仍采用 **`CC BY-NC-SA 4.0`**（知识共享 署名—非商业性使用—相同方式共享 4.0 国际）协议授权。
- **数字仓库**：https://openlist.odyy345.com/PREP
