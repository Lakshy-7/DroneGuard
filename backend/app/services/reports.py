"""PDF and CSV report generation from database rows."""
import csv
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _safe_cell(value) -> str:
    text = "" if value is None else str(value)
    # Stop spreadsheet programs from executing user-entered text as formulas.
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def to_csv(headers: list[str], rows: list[list]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows([[_safe_cell(v) for v in r] for r in rows])
    return buf.getvalue().encode("utf-8-sig")


def to_pdf(title: str, sections: list[tuple[str, list[str], list[list]]], notes: str = "") -> bytes:
    """sections: (heading, column headers, rows)."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title=title, leftMargin=36, rightMargin=36)
    styles = getSampleStyleSheet()
    small = styles["BodyText"].clone("small", fontSize=8, leading=10)

    def cell(v):
        return Paragraph(escape("" if v is None else str(v)).replace("\n", "<br/>"), small)

    story = [Paragraph(escape(title), styles["Title"])]
    if notes:
        story.append(Paragraph(escape(notes), styles["BodyText"]))
    for heading, headers, rows in sections:
        story += [Spacer(1, 12), Paragraph(escape(heading), styles["Heading2"])]
        if not rows:
            story.append(Paragraph("No records.", styles["BodyText"]))
            continue
        table = Table([[cell(h) for h in headers]] + [[cell(v) for v in r] for r in rows],
                      colWidths=[doc.width / len(headers)] * len(headers), repeatRows=1)
        table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                                   ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8c468")),
                                   ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story.append(table)
    doc.build(story)
    return buf.getvalue()
