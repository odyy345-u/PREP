#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "weasyprint>=62.0",
#   "segno>=1.6.1",
# ]
# ///
# SPDX-License-Identifier: GPL-3.0-only
# 许可声明：本程序代码采用 GNU General Public License v3.0 (GPL-3.0) 协议；项目文稿、图片及视觉设计仍采用 CC BY-NC-SA 4.0 协议。
"""
自动生成矢量二维码并内联至盒盖内侧铭牌 HTML，
支持灵活配置配额编号规则，导出 A4 横版 PDF 并可选直接调用 lp 打印。
"""

import argparse
import io
import re
import subprocess
from pathlib import Path

import segno
from weasyprint import HTML
from weasyprint.text.fonts import FontConfiguration


def make_qr_svg(url: str) -> str:
    """生成纯黑白、无白边、高容错(Q级)的内联 SVG 二维码。"""
    qr = segno.make(url, error="q")
    buf = io.BytesIO()
    qr.save(
        buf,
        kind="svg",
        xmldecl=False,
        border=0,
        dark="#000000",
        light=None,
        nl=False,
    )
    return buf.getvalue().decode("utf-8")


def parse_numbers(start: int, end: int | None, total: int, numbers_arg: str | None) -> list[int]:
    """解析需要生成的编号序列。"""
    if numbers_arg:
        result: list[int] = []
        for part in numbers_arg.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                a, b = part.split("-", 1)
                result.extend(range(int(a), int(b) + 1))
            else:
                result.append(int(part))
        return result

    actual_end = total if end is None else end
    return list(range(start, actual_end + 1))


def build_pdf(
    template_path: Path,
    output_path: Path,
    url: str,
    numbers: list[int],
    total: int,
    prefix: str,
    pad: int,
    serial_format: str,
) -> None:
    html_template = template_path.read_text(encoding="utf-8")

    # 1. 注入矢量 SVG 二维码
    qr_svg = make_qr_svg(url)
    placeholder_pattern = re.compile(
        r'<div\s+class="qr-placeholder[^"]*">.*?</div>',
        flags=re.DOTALL,
    )
    if not placeholder_pattern.search(html_template):
        raise ValueError("未在模板中找到 .qr-placeholder 占位元素，请检查 HTML。")
    html_with_qr = placeholder_pattern.sub(qr_svg, html_template, count=1)

    # 2. 匹配配额编号容器内容（不依赖具体占位文本）
    serial_pattern = re.compile(
        r'(<div\s+class="serial-line[^"]*">).*?(</div>)',
        flags=re.DOTALL,
    )
    if not serial_pattern.search(html_with_qr):
        raise ValueError("未在模板中找到 .serial-line 容器，请检查 HTML。")

    # 3. 逐页渲染并合并（共享 FontConfiguration 避免重复扫描系统字库）
    all_pages = []
    base_doc = None
    base_url = str(template_path.resolve().parent)
    font_config = FontConfiguration()

    for idx in numbers:
        serial_str = serial_format.format(
            prefix=prefix,
            idx=idx,
            total=total,
            pad=pad,
        )
        page_html = serial_pattern.sub(
            lambda m: f"{m.group(1)}{serial_str}{m.group(2)}",
            html_with_qr,
            count=1,
        )

        doc = HTML(string=page_html, base_url=base_url).render(font_config=font_config)
        if len(doc.pages) != 1:
            print(
                f"[警告] {serial_str} 渲染出了 {len(doc.pages)} 页（预期 1 页），"
                "请检查字体或宽度是否溢出。"
            )

        if base_doc is None:
            base_doc = doc
        all_pages.extend(doc.pages)
        print(f"已渲染: {serial_str}")

    if base_doc is None:
        raise RuntimeError("未生成任何页面，请检查编号参数。")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    base_doc.copy(all_pages).write_pdf(output_path)
    print(f"\n完成！共输出 {len(all_pages)} 页 -> {output_path.resolve()}")


def print_pdf(pdf_path: Path, printer: str, copies: int = 1) -> None:
    """调用 CUPS lp 命令进行 A4 单面无缩放打印。"""
    cmd = [
        "lp",
        "-d", printer,
        "-n", str(copies),
        "-o", "PageSize=A4",
        "-o", "sides=one-sided",
        "-o", "fit-to-page=false",
        str(pdf_path),
    ]
    print(f"\n执行打印命令: {' '.join(cmd)}")
    subprocess.run(cmd, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="批量生成带二维码的盒盖内侧铭牌 PDF")
    parser.add_argument(
        "-t", "--template",
        type=Path,
        default=Path("lid_label.html"),
        help="HTML 模板路径（默认: lid_label.html）",
    )
    parser.add_argument(
        "-o", "--output",
        type=Path,
        default=Path("dist/03_单本盒不干胶套件_34x26x6cm/prep_lid_labels_a4.pdf"),
        help="输出 PDF 路径（默认: dist/03_单本盒不干胶套件_34x26x6cm/prep_lid_labels_a4.pdf）",
    )
    parser.add_argument(
        "--url",
        default="https://openlist.odyy345.com/PREP",
        help="二维码指向的 URL",
    )
    # 配额编号配置项
    parser.add_argument("--start", type=int, default=1, help="起始编号（默认: 1）")
    parser.add_argument("--end", type=int, default=None, help="结束编号（默认与 --total 相同）")
    parser.add_argument("--total", type=int, default=15, help="配额总数/分母（默认: 15）")
    parser.add_argument(
        "--numbers",
        default=None,
        help="手动指定编号列表或区间，如 '1,3,5-8'（设置后覆盖 --start/--end）",
    )
    parser.add_argument("--prefix", default="NO. ", help="编号前缀（默认: 'NO. '）")
    parser.add_argument("--pad", type=int, default=2, help="数字补零位数（默认: 2）")
    parser.add_argument(
        "--serial-format",
        default="{prefix}{idx:0{pad}d} / {total:0{pad}d}",
        help="编号格式模板，可用变量: prefix, idx, total, pad",
    )
    # 打印选项
    parser.add_argument(
        "--printer",
        default=None,
        help="指定 CUPS 打印机名称（如 MP-2014），填写后生成完毕自动调用 lp 打印",
    )
    parser.add_argument("--copies", type=int, default=1, help="打印份数（默认: 1）")
    args = parser.parse_args()

    numbers = parse_numbers(args.start, args.end, args.total, args.numbers)
    build_pdf(
        template_path=args.template,
        output_path=args.output,
        url=args.url,
        numbers=numbers,
        total=args.total,
        prefix=args.prefix,
        pad=args.pad,
        serial_format=args.serial_format,
    )

    if args.printer:
        print_pdf(args.output, args.printer, args.copies)


if __name__ == "__main__":
    main()