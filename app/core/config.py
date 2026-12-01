"""Application configuration using Pydantic Settings and pathlib."""

from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent
APP_DIR = BASE_DIR / "app"
WEB_DIR = APP_DIR / "web"
ASSETS_DIR = WEB_DIR / "assets"


class Settings(BaseSettings):
    """Centralized application settings."""

    model_config = SettingsConfigDict(
        env_file=(BASE_DIR / ".env", BASE_DIR / ".env.local"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    APP_NAME: str = "IMPULSO"
    APP_ENV: str = "development"
    APP_VERSION: str = "1.0.0"
    APP_TIMEZONE: str = "America/Bogota"

    PUBLIC_BASE_URL: str = "http://localhost:8000"
    DATA_DIR: Path = Path("./data")

    SECRET_KEY: str = "dev-insecure-secret-key-change-in-production-32chars"
    ADMIN_INITIAL_USERNAME: str = ""
    ADMIN_INITIAL_PASSWORD: str = ""

    SESSION_TTL_MINUTES: int = Field(default=120, ge=5, le=1440)
    PDF_TOKEN_TTL_MINUTES: int = Field(default=15, ge=1, le=1440)

    MAX_UPLOAD_MB: int = Field(default=5, ge=1, le=20)
    IMAGE_TARGET_KB: int = Field(default=500, ge=100, le=2048)

    SEARCH_MIN_CHARACTERS: int = Field(default=3, ge=1, le=10)
    SEARCH_MAX_RESULTS: int = Field(default=10, ge=1, le=25)

    STORY_MIN_LENGTH: int = Field(default=80, ge=10, le=500)
    STORY_MAX_LENGTH: int = Field(default=1200, ge=100, le=5000)

    THANKS_MAX_LENGTH: int = Field(default=500, ge=50, le=2000)

    SQLITE_BUSY_TIMEOUT_MS: int = Field(default=5000, ge=1000, le=30000)

    DISK_WARNING_PERCENT: int = Field(default=80, ge=50, le=99)
    DISK_CRITICAL_PERCENT: int = Field(default=90, ge=60, le=99)

    GIPHY_API_KEY: str = ""
    KLIPY_API_KEY: str = ""

    LOG_LEVEL: str = "INFO"

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() == "production"

    @property
    def timezone(self) -> ZoneInfo:
        return ZoneInfo(self.APP_TIMEZONE)

    @property
    def resolved_data_dir(self) -> Path:
        p = self.DATA_DIR
        if not p.is_absolute():
            p = (BASE_DIR / p).resolve()
        return p

    @property
    def db_dir(self) -> Path:
        return self.resolved_data_dir / "database"

    @property
    def db_path(self) -> Path:
        return self.db_dir / "impulso.db"

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.db_path.as_posix()}"

    @property
    def uploads_dir(self) -> Path:
        return self.resolved_data_dir / "uploads" / "postulaciones"

    @property
    def gallery_dir(self) -> Path:
        return self.resolved_data_dir / "gallery"

    @property
    def templates_dir(self) -> Path:
        return self.resolved_data_dir / "templates" / "versiones"

    @property
    def temp_dir(self) -> Path:
        return self.resolved_data_dir / "temp"

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_MB * 1024 * 1024

    def validate_production_requirements(self) -> None:
        """Fail explicitly in production if critical configuration or persistent disk is missing."""
        if not self.is_production:
            return
        if not self.SECRET_KEY or len(self.SECRET_KEY) < 32 or "dev-insecure" in self.SECRET_KEY:
            raise RuntimeError(
                "FATAL: SECRET_KEY debe estar configurada con al menos 32 caracteres seguros en produccion."
            )
        if not self.PUBLIC_BASE_URL or "localhost" in self.PUBLIC_BASE_URL:
            raise RuntimeError(
                "FATAL: PUBLIC_BASE_URL debe apuntar al dominio real de produccion."
            )
        data_root = self.resolved_data_dir
        if not data_root.exists():
            raise RuntimeError(
                f"FATAL: El disco persistente DATA_DIR ({data_root}) no existe o no esta montado."
            )
        test_file = data_root / ".write_probe"
        try:
            test_file.write_text("ok", encoding="utf-8")
            test_file.unlink()
        except OSError as exc:
            raise RuntimeError(
                f"FATAL: No hay permisos de escritura en DATA_DIR ({data_root}): {exc}"
            ) from exc

    def ensure_directories(self) -> None:
        """Initialize required persistent directories safely."""
        for directory in (
            self.db_dir,
            self.uploads_dir,
            self.gallery_dir / "avatares",
            self.gallery_dir / "ilustraciones",
            self.gallery_dir / "gifs",
            self.templates_dir,
            self.temp_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
