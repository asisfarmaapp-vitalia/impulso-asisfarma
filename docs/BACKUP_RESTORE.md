# Respaldo y Restauración – IMPULSO Asisfarma V1.0

## Generación de Respaldos Manuales

Desde `/admin` -> **Respaldos** -> **Generar respaldo**, el sistema:
1. Valida la sesión administrativa y el espacio disponible.
2. Ejecuta `sqlite3.Connection.backup()` para obtener una copia consistente compatible con modo WAL.
3. Empaqueta en `IMPULSO_BACKUP_YYYYMMDD_HHMMSS.zip`:
   - `database/impulso.db`
   - `uploads/`
   - `gallery/`
   - `templates/`
   - `manifest.json` (fecha, versión de app, revisión Alembic, conteos y hashes SHA-256 por archivo).
4. Elimina los archivos temporales tras la descarga.

> **Advertencia:** El respaldo contiene datos personales e historias. Guárdalo en un repositorio corporativo cifrado o con acceso restringido fuera de Render.

## Procedimiento de Restauración (Entorno Controlado)

La restauración no se realiza desde el panel web para evitar borrados accidentales. Para restaurar:
1. Detener temporalmente el servicio web o trabajar sobre un disco montado en mantenimiento.
2. Descomprimir `IMPULSO_BACKUP_YYYYMMDD_HHMMSS.zip` en una carpeta temporal.
3. Verificar integridad de cada archivo contra `manifest.json` (hashes SHA-256) y ejecutar `PRAGMA integrity_check;` sobre `database/impulso.db`.
4. Copiar `database/impulso.db` a `<DATA_DIR>/database/impulso.db` (eliminando cualquier `-wal`/`-shm` previo) y restaurar `uploads/`, `gallery/` y `templates/` en `<DATA_DIR>/`.
5. Iniciar nuevamente el servicio con `python -m scripts.start`.
