#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "weasyprint>=62.0",
# ]
# ///
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。
"""
附录 C 图形化引导卡（C-01 ~ C-13）A4 四拼双面打印稿生成脚本
支持读取正面 SVG 目录（默认优先 appendix_c_cards_svg-v2.3）与背面 SVG 目录（appendix_c_backs），
生成 A4 四拼长边翻转镜像双面 HTML 及矢量 PDF。
"""

import argparse
from pathlib import Path
from weasyprint import HTML


def resolve_default_front_dir() -> Path:
    repo_root = Path(__file__).resolve().parents[2]
    for p in (
        repo_root / "assets/appendix_c/fronts_svg",
        Path("assets/appendix_c/fronts_svg"),
        Path("appendix_c_cards_svg-v2.3"),
    ):
        if p.is_dir():
            return p
    return repo_root / "assets/appendix_c/fronts_svg"


def resolve_default_back_dir() -> Path:
    repo_root = Path(__file__).resolve().parents[2]
    for p in (
        repo_root / "assets/appendix_c/backs_svg",
        Path("assets/appendix_c/backs_svg"),
        Path("appendix_c_backs"),
    ):
        if p.is_dir():
            return p
    return repo_root / "assets/appendix_c/backs_svg"


def cell_html(svg_path: Path | None) -> str:
    if svg_path is None:
        return '<div class="cell empty"></div>'
    uri = svg_path.resolve().as_uri()
    return f"""
    <div class="cell">
      <img src="{uri}" alt="{svg_path.name}"/>
      <span class="crop tl"></span>
      <span class="crop tr"></span>
      <span class="crop bl"></span>
      <span class="crop br"></span>
    </div>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="生成附录 C 图卡 A4 四拼双面打印 HTML 与矢量 PDF")
    parser.add_argument("--front-dir", type=Path, default=resolve_default_front_dir(), help="正面 SVG 目录")
    parser.add_argument("--back-dir", type=Path, default=resolve_default_back_dir(), help="背面 SVG 目录")
    parser.add_argument("--out-html", type=Path, default=Path("dist/02_附录C_PVC防水引导卡_100x140mm/appendix_c_4up_a4_duplex.html"), help="输出拼版 HTML 路径")
    parser.add_argument("-o", "--out-pdf", type=Path, default=Path("dist/02_附录C_PVC防水引导卡_100x140mm/appendix_c_4up_a4_duplex.pdf"), help="输出双面打印 PDF 路径")
    args = parser.parse_args()

    fronts = sorted(args.front_dir.glob("C-*.svg"))
    backs = sorted(args.back_dir.glob("C-*_背面.svg"))
    assert len(fronts) == 13, f"正面应有 13 张 SVG（{args.front_dir}），当前找到 {len(fronts)} 张"
    assert len(backs) == 13, f"背面应有 13 张 SVG（{args.back_dir}），当前找到 {len(backs)} 张"

    pages_html = []
    for i in range(0, len(fronts), 4):
        f_chunk = list(fronts[i : i + 4])
        b_chunk = list(backs[i : i + 4])
        while len(f_chunk) < 4:
            f_chunk.append(None)
            b_chunk.append(None)

        pages_html.append('<section class="sheet">' + "".join(cell_html(p) for p in f_chunk) + "</section>")
        b_mirrored = [b_chunk[1], b_chunk[0], b_chunk[3], b_chunk[2]]
        pages_html.append('<section class="sheet">' + "".join(cell_html(p) for p in b_mirrored) + "</section>")

    html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>附录 C 图卡 A4 四拼双面打印稿</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 0;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ background: #ffffff; }}
  .sheet {{
    width: 210mm;
    height: 297mm;
    font-size: 0;
    background: #fff;
    page-break-after: always;
    break-after: page;
    overflow: hidden;
  }}
  .sheet:last-child {{
    page-break-after: auto;
    break-after: auto;
  }}
  .cell {{
    position: relative;
    display: inline-block;
    vertical-align: top;
    width: 105mm;
    height: 148.5mm;
    overflow: hidden;
  }}
  .cell img {{
    width: 105mm;
    height: 148.5mm;
    object-fit: contain;
    display: block;
  }}
  .crop {{
    position: absolute;
    width: 4mm;
    height: 4mm;
  }}
  .crop.tl {{ top: 0; left: 0; border-top: 0.2mm solid #bbb; border-left: 0.2mm solid #bbb; }}
  .crop.tr {{ top: 0; right: 0; border-top: 0.2mm solid #bbb; border-right: 0.2mm solid #bbb; }}
  .crop.bl {{ bottom: 0; left: 0; border-bottom: 0.2mm solid #bbb; border-left: 0.2mm solid #bbb; }}
  .crop.br {{ bottom: 0; right: 0; border-bottom: 0.2mm solid #bbb; border-right: 0.2mm solid #bbb; }}
</style>
</head>
<body>
{"".join(pages_html)}
</body>
</html>
"""

    args.out_html.parent.mkdir(parents=True, exist_ok=True)
    args.out_html.write_text(html_doc, encoding="utf-8")
    print(f"已生成拼版 HTML：{args.out_html}")

    args.out_pdf.parent.mkdir(parents=True, exist_ok=True)
    HTML(string=html_doc, base_url=str(Path.cwd())).write_pdf(str(args.out_pdf))
    print(f"已导出 A4 四拼双面打印 PDF：{args.out_pdf}")


if __name__ == "__main__":
    main()
