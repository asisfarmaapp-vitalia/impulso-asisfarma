# Arquitectura de Software – IMPULSO Asisfarma V1.0

## Visión General

La aplicación implementa una **arquitectura monolítica modular**, servida por un único proceso Web (FastAPI + Uvicorn, 1 worker) sin microservicios, Docker ni servicios externos.

## Capas y Separación de Responsabilidades

1. **Presentación (`app/web/`):**
   - Frontend público (`public/index.html`, `assets/css/public.css`, `assets/js/public.js`): HTML5 + CSS3 + JS nativo.
   - Frontend administrativo (`admin/login.html`, `admin/index.html`, `assets/css/admin.css`, `assets/js/admin.js`).
   - Recursos estáticos locales: logotipos extraídos (`asisfarma.png`, `impulso.png`), ilustración inferior, fuente `Nunito` local y galería inicial.
2. **API REST (`app/modules/*/router.py`):**
   - Prefijo `/api/v1`. Validación de entradas con Pydantic y `Form`/`UploadFile`.
   - Operaciones intensivas (Pillow, ReportLab, OpenPyXL, QR, ZIP backup) ejecutadas en `run_in_threadpool` para no bloquear el event loop.
3. **Servicios de Aplicación (`app/modules/*/service.py`):**
   - Reglas de negocio, idempotencia, transacciones atómicas, compensación de archivos en caso de error y auditoría técnica.
4. **Repositorios (`app/modules/*/repository.py`):**
   - Consultas SQLAlchemy parametrizadas y paginadas.
5. **Persistencia (`app/core/database.py`, `app/modules/*/models.py`, `migrations/`):**
   - SQLite 3 en modo `WAL` con `foreign_keys=ON` y `busy_timeout=5000`.
   - Migraciones idempotentes mediante Alembic ejecutadas al arranque (`scripts/start.py`).
6. **Servicios de Infraestructura (`app/services/`):**
   - `pdf_service.py` (ReportLab), `image_service.py` (Pillow), `excel_service.py` (OpenPyXL), `qr_service.py` (qrcode), `backup_service.py` (`sqlite3.backup` + ZIP).
