"""High-quality on-demand PDF recognition card generation using ReportLab."""

from html import escape
from io import BytesIO
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

from app.core.config import ASSETS_DIR


_FONTS_REGISTERED = False

COLOR_BLUE = colors.HexColor("#00549F")
COLOR_NAVY = colors.HexColor("#0B3560")
COLOR_CYAN = colors.HexColor("#00AFD9")
COLOR_GOLD = colors.HexColor("#D4A237")
COLOR_ICE = colors.HexColor("#E8F6FC")
COLOR_INK = colors.HexColor("#16324F")
COLOR_MUT = colors.HexColor("#4A5F75")
COLOR_LINE = colors.HexColor("#CFE3EE")
COLOR_SOFT = colors.HexColor("#F1FAFD")


def _register_fonts() -> None:
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return
    fonts_dir = ASSETS_DIR / "fonts"
    font_files = {
        "Nunito": fonts_dir / "Nunito-Regular.ttf",
        "Nunito-SemiBold": fonts_dir / "Nunito-SemiBold.ttf",
        "Nunito-SemiBoldItalic": fonts_dir / "Nunito-SemiBoldItalic.ttf",
        "Nunito-Bold": fonts_dir / "Nunito-Bold.ttf",
        "Nunito-ExtraBold": fonts_dir / "Nunito-ExtraBold.ttf",
    }
    for name, path in font_files.items():
        if path.exists():
            pdfmetrics.registerFont(TTFont(name, str(path)))
    _FONTS_REGISTERED = True


def _format_multiline_html(text: str) -> str:
    escaped = escape(text.strip())
    return escaped.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br/>")


def _draw_image_proportional(
    c: canvas.Canvas,
    img_path: Path,
    center_x: float,
    top_y: float,
    max_w: float,
    max_h: float,
) -> float:
    """Draw image preserving aspect ratio; return actual drawn height."""
    with PILImage.open(img_path) as im:
        iw, ih = im.size
    if iw <= 0 or ih <= 0:
        return 0.0
    scale = min(max_w / iw, max_h / ih)
    draw_w = iw * scale
    draw_h = ih * scale
    x = center_x - draw_w / 2.0
    y = top_y - draw_h
    c.drawImage(ImageReader(str(img_path)), x, y, width=draw_w, height=draw_h, mask="auto")
    return draw_h


