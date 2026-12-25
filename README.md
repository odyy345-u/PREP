# PREP 开源实体发布版工程（全量原始设计与自动化印前构建系统）

本仓库是开源项目 **《多意识体危机状态安全协议》（PREP, Plural Response & Emergency Protocol · `REV 01`）** 的**全量原始设计母版与自动化印前编译工程**。  
无需任何外部未公开依赖，即可从 `assets/` 中的原始 Word 文稿、纸箱厂矢量 CAD 刀模 PDF、13 张引导卡正反面矢量 SVG、HTML 铭牌母版与手写签名原扫，一键编译出 `dist/` 下的全套印刷厂上机原稿与自家激光打印物料。

---

## 一、工程目录结构（模块化分类）

```text
.
├── build_dist_print.sh                 # 一键构建总入口（支持全量/手册/图卡/纸箱独立编译）
├── pyproject.toml                      # Python / uv 依赖声明
├── LICENSE.md                          # 双许可协议声明（代码 GPL-3.0 + 文稿/视觉设计 CC BY-NC-SA 4.0）
├── LICENSE-GPL-3.0.txt                 # GNU GPL v3.0 协议全文
│
├── assets/                             # 【原始设计母版与源素材】
│   ├── manual/                         # 协议手册 Word 母版（定稿母版 + 初版溯源稿）
│   ├── packaging/                      # 纸箱厂原始 1:1 矢量刀图 PDF、盒盖铭牌 HTML、手写签名原扫
│   └── appendix_c/                     # 附录 C 离线引导卡 13 张正/背面原始 SVG 与设计规范大纲
│
├── scripts/                            # 【按业务职责分类的自动化源码】
│   ├── manual/                         # 1. 协议手册校订、精简版派生与瑞士网格 QRH PDF 渲染引擎
│   ├── packaging/                      # 2. 5 层 EE 瓦档案箱刀版、工程指引、封箱贴、书脊贴、周边贴、信函与 A6 硬卡
│   ├── pvc_cards/                      # 3. 附录 C 104×144mm InDesign CMYK 印前稿与 A4 四拼双面塑封稿
│   ├── legacy_boxes/                   # 4. 共享 SVG 工业矢量原语库 + 历史备选纸箱方案生成器
│   └── tools/                          # 5. 黑白激光/喷墨打印机手送台双面辅助脚本（mp2014-duplex.sh 等）
│
└── dist/                               # 【发行与印刷成品输出总目录】（运行 build_dist_print.sh 自动生成）
    ├── 01_协议手册正文/
    ├── 02_附录C_PVC防水引导卡_100x140mm/
    ├── 03_定制双本档案箱量产总包_360x257x85_5层E瓦/
    ├── 04_历史与备选包装方案/
    └── 99_发布版工程/                  # 可独立打包分发的完整纯净工程镜像
```

---

## 二、运行环境依赖

