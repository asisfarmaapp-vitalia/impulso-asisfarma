# API REST – IMPULSO Asisfarma V1.0

Prefijo base: `/api/v1`. En producción (`APP_ENV=production`), `/docs`, `/redoc` y `/openapi.json` están deshabilitados.

## Endpoints Públicos

- `GET /health`: Estado básico del servicio (`{"status": "ok"}`).
- `GET /api/v1/colaboradores/buscar?q=...&exclude=...`: Búsqueda predictiva (mín. 3 chars, máx. 10 resultados, sin `codigo_empleado`).
- `GET /api/v1/galeria?categoria=...&tipo=...`: Lista recursos activos de galería local.
- `GET /api/v1/galeria/media/{public_id}`: Sirve archivos de galería local.
- `GET /api/v1/galeria/giphy/buscar?q=...&limit=12`: Consulta GIFs desde KLIPY (prioritario si `KLIPY_API_KEY` está configurado) o GIPHY (`rating=g`).
- `POST /api/v1/galeria/giphy/seleccionar`: Descarga, valida y persiste localmente el GIF seleccionado para usarlo en la tarjeta y PDF.
- `POST /api/v1/postulaciones` (`multipart/form-data`): Registra reconocimiento con idempotencia y retorna `codigo` + `pdf_token`.
- `GET /api/v1/postulaciones/pdf/{token}`: Descarga la tarjeta PDF (`IMPULSO_IMP-000001.pdf`) mediante token temporal firmado.
- `GET /api/v1/identidad/estado/{public_id}`: Verifica si el colaborador ya participó en Identidad AsisFarma.
- `POST /api/v1/identidad`: Registra la consigna institucional única por colaborador (`frase` 10–120 chars + `inspiracion` 10–500 chars, inmutable).

## Endpoints Administrativos (Requieren cookie de sesión; mutaciones requieren `X-CSRF-Token`)

### Autenticación
- `POST /api/v1/admin/login`
- `POST /api/v1/admin/logout`
- `GET /api/v1/admin/session`
- `PUT /api/v1/admin/password`

### Dashboard y Auditoría
- `GET /api/v1/admin/dashboard`
- `GET /api/v1/admin/catalogos`
- `GET /api/v1/admin/auditoria`

### Postulaciones
- `GET /api/v1/admin/postulaciones` (paginado + filtros por código, fecha, área, `nominado_departamento`, ciudad, imagen; incluye `top_ranking` Top 3 con empates)
- `GET /api/v1/admin/postulaciones/excel` (exporta todas las postulaciones en 2 hojas: `Postulaciones` y `Resumen Podio`)
- `GET /api/v1/admin/postulaciones/pdf-masivo` (descarga masiva de todas las tarjetas PDF en `IMPULSO_Tarjetas_PDF.zip` con nombre `IMP-XXXXXX_NOMBRE_NOMINADO.pdf`)
- `GET /api/v1/admin/postulaciones/{id}`
- `GET /api/v1/admin/postulaciones/{id}/pdf`
- `GET /api/v1/admin/postulaciones/{id}/imagen`
- `DELETE /api/v1/admin/postulaciones` (elimina todas las postulaciones y fotos personales asociadas; requiere `X-CSRF-Token`)

### Colaboradores
- `GET /api/v1/admin/colaboradores`
- `GET /api/v1/admin/colaboradores/plantilla`
- `POST /api/v1/admin/colaboradores/importar/validar`
- `POST /api/v1/admin/colaboradores/importar/confirmar`
- `GET /api/v1/admin/colaboradores/importaciones`
- `DELETE /api/v1/admin/colaboradores/maestro`
- `GET /api/v1/admin/colaboradores/faltantes` (colaboradores activos con 0 postulaciones enviadas, con filtros por departamento, área, ciudad y búsqueda)
- `GET /api/v1/admin/colaboradores/faltantes/excel` (exporta el listado filtrado a `.xlsx`)

### Galería
- `GET /api/v1/admin/galeria`
- `POST /api/v1/admin/galeria`
- `POST /api/v1/admin/galeria/masivo` (carga masiva de avatares/recursos, hasta 100 archivos por lote)
- `PATCH /api/v1/admin/galeria/{id}`

### Código QR y Respaldos
- `GET /api/v1/admin/qr`
- `GET /api/v1/admin/qr/png`
- `GET /api/v1/admin/qr/pdf`
- `POST /api/v1/admin/backup`

### Identidad AsisFarma
- `GET /api/v1/admin/identidad` (paginado + filtros por búsqueda, departamento y ciudad)
- `GET /api/v1/admin/identidad/excel` (exporta todas las frases a `IMPULSO_Identidad_Asisfarma.xlsx`)
- `DELETE /api/v1/admin/identidad` (elimina todas las frases; requiere `X-CSRF-Token`)
- `GET /api/v1/admin/identidad/qr`, `/qr/png`, `/qr/pdf` (QR apuntando a `${PUBLIC_BASE_URL}/identidad-asisfarma`)
