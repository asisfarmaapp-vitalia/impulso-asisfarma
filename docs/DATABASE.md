# Base de Datos – IMPULSO Asisfarma V1.0

## Motor y Configuración SQLite

- **Motor:** SQLite 3 embebido (`<DATA_DIR>/database/impulso.db`).
- **PRAGMAs aplicados por conexión:**
  - `PRAGMA journal_mode=WAL;`
  - `PRAGMA foreign_keys=ON;`
  - `PRAGMA busy_timeout=5000;`
  - `PRAGMA synchronous=NORMAL;`
- **Fechas:** Almacenadas en UTC y convertidas a `America/Bogota` para presentación operativa.
- **Migraciones:** Gestionadas con Alembic (`migrations/versions/`).

## Modelo de Tablas

1. `areas`: Catálogo normalizado de áreas (`id`, `nombre`, `nombre_normalizado`, `activo`, `created_at`, `updated_at`).
2. `ciudades`: Catálogo normalizado de ciudades (`id`, `nombre`, `nombre_normalizado`, `activo`, `created_at`, `updated_at`).
3. `colaboradores`: Maestro importado (`id`, `public_id` opaco, `codigo_empleado` único generado internamente, `nombre_completo`, `nombre_normalizado`, `cargo`, `departamento`, `area_id` para `Área`, `ciudad_id`, `activo`).
4. `postulaciones`: Registros históricos inmutables (`id`, `codigo` único `IMP-000001`, `postulante_id`, `nominado_id`, campos históricos de nombre/área/ciudad de ambos, `historia`, `gracias_opcional`, `imagen_id`, `autorizaciones`, `version_autorizaciones`, `version_plantilla_pdf`, `clave_idempotencia` única, `created_at`). Restricción `CHECK (postulante_id != nominado_id)`.
5. `imagenes`: Metadatos de fotografías personales privadas y recursos de galería (`id`, `public_id`, `tipo`, `categoria`, `nombre`, `ruta_relativa`, `ruta_fotograma_pdf`, `mime_type`, `tamano_bytes`, `ancho`, `alto`, `hash_sha256`, `origen`, `licencia`, `atribucion`, `activo`).
6. `administrador`: Administrador único (`id`, `usuario`, `password_hash` Argon2id, `activo`, `ultimo_acceso`).
7. `sesiones_administrativas`: Sesiones revocables (`id`, `admin_id`, `token_hash` SHA-256, `expires_at`, `activo`, `last_activity_at`).
8. `importaciones`: Auditoría de cargas Excel.
9. `configuracion`: Parámetros clave-valor.
10. `auditoria_tecnica`: Registro de eventos administrativos relevantes sin datos sensibles.
11. `identidad_frases`: Consignas institucionales de `/identidad-asisfarma` (`id`, `codigo` único `IDN-000001`, `colaborador_id` único para garantizar 1 participación por colaborador, campos históricos de nombre/cargo/área/departamento/ciudad, `frase` de 10 a 120 caracteres, `inspiracion` de 10 a 500 caracteres, `clave_idempotencia` única, `created_at`).
