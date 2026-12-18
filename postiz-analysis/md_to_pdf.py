#!/usr/bin/env python3
"""Combine the tutorial Markdown files from one output folder into a PDF.

Usage: python3 md_to_pdf.py <tutorial-dir> <out.pdf>
"""
import os
import re
import sys

import markdown
from weasyprint import HTML

CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm;
  @bottom-center { content: counter(page); font-size: 9pt; color: #666; } }
body { font-family: "DejaVu Sans", sans-serif; font-size: 10.5pt; line-height: 1.5;
  color: #1b1b1b; }
h1 { font-size: 20pt; border-bottom: 2px solid #1f6feb; padding-bottom: 4pt;
  page-break-before: always; }
h1.first { page-break-before: avoid; }
h2 { font-size: 14pt; margin-top: 14pt; color: #1f3d7a; }
h3 { font-size: 12pt; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 8.5pt;
  background: #f2f4f8; padding: 1px 3px; border-radius: 3px; }
pre { background: #f6f8fa; border: 1px solid #dde3ea; border-radius: 4px;
  padding: 8px; white-space: pre-wrap; page-break-inside: avoid; }
pre code { background: none; padding: 0; }
blockquote { border-left: 3px solid #b9c6d6; margin-left: 0; padding-left: 10px;
  color: #444; }
table { border-collapse: collapse; font-size: 9.5pt; }
th, td { border: 1px solid #cfd8e3; padding: 4px 6px; }
a { color: #1f6feb; text-decoration: none; }
"""


def mermaid_to_list(text):
    """Turn a mermaid flowchart block into a plain bullet list of relations."""
    pattern = re.compile(r"```mermaid\n(.*?)```", re.S)

    def convert(match):
        nodes = dict(re.findall(r'(\w+)\[\"([^\"]+)\"\]', match.group(1)))
        edges = re.findall(
            r"(\w+)\s*--\s*\"([^\"]*)\"\s*-->\s*(\w+)", match.group(1)
        )
        if not edges:
            return ""
        lines = ["**Relations between the parts:**", ""]
        for src, label, dst in edges:
            lines.append(
                f"- {nodes.get(src, src)} -> *{label}* -> {nodes.get(dst, dst)}"
            )
        return "\n".join(lines) + "\n"

    return pattern.sub(convert, text)


def chapter_files(folder):
    names = [n for n in os.listdir(folder) if n.endswith(".md")]
    index = [n for n in names if n.startswith("index")]
    rest = sorted(n for n in names if not n.startswith("index"))
    return index + rest


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    folder, out_pdf = sys.argv[1], sys.argv[2]

    files = chapter_files(folder)
    anchor = {name: "ch-" + re.sub(r"[^a-z0-9]+", "-", name.lower()) for name in files}

    md = markdown.Markdown(extensions=["fenced_code", "tables", "sane_lists"])
    parts = []
    for i, name in enumerate(files):
        with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        # point links between chapters to the right place in the single PDF
        for other, target in anchor.items():
            text = text.replace("](" + other + ")", "](#" + target + ")")
        html = md.convert(mermaid_to_list(text))
        md.reset()
        # first heading of the whole file must not force a page break
        if i == 0:
            html = html.replace("<h1>", '<h1 class="first">', 1)
        parts.append(f'<section id="{anchor[name]}">{html}</section>')

    title = os.path.basename(os.path.normpath(folder))
    doc = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        f"<title>{title}</title><style>{CSS}</style></head><body>"
        + "\n".join(parts)
        + "</body></html>"
    )
    HTML(string=doc, base_url=folder).write_pdf(out_pdf)
    print("wrote", out_pdf, os.path.getsize(out_pdf), "bytes")


if __name__ == "__main__":
    main()
