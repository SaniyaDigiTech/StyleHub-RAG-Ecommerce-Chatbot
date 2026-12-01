"""StyleHub bill / invoice PDF generator (uses reportlab).

Install once:  pip install reportlab pillow
"""
import io
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage,
)

# ---- StyleHub pink theme (same family as the chatbot popup) ----
PAGE_BG = colors.HexColor("#F7D6E1")     # PDF background colour
BAND = colors.HexColor("#E37C91")        # header band
DEEP = colors.HexColor("#8F3456")        # headings / accents
TEXT = colors.HexColor("#492337")        # body text
CARD = colors.white

# Helvetica has no rupee sign, so the bill uses "Rs." (works on every PC).
def money(x):
    return f"Rs. {x:,.0f}"


def _thumb(image_path, size=16 * mm):
    """Small product picture for the bill (None if the file is missing)."""
    try:
        from PIL import Image
        p = Path(image_path)
        if not p.exists():
            return None
        img = Image.open(p).convert("RGB")
        img.thumbnail((220, 280))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=80)
        buf.seek(0)
        w, h = img.size
        scale = size / max(w, h)
        return RLImage(buf, width=w * scale, height=h * scale)
    except Exception:
        return None


def _draw_page(canvas, doc):
    w, h = A4
    canvas.saveState()
    canvas.setFillColor(PAGE_BG)               # full page background
    canvas.rect(0, 0, w, h, stroke=0, fill=1)
    canvas.setFillColor(BAND)                  # top band
    canvas.rect(0, h - 38 * mm, w, 38 * mm, stroke=0, fill=1)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 28)
    canvas.drawString(18 * mm, h - 22 * mm, "STYLEHUB")
    canvas.setFont("Helvetica", 10)
    canvas.drawString(18 * mm, h - 29 * mm, "Let's explore your style.")
    canvas.setFont("Helvetica-Bold", 16)
    canvas.drawRightString(w - 18 * mm, h - 22 * mm, "BILL / INVOICE")
    canvas.setFont("Helvetica", 9)
    canvas.drawRightString(w - 18 * mm, h - 29 * mm, f"Invoice No: {doc.invoice_no}")
    # footer
    canvas.setFillColor(DEEP)
    canvas.setFont("Helvetica-Oblique", 9)
    canvas.drawCentredString(w / 2, 14 * mm,
                             "Thank you for shopping with StyleHub!  Collection selected by Saniya Patel.")
    canvas.setFont("Helvetica", 8)
    canvas.drawCentredString(w / 2, 9 * mm, "This is a computer generated bill.")
    canvas.restoreState()


def generate_invoice_pdf(order, base_dir=None):
    """
    order = {
      "invoice_no": str, "date": str,
      "customer": {"name","phone","email","address","city","pincode"},
      "payment_method": str, "payment_status": str,
      "items": [{"product": {...}, "quantity": int}],
    }
    returns PDF bytes
    """
    base_dir = Path(base_dir or ".")
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=46 * mm, bottomMargin=22 * mm,
        title=f"StyleHub Bill {order['invoice_no']}", author="StyleHub",
    )
    doc.invoice_no = order["invoice_no"]

    body = ParagraphStyle("body", fontName="Helvetica", fontSize=9.5, leading=13, textColor=TEXT)
    bold = ParagraphStyle("bold", parent=body, fontName="Helvetica-Bold")
    head = ParagraphStyle("head", parent=body, fontName="Helvetica-Bold", fontSize=11, textColor=DEEP)
    cell = ParagraphStyle("cell", parent=body, fontSize=9, leading=11)
    cellb = ParagraphStyle("cellb", parent=cell, fontName="Helvetica-Bold")

    c = order["customer"]
    story = []

    # --- bill to / order info ---
    left = [
        Paragraph("BILLED TO", head),
        Paragraph(c["name"], bold),
        Paragraph(c["address"].replace("\n", "<br/>"), body),
        Paragraph(f'{c["city"]} - {c["pincode"]}', body),
        Paragraph(f'Phone: {c["phone"]}', body),
    ]
    if c.get("email"):
        left.append(Paragraph(f'Email: {c["email"]}', body))
    right = [
        Paragraph("ORDER DETAILS", head),
        Paragraph(f'Date: {order["date"]}', body),
        Paragraph(f'Payment: {order["payment_method"]}', body),
        Paragraph(f'Status: <b>{order["payment_status"]}</b>', body),
    ]
    info = Table([[left, right]], colWidths=[95 * mm, 69 * mm])
    info.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), CARD),
        ("BOX", (0, 0), (-1, -1), 0.6, BAND),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story += [info, Spacer(1, 7 * mm)]

    # --- items table ---
    rows = [[Paragraph(t, ParagraphStyle("th", parent=cellb, textColor=colors.white))
             for t in ("Item", "Product", "Qty", "MRP", "Disc.", "Amount")]]
    subtotal = discount_total = 0
    for it in order["items"]:
        p, q = it["product"], it["quantity"]
        mrp = p["price"] * q
        disc = round(mrp * (p.get("discount", 0) or 0) / 100)
        subtotal += mrp
        discount_total += disc
        img_path = Path(p.get("image", ""))
        if not img_path.is_absolute():
            img_path = base_dir / img_path
        thumb = _thumb(img_path) or Paragraph("-", cell)
        name = Paragraph(
            f'<b>{p["name"]}</b><br/><font size=8>Colour: {p.get("color","")} | '
            f'{p.get("material","")}</font>', cell)
        rows.append([
            thumb, name, Paragraph(str(q), cell),
            Paragraph(money(mrp), cell),
            Paragraph(f'{p.get("discount", 0)}%', cell),
            Paragraph(money(mrp - disc), cellb),
        ])

    t = Table(rows, colWidths=[20 * mm, 62 * mm, 12 * mm, 24 * mm, 14 * mm, 32 * mm], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), DEEP),
        ("BACKGROUND", (0, 1), (-1, -1), CARD),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [CARD, colors.HexColor("#FFF3F7")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOX", (0, 0), (-1, -1), 0.6, BAND),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#F0C4D2")),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story += [t, Spacer(1, 6 * mm)]

    # --- totals ---
    total = subtotal - discount_total
    tot_rows = [
        ["Subtotal (MRP)", money(subtotal)],
        ["Discount", "- " + money(discount_total)],
        ["Delivery", "FREE"],
        ["TOTAL", money(total)],
    ]
    tt = Table(tot_rows, colWidths=[40 * mm, 38 * mm], hAlign="RIGHT")
    tt.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"), ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("TEXTCOLOR", (0, 0), (-1, -1), TEXT),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("BACKGROUND", (0, 0), (-1, -2), CARD),
        ("BACKGROUND", (0, -1), (-1, -1), BAND),
        ("TEXTCOLOR", (0, -1), (-1, -1), colors.white),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("FONTSIZE", (0, -1), (-1, -1), 12),
        ("BOX", (0, 0), (-1, -1), 0.6, BAND),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(tt)

    doc.build(story, onFirstPage=_draw_page, onLaterPages=_draw_page)
    return buf.getvalue()


def order_totals(items):
    """(subtotal_mrp, discount, payable) for a list of {"product","quantity"}."""
    sub = disc = 0
    for it in items:
        p, q = it["product"], it["quantity"]
        mrp = p["price"] * q
        sub += mrp
        disc += round(mrp * (p.get("discount", 0) or 0) / 100)
    return sub, disc, sub - disc