1. **Python 与包管理器**：`Python >= 3.11` + [`uv`](https://docs.astral.sh/uv/)（所有脚本均内嵌 PEP 723 依赖头，并附带 `pyproject.toml`，`uv run` 自动解析隔离环境）。
2. **系统工具**：
   - `ghostscript`（提供 `gs` 命令，用于纸箱印前字体 100% 矢量转曲 `-dNoOutputFonts` 与 3D 预览贴图渲染）
   - WeasyPrint 运行时库（`pango`、`cairo`、`gdk-pixbuf2`）
3. **推荐字体**：
   - **中文黑体**：`Sarasa Gothic SC`（更纱黑体 SC / `ttf-sarasa-gothic`；缺失时自动回退至 `Source Han Sans SC` / `Noto Sans CJK SC`）
   - **正文楷体（协议手册逐步解释版）**：`方正楷体_GBK`（缺失时自动回退系统楷体）
   - **等宽英文与编号**：`JetBrainsMono Nerd Font` 或 `JetBrains Mono`

---

## 三、快速构建命令

在工程根目录下直接执行：

```bash
# 1. 默认量产模式：一键生成 03 定制双本档案箱量产总包（纸箱厂双黑/纯黑印前稿 + 贴纸/周边贴 + 白卡/A6硬卡 + 工程指引）
./build_dist_print.sh

# 2. 完整重编模式：从 assets/manual/ 母版重编 01 协议手册正文（完整版+精简版 印刷/屏读 PDF）+ 03 定制档案箱总包
./build_dist_print.sh --with-manual

# 3. 仅重编协议手册正文
./build_dist_print.sh --manual-only

# 4. 仅重编 02 附录 C 防水 PVC 引导卡（104×144mm InDesign CMYK 印前标记稿 + A4 四拼双面打印稿）
./build_dist_print.sh --pvc-cards

# 5. 快速微调纸箱刀版与工程图（约 6 秒）
./build_dist_print.sh --box-only

# 6. 全量归档构建：一次性编译 01 手册 + 02 附录C图卡 + 03 定制档案箱总包 + 04 历史与备选包装方案
./build_dist_print.sh --all
```

常用可选参数：`--offline`（纯离线使用本地 `uv` 缓存）、`--count 15`（修改配额连号套数）、`--rev "REV 02"`（一键升级版本号补丁贴与页眉）、`--out-root DIR`（自定义输出根目录）。

---

## 四、模块脚本职责速查

### 1. `scripts/manual/` —— 协议手册排版与 QRH PDF 引擎
- `format_manual.py`：全书标题层级修复、脚注重排、附录 C 术语注音白话化及双面印刷分页准备。
- `make_streamlined.py`：从完整版 `.docx` 自动按“逐步解释版 + 第八章极简汇总”规则派生精简版 `.docx`。
- `docx_to_qrh_pdf.py`：将 `.docx` 编译为瑞士国际网格 × 航空 QRH 检查单 PDF（双面 30 孔镜像装订边距 + 右侧阶梯切口标，同步输出纯白印刷版与暖米黄屏读版）。
- `build_qrh_full_specimen.py` / `qrh_swiss_print_formatter.py`：全控件样张测试与打印格式辅助模块。

### 2. `scripts/packaging/` —— 五层双 E 瓦定制档案箱与盒内物料
- `build_vendor_769x724_box.py`：解析厂家原始 CAD PDF 几何边界，输出 `(0, 0)` 零误差套准的下厂净版 `plate_only`、带刀线校对版 `dieline` 与六面审阅稿 `six_faces`（支持双黑 CMYK 优化版与 `--pure-k100` 纯单通道黑版）。
- `build_vendor_engineering_guide.py`：生成 3 页 A4 横版《总装工程图、1m×1m 珍珠棉 10 套排样图与标准装箱 SOP》。
- `build_vendor_cwrap_seal.py`：生成 `90×200mm`（`55+85+60mm`）C 型跨底缝防拆封箱贴（发货日期留空手写）。
- `make_lid_label.py`：基于 `assets/packaging/lid_label.html` 生成盒盖内侧满幅 A4 技术铭牌。
- `build_vendor_sub_labels.py`：生成双套拼盒内子件核验封签与 **2 枚独立虚线裁切的 `20×186mm` 活页夹书脊贴**。
- `build_merch_stickers.py`：生成**独立整页 A4（5 排 17 枚）周边 / Logo / 日常现实锚定特典贴纸页**（同时兼容哑光白防水激光合成不干胶与浅色牛皮不干胶）。
- `build_first_batch_letter.py`：抠取 `assets/packaging/16601.jpeg` 手写签名并合成 `RS-485` 矢量机械签名，输出 230g A4 白卡连号致持有者信。
- `build_design_notes.py`：生成 A4 单页《实体设计意图与档案盒留存说明》（左侧预留 `24mm` 30 孔装订边距）。
- `build_a6_cards.py`：生成 350g A6 双面硬卡（`A6-01` 装订规程与现实锚定立卡、`A6-02` 图卡舱分流顶盖与随身钱包急救双联卡）。

### 3. `scripts/pvc_cards/` —— 附录 C 防水 PVC 引导卡
- `build_pvc_cards_pdf.py`：从 `assets/appendix_c/fronts_svg/` 生成带 Adobe InDesign 原生 CMYK 裁切线、套准十字线与阶梯灰卡的 `104×144mm`（含 2mm 出血）全转曲印前 PDF。
- `generate_appendix_c_backs.py` / `make_4up_a4.py`：生成 13 张背面引导 SVG 及 A4 四拼长边翻转双面打印塑封版。

### 4. `scripts/legacy_boxes/` & `scripts/tools/`
- `build_std36x26x8_full_print.py` / `build_evergreen_box.py`：提供全工程共享的 Code39 条码、45° 警戒斜纹、同心靶标等矢量原语，以及模块化版本配额补丁贴（`--patches-only`）。
- `build_std_dual_box_36x26x8.py` / `build_dual_binder_box.py` / `build_seal_labels_vertical.py` / `build_sub_labels.py` / `build_packing_card.py`：在 `--all` 模式下重现 `04_历史与备选包装方案/`。
- `mp2014-duplex.sh` / `dcp_t230_a6_card.sh`：手送台奇偶页分批双面打印辅助工具。

---

## 五、开源许可协议（代码与内容分立双协议）

- **所有代码部分（`scripts/`、`build_dist_print.sh`、`pyproject.toml`）**：采用 **`GNU General Public License v3.0`（`GPL-3.0`）** 协议授权。
- **其余全部内容（`assets/` 文稿、签名图片、引导卡矢量图、HTML 版式母版及 `dist/` 全部视觉设计成品）**：采用 **`CC BY-NC-SA 4.0`**（知识共享 署名—非商业性使用—相同方式共享 4.0 国际）协议授权。
- **数字仓库**：https://openlist.odyy345.com/PREP
