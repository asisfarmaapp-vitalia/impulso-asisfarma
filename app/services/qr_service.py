"""QR code generation service (high-resolution PNG and printable corporate PDF)."""

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
import qrcode
from qrcode.constants import ERROR_CORRECT_M

from app.core.config import ASSETS_DIR, get_settings
from app.services.pdf_service import _register_fonts, COLOR_BLUE, COLOR_MUT


def generate_qr_png_bytes(url: str, box_size: int = 20) -> bytes:
    """Generate a high-contrast PNG QR code with proper quiet zone."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECT_M,
        box_size=box_size,
        border=4,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    buf = BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def generate_qr_printable_pdf(
    url: str,
    title: str = "Tú me impulsas",
    subtitle: str = "Escanea este código QR para reconocer a un compañero o compañera",
    show_impulso: bool = True,
) -> bytes:
    """Generate a corporate printable PDF poster containing the scannable QR code."""
    _register_fonts()
    qr_png = generate_qr_png_bytes(url, box_size=18)

    buf = BytesIO()
    page_w, page_h = letter
    c = canvas.Canvas(buf, pagesize=letter)
    c.setTitle(f"AsisFarma - {title}")

    c.setFillColor(colors.white)
    c.rect(0, 0, page_w, page_h, stroke=0, fill=1)

    asis_path = ASSETS_DIR / "logos" / "asisfarma.png"
    imp_path = ASSETS_DIR / "logos" / "impulso.png"
    y = page_h - 60

    if asis_path.exists():
        c.drawImage(ImageReader(str(asis_path)), (page_w - 270) / 2, y - 104, width=270, height=104, preserveAspectRatio=True, mask="auto")
        y -= 114
    if show_impulso and imp_path.exists():
        c.drawImage(ImageReader(str(imp_path)), (page_w - 185) / 2, y - 58, width=185, height=58, preserveAspectRatio=True, mask="auto")
        y -= 74

    c.setFillColor(COLOR_BLUE)
    c.setFont("Nunito-ExtraBold", 24)
    c.drawCentredString(page_w / 2, y, title)
    y -= 28

    c.setFillColor(COLOR_MUT)
    c.setFont("Nunito-Bold", 12)
    c.drawCentredString(page_w / 2, y, subtitle)
    y -= 36

    qr_size = 280
    c.drawImage(ImageReader(BytesIO(qr_png)), (page_w - qr_size) / 2, y - qr_size, width=qr_size, height=qr_size)
    y -= qr_size + 28

    c.setFillColor(COLOR_BLUE)
    c.setFont("Nunito-Bold", 11)
    c.drawCentredString(page_w / 2, y, url)
    y -= 26

    c.setFillColor(COLOR_MUT)
    c.setFont("Nunito", 10)
    c.drawCentredString(page_w / 2, y, "Una dosis de vida para seguir alcanzando metas, juntos.")

    c.showPage()
    c.save()
    return buf.getvalue()
