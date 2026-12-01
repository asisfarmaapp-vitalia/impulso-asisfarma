# Seguridad – IMPULSO Asisfarma V1.0

## Controles Implementados

- **Autenticación administrativa:** Hash de contraseñas con **Argon2id** (`argon2-cffi`).
- **Sesiones revocables:** Cookies `HttpOnly`, `SameSite=Lax`, `Secure` en producción; almacenamiento en SQLite únicamente mediante hash SHA-256 del token.
- **Protección CSRF:** Header `X-CSRF-Token` validado por HMAC en todas las peticiones mutables administrativas.
- **Rate limiting:** Control por IP en login administrativo, búsqueda predictiva, envío de postulaciones y descarga de PDF.
- **Validación de archivos:** Verificación de firma mágica (JPEG/PNG/GIF), decodificación con Pillow, límite de megapíxeles contra bombas de descompresión, eliminación de metadatos EXIF y nombres UUID internos.
- **Privacidad de fotografías:** Las fotos personales se almacenan fuera de `/assets`, en `<DATA_DIR>/uploads/postulaciones/`, accesibles únicamente por el administrador autenticado o incluidas en la tarjeta PDF mediante token firmado.
- **Prevención de inyección y XSS:** Consultas ORM parametrizadas, rechazo de etiquetas `<script>`/`<iframe>` y escape contextual en frontend y ReportLab.
- **Cabeceras de seguridad:** `Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy` y `HSTS` en producción.

## Recuperación Administrativa

En caso de olvidar la contraseña administrativa, con acceso de infraestructura (Render Shell) se puede ejecutar un comando puntual en Python para actualizar `password_hash` en la tabla `administrador` usando `hash_password(...)` de `app.core.security`.
