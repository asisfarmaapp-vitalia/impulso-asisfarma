"""Integration tests for predictive search, postulaciones, idempotency, concurrency, and historical preservation."""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from openpyxl import Workbook

from tests.conftest import admin_login_helper


def _seed_collaborators(client, rows, include_estado=False):
    csrf = admin_login_helper(client)
    wb = Workbook()
    ws = wb.active
    headers = ["Nombres completos", "Cargo Empleado", "Área", "Departamento", "Ciudad Donde Labora"]
    if include_estado:
        headers.append("Estado")
    ws.append(headers)
    for r in rows:
        ws.append(r)
    buf = BytesIO()
    wb.save(buf)
    val = client.post(
        "/api/v1/admin/colaboradores/importar/validar",
        files={"file": ("col.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers={"X-CSRF-Token": csrf},
    ).json()
    assert val["puede_confirmar"] is True
    client.post(
        "/api/v1/admin/colaboradores/importar/confirmar",
        json={"import_token": val["import_token"]},
        headers={"X-CSRF-Token": csrf},
    )


def test_predictive_search_accents_word_order_inactive_and_exclude(app_client):
    client, _ = app_client
    _seed_collaborators(
        client,
        [
            ["García López José Andrés", "ANALISTA", "Gestión Humana", "Talento Humano", "Bogotá", "ACTIVO"],
            ["Martínez Ruiz Laura Sofía", "COORDINADOR", "Operaciones", "Logística", "Medellín", "ACTIVO"],
            ["García Pérez Carlos Iván", "AUXILIAR", "Calidad", "Aseguramiento", "Cali", "INACTIVO"],
        ],
        include_estado=True,
    )

    r_short = client.get("/api/v1/colaboradores/buscar", params={"q": "jo"}).json()
    assert r_short["items"] == []

    r1 = client.get("/api/v1/colaboradores/buscar", params={"q": "jose garcia"}).json()
    assert len(r1["items"]) == 1
    assert r1["items"][0]["nombre_completo"] == "García López José Andrés"
    assert "codigo_empleado" not in r1["items"][0]

    r2 = client.get("/api/v1/colaboradores/buscar", params={"q": "garcia jose"}).json()
    assert len(r2["items"]) == 1
    assert r2["items"][0]["public_id"] == r1["items"][0]["public_id"]

    r_inact = client.get("/api/v1/colaboradores/buscar", params={"q": "carlos garcia"}).json()
    assert r_inact["items"] == []

    pid = r1["items"][0]["public_id"]
    r_excl = client.get("/api/v1/colaboradores/buscar", params={"q": "garcia", "exclude": pid}).json()
    assert r_excl["items"] == []


def test_postulacion_lifecycle_idempotency_and_historical_immutability(app_client):
    client, _ = app_client
    _seed_collaborators(client, [
        ["Torres Gómez Ana María", "ANALISTA", "Calidad", "Control de Calidad", "Bogotá"],
        ["Díaz Rojas Luis Felipe", "COORDINADOR", "Logística", "Distribución", "Cali"],
    ])

    ana = client.get("/api/v1/colaboradores/buscar", params={"q": "ana torres"}).json()["items"][0]
    luis = client.get("/api/v1/colaboradores/buscar", params={"q": "luis diaz"}).json()["items"][0]
    story = "Gracias por enseñarme con tanta paciencia cada proceso del área y apoyarme siempre en los momentos clave."

    r_self = client.post(
        "/api/v1/postulaciones",
        data={
            "postulante_public_id": ana["public_id"],
            "nominado_public_id": ana["public_id"],
            "historia": story,
            "real_confirmado": "true",
            "clave_idempotencia": "idem-self-001",
        },
    )
    assert r_self.status_code == 400

    r_short = client.post(
        "/api/v1/postulaciones",
        data={
            "postulante_public_id": ana["public_id"],
            "nominado_public_id": luis["public_id"],
            "historia": "Muy corta",
            "real_confirmado": "true",
            "clave_idempotencia": "idem-short-001",
        },
    )
    assert r_short.status_code == 400

    r_ok = client.post(
        "/api/v1/postulaciones",
        data={
            "postulante_public_id": ana["public_id"],
            "nominado_public_id": luis["public_id"],
            "historia": story,
            "real_confirmado": "true",
            "consentimiento_comunicacion": "true",
            "clave_idempotencia": "idem-valid-001",
        },
    )
    assert r_ok.status_code == 200
    d_ok = r_ok.json()
    assert d_ok["codigo"] == "IMP-000001"
    assert d_ok["nominado_area"] == "Logística"

    r_retry = client.post(
        "/api/v1/postulaciones",
        data={
            "postulante_public_id": ana["public_id"],
            "nominado_public_id": luis["public_id"],
            "historia": story,
            "real_confirmado": "true",
            "clave_idempotencia": "idem-valid-001",
        },
    )
    assert r_retry.status_code == 200
    assert r_retry.json()["codigo"] == "IMP-000001"

    r_repeat = client.post(
        "/api/v1/postulaciones",
        data={
            "postulante_public_id": ana["public_id"],
            "nominado_public_id": luis["public_id"],
            "historia": story + " Otra historia distinta y real.",
            "real_confirmado": "true",
            "clave_idempotencia": "idem-valid-002",
        },
    )
    assert r_repeat.status_code == 200
    assert r_repeat.json()["codigo"] == "IMP-000002"

    _seed_collaborators(client, [
        ["Díaz Rojas Luis Felipe", "GERENTE", "Innovación", "Proyectos", "Barranquilla"],
    ])
    admin_login_helper(client)
    detail = client.get("/api/v1/admin/postulaciones/1").json()
    assert detail["nominado_area"] == "Logística"
    assert detail["nominado_ciudad"] == "Cali"


def test_concurrent_postulaciones_generate_unique_codes(app_client):
    client, _ = app_client
    _seed_collaborators(client, [
        ["Vargas Elena", "EJECUTIVO", "Ventas", "Comercial", "Bogotá"],
        ["Castro Mateo", "ANALISTA", "TI", "Tecnología", "Medellín"],
    ])
    elena = client.get("/api/v1/colaboradores/buscar", params={"q": "elena vargas"}).json()["items"][0]
    mateo = client.get("/api/v1/colaboradores/buscar", params={"q": "mateo castro"}).json()["items"][0]
    story = "Excelente trabajo en equipo durante el lanzamiento del proyecto y gran disposición siempre."

    def submit_one(idx: int):
        return client.post(
            "/api/v1/postulaciones",
            data={
                "postulante_public_id": elena["public_id"],
                "nominado_public_id": mateo["public_id"],
                "historia": f"{story} ({idx})",
                "real_confirmado": "true",
                "clave_idempotencia": f"idem-conc-{idx:03d}",
            },
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(submit_one, range(6)))

    assert all(r.status_code == 200 for r in responses)
    codes = {r.json()["codigo"] for r in responses}
    assert len(codes) == 6


def test_faltantes_participar_filters_excel_and_clear_postulaciones(app_client):
    from io import BytesIO
    from openpyxl import load_workbook

    client, _ = app_client
    _seed_collaborators(
        client,
        [
            ["Mora Valentina", "ANALISTA", "Calidad", "Aseguramiento", "Bogotá", "ACTIVO"],
            ["Guzmán Andrés", "COORDINADOR", "Operaciones", "Logística", "Cali", "ACTIVO"],
            ["Pardo Juliana", "EJECUTIVO", "Calidad", "Control", "Medellín", "ACTIVO"],
            ["Inactivo Pedro", "AUXILIAR", "Calidad", "Control", "Bogotá", "INACTIVO"],
        ],
        include_estado=True,
    )
    csrf = admin_login_helper(client)

    val = client.get("/api/v1/colaboradores/buscar", params={"q": "valentina mora"}).json()["items"][0]
    andres = client.get("/api/v1/colaboradores/buscar", params={"q": "andres guzman"}).json()["items"][0]

    # Valentina sends 1 postulacion to Andres (so Andres was nominated, NOT sender)
    r = client.post(
        "/api/v1/postulaciones",
        data={
            "postulante_public_id": val["public_id"],
            "nominado_public_id": andres["public_id"],
            "historia": "Gracias Andrés por apoyar siempre las entregas de logística con tanta claridad y rapidez.",
            "real_confirmado": "true",
            "clave_idempotencia": "idem-faltantes-1",
        },
    )
    assert r.status_code == 200

    # Active = 3, Participated (sent >= 1) = 1 (Valentina), Missing = 2 (Andres, Juliana)
    f_all = client.get("/api/v1/admin/colaboradores/faltantes").json()
    assert f_all["total_activos"] == 3
    assert f_all["total_participaron"] == 1
    assert f_all["total_faltantes"] == 2
    assert {c["nombre_completo"] for c in f_all["items"]} == {"Guzmán Andrés", "Pardo Juliana"}
    assert {x["label"]: x["count"] for x in f_all["por_ciudad"]} == {"Cali": 1, "Medellín": 1}
    assert {x["label"]: x["count"] for x in f_all["por_departamento"]} == {"Logística": 1, "Control": 1}

    # Filter by area=Calidad -> only Juliana
    f_area = client.get("/api/v1/admin/colaboradores/faltantes", params={"area": "Calidad"}).json()
    assert f_area["total"] == 1
    assert f_area["items"][0]["nombre_completo"] == "Pardo Juliana"

    # Filter by departamento=Control -> only Juliana
    f_depto = client.get("/api/v1/admin/colaboradores/faltantes", params={"departamento": "Control"}).json()
    assert f_depto["total"] == 1
    assert f_depto["items"][0]["nombre_completo"] == "Pardo Juliana"

    # Filter by ciudad=Cali -> only Andres
    f_city = client.get("/api/v1/admin/colaboradores/faltantes", params={"ciudad": "Cali"}).json()
    assert f_city["total"] == 1
    assert f_city["items"][0]["nombre_completo"] == "Guzmán Andrés"

    # Download Excel filtered by area=Calidad
    xlsx_resp = client.get("/api/v1/admin/colaboradores/faltantes/excel", params={"area": "Calidad"})
    assert xlsx_resp.status_code == 200
    assert "IMPULSO_Faltantes_Por_Participar.xlsx" in xlsx_resp.headers["content-disposition"]
    wb = load_workbook(BytesIO(xlsx_resp.content))
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    assert len(rows) == 2  # header + Juliana
    assert rows[1][0] == "Pardo Juliana"
    wb.close()

    # Delete all postulaciones (requires CSRF)
    assert client.delete("/api/v1/admin/postulaciones").status_code == 403
    del_resp = client.delete("/api/v1/admin/postulaciones", headers={"X-CSRF-Token": csrf})
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] == 1
    assert client.get("/api/v1/admin/postulaciones").json()["total"] == 0

    # After clearing postulaciones, all 3 active collaborators are pending again
    f_after = client.get("/api/v1/admin/colaboradores/faltantes").json()
    assert f_after["total_participaron"] == 0
    assert f_after["total_faltantes"] == 3


def test_postulaciones_top3_ranking_ties_and_city_depto_filters(app_client):
    client, _ = app_client
    _seed_collaborators(
        client,
        [
            ["Sender Uno", "ANALISTA", "TI", "Tecnología", "Bogotá"],
            ["Winner Uno", "LIDER", "TI", "Tecnología", "Bogotá"],
            ["Winner Dos", "ANALISTA", "Calidad", "Control", "Cali"],
            ["Tie TresA", "AUXILIAR", "Calidad", "Control", "Cali"],
            ["Tie TresB", "EJECUTIVO", "Ventas", "Comercial", "Bogotá"],
        ],
    )
    s1 = client.get("/api/v1/colaboradores/buscar", params={"q": "sender uno"}).json()["items"][0]
    w1 = client.get("/api/v1/colaboradores/buscar", params={"q": "winner uno"}).json()["items"][0]
    w2 = client.get("/api/v1/colaboradores/buscar", params={"q": "winner dos"}).json()["items"][0]
    t3a = client.get("/api/v1/colaboradores/buscar", params={"q": "tie tresa"}).json()["items"][0]
    t3b = client.get("/api/v1/colaboradores/buscar", params={"q": "tie tresb"}).json()["items"][0]

    story = "Gracias por tu gran apoyo constante en el equipo y tu excelente actitud de servicio."
    # w1 gets 3, w2 gets 2, t3a gets 1, t3b gets 1 (tie at rank #3)
    nominations = [
        (s1, w1), (w2, w1), (t3a, w1),
        (s1, w2), (w1, w2),
        (s1, t3a),
        (s1, t3b),
    ]
    for idx, (post, nom) in enumerate(nominations):
        resp = client.post(
            "/api/v1/postulaciones",
            data={
                "postulante_public_id": post["public_id"],
                "nominado_public_id": nom["public_id"],
                "historia": f"{story} ({idx})",
                "real_confirmado": "true",
                "clave_idempotencia": f"idem-rank-{idx}",
            },
        )
        assert resp.status_code == 200

    res = client.get("/api/v1/admin/postulaciones").json()
    top = res["top_ranking"]
    assert len(top) == 4  # #1 w1(3), #2 w2(2), #3 t3a(1), #3 t3b(1)
    assert [(r["puesto"], r["nombre_completo"], r["total_postulaciones"]) for r in top] == [
        (1, "Winner Uno", 3),
        (2, "Winner Dos", 2),
        (3, "Tie TresA", 1),
        (3, "Tie TresB", 1),
    ]

    # Filter by nominado_ciudad=Cali
    res_cali = client.get("/api/v1/admin/postulaciones", params={"nominado_ciudad": "Cali"}).json()
    assert [(r["puesto"], r["nombre_completo"], r["total_postulaciones"]) for r in res_cali["top_ranking"]] == [
        (1, "Winner Dos", 2),
        (2, "Tie TresA", 1),
    ]

    # Filter by nominado_departamento=Control
    res_depto = client.get("/api/v1/admin/postulaciones", params={"nominado_departamento": "Control"}).json()
    assert [(r["puesto"], r["nombre_completo"], r["total_postulaciones"]) for r in res_depto["top_ranking"]] == [
        (1, "Winner Dos", 2),
        (2, "Tie TresA", 1),
    ]

    # Export all postulaciones + Resumen Podio to Excel (2 sheets, exact 6 columns)
    from io import BytesIO
    from openpyxl import load_workbook

    xlsx_resp = client.get("/api/v1/admin/postulaciones/excel")
    assert xlsx_resp.status_code == 200
    assert "IMPULSO_Postulaciones.xlsx" in xlsx_resp.headers["content-disposition"]
    wb = load_workbook(BytesIO(xlsx_resp.content))
    assert wb.sheetnames == ["Postulaciones", "Resumen Podio"]

    ws_det = wb["Postulaciones"]
    det_rows = list(ws_det.iter_rows(values_only=True))
    assert det_rows[0] == ("Postulante", "Nominado", "Área (Nom.)", "Ciudad (Nom.)", "Agradecimiento", "Gracias a ti")
    assert len(det_rows) == 8  # header + 7 postulaciones

    ws_pod = wb["Resumen Podio"]
    pod_rows = list(ws_pod.iter_rows(values_only=True))
    assert pod_rows[0] == ("Puesto", "Nombre completo", "Cargo", "Departamento", "Ciudad", "Total postulaciones")
    assert len(pod_rows) == 5  # header + 4 ranked (includes tie at 3°)
    assert pod_rows[1][0] == "1° Lugar"
    assert pod_rows[1][1] == "Winner Uno"
    assert pod_rows[1][5] == 3
    wb.close()

    # Bulk download all PDFs as ZIP
    import zipfile

    zip_resp = client.get("/api/v1/admin/postulaciones/pdf-masivo")
    assert zip_resp.status_code == 200
    assert zip_resp.headers["content-type"] == "application/zip"
    assert "IMPULSO_Tarjetas_PDF.zip" in zip_resp.headers["content-disposition"]
    with zipfile.ZipFile(BytesIO(zip_resp.content)) as zf:
        names = zf.namelist()
        assert len(names) == 7
        assert all(n.startswith("IMP-") and n.endswith(".pdf") for n in names)
        assert any(n.endswith("_WINNER_UNO.pdf") for n in names)
        assert zf.read(names[0]).startswith(b"%PDF-1.")
