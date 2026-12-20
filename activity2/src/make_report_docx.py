"""
Markdown -> Word converter for the project reports (python-docx).

Supports: TITLE:/SUBTITLE: lines, # / ## / ### headings, paragraphs,
**bold**, *italic*, `code`, bullets (-, *; nested with two spaces), literally
numbered lists, pipe tables, images ![caption](path) (path relative to the
markdown file), display equations on lines starting with '$$'.

Usage
  python src/make_report_docx.py                  # Task 2 report
  python src/make_report_docx.py --combined       # Activities 1 + 2 in one report
"""
import argparse
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor, Cm

ROOT = Path(__file__).resolve().parents[1]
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
            r = par.add_run(part[2:-2]); r.bold = True
        elif part.startswith("`") and part.endswith("`"):
            r = par.add_run(part[1:-1]); r.font.name = "Consolas"
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            r = par.add_run(part[1:-1]); r.italic = True
        else:
            r = par.add_run(part)
        if bold:
            r.bold = True
        if size:
            r.font.size = Pt(size)


def shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def add_table(doc, rows):
    header = [c.strip() for c in rows[0].strip().strip("|").split("|")]
    body = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows[2:]]
    t = doc.add_table(rows=1 + len(body), cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    size = 7.0 if len(header) > 9 else (7.5 if len(header) > 6 else 8.5)
    for j, h in enumerate(header):
        c = t.cell(0, j); c.text = ""
        add_runs(c.paragraphs[0], h, size=size, bold=True)
        shade(c, "D9E2F3")
    for i, r in enumerate(body, 1):
        for j in range(len(header)):
            c = t.cell(i, j); c.text = ""
            add_runs(c.paragraphs[0], r[j] if j < len(r) else "", size=size)
    doc.add_paragraph()


def new_document():
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(10.5)
    for s in doc.sections:
        s.left_margin = s.right_margin = Cm(2.0)
        s.top_margin = s.bottom_margin = Cm(2.0)
    return doc


def title(doc, text, size=16):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text); r.bold = True; r.font.size = Pt(size); r.font.color.rgb = RGBColor(0x1F, 0x3B, 0x63)


def subtitle(doc, text):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_runs(p, text, size=11)


def render(doc, md_path: Path, level_shift=0, part=None, part_title=None, keep_titles=True):
    lines = md_path.read_text(encoding="utf-8").splitlines()
    if part:
        # prefix figure/table numbers so the two parts do not clash
        lines = [re.sub(r"\b(Figs?\.|Tables?)\s(\d+)", lambda m: f"{m.group(1)} {part}.{m.group(2)}", ln)
                 for ln in lines]
        lines = [re.sub(r"(Figs?\. [A-Z]\.\d+)(\s*(?:and|,|–|-)\s*)(\d+)\b",
                        lambda m: f"{m.group(1)}{m.group(2)}{part}.{m.group(3)}", ln) for ln in lines]
    base = md_path.parent
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("<!--"):
            while "-->" not in lines[i]:
                i += 1
            i += 1
            continue
        if ln.startswith("TITLE: "):
            if keep_titles:
                title(doc, ln[7:])
            elif part_title:
                h = doc.add_heading(part_title, level=1)
        elif ln.startswith("SUBTITLE: "):
            if keep_titles:
                subtitle(doc, ln[10:])
        elif re.match(r"^#{1,3} ", ln):
            lvl = len(ln.split(" ")[0])
            doc.add_heading(ln[lvl + 1:], level=min(lvl + level_shift, 4))
        elif ln.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i]); i += 1
            add_table(doc, block)
            continue
        elif ln.startswith("!["):
            m = re.match(r"!\[(.*)\]\((.*)\)", ln)
            doc.add_picture(str((base / m.group(2)).resolve()), width=Cm(17))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            cap = doc.add_paragraph(); cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_runs(cap, m.group(1), size=9)
        elif ln.startswith("$$"):
            p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(ln.strip("$ ").strip()); r.italic = True; r.font.name = "Cambria Math"
        elif re.match(r"^\s*[-*] ", ln):
            p = doc.add_paragraph(style="List Bullet 2" if ln.startswith("  ") else "List Bullet")
            add_runs(p, re.sub(r"^\s*[-*] ", "", ln))
        elif ln.startswith("    ") and ln.strip():
            p = doc.add_paragraph(); p.paragraph_format.left_indent = Cm(1.3)
            add_runs(p, ln.strip())
        elif re.match(r"^\d+\. ", ln):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.9)
            p.paragraph_format.first_line_indent = Cm(-0.6)
            p.paragraph_format.space_after = Pt(2)
            add_runs(p, ln.strip())
        elif ln.strip():
            buf = [ln.strip()]
            while (i + 1 < len(lines) and lines[i + 1].strip()
                   and not re.match(r"^(#|\||!\[|\$\$|\s*[-*] |\d+\. |TITLE|SUBTITLE|<!--)", lines[i + 1])):
                i += 1
                buf.append(lines[i].strip())
            p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(4)
            add_runs(p, " ".join(buf))
        i += 1


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--combined", action="store_true")
    a = ap.parse_args()
    doc = new_document()
    if not a.combined:
        render(doc, ROOT / "report" / "Task2_Report.md")
        out = ROOT / "report" / "Task2_Report.docx"
    else:
        t1 = ROOT.parent / "Task 1" / "report" / "Task1_Report.md"
        t2 = ROOT / "report" / "Task2_Report.md"
        front = ROOT / "report" / "Combined_FrontMatter.md"
        render(doc, front)
        page_break(doc)
        render(doc, t1, level_shift=1, part="A", keep_titles=False,
               part_title="Part A – Activity 1: Fault Detection for the TEP")
        page_break(doc)
        render(doc, t2, level_shift=1, part="B", keep_titles=False,
               part_title="Part B – Activity 2: Plantwide Decentralized Control of the TEP")
        out = ROOT / "report" / "SCE520_TEP_Combined_Report.docx"
    doc.save(out)
    print("written", out)


if __name__ == "__main__":
    main()
