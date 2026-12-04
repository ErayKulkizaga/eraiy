"""Portable single-column CV renderer."""
import re
from datetime import datetime
import os
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

FONT = "Calibri"
MARGIN_CM = 1.3
MARGIN_TB_CM = 1.0
BODY_PT = 10
ACCENT = (0x1F, 0x3A, 0x5F)


def _doc_title(data):
    return f"{data['name']} - {data['title']}"


# E-mail addresses and bare web addresses (linkedin.com/in/x, github.com/x, site.com) become clickable links.
LINK_RE = re.compile(
    r"""(?P<web>https?://[^\s<>"']+)"""
    r"|(?P<email>[\w.+-]+@[\w-]+(?:\.[\w-]+)+)"
    r"""|(?P<bare>(?<![\w@/.-])(?:[\w-]+\.)+[a-z]{2,63}(?:[/?#][^\s<>"']*)?)""",
    re.IGNORECASE,
)


def _split_links(text):
    """[(chunk, href_or_None), ...] covering the whole text."""
    out, pos = [], 0
    for m in LINK_RE.finditer(text):
        if m.start() > pos:
            out.append((text[pos : m.start()], None))
        label = m.group(0).rstrip(".,;:!?")
        while label.endswith(")") and label.count(")") > label.count("("):
            label = label[:-1]
        href = label if m.lastgroup == "web" else ("mailto:" if m.lastgroup == "email" else "https://") + label
        out.append((label, href))
        pos = m.start() + len(label)
    if pos < len(text):
        out.append((text[pos:], None))
    return out


def _pdf_links(text):
    return "".join(escape(c) if not h else f'<a href={quoteattr(h)}>{escape(c)}</a>' for c, h in _split_links(text))


# ---------- DOCX ----------
def _border_bottom(paragraph):
    p_pr = paragraph._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    for k, v in {"w:val": "single", "w:sz": "6", "w:space": "1", "w:color": "1F3A5F"}.items():
        bottom.set(qn(k), v)
    bdr.append(bottom)
    p_pr.append(bdr)


def _para(doc, space_after=0, space_before=0, align=None):
    p = doc.add_paragraph()
    f = p.paragraph_format
    f.space_after, f.space_before, f.line_spacing = Pt(space_after), Pt(space_before), 1.0
    if align is not None:
        p.alignment = align
    return p


def _run(p, text, size: float = BODY_PT, bold=False, italic=False, color=None):
    r = p.add_run(text)
    r.font.name, r.font.size, r.bold, r.italic = FONT, Pt(size), bold, italic
    r._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    if color:
        r.font.color.rgb = RGBColor(*color)
    return r


