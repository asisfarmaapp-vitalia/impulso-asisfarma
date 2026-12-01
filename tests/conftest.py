"""Shared Pytest fixtures for isolated SQLite and persistent disk tests."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import get_engine
from app.core.security import rate_limiter


@pytest.fixture()
def app_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    data_dir = tmp_path / "data"
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-with-more-than-32-characters-123456")
    monkeypatch.setenv("ADMIN_INITIAL_USERNAME", "admin_test")
    monkeypatch.setenv("ADMIN_INITIAL_PASSWORD", "AdminTest123!")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://impulso-test.example.com")

    get_settings.cache_clear()
    rate_limiter.reset()

    from scripts.start import run_startup_sequence
    from app.main import create_app

    run_startup_sequence()
    app = create_app()

    with TestClient(app) as client:
        yield client, data_dir

    engine = get_engine()
    engine.dispose()
    get_settings.cache_clear()


def admin_login_helper(client: TestClient) -> str:
    resp = client.post(
        "/api/v1/admin/login",
        json={"usuario": "admin_test", "password": "AdminTest123!"},
    )
    assert resp.status_code == 200
    return resp.json()["csrf_token"]
