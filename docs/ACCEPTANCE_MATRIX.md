# Matriz de Cumplimiento de Criterios de Aceptación – IMPULSO Asisfarma V1.0

| Criterio | Estado | Evidencia / Ubicación |
| :--- | :--- | :--- |
| Diseño público fiel al HTML original | Cumplido | `app/web/public/index.html`, `app/web/assets/css/public.css`, logos e ilustración extraídos |
| Backend real con FastAPI y SQLite (WAL) | Cumplido | `app/main.py`, `app/core/database.py`, `migrations/versions/0001_initial_schema.py` |
| Importación Excel de maestro de colaboradores | Cumplido | `app/services/excel_service.py`, `app/modules/colaboradores/service.py` |
| Buscador predictivo desde SQLite (sin tildes, orden libre) | Cumplido | `GET /api/v1/colaboradores/buscar`, `app/core/text.py` |
| Identificación inicial y carga/bloqueo de área y ciudad | Cumplido | `app/web/assets/js/public.js` |
| Prevención de autonominaciones y nominaciones ilimitadas | Cumplido | Validación frontend + backend + `CheckConstraint` en SQLite |
| Imágenes opcionales, galería local y fotos privadas | Cumplido | `app/modules/galeria/`, `app/services/image_service.py`, `scripts/seed_gallery.py` |
| Registro persistente, inmutable e idempotente (`IMP-XXXXXX`) | Cumplido | `app/modules/postulaciones/service.py`, `repository.py` |
| Tarjetas PDF alta calidad (ReportLab + Nunito local) | Cumplido | `app/services/pdf_service.py`, `GET /api/v1/postulaciones/pdf/{token}` |
| Panel administrativo (Argon2id, cookies, CSRF, solo lectura) | Cumplido | `app/modules/autenticacion/`, `app/modules/administracion/`, `app/web/admin/` |
| Código QR con `PUBLIC_BASE_URL` (PNG y PDF imprimible) | Cumplido | `app/services/qr_service.py` |
| Respaldos manuales consistentes (`.zip` + `manifest.json`) | Cumplido | `app/services/backup_service.py` |
| Pruebas automatizadas ejecutadas | Cumplido | `tests/` (11 pruebas pasando en `pytest`) |
| Configuración Render Starter + documentación completa | Cumplido | `render.yaml`, `scripts/start.py`, `docs/*.md`, `README.md` |
