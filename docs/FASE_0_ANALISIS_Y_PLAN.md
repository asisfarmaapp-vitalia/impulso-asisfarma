# Fase 0: Análisis del HTML Original, Matriz de Trazabilidad y Plan Técnico

**Proyecto:** IMPULSO – Asisfarma V1.0  
**Referencia visual obligatoria:** `references/IMPULSO_pagina_postulaciones.html`

---

## 1. Inventario de Recursos Gráficos del HTML Original

| Identificador JS | Formato original | Uso en HTML original | Destino estático en proyecto |
| :--- | :--- | :--- | :--- |
| `IMG.asis` | PNG (Base64) | Logo institucional Asisfarma (`width: 150px` / `110px` compacto) | `app/web/assets/logos/asisfarma.png` |
| `IMG.imp` | PNG (Base64) | Logo campaña IMPULSO (`width: min(480px, 86%)`) | `app/web/assets/logos/impulso.png` |
| `IMG.ill` | JPEG (Base64) | Ilustración inferior con máscara degradada | `app/web/assets/images/ilustracion_inferior.jpg` |

---

## 2. Identidad Visual, Tipografía y Paleta Corporativa

* **Tipografía:** `Nunito` (pesos `400`, `600`, `700`, `800`), alojada localmente en `app/web/assets/fonts/` (`.woff2`/`.ttf`) bajo licencia SIL Open Font License (OFL), eliminando la dependencia externa a Google Fonts.
* **Variables CSS (`:root`):**
  * `--blue: #00549F` (Azul principal)
  * `--cyan: #00AFD9` (Cian principal)
  * `--cyan-d: #007FA3` (Cian oscuro)
  * `--soft: #F1FAFD` (Fondo suave)
  * `--ink: #16324F` (Texto principal)
  * `--mut: #4A5F75` (Texto secundario)
  * `--line: #CFE3EE` (Bordes)
  * `--err: #B3261E` (Error)
  * `--white: #FFFFFF` (Blanco)

---

## 3. Análisis de Pantallas, Textos, Validaciones y Flujo

### 3.1. Flujo Original vs. Requerimientos V1.0

| Pantalla | Comportamiento HTML Original | Adaptación V1.0 (Prioridad Funcional) |
| :--- | :--- | :--- |
| **Bienvenida (`home`)** | Logos, eslogan *"Una dosis de vida para seguir alcanzando metas, juntos."*, título *"Tú me impulsas"*, texto introductorio, botón *"Nominar a quien me impulsa"*, badge demo. | Se conserva fielmente el diseño y textos (limpiando caracteres `?` de codificación a UTF-8). Se elimina el badge demo. |
| **Identificación Postulante (`s1a`)** | Pide `nomName`, `nomEmail` (correo), `nomArea`, `nomCity` en texto libre. Bloquea si el correo ya nominó en `localStorage`. | **Se elimina `nomEmail`**. Encabezado: *"¡Hola! Dime, ¿quién eres?"* e instrucción *"Escribe tu nombre completo y selecciónalo de la lista."* Buscador predictivo conectado a SQLite (mín. 3 chars, debounce 300ms, máx. 10 resultados). Carga y bloquea Área y Ciudad. Nominaciones ilimitadas. |
| **Identificación Nominado (`s1b`)** | Pide `tgtName`, `tgtArea`, `tgtCity` en texto libre. Valida `norm(nomName) !== norm(tgtName)`. | Encabezado: *"¿A quién quieres reconocer?"*. Mismo buscador predictivo excluyendo al postulante (`public_id`). Carga y bloquea Área y Ciudad. Validación estricta en backend. |
| **Historia e Imagen (`s2`)** | `story` (80–1200 chars), `thanks` opcional (500 chars), `pic` (JPG/PNG ≤ 5 MB), checkboxes `real` (obligatorio) y `consent` (opcional), nota legal `RULE`. | Se conservan textos, límites y autorizaciones. Se amplía el selector de imagen opcional a 5 opciones: Foto propia (procesada con Pillow en disco privado), Avatar, Ilustración, GIF (galería local) o Sin imagen. |
| **Vista Previa (`prev`)** | Renderiza `.card` con logo IMPULSO, *"Gracias a ti"*, nominado, historia, `thanks` (si aplica), imagen (si aplica), *"Con gratitud, [Postulante]"* y eslogan. | Se conserva fielmente la tarjeta. El envío ejecuta `POST /api/v1/postulaciones` con clave de idempotencia y memoria de sesión (sin `localStorage`). |
| **Confirmación (`done`)** | Resumen visual, botón *"Ver mi agradecimiento"*, botón *"Descargar tarjeta digital"* (Canvas a PNG). | Se muestra código `IMP-000001`, resumen, botón **"Descargar tarjeta PDF"** (token temporal, generado en backend con ReportLab) y botón **"Realizar otro reconocimiento"** (limpia sesión). Se elimina descarga PNG. |

