"""Shared layout for the module proposals (A4, SARFill purple). Needs: uv pip install reportlab"""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, Image, KeepTogether, PageTemplate, Paragraph, Spacer, Table,
                                TableStyle)

HERE = Path(__file__).parent
F = "/usr/share/fonts/truetype/noto/NotoSans-"
for n, f in (("NS", "Regular"), ("NS-B", "Bold"), ("NS-I", "Italic"), ("NS-BI", "BoldItalic")):
    pdfmetrics.registerFont(TTFont(n, f"{F}{f}.ttf"))
pdfmetrics.registerFont(TTFont("DJ", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))  # Noto Sans here has no "less or equal" sign
pdfmetrics.registerFontFamily("NS", normal="NS", bold="NS-B", italic="NS-I", boldItalic="NS-BI")
INK, SOFT, LINE, PURPLE, PALE = (colors.HexColor(c) for c in ("#1a1a1a", "#55534e", "#d9d7d0", "#5b2a86", "#f4f0f8"))
W = A4[0] - 4.2 * cm


def st(name, **k):
    return ParagraphStyle(name, **{**dict(fontName="NS", fontSize=9.8, leading=14.2, textColor=INK, alignment=TA_LEFT, spaceAfter=6), **k})


BODY, SMALL = st("b"), st("s", fontSize=8.2, leading=11.2, textColor=SOFT, spaceAfter=8)
H1 = st("h1", fontName="NS-B", fontSize=14, leading=18, spaceBefore=12, spaceAfter=5, textColor=PURPLE, keepWithNext=1)
H2 = st("h2", fontName="NS-B", fontSize=10.8, leading=14, spaceBefore=6, spaceAfter=3, keepWithNext=1)
BUL = st("bul", leftIndent=12, bulletIndent=1, spaceAfter=3.5)
CELL, HEAD = st("c", fontSize=8.4, leading=11.3, spaceAfter=0), st("h", fontName="NS-B", fontSize=8.4, leading=11.3, spaceAfter=0)
REF = st("r", fontSize=8.3, leading=11.4, leftIndent=17, firstLineIndent=-17, spaceAfter=3)
doc = []


def h1(t): doc.append(CondPageBreak(3.2 * cm)), doc.append(Paragraph(t, H1))
def h2(t): doc.append(Paragraph(t, H2))
def p(t): doc.append(Paragraph(t, BODY))
def gap(x=4): doc.append(Spacer(1, x))


def bullets(*ts):
    doc.extend(Paragraph(t, BUL, bulletText="•") for t in ts)
    gap(3)


def table(head, rows, widths, caption, split=False):
    t = Table([[Paragraph(c, HEAD) for c in head]] + [[Paragraph(c, CELL) for c in r] for r in rows], colWidths=[w * W for w in widths], repeatRows=1)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 0), (-1, 0), PALE), ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
                           ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5), ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5)]))
    cap = Paragraph(caption, st("cap", fontSize=8.4, leading=11.4, textColor=SOFT, spaceAfter=3, spaceBefore=4, keepWithNext=1))
    doc.append(KeepTogether([cap, t, Spacer(1, 9)]) if len(rows) < 9 and not split else cap)
    if len(rows) >= 9 or split:
        doc.extend([t, Spacer(1, 9)])


def figure(name, caption):
    path = str(HERE / "figures" / f"{name}.png")
    w, h = ImageReader(path).getSize()
    doc.append(KeepTogether([Spacer(1, 3), Image(path, W, W * h / w), Paragraph(caption, SMALL)]))


def box(t):
    b = Table([[Paragraph(t, st("box", spaceAfter=0))]], colWidths=[W])
    b.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), PALE), ("LINEBEFORE", (0, 0), (0, -1), 3, PURPLE), ("LEFTPADDING", (0, 0), (-1, -1), 11),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 9), ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 9)]))
    doc.extend([b, Spacer(1, 8)])


def title(kicker, text, meta):
    doc.append(Paragraph(kicker, st("k", fontName="NS-B", fontSize=8.4, textColor=SOFT, spaceAfter=5)))
    doc.append(Paragraph(text, st("t", fontName="NS-B", fontSize=18.5, leading=24, textColor=PURPLE, spaceAfter=9)))
    m = Table([[Paragraph(a, HEAD), Paragraph(b, CELL)] for a, b in meta], colWidths=[0.19 * W, 0.81 * W])
    m.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEABOVE", (0, 0), (-1, 0), 0.6, LINE), ("LINEBELOW", (0, -1), (-1, -1), 0.6, LINE),
                           ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    doc.extend([m, Spacer(1, 8)])


def references(refs):
    h1("References")
    doc.extend(Paragraph(f"[{i}]&nbsp; {r}", REF) for i, r in enumerate(refs, 1))


def build(filename, module, date, subject):
    def footer(c, d):
        c.saveState()
        c.setFont("NS", 7.8)
        c.setFillColor(SOFT)
        c.drawString(2.1 * cm, 1.15 * cm, f"SARFill {module} proposal  |  Team Outliers  |  {date}")
        c.drawRightString(A4[0] - 2.1 * cm, 1.15 * cm, f"Page {d.page}")
        c.restoreState()

    t = BaseDocTemplate(str(HERE / filename), pagesize=A4, title=f"SARFill {module} research proposal", author="Team Outliers, University of Moratuwa", subject=subject)
    t.addPageTemplates(PageTemplate(id="p", frames=[Frame(2.1 * cm, 1.8 * cm, W, A4[1] - 3.6 * cm, 0, 0, 0, 0)], onPage=footer))
    t.build(doc)
    print("wrote", HERE / filename)
