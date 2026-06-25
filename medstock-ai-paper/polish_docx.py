"""Post-process the pandoc-generated DOCX into a journal-style manuscript."""
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

SRC = "MedStock-AI_paper.docx"
OUT = "MedStock-AI_paper.docx"

BODY_FONT = "Times New Roman"
CODE_FONT = "Consolas"
d = Document(SRC)

# ---- page geometry: A4 with 2.5 cm margins ----
for sec in d.sections:
    sec.page_height = Cm(29.7)
    sec.page_width = Cm(21.0)
    sec.top_margin = sec.bottom_margin = Cm(2.5)
    sec.left_margin = sec.right_margin = Cm(2.5)


def set_style_font(name, font=BODY_FONT, size=None, bold=None, italic=None,
                   align=None, space_before=None, space_after=None, color=None):
    if name not in d.styles:
        return
    st = d.styles[name]
    st.font.name = font
    # ensure the font applies to ascii + hAnsi ranges
    rpr = st.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs"):
        rfonts.set(qn(attr), font)
    if size is not None:
        st.font.size = Pt(size)
    if bold is not None:
        st.font.bold = bold
    if italic is not None:
        st.font.italic = italic
    if color is not None:
        st.font.color.rgb = color
    pf = getattr(st, "paragraph_format", None)
    if pf is None:
        return
    if align is not None:
        pf.alignment = align
    if space_before is not None:
        pf.space_before = Pt(space_before)
    if space_after is not None:
        pf.space_after = Pt(space_after)


# ---- base body styles: serif, justified ----
for s in ("Normal", "Body Text", "First Paragraph", "Compact"):
    set_style_font(s, size=10.5, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
                   space_after=6)

# ---- headings ----
set_style_font("Heading 1", size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER,
               space_before=0, space_after=10, color=RGBColor(0, 0, 0))
set_style_font("Heading 2", size=13, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT,
               space_before=12, space_after=4, color=RGBColor(0, 0, 0))
set_style_font("Heading 3", size=11.5, bold=True, italic=False,
               align=WD_ALIGN_PARAGRAPH.LEFT, space_before=8, space_after=3,
               color=RGBColor(0, 0, 0))

# ---- code listings: monospace, small ----
set_style_font("Source Code", font=CODE_FONT, size=8.5,
               align=WD_ALIGN_PARAGRAPH.LEFT, space_after=8)
set_style_font("Verbatim Char", font=CODE_FONT)

# ---- locate the Abstract and References headings ----
abstract_idx = ref_idx = None
for i, p in enumerate(d.paragraphs):
    if p.style.name == "Heading 2" and p.text.strip() == "Abstract":
        abstract_idx = i
    if p.style.name == "Heading 2" and p.text.strip() == "References":
        ref_idx = i

# ---- centre title + author block (everything before Abstract) ----
for p in d.paragraphs[:abstract_idx]:
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
# author names a touch larger
if abstract_idx and abstract_idx > 1:
    for r in d.paragraphs[1].runs:
        r.font.size = Pt(11.5)

# ---- centre images and format figure captions ----
DRAW = ".//{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}inline"
for i, p in enumerate(d.paragraphs):
    has_img = bool(p._p.findall(DRAW)) or ("graphicData" in p._p.xml)
    if has_img:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        # next paragraph is the caption
        if i + 1 < len(d.paragraphs):
            cap = d.paragraphs[i + 1]
            if cap.text.strip().startswith("Figure"):
                cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                cap.paragraph_format.space_after = Pt(10)
                for r in cap.runs:
                    r.font.size = Pt(9.5)

# ---- table captions ("Table N:") rendered as bold centred captions ----
for p in d.paragraphs:
    t = p.text.strip()
    if t.startswith("Table 1") or t.startswith("Table 2"):
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for r in p.runs:
            r.font.bold = True
            r.font.size = Pt(9.5)

# ---- tables: serif, smaller, header row bold ----
for tbl in d.tables:
    for ri, row in enumerate(tbl.rows):
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.space_after = Pt(1)
                for r in p.runs:
                    r.font.name = BODY_FONT
                    r.font.size = Pt(9)
                    if ri == 0:
                        r.font.bold = True

# ---- references: hanging indent, smaller ----
if ref_idx is not None:
    for p in d.paragraphs[ref_idx + 1:]:
        if p.style.name in ("Compact", "Body Text", "First Paragraph", "Normal"):
            p.paragraph_format.left_indent = Pt(18)
            p.paragraph_format.first_line_indent = Pt(-18)
            p.paragraph_format.space_after = Pt(3)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            for r in p.runs:
                r.font.size = Pt(9.5)

# ---- page number in footer ----
def add_page_number(section):
    footer = section.footer
    para = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = para.add_run()
    fld1 = OxmlElement("w:fldChar"); fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld2 = OxmlElement("w:fldChar"); fld2.set(qn("w:fldCharType"), "end")
    run._r.append(fld1); run._r.append(instr); run._r.append(fld2)
    run.font.name = BODY_FONT
    run.font.size = Pt(9)

for sec in d.sections:
    add_page_number(sec)

d.save(OUT)
print("Saved", OUT)
print("Abstract at para", abstract_idx, "| References at para", ref_idx)
