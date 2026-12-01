"""Integration tests for image upload validation, Pillow optimization, gallery, and ReportLab PDF."""

from io import BytesIO
from PIL import Image

from tests.integration.test_busqueda_y_postulaciones import _seed_collaborators


def _make_png_bytes(w: int = 800, h: int = 600, color=(0, 84, 159)) -> bytes:
    im = Image.new("RGB", (w, h), color)
    buf = BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def test_image_validation_rejects_fake_extension_and_oversize(app_client):
    client, _ = app_client
    _seed_collaborators(client, [
        ["Mendoza Sofía", "ANALISTA", "Calidad", "Aseguramiento", "Bogotá"],
        ["Ríos Daniel", "COORDINADOR", "Operaciones", "Logística", "Cali"],
    ])
    sofia = client.get("/api/v1/colaboradores/buscar", params={"q": "sofia mendoza"}).json()["items"][0]
    daniel = client.get("/api/v1/colaboradores/buscar", params={"q": "daniel rios"}).json()["items"][0]
    story = "Muchas gracias por tu apoyo constante en cada auditoría y por compartir tu conocimiento con todos."

    # Fake JPG containing plain text
    r_fake = client.post(
        "/api/v1/postulaciones",
        data={
            "postulante_public_id": sofia["public_id"],
            "nominado_public_id": daniel["public_id"],
            "historia": story,
            "real_confirmado": "true",
            "clave_idempotencia": "idem-fake-img",
        },
        files={"foto": ("fake.jpg", b"not-an-image-at-all", "image/jpeg")},
    )
    assert r_fake.status_code == 400

    # Oversize > 5MB
    big_bytes = b"\xff\xd8\xff" + b"0" * (5 * 1024 * 1024 + 100)
    r_big = client.post(
        "/api/v1/postulaciones",
        data={
            "postulante_public_id": sofia["public_id"],
            "nominado_public_id": daniel["public_id"],
            "historia": story,
            "real_confirmado": "true",
            "clave_idempotencia": "idem-big-img",
        },
        files={"foto": ("big.jpg", big_bytes, "image/jpeg")},
    )
    assert r_big.status_code == 400


def test_pdf_generation_with_photo_gif_and_lengths(app_client):
    client, data_dir = app_client
    _seed_collaborators(client, [
        ["Herrera Camila", "EJECUTIVO", "Mercadeo", "Comercial", "Bogotá"],
        ["Salazar Andrés", "ANALISTA", "TI", "Tecnología", "Medellín"],
    ])
    camila = client.get("/api/v1/colaboradores/buscar", params={"q": "camila herrera"}).json()["items"][0]
    andres = client.get("/api/v1/colaboradores/buscar", params={"q": "andres salazar"}).json()["items"][0]

    # 1. With personal PNG photo (80 chars)
    png_bytes = _make_png_bytes(1200, 900)
    story_80 = "A" * 80 + " con tildes áéíóú ñ."
    r1 = client.post(
        "/api/v1/postulaciones",
        data={
            "postulante_public_id": camila["public_id"],
            "nominado_public_id": andres["public_id"],
            "historia": story_80,
            "real_confirmado": "true",
            "clave_idempotencia": "idem-pdf-photo",
        },
        files={"foto": ("recuerdo.png", png_bytes, "image/png")},
    )
    assert r1.status_code == 200
    token1 = r1.json()["pdf_token"]

    # Ensure uploaded photo is stored privately and NOT exposed under /assets
    uploaded_files = list((data_dir / "uploads" / "postulaciones").glob("*"))
    assert len(uploaded_files) == 1
    assert client.get(f"/assets/uploads/postulaciones/{uploaded_files[0].name}").status_code == 404

    pdf1 = client.get(f"/api/v1/postulaciones/pdf/{token1}")
    assert pdf1.status_code == 200
    assert pdf1.headers["content-type"] == "application/pdf"
    assert pdf1.content.startswith(b"%PDF-1.")
    assert "IMPULSO_IMP-000001.pdf" in pdf1.headers["content-disposition"]

    # 2. With gallery GIF + 1200-char story (must extract static frame and fit single page)
    gal = client.get("/api/v1/galeria", params={"tipo": "gif"}).json()
    assert len(gal["items"]) >= 1
    gif_pid = gal["items"][0]["public_id"]

    story_1200 = ("Gracias por tu compromiso diario y tu liderazgo cercano.\n" * 20)[:1200]
    r2 = client.post(
        "/api/v1/postulaciones",
        data={
            "postulante_public_id": camila["public_id"],
            "nominado_public_id": andres["public_id"],
            "historia": story_1200,
            "real_confirmado": "true",
            "clave_idempotencia": "idem-pdf-gif",
            "galeria_imagen_public_id": gif_pid,
        },
    )
    assert r2.status_code == 200
    pdf2 = client.get(f"/api/v1/postulaciones/pdf/{r2.json()['pdf_token']}")
    assert pdf2.status_code == 200
    assert pdf2.content.startswith(b"%PDF-1.")

    # Invalid PDF token rejected
    assert client.get("/api/v1/postulaciones/pdf/invalid-token").status_code == 404


