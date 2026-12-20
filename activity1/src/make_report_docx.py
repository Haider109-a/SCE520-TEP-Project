"""
Convert report/Task1_Report.md into report/Task1_Report.docx (python-docx).
Supports: # / ## / ### headings, paragraphs, **bold**, *italic*, `code`,
bullet (-, *) and numbered (1.) lists, pipe tables, images ![caption](path),
and display equations written as a line starting with '$$' (rendered as
centred italic text).

Usage: python src/make_report_docx.py
"""
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor, Cm

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "report" / "Task1_Report.md"
OUT = ROOT / "report" / "Task1_Report.docx"

INLINE = re.compile(r"(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`)")


def add_runs(par, text, size=None, bold=False):
    if text.startswith("\\*"):
        r = par.add_run("*")
        if size:
            r.font.size = Pt(size)
        text = text[2:]
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            r = par.add_run(part[2:-2])
            r.bold = True
        elif part.startswith("`") and part.endswith("`"):
            r = par.add_run(part[1:-1])
            r.font.name = "Consolas"
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            r = par.add_run(part[1:-1])
            r.italic = True
        else:
            r = par.add_run(part)
        if bold:
            r.bold = True
        if size:
            r.font.size = Pt(size)


def shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def add_table(doc, rows):
    header = [c.strip() for c in rows[0].strip().strip("|").split("|")]
    body = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows[2:]]
    t = doc.add_table(rows=1 + len(body), cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    size = 7.5 if len(header) > 6 else 8.5
    for j, h in enumerate(header):
        c = t.cell(0, j)
        c.text = ""
        add_runs(c.paragraphs[0], h, size=size, bold=True)
        shade(c, "D9E2F3")
    for i, r in enumerate(body, 1):
        for j in range(len(header)):
            c = t.cell(i, j)
            c.text = ""
            add_runs(c.paragraphs[0], r[j] if j < len(r) else "", size=size)
    doc.add_paragraph()


def main():
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(10.5)
    for s in doc.sections:
        s.left_margin = s.right_margin = Cm(2.0)
        s.top_margin = s.bottom_margin = Cm(2.0)

    lines = SRC.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("<!--"):
            while "-->" not in lines[i]:
                i += 1
            i += 1
            continue
        if ln.startswith("TITLE: "):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(ln[7:])
            r.bold = True
            r.font.size = Pt(16)
            r.font.color.rgb = RGBColor(0x1F, 0x3B, 0x63)
        elif ln.startswith("SUBTITLE: "):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_runs(p, ln[10:], size=11)
        elif ln.startswith("### "):
            doc.add_heading(ln[4:], level=3)
        elif ln.startswith("## "):
            doc.add_heading(ln[3:], level=2)
        elif ln.startswith("# "):
            doc.add_heading(ln[2:], level=1)
        elif ln.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i])
                i += 1
            add_table(doc, block)
            continue
        elif ln.startswith("!["):
            m = re.match(r"!\[(.*)\]\((.*)\)", ln)
            doc.add_picture(str(ROOT / "report" / m.group(2)), width=Cm(17))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            cap = doc.add_paragraph()
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_runs(cap, m.group(1), size=9)
        elif ln.startswith("$$"):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(ln.strip("$ ").strip())
            r.italic = True
            r.font.name = "Cambria Math"
        elif re.match(r"^\s*[-*] ", ln):
            nested = ln.startswith("  ")
            p = doc.add_paragraph(style="List Bullet 2" if nested else "List Bullet")
            add_runs(p, re.sub(r"^\s*[-*] ", "", ln))
        elif ln.startswith("    ") and ln.strip():
            # continuation paragraph inside a list item
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(1.3)
            add_runs(p, ln.strip())
        elif re.match(r"^\d+\. ", ln):
            # literal numbers so every list restarts at 1
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.9)
            p.paragraph_format.first_line_indent = Cm(-0.6)
            p.paragraph_format.space_after = Pt(2)
            add_runs(p, ln.strip())
        elif ln.strip():
            # join wrapped paragraph lines
            buf = [ln.strip()]
            while (i + 1 < len(lines) and lines[i + 1].strip()
                   and not re.match(r"^(#|\||!\[|\$\$|\s*[-*] |\d+\. |TITLE|SUBTITLE|<!--)",
                                    lines[i + 1])):
                i += 1
                buf.append(lines[i].strip())
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(4)
            add_runs(p, " ".join(buf))
        i += 1
    doc.save(OUT)
    print("written", OUT)


if __name__ == "__main__":
    main()