def generate_recognition_card_pdf(
    codigo: str,
    nominado_nombre: str,
    nominado_area: str,
    nominado_ciudad: str,
    postulante_nombre: str,
    postulante_area: str,
    postulante_ciudad: str,
    historia: str,
    gracias_opcional: str | None = None,
    imagen_path: Path | None = None,
    fecha_texto: str = "",
) -> bytes:
    """Generate a single-page PDF recognition card faithful to the original IMPULSO card."""
    _register_fonts()
    has_nunito = "Nunito" in pdfmetrics.getRegisteredFontNames()
    f_reg = "Nunito" if has_nunito else "Helvetica"
    f_semi = "Nunito-SemiBold" if has_nunito else "Helvetica"
    f_italic = "Nunito-SemiBoldItalic" if has_nunito else "Helvetica-Oblique"
    f_bold = "Nunito-Bold" if has_nunito else "Helvetica-Bold"
    f_extra = "Nunito-ExtraBold" if has_nunito else "Helvetica-Bold"

    page_w = 540.0
    margin_x = 36.0
    card_x = margin_x
    card_w = page_w - 2 * margin_x
    has_image = bool(imagen_path and imagen_path.exists())
    img_col_w = 165.0 if has_image else 0.0
    col_gap = 18.0 if has_image else 0.0
    text_box_w = (card_w - 52.0 - img_col_w - col_gap) if has_image else (card_w - 64.0)
    quote_inner_w = text_box_w - 24.0

    # Prepare story paragraph & optional thanks paragraph separately
    story_html = _format_multiline_html(historia)
    story_style = ParagraphStyle(
        name="Story",
        fontName=f_italic,
        fontSize=11.0,
        leading=15.8,
        textColor=COLOR_INK,
        alignment=TA_LEFT,
    )
    story_para = Paragraph(story_html, story_style)
    _, story_h = story_para.wrap(quote_inner_w, 2000)
    quote_box_h = story_h + 22.0

    thanks_para = None
    thanks_box_h = 0.0
    if gracias_opcional and gracias_opcional.strip():
        thanks_html = f"<b>Gracias a ti, este año pude…</b><br/>{_format_multiline_html(gracias_opcional)}"
        thanks_style = ParagraphStyle(
            name="Thanks",
            fontName=f_reg,
            fontSize=10.2,
            leading=14.2,
            textColor=COLOR_INK,
            alignment=TA_LEFT,
        )
        thanks_para = Paragraph(thanks_html, thanks_style)
        _, thanks_h = thanks_para.wrap(quote_inner_w, 2000)
        thanks_box_h = thanks_h + 18.0

    text_col_h = quote_box_h + (10.0 + thanks_box_h if thanks_para else 0.0)

    # Measure image height if provided
    img_draw_h = 0.0
    if has_image:
        with PILImage.open(imagen_path) as im:
            iw, ih = im.size
        if iw > 0 and ih > 0:
            scale = min(img_col_w / iw, 210.0 / ih)
            img_draw_h = ih * scale

    body_h = max(text_col_h, img_draw_h)

    # Measure name font size
    full_name_upper = nominado_nombre.upper()
    name_font_size = 21.0
    while pdfmetrics.stringWidth(full_name_upper, f_extra, name_font_size) > (card_w - 64.0) and name_font_size > 12.0:
        name_font_size -= 1.0

    # Dynamic page height calculation so content never clips or overflows onto a 2nd page
    header_h = 148.0  # logos + top padding
    meta_top_h = 98.0  # badge + GRACIAS A TI + name + location pill
    footer_h = 112.0  # signature + blue/gold wave footer + code
    ill_h = 70.0
    page_h = max(660.0, header_h + meta_top_h + body_h + footer_h + ill_h + 36.0)

    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=(page_w, page_h))
    c.setTitle(f"IMPULSO - {codigo}")
    c.setAuthor("Asisfarma - IMPULSO")

    # White background
    c.setFillColor(colors.white)
    c.rect(0, 0, page_w, page_h, stroke=0, fill=1)

    # Bottom illustration if available
    ill_path = ASSETS_DIR / "images" / "ilustracion_inferior.jpg"
    if ill_path.exists():
        with PILImage.open(ill_path) as im:
            iw, ih = im.size
        if iw > 0:
            actual_ill_h = page_w * (ih / iw)
            c.drawImage(ImageReader(str(ill_path)), 0, 0, width=page_w, height=actual_ill_h, mask="auto")
            c.saveState()
            c.setFillColor(colors.Color(1, 1, 1, alpha=0.58))
            c.rect(0, actual_ill_h * 0.50, page_w, actual_ill_h * 0.50, stroke=0, fill=1)
            c.restoreState()

    # Card container occupies from top margin down to illustration
    card_top = page_h - 22.0
    card_bottom = ill_h + 18.0
    card_h = card_top - card_bottom
    asis_path = ASSETS_DIR / "logos" / "asisfarma.png"
    imp_path = ASSETS_DIR / "logos" / "impulso.png"

    c.saveState()
    c.setFillColor(colors.Color(1, 1, 1, alpha=0.97))
    c.setStrokeColor(COLOR_LINE)
    c.setLineWidth(1.5)
    c.roundRect(card_x, card_bottom, card_w, card_h, 16.0, stroke=1, fill=1)

    # Clip decorative waves inside rounded card
    clip = c.beginPath()
    clip.roundRect(card_x, card_bottom, card_w, card_h, 16.0)
    c.clipPath(clip, stroke=0, fill=0)

    # Top-left decorative corner wave
    p_tl = c.beginPath()
    p_tl.moveTo(card_x, card_top)
    p_tl.lineTo(card_x + 125.0, card_top)
    p_tl.curveTo(card_x + 85.0, card_top - 18.0, card_x + 40.0, card_top - 42.0, card_x, card_top - 72.0)
    p_tl.close()
    c.setFillColor(COLOR_BLUE)
    c.drawPath(p_tl, stroke=0, fill=1)

    c.setStrokeColor(COLOR_GOLD)
    c.setLineWidth(2.4)
    p_tl_gold = c.beginPath()
    p_tl_gold.moveTo(card_x + 125.0, card_top)
    p_tl_gold.curveTo(card_x + 85.0, card_top - 18.0, card_x + 40.0, card_top - 42.0, card_x, card_top - 72.0)
    c.drawPath(p_tl_gold, stroke=1, fill=0)

    # Top-right decorative corner wave
    rx = card_x + card_w
    p_tr = c.beginPath()
    p_tr.moveTo(rx, card_top)
    p_tr.lineTo(rx - 125.0, card_top)
    p_tr.curveTo(rx - 85.0, card_top - 18.0, rx - 40.0, card_top - 42.0, rx, card_top - 72.0)
    p_tr.close()
    c.setFillColor(COLOR_BLUE)
    c.drawPath(p_tr, stroke=0, fill=1)

    c.setStrokeColor(COLOR_GOLD)
    c.setLineWidth(2.4)
    p_tr_gold = c.beginPath()
    p_tr_gold.moveTo(rx - 125.0, card_top)
    p_tr_gold.curveTo(rx - 85.0, card_top - 18.0, rx - 40.0, card_top - 42.0, rx, card_top - 72.0)
    c.drawPath(p_tr_gold, stroke=1, fill=0)

    # Bottom wave inside card
    wave_h = 44.0
    p_bot_cyan = c.beginPath()
    p_bot_cyan.moveTo(card_x, card_bottom)
    p_bot_cyan.lineTo(rx, card_bottom)
    p_bot_cyan.lineTo(rx, card_bottom + wave_h + 6.0)
    p_bot_cyan.curveTo(card_x + card_w * 0.65, card_bottom + wave_h - 10.0, card_x + card_w * 0.30, card_bottom + wave_h + 12.0, card_x, card_bottom + wave_h - 4.0)
    p_bot_cyan.close()
    c.setFillColor(COLOR_CYAN)
    c.drawPath(p_bot_cyan, stroke=0, fill=1)

    p_bot_blue = c.beginPath()
    p_bot_blue.moveTo(card_x, card_bottom)
    p_bot_blue.lineTo(rx, card_bottom)
    p_bot_blue.lineTo(rx, card_bottom + wave_h - 2.0)
    p_bot_blue.curveTo(card_x + card_w * 0.65, card_bottom + wave_h - 16.0, card_x + card_w * 0.30, card_bottom + wave_h + 6.0, card_x, card_bottom + wave_h - 10.0)
    p_bot_blue.close()
    c.setFillColor(COLOR_BLUE)
    c.drawPath(p_bot_blue, stroke=0, fill=1)

    c.setStrokeColor(COLOR_GOLD)
    c.setLineWidth(2.4)
    p_bot_gold = c.beginPath()
    p_bot_gold.moveTo(card_x, card_bottom + wave_h - 4.0)
    p_bot_gold.curveTo(card_x + card_w * 0.30, card_bottom + wave_h + 12.0, card_x + card_w * 0.65, card_bottom + wave_h - 10.0, rx, card_bottom + wave_h + 6.0)
    c.drawPath(p_bot_gold, stroke=1, fill=0)
    c.restoreState()

    # Logos inside top of card (Asisfarma larger, IMPULSO below)
    inner_y = card_top - 16.0
    if asis_path.exists():
        drawn = _draw_image_proportional(c, asis_path, page_w / 2.0, inner_y, 180.0, 70.0)
        inner_y -= drawn + 4.0
    if imp_path.exists():
        drawn = _draw_image_proportional(c, imp_path, page_w / 2.0, inner_y, 130.0, 42.0)
        inner_y -= drawn + 10.0

    # Special recognition pill badge
    badge_w = 210.0
    badge_h = 20.0
    c.saveState()
    c.setFillColor(COLOR_BLUE)
    c.roundRect((page_w - badge_w) / 2.0, inner_y - badge_h + 5.0, badge_w, badge_h, 10.0, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont(f_extra, 8.5)
    c.drawCentredString(page_w / 2.0, inner_y - 9.0, "★  RECONOCIMIENTO ESPECIAL  ★")
    c.restoreState()
    inner_y -= 30.0

    # "GRACIAS A TI"
    c.setFillColor(COLOR_MUT)
    c.setFont(f_bold, 9.0)
    c.drawCentredString(page_w / 2.0, inner_y, "—  G R A C I A S   A   T I  —")
    inner_y -= 24.0

    # Nominated name
    c.setFillColor(COLOR_NAVY)
    c.setFont(f_extra, name_font_size)
    c.drawCentredString(page_w / 2.0, inner_y, full_name_upper)
    inner_y -= 22.0

    # Nominated area · city pill
    loc_text = f"{nominado_area} · {nominado_ciudad}".upper()
    loc_w = min(card_w - 50.0, pdfmetrics.stringWidth(loc_text, f_bold, 8.5) + 28.0)
    c.saveState()
    c.setFillColor(COLOR_ICE)
    c.setStrokeColor(COLOR_LINE)
    c.setLineWidth(1.0)
    c.roundRect((page_w - loc_w) / 2.0, inner_y - 5.0, loc_w, 18.0, 9.0, stroke=1, fill=1)
    c.setFillColor(COLOR_BLUE)
    c.setFont(f_bold, 8.5)
    c.drawCentredString(page_w / 2.0, inner_y + 1.0, loc_text)
    c.restoreState()
    inner_y -= 22.0

    # Body: left image (if any) + right story & optional thanks boxes
    text_x = (card_x + 26.0 + img_col_w + col_gap) if has_image else (card_x + 32.0)
    if has_image:
        img_center_x = card_x + 26.0 + img_col_w / 2.0
        _draw_image_proportional(c, imagen_path, img_center_x, inner_y, img_col_w, 210.0)

    # Quote box
    c.saveState()
    c.setFillColor(colors.white)
    c.setStrokeColor(COLOR_LINE)
    c.setLineWidth(1.1)
    c.roundRect(text_x, inner_y - quote_box_h, text_box_w, quote_box_h, 12.0, stroke=1, fill=1)
    c.setFillColor(COLOR_CYAN)
    c.setFont(f_extra, 18.0)
    c.drawString(text_x + 8.0, inner_y - 16.0, "“")
    c.drawRightString(text_x + text_box_w - 8.0, inner_y - quote_box_h + 4.0, "”")
    c.restoreState()
    story_para.drawOn(c, text_x + 12.0, inner_y - 12.0 - story_h)

    if thanks_para is not None:
        thanks_top = inner_y - quote_box_h - 10.0
        c.saveState()
        c.setFillColor(COLOR_ICE)
        c.setStrokeColor(COLOR_LINE)
        c.setLineWidth(1.0)
        c.roundRect(text_x, thanks_top - thanks_box_h, text_box_w, thanks_box_h, 10.0, stroke=1, fill=1)
        c.restoreState()
        thanks_para.drawOn(c, text_x + 12.0, thanks_top - 9.0 - thanks_h)

    inner_y -= body_h + 18.0

    # Signature
    sig_y = max(card_bottom + 72.0, inner_y)
    c.setFillColor(COLOR_MUT)
    c.setFont(f_italic, 10.0)
    c.drawCentredString(page_w / 2.0, sig_y, "Con gratitud,")

    sender_upper = postulante_nombre.upper()
    c.setFillColor(COLOR_NAVY)
    c.setFont(f_extra, 11.5)
    c.drawCentredString(page_w / 2.0, sig_y - 16.0, sender_upper)
    sw = pdfmetrics.stringWidth(sender_upper, f_extra, 11.5)
    line_y = sig_y - 12.5
    c.saveState()
    c.setStrokeColor(COLOR_GOLD)
    c.setLineWidth(1.4)
    if (page_w / 2.0 - sw / 2.0 - 42.0) > card_x + 18.0:
        c.line(page_w / 2.0 - sw / 2.0 - 40.0, line_y, page_w / 2.0 - sw / 2.0 - 10.0, line_y)
        c.line(page_w / 2.0 + sw / 2.0 + 10.0, line_y, page_w / 2.0 + sw / 2.0 + 40.0, line_y)
    c.restoreState()

    # Slogan inside bottom blue wave
    c.setFillColor(colors.white)
    c.setFont(f_italic, 10.0)
    c.drawCentredString(page_w / 2.0, card_bottom + 14.0, "Una dosis de vida para seguir alcanzando metas, juntos.")

    # Reference code & date at bottom margin
    c.setFillColor(COLOR_MUT)
    c.setFont(f_semi, 8.5)
    footer_label = f"Código de reconocimiento: {codigo}"
    if fecha_texto:
        footer_label += f" · {fecha_texto}"
    c.drawCentredString(page_w / 2.0, 14.0, footer_label)

    c.showPage()
    c.save()
    return buf.getvalue()
