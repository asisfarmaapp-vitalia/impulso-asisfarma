# IMPULSO – Asisfarma V1.0

Plataforma digital de reconocimiento corporativo para los colaboradores de **Asisfarma**.

## Características principales

- **Formulario público sin autenticación**: Identificación mediante buscador predictivo conectado al maestro de colaboradores en SQLite.
- **Personalización opcional**: Fotografía propia (optimizada con Pillow), o avatares, ilustraciones y GIFs de la galería local.
- **Tarjetas PDF de alta calidad**: Generación bajo demanda en backend con ReportLab y tipografía local `Nunito`, descargable mediante token temporal.
- **Panel administrativo privado (`/admin`)**: Autenticación Argon2id, sesiones revocables, CSRF, dashboard con métricas reales y ocupación de disco, consulta paginada/filtrada de postulaciones (solo lectura), importación Excel (`.xlsx`) en dos fases, gestión de galería, código QR y respaldos manuales `.zip`.

## Instalación y ejecución local

### Windows (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python -m scripts.start
```

### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m scripts.start
```

Accede a:
- Formulario público: `http://localhost:8000/`
- Panel administrativo: `http://localhost:8000/admin/login`
- Salud del servicio: `http://localhost:8000/health`

## Pruebas automatizadas

```bash
pytest -v
```

## Documentación técnica

- [Fase 0: Análisis y Plan](docs/FASE_0_ANALISIS_Y_PLAN.md)
- [Arquitectura](docs/ARCHITECTURE.md)
- [Base de Datos](docs/DATABASE.md)
- [API REST](docs/API.md)
- [Despliegue en Render](docs/DEPLOY_RENDER.md)
- [Guía Administrativa](docs/ADMIN_GUIDE.md)
- [Seguridad](docs/SECURITY.md)
- [Respaldo y Restauración](docs/BACKUP_RESTORE.md)
