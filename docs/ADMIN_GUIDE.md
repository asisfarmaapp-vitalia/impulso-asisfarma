# Guía Administrativa – IMPULSO Asisfarma V1.0

## Acceso al Panel

Ingresa a `/admin/login` con el usuario y contraseña configurados. La sesión tiene una vigencia configurable (`SESSION_TTL_MINUTES`, 120 minutos por defecto).

## Secciones del Panel

1. **Inicio (Dashboard):** Indicadores reales en tiempo real (total de postulaciones, colaboradores activos, colaboradores que nominan, reconocidos, proporción con/sin imagen, ocupación de disco persistente y gráficos por mes, área y ciudad).
2. **Postulaciones:** Consulta paginada con filtros por departamento y ciudad. Incluye el **Podio Top 3** de colaboradores con más reconocimientos recibidos (mostrando empates y detalle de historias), descarga de PDF individual, **Descargar PDFs (.zip)** (descarga masiva de todas las tarjetas individuales nombradas como `IMP-XXXXXX_NOMBRE_NOMINADO.pdf` dentro de `IMPULSO_Tarjetas_PDF.zip`), **Descargar Excel (.xlsx)** (2 hojas: `Postulaciones` con las 6 columnas solicitadas y `Resumen Podio` con 1°, 2° y 3° lugar) y **Eliminar todas las postulaciones** (con confirmación explícita).
3. **Faltan por participar:** Muestra el avance de participación sobre el total de colaboradores activos y lista a quienes tienen **0 postulaciones enviadas**, con filtros por departamento, ciudad y búsqueda, además de botón para **Descargar Excel (.xlsx)**.
4. **Identidad Asisfarma:** Permite consultar, filtrar, exportar a Excel (`.xlsx`), eliminar (para pruebas) las frases postuladas en `/identidad-asisfarma`, y descargar el enlace o código QR (PNG/PDF) específico de esa campaña.
4. **Colaboradores:**
   - Descarga la **plantilla Excel (.xlsx)** oficial con la estructura:
     - `Nombres completos`
     - `Cargo Empleado`
     - `Área`
     - `Departamento`
     - `Ciudad Donde Labora`
     - *(Opcional)* `Estado` (`ACTIVO` / `INACTIVO`; si se omite, se importa como `ACTIVO`).
   - Sube el archivo en **Validar archivo** para revisar el resumen (nuevos, actualizados, sin cambios, inválidos, duplicados) sin modificar producción. Si deseas cambiar el archivo seleccionado antes de confirmar, pulsa **Quitar archivo**.
   - Si no hay errores, pulsa **Confirmar e importar**.
   - Si necesitas reemplazar por completo una carga anterior por un archivo nuevo con la estructura actualizada, pulsa **Eliminar maestro actual** (elimina colaboradores sin postulaciones e inactiva los que ya tienen historial para preservar las postulaciones registradas) y luego carga el nuevo Excel.
   - La ausencia de un colaborador en un archivo nuevo no lo elimina ni lo inactiva automáticamente; usa la columna opcional `Estado` (`ACTIVO` / `INACTIVO`) para inactivar.
5. **Galería:** Agrega avatares o GIFs de forma individual o mediante **carga masiva** (hasta 100 archivos por lote, tomando el nombre desde cada archivo), o habilita/inhabilita recursos existentes sin eliminar el historial.
5. **Código QR:** Visualiza el QR apuntando a `PUBLIC_BASE_URL`, copia el enlace, descarga PNG en alta resolución o descarga/imprime el afiche PDF corporativo.
6. **Respaldos:** Descarga un archivo `.zip` consistente con base de datos, archivos e integridad SHA-256.
7. **Configuración:** Cambia la contraseña administrativa y consulta la auditoría técnica reciente.
