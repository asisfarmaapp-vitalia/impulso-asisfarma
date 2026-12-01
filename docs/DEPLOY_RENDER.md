# Despliegue en Render – IMPULSO Asisfarma V1.0

## Especificación del Servicio

- **Tipo:** Render Web Service (Python nativo)
- **Plan:** Starter (1 instancia)
- **Persistent Disk:** 2 GB montado en `/var/data`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `python -m scripts.start`
- **Health Check Path:** `/health`

## Pasos de Despliegue

1. Subir el repositorio a GitHub (verificando que `.env` y `data/` no estén rastreados).
2. En Render, crear un nuevo **Blueprint** (usando `render.yaml`) o **Web Service** conectado al repositorio.
3. Verificar que el disco persistente esté configurado en `/var/data` (2 GB).
4. Configurar las variables de entorno pendientes (`sync: false`):
   - `PUBLIC_BASE_URL`: URL HTTPS definitiva asignada por Render (ej. `https://impulso-asisfarma.onrender.com`).
   - `ADMIN_INITIAL_USERNAME`: Usuario del administrador único.
   - `ADMIN_INITIAL_PASSWORD`: Contraseña robusta inicial (mínimo 10 caracteres).
   - `SECRET_KEY`: Generada automáticamente por Render (≥ 32 caracteres).
   - `KLIPY_API_KEY`: *(Opcional, gratuito)* Clave de la API de KLIPY para habilitar la búsqueda de GIFs en el formulario público.
   - `GIPHY_API_KEY`: *(Opcional)* Clave de la API de GIPHY como alternativa para búsqueda de GIFs.
5. Desplegar el servicio. Al arrancar, `scripts/start.py` validará el montaje de `/var/data`, ejecutará `alembic upgrade head`, creará el administrador inicial si aún no existe, poblará la galería local inicial e iniciará Uvicorn en `0.0.0.0:$PORT`.
6. Validar `GET /health` -> `200 OK {"status": "ok"}`.

## Actualización de Versiones

- Cada nuevo `git push` ejecuta `pip install -r requirements.txt` y reinicia con `python -m scripts.start`.
- Las migraciones Alembic pendientes se aplican de forma idempotente sobre `/var/data/database/impulso.db` sin eliminar datos ni fotografías existentes.