---

## 4. Matriz de Trazabilidad de Requerimientos

| Código | Requerimiento | Módulo / Componente | Criterio de Verificación |
| :--- | :--- | :--- | :--- |
| **REQ-01** | Arquitectura monolítica modular FastAPI + SQLite WAL | `app/main.py`, `app/core/database.py` | Arranque único, `PRAGMA journal_mode=WAL`, `foreign_keys=ON` |
| **REQ-02** | Extracción fiel de identidad visual e imágenes Base64 | `app/web/assets/`, `app/web/public/` | Logos e ilustración idénticos, fuente Nunito local |
| **REQ-03** | Maestro de colaboradores vía Excel XLSX (2 fases) | `app/modules/colaboradores/`, `excel_service.py` | Plantilla descargable (`Nombres completos`, `Cargo Empleado`, `Área`, `Departamento`, `Ciudad Donde Labora`), validación previa, importación transaccional |
| **REQ-04** | Buscador predictivo sin descargar maestro completo | `GET /api/v1/colaboradores/buscar` | ≥3 chars, máx 10 resultados, sin tildes, orden independiente, `public_id` |
| **REQ-05** | Registro inmutable, código `IMP-000001`, idempotencia | `app/modules/postulaciones/` | Concurrencia segura, datos históricos preservados, no autonominación |
| **REQ-06** | Carga segura de fotos (Pillow) y galería local | `app/modules/galeria/`, `image_service.py` | Firma MIME/magic bytes, EXIF, 250-500KB, almacenamiento privado |
| **REQ-07** | Tarjetas PDF alta calidad con ReportLab y token | `app/services/pdf_service.py` | Nunito embebida, texto seleccionable, GIF a fotograma, descarga por token |
| **REQ-08** | Panel admin con Argon2id, cookies, CSRF y auditoría | `app/modules/autenticacion/`, `administracion/` | Sesión revocable, solo lectura postulaciones, métricas reales y disco |
| **REQ-09** | Módulo QR con `PUBLIC_BASE_URL` | `app/modules/qr/`, `qr_service.py` | Vista previa, PNG alta res, PDF, URL exacta verificada |
| **REQ-10** | Respaldos manuales consistentes (`.zip` + `manifest.json`) | `app/modules/respaldos/`, `backup_service.py` | `sqlite3.backup`, archivos persistentes, hashes SHA-256 |
| **REQ-11** | Configuración de despliegue Render Starter + 2GB Disk | `render.yaml`, `scripts/start.py`, `docs/` | Validación estricta `DATA_DIR=/var/data`, migraciones al arranque |
| **REQ-12** | Suite completa de pruebas automatizadas | `tests/` | Unitarias, integración, maestro, búsqueda, seguridad, PDF, concurrencia |

---

## 5. Plan de Implementación por Fases

1. **Fase 1 – Fundamentos:** Estructura de carpetas, `.env.example`, `.gitignore`, `requirements.txt`, `app/core/` (configuración, SQLite WAL, seguridad Argon2id/CSRF/rate-limit, excepciones, logging) y Alembic.
2. **Fase 2 – Maestro de Colaboradores:** Modelos (`Area`, `Ciudad`, `Colaborador`, `Importacion`), servicio OpenPyXL (plantilla + validación + confirmación), buscador predictivo normalizado.
3. **Fase 3 – Frontend Público y Postulaciones:** Extracción de assets Base64, descarga/instalación de fuente Nunito local, UI pública fiel al HTML original, modelo `Postulacion`, secuencia atómica `IMP-XXXXXX`, idempotencia.
4. **Fase 4 – Galería Local e Imágenes:** Generación de galería local inicial (avatares, ilustraciones, GIFs con licencias documentadas), procesamiento seguro Pillow, almacenamiento privado y endpoint autorizado.
5. **Fase 5 – Tarjetas PDF:** Diseño vectorial ReportLab fiel a `.card`, embebido de Nunito, manejo de historias 80–1200 chars, fotograma estático para GIF, tokens de descarga con TTL.
6. **Fase 6 – Panel Administrativo:** Login Argon2id, sesiones en BD, CSRF, dashboard con métricas y uso de disco (80%/90%), tabla paginada/filtrada de postulaciones, gestión de colaboradores y galería.
7. **Fase 7 – QR y Respaldos:** Generador QR (`qrcode`) en PNG/PDF/impresión, generador de respaldos `.zip` con `sqlite3.backup` y `manifest.json`.
8. **Fase 8 – Calidad y Seguridad:** Pruebas Pytest completas (funcionales, seguridad, concurrencia, PDF, persistencia, responsive).
9. **Fase 9 – Producción y Documentación:** `render.yaml`, `scripts/start.py` y los 7+ documentos requeridos en `docs/`.
