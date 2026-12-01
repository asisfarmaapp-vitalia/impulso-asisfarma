"""Tests for collaborator Excel template, two-phase import, updates, and historical preservation."""

from io import BytesIO
from openpyxl import Workbook, load_workbook

from tests.conftest import admin_login_helper


def _make_xlsx(rows: list[list], headers: list[str] | None = None) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Colaboradores"
    ws.append(headers or ["Nombres completos", "Cargo Empleado", "Área", "Departamento", "Ciudad Donde Labora"])
    for r in rows:
        ws.append(r)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_template_download(app_client):
    client, _ = app_client
    admin_login_helper(client)
    resp = client.get("/api/v1/admin/colaboradores/plantilla")
    assert resp.status_code == 200
    assert "spreadsheetml" in resp.headers["content-type"]
    wb = load_workbook(BytesIO(resp.content))
    ws = wb["Colaboradores"]
    headers = [ws.cell(row=1, column=i).value for i in range(1, 6)]
    assert headers == ["Nombres completos", "Cargo Empleado", "Área", "Departamento", "Ciudad Donde Labora"]


def test_import_five_columns_and_updates(app_client):
    client, _ = app_client
    csrf = admin_login_helper(client)

    xlsx_bytes = _make_xlsx([
        ["GARCIA LOPEZ JOSE ANDRES", "ANALISTA DE CALIDAD", "CALIDAD AMBIENTAL", "GESTION ADMINISTRATIVA Y TECNOLOGICA", "BOGOTA, D.C."],
        ["PEREZ RUIZ MARIA FERNANDA", "COORDINADOR DE PRODUCCION", "CENTRAL DE MEZCLAS MEDELLIN", "PRODUCCION DE DOSIS UNITARIA", "MEDELLIN"],
    ])
    val_resp = client.post(
        "/api/v1/admin/colaboradores/importar/validar",
        files={"file": ("maestro.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers={"X-CSRF-Token": csrf},
    )
    assert val_resp.status_code == 200
    val_data = val_resp.json()
    assert val_data["puede_confirmar"] is True
    assert val_data["registros_nuevos"] == 2

    list_before = client.get("/api/v1/admin/colaboradores").json()
    assert list_before["total"] == 0

    conf_resp = client.post(
        "/api/v1/admin/colaboradores/importar/confirmar",
        json={"import_token": val_data["import_token"]},
        headers={"X-CSRF-Token": csrf},
    )
    assert conf_resp.status_code == 200
    assert conf_resp.json()["registros_nuevos"] == 2

    list_after = client.get("/api/v1/admin/colaboradores").json()
    assert list_after["total"] == 2

    xlsx2 = _make_xlsx([
        ["GARCIA LOPEZ JOSE ANDRES", "JEFE DE CALIDAD", "COMPRAS", "GESTION LOGISTICA Y COMPRAS", "Cali"],
    ])
    val2 = client.post(
        "/api/v1/admin/colaboradores/importar/validar",
        files={"file": ("maestro2.xlsx", xlsx2, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers={"X-CSRF-Token": csrf},
    ).json()
    assert val2["registros_actualizados"] == 1
    client.post(
        "/api/v1/admin/colaboradores/importar/confirmar",
        json={"import_token": val2["import_token"]},
        headers={"X-CSRF-Token": csrf},
    )

    list2 = client.get("/api/v1/admin/colaboradores").json()
    assert list2["total"] == 2
    by_name = {c["nombre_completo"]: c for c in list2["items"]}
    assert by_name["GARCIA LOPEZ JOSE ANDRES"]["cargo"] == "JEFE DE CALIDAD"
    assert by_name["GARCIA LOPEZ JOSE ANDRES"]["area"] == "COMPRAS"
    assert by_name["GARCIA LOPEZ JOSE ANDRES"]["departamento"] == "GESTION LOGISTICA Y COMPRAS"
    assert by_name["PEREZ RUIZ MARIA FERNANDA"]["activo"] is True


def test_import_rejects_bad_headers_duplicates_and_empty_fields(app_client):
    client, _ = app_client
    csrf = admin_login_helper(client)

    bad_hdr = _make_xlsx([["A", "B", "C", "D", "E"]], headers=["Nombre", "Cargo", "Area", "Depto", "Ciudad"])
    r1 = client.post(
        "/api/v1/admin/colaboradores/importar/validar",
        files={"file": ("bad.xlsx", bad_hdr, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers={"X-CSRF-Token": csrf},
    )
    assert r1.status_code == 400

    dup_and_empty = _make_xlsx([
        ["GOMEZ ANA", "ANALISTA", "CALIDAD", "GESTION", "BOGOTA, D.C."],
        ["GOMEZ ANA", "ANALISTA", "CALIDAD", "GESTION", "BOGOTA, D.C."],
        ["", "ANALISTA", "CALIDAD", "GESTION", "BOGOTA, D.C."],
    ])
    r2 = client.post(
        "/api/v1/admin/colaboradores/importar/validar",
        files={"file": ("dup.xlsx", dup_and_empty, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers={"X-CSRF-Token": csrf},
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["puede_confirmar"] is False
    assert d2["registros_duplicados"] == 1
    assert d2["registros_invalidos"] == 1


def test_clear_master_deletes_unreferenced_and_allows_reimport(app_client):
    client, _ = app_client
    csrf = admin_login_helper(client)

    xlsx = _make_xlsx([
        ["RUIZ CAMILO", "ANALISTA", "TI", "TECNOLOGIA", "BOGOTA, D.C."],
        ["LOPEZ VALERIA", "COORDINADOR", "CALIDAD", "ASEGURAMIENTO", "CALI"],
    ])
    val = client.post(
        "/api/v1/admin/colaboradores/importar/validar",
        files={"file": ("maestro1.xlsx", xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers={"X-CSRF-Token": csrf},
    ).json()
    client.post(
        "/api/v1/admin/colaboradores/importar/confirmar",
        json={"import_token": val["import_token"]},
        headers={"X-CSRF-Token": csrf},
    )
    assert client.get("/api/v1/admin/colaboradores").json()["total"] == 2

    # Clear master
    del_resp = client.delete("/api/v1/admin/colaboradores/maestro", headers={"X-CSRF-Token": csrf})
    assert del_resp.status_code == 200
    del_data = del_resp.json()
    assert del_data["deleted"] == 2
    assert del_data["deactivated"] == 0
    assert client.get("/api/v1/admin/colaboradores").json()["total"] == 0

    # Re-import new file
    xlsx2 = _make_xlsx([
        ["TORRES ANDREA", "JEFE", "TALENTO HUMANO", "GESTION HUMANA", "MEDELLIN"],
    ])
    val2 = client.post(
        "/api/v1/admin/colaboradores/importar/validar",
        files={"file": ("maestro2.xlsx", xlsx2, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers={"X-CSRF-Token": csrf},
    ).json()
    assert val2["registros_nuevos"] == 1
    client.post(
        "/api/v1/admin/colaboradores/importar/confirmar",
        json={"import_token": val2["import_token"]},
        headers={"X-CSRF-Token": csrf},
    )
    assert client.get("/api/v1/admin/colaboradores").json()["total"] == 1
