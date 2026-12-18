"""Integration tests for Identidad AsisFarma module."""

from io import BytesIO
from openpyxl import Workbook, load_workbook

from tests.conftest import admin_login_helper


def _seed_collaborators(client, rows):
    csrf = admin_login_helper(client)
    wb = Workbook()
    ws = wb.active
    ws.append(["Nombres completos", "Cargo Empleado", "Área", "Departamento", "Ciudad Donde Labora"])
    for r in rows:
        ws.append(r)
    buf = BytesIO()
    wb.save(buf)
    wb.close()
    val = client.post(
        "/api/v1/admin/colaboradores/importar/validar",
        files={"file": ("maestro.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers={"X-CSRF-Token": csrf},
    ).json()
    client.post(
        "/api/v1/admin/colaboradores/importar/confirmar",
        json={"import_token": val["import_token"]},
        headers={"X-CSRF-Token": csrf},
    )
    return csrf


def test_identidad_landing_single_participation_admin_excel_and_qr(app_client):
    client, _ = app_client
    csrf = _seed_collaborators(
        client,
        [
            ["Suárez Valentina", "ANALISTA", "Calidad", "Aseguramiento", "Bogotá"],
            ["Gómez Sebastián", "COORDINADOR", "Operaciones", "Logística", "Cali"],
        ],
    )

    # Root URL redirects to /identidad-asisfarma; /impulso remains available
    root_resp = client.get("/", follow_redirects=False)
    assert root_resp.status_code == 302
    assert root_resp.headers["location"] == "/identidad-asisfarma"
    assert client.get("/impulso").status_code == 200

    # Landing page route serves HTML with flyer image link
    page = client.get("/identidad-asisfarma")
    assert page.status_code == 200
    assert "identidad.js" in page.text

    val = client.get("/api/v1/colaboradores/buscar", params={"q": "valentina suarez"}).json()["items"][0]
    seb = client.get("/api/v1/colaboradores/buscar", params={"q": "sebastian gomez"}).json()["items"][0]

    # Check initial participation status
    chk1 = client.get(f"/api/v1/identidad/estado/{val['public_id']}")
    assert chk1.status_code == 200
    assert chk1.json()["ya_participo"] is False

    # Long phrase (>30) rejected
    long_resp = client.post(
        "/api/v1/identidad",
        json={
            "colaborador_public_id": val["public_id"],
            "frase": "Frase demasiado larga supera treinta",
            "inspiracion": "Porque representa nuestra unidad diaria en AsisFarma.",
            "clave_idempotencia": "idem-idn-long",
        },
    )
    assert long_resp.status_code == 422

    # Valid submission (<=10 chars)
    ok_resp = client.post(
        "/api/v1/identidad",
        json={
            "colaborador_public_id": val["public_id"],
            "frase": "Dosis vida",
            "inspiracion": "Refleja el compromiso y la cercanía de todo nuestro equipo.",
            "clave_idempotencia": "idem-idn-001",
        },
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["codigo"] == "IDN-000001"

    # Idempotency returns same code without error
    idem_resp = client.post(
        "/api/v1/identidad",
        json={
            "colaborador_public_id": val["public_id"],
            "frase": "Dosis vida",
            "inspiracion": "Refleja el compromiso y la cercanía de todo nuestro equipo.",
            "clave_idempotencia": "idem-idn-001",
        },
    )
    assert idem_resp.status_code == 200
    assert idem_resp.json()["codigo"] == "IDN-000001"

    # Second participation by same collaborator rejected
    chk2 = client.get(f"/api/v1/identidad/estado/{val['public_id']}").json()
    assert chk2["ya_participo"] is True

    dup_resp = client.post(
        "/api/v1/identidad",
        json={
            "colaborador_public_id": val["public_id"],
            "frase": "Otra frase",
            "inspiracion": "Segundo intento que debe ser rechazado.",
            "clave_idempotencia": "idem-idn-002",
        },
    )
    assert dup_resp.status_code == 400

    # Second collaborator submits
    ok2 = client.post(
        "/api/v1/identidad",
        json={
            "colaborador_public_id": seb["public_id"],
            "frase": "Unidos hoy",
            "inspiracion": "Porque cada entrega lleva bienestar y esperanza a las familias.",
            "clave_idempotencia": "idem-idn-003",
        },
    )
    assert ok2.status_code == 200
    assert ok2.json()["codigo"] == "IDN-000002"

    # Admin list & filters
    adm_all = client.get("/api/v1/admin/identidad").json()
    assert adm_all["total"] == 2
    adm_cali = client.get("/api/v1/admin/identidad", params={"ciudad": "Cali"}).json()
    assert adm_cali["total"] == 1
    assert adm_cali["items"][0]["colaborador_nombre"] == "Gómez Sebastián"

    # Admin Excel export
    xlsx_resp = client.get("/api/v1/admin/identidad/excel")
    assert xlsx_resp.status_code == 200
    assert "IMPULSO_Identidad_Asisfarma.xlsx" in xlsx_resp.headers["content-disposition"]
    wb = load_workbook(BytesIO(xlsx_resp.content))
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    assert len(rows) == 3  # header + 2 phrases
    assert rows[0] == ("Código", "Fecha", "Colaborador", "Cargo", "Área", "Departamento", "Ciudad", "Consigna", "Inspiración")
    wb.close()

    # Admin QR points to /identidad-asisfarma
    qr_info = client.get("/api/v1/admin/identidad/qr").json()
    assert qr_info["url"] == "https://impulso-test.example.com/identidad-asisfarma"
    assert client.get("/api/v1/admin/identidad/qr/png").headers["content-type"] == "image/png"
    assert client.get("/api/v1/admin/identidad/qr/pdf").content.startswith(b"%PDF-1.")

    # Clear all (requires CSRF)
    assert client.delete("/api/v1/admin/identidad").status_code == 403
    del_resp = client.delete("/api/v1/admin/identidad", headers={"X-CSRF-Token": csrf})
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] == 2
    assert client.get("/api/v1/admin/identidad").json()["total"] == 0
