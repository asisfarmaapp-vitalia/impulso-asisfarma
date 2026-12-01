"""Integration tests for admin security (Argon2id, CSRF, sessions), QR, backup, and persistence."""

import hashlib
import json
from pathlib import Path
import sqlite3
import zipfile

from tests.conftest import admin_login_helper


def test_admin_auth_csrf_and_password_change(app_client):
    client, _ = app_client

    # Unauthorized without cookie
    assert client.get("/api/v1/admin/dashboard").status_code == 401

    # Wrong password rejected
    bad = client.post("/api/v1/admin/login", json={"usuario": "admin_test", "password": "WrongPassword!"})
    assert bad.status_code == 401

    csrf = admin_login_helper(client)
    assert client.get("/api/v1/admin/dashboard").status_code == 200

    # CSRF required on POST/PUT/PATCH
    no_csrf = client.post("/api/v1/admin/backup")
    assert no_csrf.status_code == 403

    # Logout revokes session
    out = client.post("/api/v1/admin/logout", headers={"X-CSRF-Token": csrf})
    assert out.status_code == 200
    assert client.get("/api/v1/admin/dashboard").status_code == 401


def test_qr_generation_and_backup_restore_integrity(app_client, tmp_path: Path):
    client, _ = app_client
    csrf = admin_login_helper(client)

    qr_info = client.get("/api/v1/admin/qr").json()
    assert qr_info["url"] == "https://impulso-test.example.com"
    assert qr_info["png_data_url"].startswith("data:image/png;base64,")

    qr_png = client.get("/api/v1/admin/qr/png")
    assert qr_png.status_code == 200
    assert qr_png.content.startswith(b"\x89PNG")

    qr_pdf = client.get("/api/v1/admin/qr/pdf")
    assert qr_pdf.status_code == 200
    assert qr_pdf.content.startswith(b"%PDF-1.")

    # Generate backup ZIP and verify manifest + isolated restore
    bk_resp = client.post("/api/v1/admin/backup", headers={"X-CSRF-Token": csrf})
    assert bk_resp.status_code == 200
    assert bk_resp.headers["content-type"] == "application/zip"

    bk_file = tmp_path / "backup_test.zip"
    bk_file.write_bytes(bk_resp.content)

    restore_dir = tmp_path / "restore_isolated"
    with zipfile.ZipFile(bk_file, "r") as zf:
        names = zf.namelist()
        assert "database/impulso.db" in names
        assert "manifest.json" in names
        zf.extractall(restore_dir)

    manifest = json.loads((restore_dir / "manifest.json").read_text(encoding="utf-8"))
    for entry in manifest["files"]:
        restored_path = restore_dir / entry["path"]
        assert restored_path.exists()
        actual_hash = hashlib.sha256(restored_path.read_bytes()).hexdigest()
        assert actual_hash == entry["sha256"]

    # Verify restored SQLite DB passes integrity check
    conn = sqlite3.connect(str(restore_dir / "database" / "impulso.db"))
    try:
        res = conn.execute("PRAGMA integrity_check;").fetchone()
        assert res[0] == "ok"
    finally:
        conn.close()


def test_health_and_path_traversal_protection(app_client):
    client, _ = app_client
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json() == {"status": "ok"}

    # Path traversal attempt on gallery media
    r = client.get("/api/v1/galeria/media/..%2F..%2F.env")
    assert r.status_code == 404
