"""CSV and PDF export of one analysis. No web framework in here, so it is easy to test."""

import csv
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.engine.narrate import signed_money

_FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value):
    """Stop spreadsheets from running text as a formula. Numbers are left alone."""
    if isinstance(value, str) and value.startswith(_FORMULA_STARTS):
        return "'" + value
    return value


def _pct(share):
    return "" if share is None else round(share * 100, 1)


def to_csv(title: str, result: dict) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    p = result["periods"]
    w.writerow(["DipDetective analysis", safe_cell(title)])
    w.writerow(["Current period", p["current"]["label"]])
    w.writerow(["Previous period", p["previous"]["label"]])
    w.writerow(["Currency", result["currency"]])
    w.writerow([])
    for i, paragraph in enumerate(result["narrative"].split("\n\n")):
        w.writerow(["Narrative" if i == 0 else "", safe_cell(paragraph)])
    w.writerow([])
    w.writerow(["Rank", "Product", "Previous revenue", "Current revenue", "Change", "Share of change (%)",
                "Volume effect", "Price effect", "Mix effect", "Main reason"])
    for r in result["tables"]["product"]:
        w.writerow([r["rank"] if r["rank"] is not None else "", safe_cell(r["name"]), r["previous"], r["current"],
                    r["change"], _pct(r["share"]), r["volume"], r["price"], r["mix"], r["dominant"]])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")  # BOM so Excel reads the rupee sign


def _pdf_text(text: str) -> str:
    """The built-in PDF fonts have no rupee sign or true minus, so swap them."""
    for old, new in (("\u20b9", "Rs "), ("\u2212", "-")):
        text = text.replace(old, new)
    return escape(text.encode("cp1252", "replace").decode("cp1252"))


def to_pdf(title: str, result: dict) -> bytes:
    cur = result["currency"]
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm, title="DipDetective analysis")
    base = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=base["BodyText"], fontName="Times-Roman", fontSize=12, leading=18, spaceAfter=8)
    small = ParagraphStyle("small", parent=base["BodyText"], fontName="Helvetica", fontSize=8, leading=10)
    p = result["periods"]
    story = [
        Paragraph(_pdf_text(title), base["Heading2"]),
        Paragraph(_pdf_text(f"{p['current']['label']} compared with {p['previous']['label']}"), small),
        Spacer(1, 6 * mm),
    ]
    story += [Paragraph(_pdf_text(para), body) for para in result["narrative"].split("\n\n")]
    story.append(Spacer(1, 4 * mm))

    head = ["Product", "Previous", "Current", "Change", "Share", "Volume", "Price", "Mix"]
    rows = [[Paragraph(_pdf_text(h), small) for h in head]]
    for r in result["tables"]["product"]:
        share = "" if r["share"] is None else f"{r['share'] * 100:.1f}%"
        cells = [r["name"], signed_money(r["previous"], cur).lstrip("+"), signed_money(r["current"], cur).lstrip("+"),
                 signed_money(r["change"], cur), share, signed_money(r["volume"], cur),
                 signed_money(r["price"], cur), signed_money(r["mix"], cur)]
        rows.append([Paragraph(_pdf_text(str(c)), small) for c in cells])
    table = Table(rows, colWidths=[44 * mm, 22 * mm, 22 * mm, 22 * mm, 16 * mm, 16 * mm, 16 * mm, 16 * mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.black),
        ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(table)
    doc.build(story)
    return buf.getvalue()
