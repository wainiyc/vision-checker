"""Markdown → PDF（零额外依赖，使用 Qt 自带的 Markdown 渲染与 PDF 输出）。

用法：python scripts/md2pdf.py docs/操作手册.md dist/操作手册.pdf
"""
from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtCore import QMarginsF, QSizeF, QUrl
from PyQt6.QtGui import QFont, QPageLayout, QPageSize, QPdfWriter, QTextDocument
from PyQt6.QtWidgets import QApplication

CSS = """
<style>
  body { font-family: "Microsoft YaHei"; font-size: 10.5pt; color: #1f2d2b; line-height: 1.45; }
  h1 { font-size: 20pt; color: #14504a; margin-bottom: 4px; }
  h2 { font-size: 14pt; color: #17685e; margin-top: 18px; }
  h3 { font-size: 12pt; color: #1f5f55; }
  p, li { font-size: 10.5pt; }
  code { background: #eef4f2; color: #17685e; }
  table { border-collapse: collapse; }
  th { background: #e4f2ee; padding: 4px; }
  td { padding: 4px; }
</style>
"""


def convert(md_path: Path, pdf_path: Path) -> None:
    app = QApplication.instance() or QApplication(sys.argv)  # noqa: F841
    text = md_path.read_text(encoding="utf-8")
    # 包一层 HTML，便于统一字体与行距
    html = CSS + "<body>" + _markdown_to_html(text) + "</body>"

    writer = QPdfWriter(str(pdf_path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setResolution(144)
    writer.setPageMargins(QMarginsF(18, 16, 18, 16), QPageLayout.Unit.Millimeter)
    writer.setTitle(md_path.stem)

    doc = QTextDocument()
    doc.setDefaultFont(QFont("Microsoft YaHei", 10))
    doc.setBaseUrl(QUrl.fromLocalFile(str(md_path.parent) + "/"))
    doc.setHtml(html)
    doc.setPageSize(QSizeF(writer.width(), writer.height()))
    doc.print(writer)


def _markdown_to_html(md: str) -> str:
    """极简 Markdown 转换：标题、列表、表格、粗体、行内代码、图片、段落。

    只覆盖手册用到的语法，避免引入第三方依赖。
    """
    import html as htmllib
    import re

    lines = md.splitlines()
    out: list[str] = []
    in_list = False
    in_table = False

    def close_list() -> None:
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    def close_table() -> None:
        nonlocal in_table
        if in_table:
            out.append("</table>")
            in_table = False

    for raw in lines:
        line = raw.rstrip()
        stripped = line.strip()

        if not stripped:
            close_list()
            close_table()
            continue

        if stripped.startswith("<img"):
            close_list()
            close_table()
            out.append(stripped)
            continue

        if stripped.startswith("!["):
            close_list()
            close_table()
            m = re.match(r"!\[(.*?)\]\((.*?)\)", stripped)
            if m:
                out.append(f'<p><img src="{m.group(2)}" width="740"></p>')
            continue

        if stripped.startswith("#"):
            close_list()
            close_table()
            level = len(stripped) - len(stripped.lstrip("#"))
            content = _inline(stripped[level:].strip(), htmllib, re)
            out.append(f"<h{min(level, 4)}>{content}</h{min(level, 4)}>")
            continue

        if stripped.startswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in cells):
                continue
            if not in_table:
                close_list()
                out.append('<table border="1" cellspacing="0" cellpadding="5" width="100%">')
                in_table = True
                row = "".join(f"<th>{_inline(c, htmllib, re)}</th>" for c in cells)
                out.append(f"<tr>{row}</tr>")
            else:
                row = "".join(f"<td>{_inline(c, htmllib, re)}</td>" for c in cells)
                out.append(f"<tr>{row}</tr>")
            continue

        if stripped.startswith(("- ", "* ")):
            close_table()
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{_inline(stripped[2:], htmllib, re)}</li>")
            continue

        if re.match(r"^\d+\.\s+", stripped):
            close_table()
            if not in_list:
                out.append("<ul>")
                in_list = True
            content = re.sub(r"^\d+\.\s+", "", stripped)
            out.append(f"<li>{_inline(content, htmllib, re)}</li>")
            continue

        if stripped == "---":
            close_list()
            close_table()
            out.append("<hr>")
            continue

        if stripped.startswith(">"):
            close_list()
            close_table()
            out.append(f'<p style="color:#5f7c77; font-size:10pt;">{_inline(stripped[1:].strip(), htmllib, re)}</p>')
            continue

        close_list()
        close_table()
        out.append(f"<p>{_inline(stripped, htmllib, re)}</p>")

    close_list()
    close_table()
    return "\n".join(out)


def _inline(text: str, htmllib, re) -> str:
    text = htmllib.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"`(.+?)`", r'<span style="background:#eef4f2;color:#17685e;">\1</span>', text)
    return text


if __name__ == "__main__":
    src = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/操作手册.md")
    dst = Path(sys.argv[2] if len(sys.argv) > 2 else "dist/操作手册.pdf")
    dst.parent.mkdir(parents=True, exist_ok=True)
    convert(src, dst)
    print("PDF 已生成：", dst)