def test_giphy_search_select_and_ssrf_guard(app_client, monkeypatch):
    import io

    client, _ = app_client
    from app.core.config import get_settings
    from app.services.giphy_service import GiphyGifItem

    settings = get_settings()
    monkeypatch.setattr(settings, "KLIPY_API_KEY", "")
    monkeypatch.setattr(settings, "GIPHY_API_KEY", "test-giphy-key")

    # Build a valid 2-frame animated GIF in memory
    f1 = Image.new("RGB", (40, 40), color=(0, 175, 217))
    f2 = Image.new("RGB", (40, 40), color=(0, 84, 159))
    gif_buf = io.BytesIO()
    f1.save(gif_buf, format="GIF", save_all=True, append_images=[f2], duration=100, loop=0)
    valid_gif_bytes = gif_buf.getvalue()

    monkeypatch.setattr(
        "app.modules.galeria.service.search_giphy_gifs",
        lambda api_key, query="", limit=12: [
            GiphyGifItem(
                id="gif123",
                title="Gracias Equipo",
                preview_url="https://media1.giphy.com/media/gif123/100w.gif",
                download_url="https://media1.giphy.com/media/gif123/200.gif",
            )
        ],
    )
    monkeypatch.setattr(
        "app.modules.galeria.service.download_giphy_gif",
        lambda url, max_bytes: valid_gif_bytes,
    )

    search_resp = client.get("/api/v1/galeria/giphy/buscar", params={"q": "gracias"})
    assert search_resp.status_code == 200
    sdata = search_resp.json()
    assert sdata["enabled"] is True
    assert len(sdata["items"]) == 1
    assert sdata["items"][0]["id"] == "gif123"

    sel_resp = client.post(
        "/api/v1/galeria/giphy/seleccionar",
        json={
            "giphy_id": "gif123",
            "title": "Gracias Equipo",
            "url": "https://media1.giphy.com/media/gif123/200.gif",
        },
    )
    assert sel_resp.status_code == 200
    sel_data = sel_resp.json()
    assert sel_data["tipo"] == "gif"
    assert sel_data["url"].startswith("/api/v1/galeria/media/")

    # SSRF guard: reject non-giphy domains directly
    from app.core.exceptions import AppError
    from app.services.giphy_service import download_giphy_gif
    import pytest

    with pytest.raises(AppError):
        download_giphy_gif("https://evil.example.com/test.gif", 1024 * 1024)


def test_klipy_search_and_select(app_client, monkeypatch):
    import io

    client, _ = app_client
    from app.core.config import get_settings
    from app.services.giphy_service import GiphyGifItem

    settings = get_settings()
    monkeypatch.setattr(settings, "KLIPY_API_KEY", "test-klipy-key")

    f1 = Image.new("RGB", (40, 40), color=(0, 175, 217))
    f2 = Image.new("RGB", (40, 40), color=(0, 84, 159))
    gif_buf = io.BytesIO()
    f1.save(gif_buf, format="GIF", save_all=True, append_images=[f2], duration=100, loop=0)
    valid_gif_bytes = gif_buf.getvalue()

    monkeypatch.setattr(
        "app.modules.galeria.service.search_klipy_gifs",
        lambda api_key, query="", limit=12: [
            GiphyGifItem(
                id="gracias-klipy-1",
                title="Gracias KLIPY",
                preview_url="https://static.klipy.com/ii/demo/sm.gif",
                download_url="https://static.klipy.com/ii/demo/md.gif",
            )
        ],
    )
    monkeypatch.setattr(
        "app.modules.galeria.service.download_klipy_gif",
        lambda url, max_bytes: valid_gif_bytes,
    )

    search_resp = client.get("/api/v1/galeria/giphy/buscar", params={"q": "gracias"})
    assert search_resp.status_code == 200
    sdata = search_resp.json()
    assert sdata["enabled"] is True
    assert sdata["provider"] == "KLIPY"
    assert sdata["items"][0]["id"] == "gracias-klipy-1"

    sel_resp = client.post(
        "/api/v1/galeria/giphy/seleccionar",
        json={
            "giphy_id": "gracias-klipy-1",
            "title": "Gracias KLIPY",
            "url": "https://static.klipy.com/ii/demo/md.gif",
        },
    )
    assert sel_resp.status_code == 200
    assert sel_resp.json()["tipo"] == "gif"
    assert sel_resp.json()["url"].startswith("/api/v1/galeria/media/")


def test_gallery_bulk_upload_avatars(app_client):
    from tests.conftest import admin_login_helper

    client, _ = app_client
    csrf = admin_login_helper(client)

    png1 = _make_png_bytes(128, 128)
    png2 = _make_png_bytes(256, 256)
    resp = client.post(
        "/api/v1/admin/galeria/masivo",
        data={
            "tipo": "avatar",
            "categoria": "Avatares",
            "origen": "Propia Asisfarma",
            "licencia": "Uso corporativo interno",
        },
        files=[
            ("files", ("avatar_feliz.png", png1, "image/png")),
            ("files", ("avatar-equipo.png", png2, "image/png")),
            ("files", ("archivo_invalido.png", b"not-an-image", "image/png")),
        ],
        headers={"X-CSRF-Token": csrf},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["uploaded"] == 2
    assert len(data["failed"]) == 1
    assert {it["nombre"] for it in data["items"]} == {"avatar feliz", "avatar equipo"}

    pub_avatars = client.get("/api/v1/galeria", params={"tipo": "avatar"}).json()["items"]
    names = {it["nombre"] for it in pub_avatars}
    assert "avatar feliz" in names
    assert "avatar equipo" in names