def _run_links(p, text, size: float = BODY_PT, italic=False):
    """Like _run, but web/e-mail addresses become real DOCX hyperlinks (same look as the text around them)."""
    for chunk, href in _split_links(text):
        r = _run(p, chunk, size, italic=italic)
        if href:
            rid = p.part.relate_to(href, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
            link = OxmlElement("w:hyperlink")
            link.set(qn("r:id"), rid)
            r._r.addprevious(link)
            link.append(r._r)


def build_docx(data, path):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(MARGIN_CM)
    sec.top_margin = sec.bottom_margin = Cm(MARGIN_TB_CM)
    tab_pos = Cm(21 - 2 * MARGIN_CM)

    _run(_para(doc, align=WD_ALIGN_PARAGRAPH.CENTER), data["name"], 18, bold=True, color=ACCENT)
    _run(_para(doc, 1, align=WD_ALIGN_PARAGRAPH.CENTER), data["title"], 11)
    for line in data["contact"]:
        _run_links(_para(doc, align=WD_ALIGN_PARAGRAPH.CENTER), line, 9.5)

    for s in data["sections"]:
        h = _para(doc, 2, 5)
        h.paragraph_format.keep_with_next = True
        _run(h, s["heading"].upper(), 10.5, bold=True, color=ACCENT)
        _border_bottom(h)
        if "text" in s:
            _run(_para(doc, 1), s["text"])
        for label, value in s.get("lines", []):
            p = _para(doc, 1)
            _run(p, f"{label}: ", bold=True)
            _run(p, value)
        for it in s.get("items", []):
            p = _para(doc, 0, 3)
            p.paragraph_format.tab_stops.add_tab_stop(tab_pos, WD_TAB_ALIGNMENT.RIGHT)
            _run(p, it["left"], bold=True)
            _run(p, "\t" + it["right"])
            if it.get("sub"):
                _run_links(_para(doc), it["sub"], 9.5, italic=True)
            for b in it.get("bullets", []):
                bp = doc.add_paragraph(style="List Bullet")
                f = bp.paragraph_format
                f.space_after, f.space_before, f.line_spacing = Pt(0), Pt(0), 1.0
                f.left_indent, f.first_line_indent = Cm(0.5), Cm(-0.35)
                _run(bp, b)
    cp, now = doc.core_properties, datetime.now()
    cp.title, cp.subject, cp.author = _doc_title(data), data["title"], data["name"]
    cp.last_modified_by, cp.comments, cp.keywords, cp.category = data["name"], "", "", ""
    cp.created = cp.modified = now  # python-docx default template carries 2013 dates
    cp.revision = 1
    doc.save(path)


# ---------- PDF ----------
def build_pdf(data, path):
    windows = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    candidates = (
        (windows, "calibri.ttf", "calibrib.ttf", "calibrii.ttf"),
        (windows, "arial.ttf", "arialbd.ttf", "ariali.ttf"),
        (Path("/System/Library/Fonts/Supplemental"), "Arial.ttf", "Arial Bold.ttf", "Arial Italic.ttf"),
        (Path("/usr/share/fonts/truetype/dejavu"), "DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans.ttf"),
    )
    for directory, regular, bold, italic in candidates:
        if all((directory / filename).is_file() for filename in (regular, bold, italic)):
            break
    else:
        raise ValueError("No supported PDF font found. Use a native document tool for the PDF.")
    pdfmetrics.registerFont(TTFont(FONT, str(directory / regular)))
    pdfmetrics.registerFont(TTFont(FONT + "-B", str(directory / bold)))
    pdfmetrics.registerFont(TTFont(FONT + "-I", str(directory / italic)))
    pdfmetrics.registerFontFamily(FONT, normal=FONT, bold=FONT + "-B", italic=FONT + "-I", boldItalic=FONT + "-B")
    accent = HexColor("#%02X%02X%02X" % ACCENT)
    lead = BODY_PT * 1.2
    st = {
        "name": ParagraphStyle("n", fontName=FONT + "-B", fontSize=18, leading=22, alignment=TA_CENTER, textColor=accent),
        "title": ParagraphStyle("t", fontName=FONT, fontSize=11, leading=14, alignment=TA_CENTER),
        "contact": ParagraphStyle("c", fontName=FONT, fontSize=9.5, leading=11.5, alignment=TA_CENTER),
        "h": ParagraphStyle("h", fontName=FONT + "-B", fontSize=10.5, leading=13, textColor=accent),
        "body": ParagraphStyle("b", fontName=FONT, fontSize=BODY_PT, leading=lead),
        "sub": ParagraphStyle("s", fontName=FONT + "-I", fontSize=9.5, leading=11.5),
        "bullet": ParagraphStyle("bl", fontName=FONT, fontSize=BODY_PT, leading=lead, leftIndent=0.5 * cm, bulletIndent=0.15 * cm),
    }
    width = A4[0] - 2 * MARGIN_CM * cm
    flow: list = [Paragraph(escape(data["name"]), st["name"]), Paragraph(escape(data["title"]), st["title"])]
    flow += [Paragraph(_pdf_links(c), st["contact"]) for c in data["contact"]]

    for s in data["sections"]:
        flow.append(Spacer(1, 4))
        head = Table([[Paragraph(escape(s["heading"].upper()), st["h"])]], colWidths=[width])
        head.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.6, accent), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                  ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                                  ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
        flow += [head, Spacer(1, 2)]
        if "text" in s:
            flow.append(Paragraph(escape(s["text"]), st["body"]))
        for label, value in s.get("lines", []):
            flow.append(Paragraph(f"<b>{escape(label)}:</b> {escape(value)}", st["body"]))
        for it in s.get("items", []):
            flow.append(Spacer(1, 3))
            row = Table([[Paragraph(f"<b>{escape(it['left'])}</b>", st["body"]),
                          Paragraph(escape(it["right"]), ParagraphStyle("r", parent=st["body"], alignment=2))]],
                        colWidths=[width * 0.73, width * 0.27])
            row.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                     ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                                     ("VALIGN", (0, 0), (-1, -1), "TOP")]))
            flow.append(row)
            if it.get("sub"):
                flow.append(Paragraph(_pdf_links(it["sub"]), st["sub"]))
            flow += [Paragraph(escape(b), st["bullet"], bulletText="•") for b in it.get("bullets", [])]

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=MARGIN_CM * cm, rightMargin=MARGIN_CM * cm,
                            topMargin=MARGIN_TB_CM * cm, bottomMargin=MARGIN_TB_CM * cm,
                            title=_doc_title(data), author=data["name"], subject=data["title"],
                            creator=data["name"], producer="", keywords="")
    doc.build(flow)
