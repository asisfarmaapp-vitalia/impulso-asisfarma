(() => {
  "use strict";

  const $ = (s) => document.querySelector(s);
  const esc = (s) =>
    String(s ?? "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[c]));

  const TZ = "America/Bogota";
  const MAX_UPLOAD_MB = 5;
  const MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024;
  function fmtDate(iso) {
    if (!iso) return "";
    try {
      return new Intl.DateTimeFormat("es-CO", {
        timeZone: TZ,
        dateStyle: "short",
        timeStyle: "short",
      }).format(new Date(iso));
    } catch {
      return iso;
    }
  }

  function fmtBytes(bytes) {
    if (!bytes) return "0 B";
    const units = ["B", "KB", "MB", "GB"];
    let i = 0;
    let val = bytes;
    while (val >= 1024 && i < units.length - 1) {
      val /= 1024;
      i++;
    }
    return `${val.toFixed(1)} ${units[i]}`;
  }

  const STATE = {
    csrfToken: "",
    usuario: "",
    tab: "inicio",
    postFilters: {
      page: 1,
      page_size: 15,
      codigo: "",
      fecha_desde: "",
      fecha_hasta: "",
      postulante: "",
      nominado: "",
      postulante_area: "",
      nominado_area: "",
      nominado_departamento: "",
      postulante_ciudad: "",
      nominado_ciudad: "",
      imagen_tipo: "",
      sort_dir: "desc",
    },
    colFilters: { page: 1, page_size: 20, q: "", activo: "" },
    faltantesFilters: { page: 1, page_size: 20, departamento: "", ciudad: "", q: "" },
    identidadFilters: { page: 1, page_size: 20, departamento: "", ciudad: "", q: "" },
    stagedImport: null,
  };

  async function apiFetch(url, opts = {}) {
    const headers = new Headers(opts.headers || {});
    const method = (opts.method || "GET").toUpperCase();
    if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && STATE.csrfToken) {
      headers.set("X-CSRF-Token", STATE.csrfToken);
    }
    const resp = await fetch(url, { ...opts, headers });
    if (resp.status === 401) {
      window.location.replace("/admin/login");
      throw new Error("Sesión expirada");
    }
    return resp;
  }

  async function init() {
    try {
      const resp = await fetch("/api/v1/admin/session");
      if (!resp.ok) {
        window.location.replace("/admin/login");
        return;
      }
      const data = await resp.json();
      STATE.csrfToken = data.csrf_token;
      STATE.usuario = data.usuario;
      $("#adminUserLabel").textContent = `Administrador: ${data.usuario}`;
      bindShell();
      loadTab("inicio");
    } catch {
      window.location.replace("/admin/login");
    }
  }

  function bindShell() {
    $("#menuToggle").onclick = () => $("#sidebar").classList.toggle("open");
    $("#closeModal").onclick = () => ($("#detailModal").hidden = true);
    $("#detailModal").addEventListener("click", (e) => {
      if (e.target === $("#detailModal")) $("#detailModal").hidden = true;
    });

    document.querySelectorAll(".nav-btn[data-tab]").forEach((btn) => {
      btn.onclick = () => {
        $("#sidebar").classList.remove("open");
        loadTab(btn.dataset.tab);
      };
    });

    $("#logoutBtn").onclick = async () => {
      await apiFetch("/api/v1/admin/logout", { method: "POST" }).catch(() => {});
      window.location.replace("/admin/login");
    };
  }

  const TITLES = {
    inicio: "Inicio",
    postulaciones: "Postulaciones",
    faltantes: "Faltan por participar",
    identidad: "Identidad Asisfarma",
    colaboradores: "Colaboradores",
    galeria: "Galería Local",
    qr: "Código QR",
    respaldos: "Respaldos",
    configuracion: "Configuración",
  };

  function loadTab(tab) {
    STATE.tab = tab;
    $("#pageTitle").textContent = TITLES[tab] || "Administración";
    document.querySelectorAll(".nav-btn[data-tab]").forEach((b) => {
      b.classList.toggle("active", b.dataset.tab === tab);
    });
    if (tab === "inicio") renderDashboard();
    else if (tab === "postulaciones") renderPostulaciones();
    else if (tab === "faltantes") renderFaltantes();
    else if (tab === "identidad") renderIdentidad();
    else if (tab === "colaboradores") renderColaboradores();
    else if (tab === "galeria") renderGaleria();
    else if (tab === "qr") renderQR();
    else if (tab === "respaldos") renderRespaldos();
    else if (tab === "configuracion") renderConfiguracion();
  }

  function renderBars(items) {
    if (!items || !items.length) return `<p style="color:var(--mut)">Sin datos registrados aún.</p>`;
    const maxVal = Math.max(...items.map((i) => i.count), 1);
    return items
      .map(
        (i) => `
      <div class="bar-row">
        <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(i.label)}">${esc(i.label)}</span>
        <div class="bar-track"><div class="bar-fill" style="width:${Math.round((i.count / maxVal) * 100)}%"></div></div>
        <strong style="text-align:right">${i.count}</strong>
      </div>
    `
      )
      .join("");
  }

  async function renderDashboard(fDesde = "", fHasta = "") {
    const box = $("#adminContent");
    box.innerHTML = `<div class="panel">Cargando indicadores…</div>`;
    const params = new URLSearchParams();
    if (fDesde) params.set("fecha_desde", fDesde);
    if (fHasta) params.set("fecha_hasta", fHasta);
    const resp = await apiFetch(`/api/v1/admin/dashboard?${params.toString()}`);
    const d = await resp.json();

    let diskAlert = "";
    if (d.disco.status === "critical") {
      diskAlert = `<div class="alert err">Advertencia crítica de almacenamiento: el disco persistente supera el ${d.disco.critical_percent}% (${d.disco.used_percent}% usado).</div>`;
    } else if (d.disco.status === "warning") {
      diskAlert = `<div class="alert warn">Advertencia de almacenamiento: el disco persistente supera el ${d.disco.warning_percent}% (${d.disco.used_percent}% usado).</div>`;
    }

    box.innerHTML = `
      ${diskAlert}
      <div class="panel" style="display:flex;gap:12px;align-items:end;flex-wrap:wrap">
        <div><label for="dDesde">Periodo desde</label><input id="dDesde" type="date" value="${esc(fDesde)}"></div>
        <div><label for="dHasta">Periodo hasta</label><input id="dHasta" type="date" value="${esc(fHasta)}"></div>
        <button type="button" class="btn sec" id="dFilterBtn">Actualizar periodo</button>
      </div>
      <div class="kpi-grid">
        <div class="kpi"><div class="val">${d.total_postulaciones}</div><div class="lbl">Total postulaciones</div></div>
        <div class="kpi"><div class="val">${d.postulaciones_periodo}</div><div class="lbl">Postulaciones en el periodo</div></div>
        <div class="kpi"><div class="val">${d.total_colaboradores_activos}</div><div class="lbl">Colaboradores activos</div></div>
        <div class="kpi"><div class="val">${d.colaboradores_que_nominan}</div><div class="lbl">Colaboradores que nominan</div></div>
        <div class="kpi"><div class="val">${d.colaboradores_nominados}</div><div class="lbl">Colaboradores reconocidos</div></div>
        <div class="kpi"><div class="val">${d.postulaciones_con_imagen} / ${d.postulaciones_sin_imagen}</div><div class="lbl">Con imagen / Sin imagen</div></div>
        <div class="kpi"><div class="val">${d.disco.used_percent}%</div><div class="lbl">Disco usado (${fmtBytes(d.disco.free_bytes)} libre)</div></div>
      </div>
      <div class="charts-grid">
        <div class="panel"><h2>Postulaciones por mes</h2>${renderBars(d.por_mes)}</div>
        <div class="panel"><h2>Participación por área</h2>${renderBars(d.por_area)}</div>
        <div class="panel"><h2>Participación por ciudad</h2>${renderBars(d.por_ciudad)}</div>
      </div>
    `;
    $("#dFilterBtn").onclick = () => renderDashboard($("#dDesde").value, $("#dHasta").value);
  }

  async function renderPostulaciones() {
    const box = $("#adminContent");
    box.innerHTML = `<div class="panel">Cargando postulaciones…</div>`;
    const [catResp, listResp] = await Promise.all([
      apiFetch("/api/v1/admin/catalogos"),
      apiFetch(`/api/v1/admin/postulaciones?${buildPostQuery()}`),
    ]);
    const cats = await catResp.json();
    const data = await listResp.json();
    const f = STATE.postFilters;

    box.innerHTML = `
      <div class="panel">
        <h2>Filtros</h2>
        <div class="filters-grid">
          <div><label for="fp_nd">Departamento</label><select id="fp_nd"><option value="">Todos</option>${(cats.departamentos || []).map((d) => `<option value="${esc(d)}" ${f.nominado_departamento === d ? "selected" : ""}>${esc(d)}</option>`).join("")}</select></div>
          <div><label for="fp_nc">Ciudad</label><select id="fp_nc"><option value="">Todas</option>${cats.ciudades.map((c) => `<option value="${esc(c)}" ${f.nominado_ciudad === c ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></div>
        </div>
        <div style="display:flex;gap:10px;flex-wrap:wrap">
          <button type="button" class="btn" id="fp_apply">Aplicar filtros</button>
          <button type="button" class="btn sec" id="fp_clear">Limpiar</button>
        </div>
      </div>

      <div class="panel">
        <h2>Podio Top 3 – Más postulaciones recibidas</h2>
        ${
          data.top_ranking && data.top_ranking.length
            ? (() => {
                const byRank = { 1: [], 2: [], 3: [] };
                data.top_ranking.forEach((r) => {
                  if (byRank[r.puesto]) byRank[r.puesto].push(r);
                });
                const podiumCol = (rank, title, medal) => {
                  const group = byRank[rank] || [];
                  const pts = group.length ? group[0].total_postulaciones : 0;
                  const isTie = group.length > 1;
                  return `
                    <div class="podium-col rank-${rank}">
                      <div class="podium-card">
                        <div class="podium-head">
                          <span class="pill ${rank === 1 ? "ok" : "info"}">${medal} ${title}${isTie ? ` · Empate (${group.length})` : ""}</span>
                          ${group.length ? `<strong style="color:var(--blue)">${pts} ${pts === 1 ? "postulación" : "postulaciones"}</strong>` : ""}
                        </div>
                        ${
                          group.length
                            ? group
                                .map(
                                  (r) => `
                            <div class="podium-person">
                              <div style="font-weight:800;color:var(--ink)">${esc(r.nombre_completo)}</div>
                              <div style="font-size:.82rem;color:var(--mut);margin-bottom:6px">${esc(r.cargo || "Sin cargo")} · ${esc(r.departamento || "Sin departamento")} · ${esc(r.ciudad)}</div>
                              <button type="button" class="btn sec" style="padding:3px 10px;min-height:30px;font-size:.8rem" data-rank-nom="${esc(r.nombre_completo)}">Ver detalle</button>
                            </div>
                          `
                                )
                                .join("")
                            : `<p style="color:var(--mut);font-size:.88rem;margin:0">Sin ocupantes en este puesto.</p>`
                        }
                      </div>
                      <div class="podium-step">${rank}° Lugar</div>
                    </div>
                  `;
                };
                return `
                  <div class="podium-grid">
                    ${podiumCol(2, "2° Puesto", "🥈")}
                    ${podiumCol(1, "1° Puesto", "🥇")}
                    ${podiumCol(3, "3° Puesto", "🥉")}
                  </div>
                `;
              })()
            : `<p style="color:var(--mut);margin:0">No hay postulaciones registradas con los filtros seleccionados.</p>`
        }
      </div>

      <div class="panel">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:10px">
          <h2 style="margin:0">Postulaciones registradas (${data.total})</h2>
          <div style="display:flex;gap:10px;flex-wrap:wrap">
            <a class="btn sec" href="/api/v1/admin/postulaciones/excel">Descargar Excel (.xlsx)</a>
            <button type="button" class="btn sec" id="btnBulkPdf" ${data.total === 0 ? "disabled" : ""}>Descargar PDFs (.zip)</button>
            <button type="button" class="btn sec" id="btnClearPostulaciones" style="color:var(--err);border-color:var(--err)" ${data.total === 0 ? "disabled" : ""}>Eliminar todas las postulaciones</button>
          </div>
        </div>
        <div id="postActionMsg"></div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Código</th>
                <th>Fecha</th>
                <th>Postulante</th>
                <th>Nominado</th>
                <th>Área (Nom.)</th>
                <th>Ciudad (Nom.)</th>
                <th>Imagen</th>
                <th>Acciones</th>
              </tr>
            </thead>
            <tbody>
              ${
                data.items.length
                  ? data.items
                      .map(
                        (p) => `
                <tr>
                  <td><strong>${esc(p.codigo)}</strong></td>
                  <td>${esc(fmtDate(p.created_at))}</td>
                  <td>${esc(p.postulante_nombre)}</td>
                  <td>${esc(p.nominado_nombre)}</td>
                  <td>${esc(p.nominado_area)}</td>
                  <td>${esc(p.nominado_ciudad)}</td>
                  <td><span class="pill info">${esc(p.imagen_tipo || "Sin imagen")}</span></td>
                  <td style="white-space:nowrap">
                    <button type="button" class="btn sec" style="padding:5px 12px;min-height:36px" data-view="${p.id}">Ver</button>
                    <a class="btn sec" style="padding:5px 12px;min-height:36px" href="/api/v1/admin/postulaciones/${p.id}/pdf">PDF</a>
                  </td>
                </tr>
              `
                      )
                      .join("")
                  : `<tr><td colspan="8" style="text-align:center;color:var(--mut)">No se encontraron postulaciones con los filtros seleccionados.</td></tr>`
              }
            </tbody>
          </table>
        </div>
        <div class="pager">
          <span style="color:var(--mut);font-weight:700">Total: ${data.total} · Página ${data.page} de ${Math.max(1, Math.ceil(data.total / data.page_size))}</span>
          <div style="display:flex;gap:8px">
            <button type="button" class="btn sec" id="pPrev" ${data.page <= 1 ? "disabled" : ""}>Anterior</button>
            <button type="button" class="btn sec" id="pNext" ${data.page * data.page_size >= data.total ? "disabled" : ""}>Siguiente</button>
          </div>
        </div>
      </div>
    `;

    const applyPostFilters = () => {
      STATE.postFilters = {
        ...STATE.postFilters,
        page: 1,
        nominado_departamento: $("#fp_nd").value,
        nominado_ciudad: $("#fp_nc").value,
      };
      renderPostulaciones();
    };
    $("#fp_apply").onclick = applyPostFilters;
    $("#fp_nd").onchange = applyPostFilters;
    $("#fp_nc").onchange = applyPostFilters;
    $("#fp_clear").onclick = () => {
      STATE.postFilters = {
        page: 1, page_size: 15, codigo: "", fecha_desde: "", fecha_hasta: "",
        postulante: "", nominado: "", postulante_area: "", nominado_area: "",
        nominado_departamento: "", postulante_ciudad: "", nominado_ciudad: "", imagen_tipo: "", sort_dir: "desc",
      };
      renderPostulaciones();
    };
    $("#pPrev").onclick = () => { STATE.postFilters.page--; renderPostulaciones(); };
    $("#pNext").onclick = () => { STATE.postFilters.page++; renderPostulaciones(); };
    box.querySelectorAll("[data-view]").forEach((b) => {
      b.onclick = () => openPostulacionModal(b.dataset.view);
    });
    box.querySelectorAll("[data-rank-nom]").forEach((b) => {
      b.onclick = () => openNominadoHistoriasModal(b.dataset.rankNom);
    });
    $("#btnBulkPdf").onclick = async () => {
      const btn = $("#btnBulkPdf");
      const msgBox = $("#postActionMsg");
      btn.disabled = true;
      btn.textContent = "Generando ZIP…";
      msgBox.innerHTML = "";
      try {
        const resp = await apiFetch("/api/v1/admin/postulaciones/pdf-masivo");
        if (!resp.ok) {
          const err = await resp.json().catch(() => ({}));
          msgBox.innerHTML = `<div class="alert err">${esc(err.detail || "No se pudo generar el ZIP de PDFs.")}</div>`;
          return;
        }
        const blob = await resp.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = "IMPULSO_Tarjetas_PDF.zip";
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
      } catch {
        msgBox.innerHTML = `<div class="alert err">Error de conexión al descargar el archivo ZIP.</div>`;
      } finally {
        btn.disabled = false;
        btn.textContent = "Descargar PDFs (.zip)";
      }
    };
    $("#btnClearPostulaciones").onclick = async () => {
      if (!window.confirm("¿Seguro que deseas ELIMINAR TODAS las postulaciones y sus fotografías asociadas? Esta acción es irreversible y está pensada para limpiar pruebas.")) {
        return;
      }
      const btn = $("#btnClearPostulaciones");
      const msgBox = $("#postActionMsg");
      btn.disabled = true;
      const resp = await apiFetch("/api/v1/admin/postulaciones", { method: "DELETE" });
      const res = await resp.json();
      if (!resp.ok) {
        msgBox.innerHTML = `<div class="alert err">${esc(res.detail || "No se pudieron eliminar las postulaciones.")}</div>`;
        btn.disabled = false;
        return;
      }
      STATE.postFilters.page = 1;
      await renderPostulaciones();
      const refreshedMsg = $("#postActionMsg");
      if (refreshedMsg) {
        refreshedMsg.innerHTML = `<div class="alert ok">${esc(res.message)}</div>`;
      }
    };
  }

  async function renderFaltantes() {
    const box = $("#adminContent");
    box.innerHTML = `<div class="panel">Cargando colaboradores pendientes por participar…</div>`;
    const f = STATE.faltantesFilters;
    const p = new URLSearchParams();
    Object.entries(f).forEach(([k, v]) => {
      if (v !== "" && v !== null && v !== undefined) p.set(k, String(v));
    });
    const exportParams = new URLSearchParams();
    if (f.departamento) exportParams.set("departamento", f.departamento);
    if (f.ciudad) exportParams.set("ciudad", f.ciudad);
    if (f.q) exportParams.set("q", f.q);

    const [catResp, faltResp] = await Promise.all([
      apiFetch("/api/v1/admin/catalogos"),
      apiFetch(`/api/v1/admin/colaboradores/faltantes?${p.toString()}`),
    ]);
    const cats = await catResp.json();
    const data = await faltResp.json();
    if (!catResp.ok || !faltResp.ok) {
      box.innerHTML = `<div class="alert err">${esc(data.detail || "No se pudo cargar el listado de faltantes por participar. Verifica que el servidor esté actualizado y recarga con Ctrl+F5.")}</div>`;
      return;
    }
    const pct = data.total_activos > 0 ? Math.round((data.total_participaron / data.total_activos) * 100) : 0;

    box.innerHTML = `
      <div class="kpi-grid">
        <div class="kpi"><div class="val">${data.total_activos}</div><div class="lbl">Colaboradores activos</div></div>
        <div class="kpi"><div class="val">${data.total_participaron}</div><div class="lbl">Ya participaron (≥ 1 enviada)</div></div>
        <div class="kpi"><div class="val">${data.total_faltantes}</div><div class="lbl">Faltan por participar (0 enviadas)</div></div>
        <div class="kpi"><div class="val">${pct}%</div><div class="lbl">Avance de participación</div></div>
      </div>

      <div class="charts-grid">
        <div class="panel"><h2>Faltan por participar por ciudad</h2>${renderBars(data.por_ciudad)}</div>
        <div class="panel"><h2>Faltan por participar por departamento</h2>${renderBars(data.por_departamento)}</div>
      </div>

      <div class="panel">
        <h2>Filtros (Colaboradores activos con 0 postulaciones enviadas)</h2>
        <div class="filters-grid">
          <div><label for="ff_q">Buscar colaborador</label><input id="ff_q" value="${esc(f.q)}" placeholder="Nombre, cargo o departamento"></div>
          <div><label for="ff_depto">Departamento</label>
            <select id="ff_depto">
              <option value="">Todos</option>
              ${(cats.departamentos || []).map((d) => `<option value="${esc(d)}" ${f.departamento === d ? "selected" : ""}>${esc(d)}</option>`).join("")}
            </select>
          </div>
          <div><label for="ff_ciudad">Ciudad</label>
            <select id="ff_ciudad">
              <option value="">Todas</option>
              ${cats.ciudades.map((c) => `<option value="${esc(c)}" ${f.ciudad === c ? "selected" : ""}>${esc(c)}</option>`).join("")}
            </select>
          </div>
        </div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center">
          <button type="button" class="btn" id="ff_apply">Aplicar filtros</button>
          <button type="button" class="btn sec" id="ff_clear">Limpiar</button>
          <a class="btn sec" href="/api/v1/admin/colaboradores/faltantes/excel?${exportParams.toString()}">Descargar Excel (.xlsx)</a>
        </div>
      </div>

      <div class="panel">
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Nombre completo</th>
                <th>Cargo</th>
                <th>Área</th>
                <th>Departamento</th>
                <th>Ciudad</th>
              </tr>
            </thead>
            <tbody>
              ${
                data.items.length
                  ? data.items
                      .map(
                        (c) => `
                <tr>
                  <td><strong>${esc(c.nombre_completo)}</strong></td>
                  <td>${esc(c.cargo)}</td>
                  <td>${esc(c.area)}</td>
                  <td>${esc(c.departamento)}</td>
                  <td>${esc(c.ciudad)}</td>
                </tr>
              `
                      )
                      .join("")
                  : `<tr><td colspan="5" style="text-align:center;color:var(--mut)">No hay colaboradores pendientes con los filtros seleccionados.</td></tr>`
              }
            </tbody>
          </table>
        </div>
        <div class="pager">
          <span style="color:var(--mut);font-weight:700">Mostrando ${data.total} pendientes · Página ${data.page} de ${Math.max(1, Math.ceil(data.total / data.page_size))}</span>
          <div style="display:flex;gap:8px">
            <button type="button" class="btn sec" id="fPrev" ${data.page <= 1 ? "disabled" : ""}>Anterior</button>
            <button type="button" class="btn sec" id="fNext" ${data.page * data.page_size >= data.total ? "disabled" : ""}>Siguiente</button>
          </div>
        </div>
      </div>
    `;

    const applyFaltantes = () => {
      STATE.faltantesFilters = {
        ...STATE.faltantesFilters,
        page: 1,
        q: $("#ff_q").value,
        departamento: $("#ff_depto").value,
        ciudad: $("#ff_ciudad").value,
      };
      renderFaltantes();
    };
    $("#ff_apply").onclick = applyFaltantes;
    $("#ff_depto").onchange = applyFaltantes;
    $("#ff_ciudad").onchange = applyFaltantes;
    $("#ff_q").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        applyFaltantes();
      }
    });
    $("#ff_clear").onclick = () => {
      STATE.faltantesFilters = { page: 1, page_size: 20, departamento: "", ciudad: "", q: "" };
      renderFaltantes();
    };
    $("#fPrev").onclick = () => { STATE.faltantesFilters.page--; renderFaltantes(); };
    $("#fNext").onclick = () => { STATE.faltantesFilters.page++; renderFaltantes(); };
  }

  async function renderIdentidad() {
    const box = $("#adminContent");
    box.innerHTML = `<div class="panel">Cargando consignas de Identidad Asisfarma…</div>`;
    const f = STATE.identidadFilters;
    const p = new URLSearchParams();
    Object.entries(f).forEach(([k, v]) => {
      if (v !== "" && v !== null && v !== undefined) p.set(k, String(v));
    });

    const [catResp, listResp, qrResp] = await Promise.all([
      apiFetch("/api/v1/admin/catalogos"),
      apiFetch(`/api/v1/admin/identidad?${p.toString()}`),
      apiFetch("/api/v1/admin/identidad/qr"),
    ]);
    const cats = await catResp.json();
    const data = await listResp.json();
    const qrData = await qrResp.json();
    if (!catResp.ok || !listResp.ok) {
      box.innerHTML = `<div class="alert err">${esc(data.detail || "No se pudo cargar Identidad Asisfarma.")}</div>`;
      return;
    }

    box.innerHTML = `
      <div class="panel" style="display:flex;gap:20px;align-items:center;flex-wrap:wrap">
        <img class="qr-preview" style="max-width:150px" src="${esc(qrData.png_data_url)}" alt="QR Identidad Asisfarma">
        <div style="flex:1;min-width:240px">
          <h2 style="margin-top:0">Acceso público · Identidad Asisfarma (${data.total} frases registradas)</h2>
          <p style="margin:6px 0 10px"><strong>Enlace:</strong> <a href="${esc(qrData.url)}" target="_blank" rel="noopener">${esc(qrData.url)}</a></p>
          <div style="display:flex;gap:10px;flex-wrap:wrap">
            <button type="button" class="btn sec" id="idCopyUrl">Copiar enlace</button>
            <a class="btn sec" href="/api/v1/admin/identidad/qr/png">Descargar QR (PNG)</a>
            <a class="btn sec" href="/api/v1/admin/identidad/qr/pdf">Descargar afiche QR (PDF)</a>
          </div>
        </div>
      </div>

      <div class="panel">
        <h2>Filtros</h2>
        <div class="filters-grid">
          <div><label for="id_q">Buscar frase o colaborador</label><input id="id_q" value="${esc(f.q)}" placeholder="Nombre, código o texto"></div>
          <div><label for="id_depto">Departamento</label>
            <select id="id_depto">
              <option value="">Todos</option>
              ${(cats.departamentos || []).map((d) => `<option value="${esc(d)}" ${f.departamento === d ? "selected" : ""}>${esc(d)}</option>`).join("")}
            </select>
          </div>
          <div><label for="id_ciudad">Ciudad</label>
            <select id="id_ciudad">
              <option value="">Todas</option>
              ${cats.ciudades.map((c) => `<option value="${esc(c)}" ${f.ciudad === c ? "selected" : ""}>${esc(c)}</option>`).join("")}
            </select>
          </div>
        </div>
        <div style="display:flex;gap:10px;flex-wrap:wrap">
          <button type="button" class="btn" id="id_apply">Aplicar filtros</button>
          <button type="button" class="btn sec" id="id_clear">Limpiar</button>
        </div>
      </div>

      <div class="panel">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:10px">
          <h2 style="margin:0">Frases postuladas (${data.total})</h2>
          <div style="display:flex;gap:10px;flex-wrap:wrap">
            <a class="btn sec" href="/api/v1/admin/identidad/excel">Descargar Excel (.xlsx)</a>
            <button type="button" class="btn sec" id="btnClearIdentidad" style="color:var(--err);border-color:var(--err)" ${data.total === 0 ? "disabled" : ""}>Eliminar todas las frases</button>
          </div>
        </div>
        <div id="identidadMsg"></div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Código</th>
                <th>Fecha</th>
                <th>Colaborador</th>
                <th>Departamento</th>
                <th>Ciudad</th>
                <th>Consigna</th>
                <th>Inspiración</th>
              </tr>
            </thead>
            <tbody>
              ${
                data.items.length
                  ? data.items
                      .map(
                        (r) => `
                <tr>
                  <td><strong>${esc(r.codigo)}</strong></td>
                  <td>${esc(fmtDate(r.created_at))}</td>
                  <td>${esc(r.colaborador_nombre)}</td>
                  <td>${esc(r.colaborador_departamento)}</td>
                  <td>${esc(r.colaborador_ciudad)}</td>
                  <td style="max-width:260px;white-space:pre-wrap">«${esc(r.frase)}»</td>
                  <td style="max-width:300px;white-space:pre-wrap">${esc(r.inspiracion || "")}</td>
                </tr>
              `
                      )
                      .join("")
                  : `<tr><td colspan="7" style="text-align:center;color:var(--mut)">Aún no hay frases registradas.</td></tr>`
              }
            </tbody>
          </table>
        </div>
        <div class="pager">
          <span style="color:var(--mut);font-weight:700">Total: ${data.total} · Página ${data.page} de ${Math.max(1, Math.ceil(data.total / data.page_size))}</span>
          <div style="display:flex;gap:8px">
            <button type="button" class="btn sec" id="idPrev" ${data.page <= 1 ? "disabled" : ""}>Anterior</button>
            <button type="button" class="btn sec" id="idNext" ${data.page * data.page_size >= data.total ? "disabled" : ""}>Siguiente</button>
          </div>
        </div>
      </div>
    `;

    $("#idCopyUrl").onclick = async () => {
      try {
        await navigator.clipboard.writeText(qrData.url);
        $("#idCopyUrl").textContent = "¡Enlace copiado!";
        setTimeout(() => ($("#idCopyUrl").textContent = "Copiar enlace"), 1800);
      } catch {}
    };

    const applyIdentidad = () => {
      STATE.identidadFilters = {
        ...STATE.identidadFilters,
        page: 1,
        q: $("#id_q").value,
        departamento: $("#id_depto").value,
        ciudad: $("#id_ciudad").value,
      };
      renderIdentidad();
    };
    $("#id_apply").onclick = applyIdentidad;
    $("#id_depto").onchange = applyIdentidad;
    $("#id_ciudad").onchange = applyIdentidad;
    $("#id_q").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        applyIdentidad();
      }
    });
    $("#id_clear").onclick = () => {
      STATE.identidadFilters = { page: 1, page_size: 20, departamento: "", ciudad: "", q: "" };
      renderIdentidad();
    };
    $("#idPrev").onclick = () => { STATE.identidadFilters.page--; renderIdentidad(); };
    $("#idNext").onclick = () => { STATE.identidadFilters.page++; renderIdentidad(); };

    $("#btnClearIdentidad").onclick = async () => {
      if (!window.confirm("¿Seguro que deseas ELIMINAR TODAS las frases de Identidad Asisfarma? Esta acción es irreversible.")) {
        return;
      }
      const btn = $("#btnClearIdentidad");
      const msgBox = $("#identidadMsg");
      btn.disabled = true;
      const resp = await apiFetch("/api/v1/admin/identidad", { method: "DELETE" });
      const res = await resp.json();
      if (!resp.ok) {
        msgBox.innerHTML = `<div class="alert err">${esc(res.detail || "No se pudieron eliminar las frases.")}</div>`;
        btn.disabled = false;
        return;
      }
      STATE.identidadFilters.page = 1;
      await renderIdentidad();
      const refreshedMsg = $("#identidadMsg");
      if (refreshedMsg) refreshedMsg.innerHTML = `<div class="alert ok">${esc(res.message)}</div>`;
    };
  }

  function buildPostQuery() {
    const p = new URLSearchParams();
    Object.entries(STATE.postFilters).forEach(([k, v]) => {
      if (v !== "" && v !== null && v !== undefined) p.set(k, String(v));
    });
    return p.toString();
  }

  async function openNominadoHistoriasModal(nombre) {
    const modal = $("#detailModal");
    const body = $("#modalBody");
    modal.hidden = false;
    $("#modalTitle").textContent = `Postulaciones recibidas · ${nombre}`;
    body.innerHTML = `<p>Cargando detalle de postulaciones…</p>`;

    const q = new URLSearchParams({ page: "1", page_size: "50", nominado: nombre });
    if (STATE.postFilters.nominado_ciudad) q.set("nominado_ciudad", STATE.postFilters.nominado_ciudad);
    if (STATE.postFilters.nominado_departamento) q.set("nominado_departamento", STATE.postFilters.nominado_departamento);

    const listResp = await apiFetch(`/api/v1/admin/postulaciones?${q.toString()}`);
    const listData = await listResp.json();
    const exactItems = (listData.items || []).filter((it) => it.nominado_nombre === nombre);
    if (!exactItems.length) {
      body.innerHTML = `<p style="color:var(--mut)">No se encontraron postulaciones para este colaborador.</p>`;
      return;
    }

    const details = await Promise.all(
      exactItems.map((it) => apiFetch(`/api/v1/admin/postulaciones/${it.id}`).then((r) => r.json()))
    );
    body.innerHTML = details
      .map(
        (d) => `
      <div class="panel" style="background:var(--soft);margin-bottom:12px">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px">
          <strong>${esc(d.codigo)} · ${esc(fmtDate(d.created_at))}</strong>
          <a class="btn sec" style="padding:4px 10px;min-height:32px;font-size:.82rem" href="/api/v1/admin/postulaciones/${d.id}/pdf">PDF</a>
        </div>
        <p style="margin:0 0 6px;font-size:.9rem"><strong>Postulante:</strong> ${esc(d.postulante_nombre)} (${esc(d.postulante_area)} · ${esc(d.postulante_ciudad)})</p>
        <p style="margin:0;white-space:pre-wrap"><strong>Historia:</strong> ${esc(d.historia)}</p>
        ${d.gracias_opcional ? `<p style="margin:6px 0 0;white-space:pre-wrap"><strong>Gracias a ti, este año pude…</strong> ${esc(d.gracias_opcional)}</p>` : ""}
      </div>
    `
      )
      .join("");
  }

  async function openPostulacionModal(id) {
    const modal = $("#detailModal");
    const body = $("#modalBody");
    modal.hidden = false;
    body.innerHTML = `<p>Cargando detalle…</p>`;
    const resp = await apiFetch(`/api/v1/admin/postulaciones/${id}`);
    const d = await resp.json();
    $("#modalTitle").textContent = `Reconocimiento ${d.codigo}`;
    body.innerHTML = `
      <p><strong>Fecha:</strong> ${esc(fmtDate(d.created_at))}</p>
      <p><strong>Postulante (histórico):</strong> ${esc(d.postulante_nombre)} (${esc(d.postulante_area)} · ${esc(d.postulante_ciudad)})</p>
      <p><strong>Nominado (histórico):</strong> ${esc(d.nominado_nombre)} (${esc(d.nominado_area)} · ${esc(d.nominado_ciudad)})</p>
      <div class="panel" style="background:var(--soft);margin-top:10px">
        <p style="margin:0;white-space:pre-wrap"><strong>Historia:</strong><br>${esc(d.historia)}</p>
        ${d.gracias_opcional ? `<p style="margin-top:8px;white-space:pre-wrap"><strong>Gracias a ti, este año pude…</strong><br>${esc(d.gracias_opcional)}</p>` : ""}
      </div>
      ${d.imagen_url ? `<p style="text-align:center"><img src="${esc(d.imagen_url)}" alt="Imagen asociada" style="max-width:100%;max-height:240px;border-radius:12px"></p>` : ""}
      <p style="font-size:.85rem;color:var(--mut)">
        <strong>Autorizaciones:</strong> Historia real (${d.autorizaciones.historia_real_respeto ? "Sí" : "No"}), Comunicación interna (${d.autorizaciones.autorizacion_comunicacion ? "Sí" : "No"})
      </p>
      <div style="margin-top:14px;display:flex;justify-content:flex-end">
        <a class="btn" href="/api/v1/admin/postulaciones/${d.id}/pdf">Descargar tarjeta PDF</a>
      </div>
    `;
  }

  async function renderColaboradores() {
    const box = $("#adminContent");
    box.innerHTML = `<div class="panel">Cargando colaboradores…</div>`;
    const p = new URLSearchParams();
    Object.entries(STATE.colFilters).forEach(([k, v]) => {
      if (v !== "") p.set(k, String(v));
    });
    const [listResp, impResp] = await Promise.all([
      apiFetch(`/api/v1/admin/colaboradores?${p.toString()}`),
      apiFetch("/api/v1/admin/colaboradores/importaciones"),
    ]);
    const listData = await listResp.json();
    const impHistory = await impResp.json();

    box.innerHTML = `
      <div class="panel">
        <h2>Importación de maestro de colaboradores (Excel .xlsx)</h2>
        <div style="display:flex;gap:12px;flex-wrap:wrap;align-items:center;margin-bottom:12px">
          <a class="btn sec" href="/api/v1/admin/colaboradores/plantilla">Descargar plantilla Excel</a>
          <input id="excelFile" type="file" accept=".xlsx" style="max-width:340px">
          <button type="button" class="btn" id="btnValidateExcel">Validar archivo</button>
          <button type="button" class="btn sec" id="btnClearExcel">Quitar archivo</button>
        </div>
        <div id="importPreviewBox"></div>
      </div>

      <div class="panel">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:10px">
          <h2 style="margin:0">Maestro actual (${listData.total} colaboradores)</h2>
          <button type="button" class="btn sec" id="btnClearMaster" style="color:var(--err);border-color:var(--err)" ${listData.total === 0 ? "disabled" : ""}>Eliminar maestro actual</button>
        </div>
        <div id="masterActionMsg"></div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px">
          <input id="colQ" placeholder="Buscar por nombre o código" value="${esc(STATE.colFilters.q)}" style="max-width:280px">
          <select id="colAct" style="max-width:160px">
            <option value="">Todos</option>
            <option value="true" ${STATE.colFilters.activo === "true" ? "selected" : ""}>Activos</option>
            <option value="false" ${STATE.colFilters.activo === "false" ? "selected" : ""}>Inactivos</option>
          </select>
          <button type="button" class="btn sec" id="colSearchBtn">Buscar</button>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Nombre completo</th><th>Cargo</th><th>Área</th><th>Departamento</th><th>Ciudad</th><th>Estado</th></tr></thead>
            <tbody>
              ${
                listData.items.length
                  ? listData.items
                      .map(
                        (c) => `
                <tr>
                  <td><strong>${esc(c.nombre_completo)}</strong></td>
                  <td>${esc(c.cargo)}</td>
                  <td>${esc(c.area)}</td>
                  <td>${esc(c.departamento)}</td>
                  <td>${esc(c.ciudad)}</td>
                  <td><span class="pill ${c.activo ? "ok" : "err"}">${c.activo ? "ACTIVO" : "INACTIVO"}</span></td>
                </tr>
              `
                      )
                      .join("")
                  : `<tr><td colspan="6" style="text-align:center;color:var(--mut)">Sin colaboradores registrados.</td></tr>`
              }
            </tbody>
          </table>
        </div>
        <div class="pager">
          <span style="color:var(--mut);font-weight:700">Página ${listData.page} de ${Math.max(1, Math.ceil(listData.total / listData.page_size))}</span>
          <div style="display:flex;gap:8px">
            <button type="button" class="btn sec" id="cPrev" ${listData.page <= 1 ? "disabled" : ""}>Anterior</button>
            <button type="button" class="btn sec" id="cNext" ${listData.page * listData.page_size >= listData.total ? "disabled" : ""}>Siguiente</button>
          </div>
        </div>
      </div>

      <div class="panel">
        <h2>Historial reciente de importaciones</h2>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Fecha</th><th>Archivo</th><th>Total</th><th>Nuevos</th><th>Actualizados</th><th>Sin cambios</th><th>Resultado</th></tr></thead>
            <tbody>
              ${
                impHistory.length
                  ? impHistory
                      .map(
                        (i) => `
                <tr>
                  <td>${esc(fmtDate(i.created_at))}</td>
                  <td>${esc(i.nombre_archivo)}</td>
                  <td>${i.total_registros}</td>
                  <td>${i.registros_nuevos}</td>
                  <td>${i.registros_actualizados}</td>
                  <td>${i.registros_sin_cambios}</td>
                  <td><span class="pill ok">${esc(i.resultado)}</span></td>
                </tr>
              `
                      )
                      .join("")
                  : `<tr><td colspan="7" style="text-align:center;color:var(--mut)">Sin importaciones previas.</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </div>
    `;

    $("#colSearchBtn").onclick = () => {
      STATE.colFilters.page = 1;
      STATE.colFilters.q = $("#colQ").value;
      STATE.colFilters.activo = $("#colAct").value;
      renderColaboradores();
    };
    $("#cPrev").onclick = () => { STATE.colFilters.page--; renderColaboradores(); };
    $("#cNext").onclick = () => { STATE.colFilters.page++; renderColaboradores(); };

    $("#btnClearExcel").onclick = () => {
      $("#excelFile").value = "";
      $("#importPreviewBox").innerHTML = "";
    };

    $("#btnClearMaster").onclick = async () => {
      if (!window.confirm("¿Seguro que deseas eliminar el maestro actual de colaboradores? Los colaboradores sin postulaciones se eliminarán y los que tengan historial quedarán inactivos para preservar las postulaciones.")) {
        return;
      }
      const btn = $("#btnClearMaster");
      const msgBox = $("#masterActionMsg");
      btn.disabled = true;
      const resp = await apiFetch("/api/v1/admin/colaboradores/maestro", { method: "DELETE" });
      const res = await resp.json();
      if (!resp.ok) {
        msgBox.innerHTML = `<div class="alert err">${esc(res.detail || "No se pudo limpiar el maestro actual.")}</div>`;
        btn.disabled = false;
        return;
      }
      await renderColaboradores();
      const refreshedMsg = $("#masterActionMsg");
      if (refreshedMsg) {
        refreshedMsg.innerHTML = `<div class="alert ok">${esc(res.message)}</div>`;
      }
    };

    $("#btnValidateExcel").onclick = async () => {
      const f = $("#excelFile").files[0];
      const prev = $("#importPreviewBox");
      if (!f) {
        prev.innerHTML = `<div class="alert err">Selecciona un archivo .xlsx primero.</div>`;
        return;
      }
      if (f.size > MAX_UPLOAD_BYTES) {
        prev.innerHTML = `<div class="alert err">El archivo supera el tamaño máximo permitido de ${MAX_UPLOAD_MB} MB (${fmtBytes(f.size)}).</div>`;
        return;
      }
      prev.innerHTML = `<p>Validando archivo…</p>`;
      const fd = new FormData();
      fd.append("file", f);
      const resp = await apiFetch("/api/v1/admin/colaboradores/importar/validar", { method: "POST", body: fd });
      const res = await resp.json();
      if (!resp.ok) {
        prev.innerHTML = `<div class="alert err">${esc(res.detail || "Error al validar el archivo.")}</div>`;
        return;
      }
      prev.innerHTML = `
        <div class="alert ${res.puede_confirmar ? "ok" : "err"}">
          Total: ${res.total_filas} · Nuevos: ${res.registros_nuevos} · Actualizados: ${res.registros_actualizados} · Sin cambios: ${res.registros_sin_cambios} · Inválidos: ${res.registros_invalidos} · Duplicados: ${res.registros_duplicados}
        </div>
        ${
          res.errores.length
            ? `<div class="table-wrap" style="margin-bottom:10px"><table><thead><tr><th>Fila</th><th>Nombre completo</th><th>Tipo</th><th>Detalle</th></tr></thead><tbody>${res.errores.map((e) => `<tr><td>${e.fila}</td><td>${esc(e.nombre_completo)}</td><td>${esc(e.tipo)}</td><td>${esc(e.mensaje)}</td></tr>`).join("")}</tbody></table></div>`
            : ""
        }
        ${
          res.puede_confirmar
            ? `<button type="button" class="btn" id="btnConfirmImport">Confirmar e importar</button>`
            : `<p style="color:var(--err);font-weight:700">Corrige los errores o duplicados en el Excel antes de confirmar.</p>`
        }
      `;
      if (res.puede_confirmar) {
        $("#btnConfirmImport").onclick = async () => {
          $("#btnConfirmImport").disabled = true;
          const cResp = await apiFetch("/api/v1/admin/colaboradores/importar/confirmar", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ import_token: res.import_token }),
          });
          const cData = await cResp.json();
          if (!cResp.ok) {
            prev.innerHTML = `<div class="alert err">${esc(cData.detail || "Error al confirmar importación.")}</div>`;
            return;
          }
          renderColaboradores();
        };
      }
    };
  }

  async function renderGaleria() {
    const box = $("#adminContent");
    box.innerHTML = `<div class="panel">Cargando galería…</div>`;
    const resp = await apiFetch("/api/v1/admin/galeria");
    const items = await resp.json();
    const cats = [
      "Agradecimiento", "Trabajo en equipo", "Compañerismo", "Liderazgo",
      "Celebración", "Admiración", "Solidaridad", "Compromiso", "Inspiración", "Avatares",
    ];

    box.innerHTML = `
      <div class="panel">
        <h2>Carga masiva de avatares o recursos (múltiples archivos)</h2>
        <div id="galBulkMsg"></div>
        <form id="galBulkForm" class="filters-grid">
          <div><label for="gb_tipo">Tipo</label><select id="gb_tipo"><option value="avatar" selected>Avatar</option><option value="gif">GIF</option><option value="sticker">Sticker</option><option value="ilustracion">Ilustración</option></select></div>
          <div><label for="gb_cat">Categoría</label><select id="gb_cat">${cats.map((c) => `<option value="${esc(c)}" ${c === "Avatares" ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></div>
          <div><label for="gb_org">Origen</label><input id="gb_org" value="Propia Asisfarma"></div>
          <div><label for="gb_lic">Licencia</label><input id="gb_lic" value="Uso corporativo interno"></div>
          <div><label for="gb_files">Archivos (PNG/JPG/GIF, máx. 100)</label><input id="gb_files" type="file" accept="image/png,image/jpeg,image/gif" multiple required></div>
          <div style="display:flex;align-items:end"><button type="submit" class="btn" id="gb_btn">Subir en lote</button></div>
        </form>
        <p style="margin:6px 0 0;font-size:.84rem;color:var(--mut)">El nombre de cada avatar se tomará automáticamente del nombre del archivo.</p>
      </div>

      <div class="panel">
        <h2>Agregar recurso individual a la galería local</h2>
        <div id="galMsg"></div>
        <form id="galForm" class="filters-grid">
          <div><label>Nombre</label><input id="g_nom" required></div>
          <div><label>Tipo</label><select id="g_tipo"><option value="avatar">Avatar</option><option value="ilustracion">Ilustración</option><option value="gif">GIF</option><option value="sticker">Sticker</option></select></div>
          <div><label>Categoría</label><select id="g_cat">${cats.map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join("")}</select></div>
          <div><label>Origen</label><input id="g_org" value="Propia Asisfarma"></div>
          <div><label>Licencia</label><input id="g_lic" value="Uso corporativo interno"></div>
          <div><label>Archivo (PNG/JPG/GIF)</label><input id="g_file" type="file" accept="image/png,image/jpeg,image/gif" required></div>
          <div style="display:flex;align-items:end"><button type="submit" class="btn">Subir recurso</button></div>
        </form>
      </div>
      <div class="panel">
        <h2>Recursos registrados (${items.length})</h2>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Vista</th><th>Nombre</th><th>Tipo</th><th>Categoría</th><th>Licencia</th><th>Estado</th><th>Acción</th></tr></thead>
            <tbody>
              ${items
                .map(
                  (it) => `
                <tr>
                  <td><img src="${esc(it.url)}" alt="${esc(it.nombre)}" style="width:48px;height:48px;object-fit:contain"></td>
                  <td>${esc(it.nombre)}</td>
                  <td>${esc(it.tipo)}</td>
                  <td>${esc(it.categoria)}</td>
                  <td>${esc(it.licencia)}</td>
                  <td><span class="pill ${it.activo ? "ok" : "err"}">${it.activo ? "ACTIVO" : "INACTIVO"}</span></td>
                  <td><button type="button" class="btn sec" data-toggle="${it.id}" data-act="${it.activo}">${it.activo ? "Inhabilitar" : "Habilitar"}</button></td>
                </tr>
              `
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    $("#galBulkForm").onsubmit = async (e) => {
      e.preventDefault();
      const files = $("#gb_files").files;
      const msgBox = $("#galBulkMsg");
      if (!files || !files.length) {
        msgBox.innerHTML = `<div class="alert err">Selecciona uno o más archivos.</div>`;
        return;
      }
      const oversized = Array.from(files).filter((f) => f.size > MAX_UPLOAD_BYTES);
      if (oversized.length) {
        msgBox.innerHTML = `<div class="alert err">Estos archivos superan el máximo permitido de ${MAX_UPLOAD_MB} MB: ${oversized.map((f) => `${esc(f.name)} (${fmtBytes(f.size)})`).join(", ")}.</div>`;
        return;
      }
      const btn = $("#gb_btn");
      btn.disabled = true;
      msgBox.innerHTML = `<p>Subiendo ${files.length} archivo(s)…</p>`;
      const fd = new FormData();
      fd.append("tipo", $("#gb_tipo").value);
      fd.append("categoria", $("#gb_cat").value);
      fd.append("origen", $("#gb_org").value);
      fd.append("licencia", $("#gb_lic").value);
      for (const f of files) {
        fd.append("files", f);
      }
      const r = await apiFetch("/api/v1/admin/galeria/masivo", { method: "POST", body: fd });
      const b = await r.json().catch(() => ({}));
      if (!r.ok) {
        msgBox.innerHTML = `<div class="alert err">${esc(b.detail || "No se pudo completar la carga masiva.")}</div>`;
        btn.disabled = false;
        return;
      }
      await renderGaleria();
      const refreshedMsg = $("#galBulkMsg");
      if (refreshedMsg) {
        const failHtml = b.failed && b.failed.length
          ? `<ul style="margin:6px 0 0;padding-left:18px">${b.failed.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`
          : "";
        refreshedMsg.innerHTML = `<div class="alert ${b.failed && b.failed.length ? "warn" : "ok"}">${esc(b.message)}${failHtml}</div>`;
      }
    };

    $("#galForm").onsubmit = async (e) => {
      e.preventDefault();
      const file = $("#g_file").files[0];
      if (!file) {
        $("#galMsg").innerHTML = `<div class="alert err">Selecciona una imagen primero.</div>`;
        return;
      }
      if (file.size > MAX_UPLOAD_BYTES) {
        $("#galMsg").innerHTML = `<div class="alert err">El archivo supera el tamaño máximo permitido de ${MAX_UPLOAD_MB} MB (${fmtBytes(file.size)}).</div>`;
        return;
      }
      const fd = new FormData();
      fd.append("nombre", $("#g_nom").value);
      fd.append("tipo", $("#g_tipo").value);
      fd.append("categoria", $("#g_cat").value);
      fd.append("origen", $("#g_org").value);
      fd.append("licencia", $("#g_lic").value);
      fd.append("file", file);
      const r = await apiFetch("/api/v1/admin/galeria", { method: "POST", body: fd });
      if (!r.ok) {
        const b = await r.json().catch(() => ({}));
        $("#galMsg").innerHTML = `<div class="alert err">${esc(b.detail || "No se pudo subir el recurso.")}</div>`;
        return;
      }
      renderGaleria();
    };

    box.querySelectorAll("[data-toggle]").forEach((btn) => {
      btn.onclick = async () => {
        const id = btn.dataset.toggle;
        const curr = btn.dataset.act === "true";
        await apiFetch(`/api/v1/admin/galeria/${id}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ activo: !curr }),
        });
        renderGaleria();
      };
    });
  }

  async function renderQR() {
    const box = $("#adminContent");
    box.innerHTML = `<div class="panel">Generando código QR…</div>`;
    const resp = await apiFetch("/api/v1/admin/qr");
    const data = await resp.json();

    box.innerHTML = `
      <div class="panel" style="text-align:center">
        <h2>Código QR del formulario público</h2>
        <p style="color:var(--mut)">URL configurada (<code>PUBLIC_BASE_URL</code>): <strong>${esc(data.url)}</strong></p>
        <p><img class="qr-preview" src="${esc(data.png_data_url)}" alt="Código QR de IMPULSO"></p>
        <div style="display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin-top:14px">
          <button type="button" class="btn" id="copyQrUrl">Copiar enlace</button>
          <a class="btn sec" href="/api/v1/admin/qr/png">Descargar PNG alta resolución</a>
          <a class="btn sec" href="/api/v1/admin/qr/pdf">Descargar PDF imprimible</a>
          <button type="button" class="btn sec" id="printQr">Imprimir</button>
        </div>
        <p id="qrCopied" style="color:var(--ok);font-weight:700" hidden>Enlace copiado al portapapeles.</p>
      </div>
    `;
    $("#copyQrUrl").onclick = async () => {
      try {
        await navigator.clipboard.writeText(data.url);
        $("#qrCopied").hidden = false;
      } catch {}
    };
    $("#printQr").onclick = () => window.print();
  }

  function renderRespaldos() {
    const box = $("#adminContent");
    box.innerHTML = `
      <div class="panel">
        <h2>Copias de seguridad manuales</h2>
        <div class="alert warn">
          Advertencia: el respaldo contiene información personal de colaboradores, historias y fotografías cargadas. Almacénalo de manera segura fuera del servidor.
        </div>
        <p style="color:var(--mut)">Incluye copia consistente de SQLite, archivos cargados, galería local, plantillas y manifiesto SHA-256.</p>
        <div id="bkMsg"></div>
        <button type="button" class="btn" id="btnBackup">Generar respaldo</button>
      </div>
    `;
    $("#btnBackup").onclick = async () => {
      const btn = $("#btnBackup");
      btn.disabled = true;
      btn.textContent = "Generando respaldo…";
      $("#bkMsg").innerHTML = "";
      try {
        const resp = await apiFetch("/api/v1/admin/backup", { method: "POST" });
        if (!resp.ok) {
          const b = await resp.json().catch(() => ({}));
          $("#bkMsg").innerHTML = `<div class="alert err">${esc(b.detail || "No se pudo generar el respaldo.")}</div>`;
          return;
        }
        const disp = resp.headers.get("Content-Disposition") || "";
        const m = disp.match(/filename="?([^"]+)"?/);
        const fname = m ? m[1] : "IMPULSO_BACKUP.zip";
        const blob = await resp.blob();
        const u = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = u;
        a.download = fname;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(u), 2500);
        $("#bkMsg").innerHTML = `<div class="alert ok">Respaldo generado y descargado: ${esc(fname)}</div>`;
      } finally {
        btn.disabled = false;
        btn.textContent = "Generar respaldo";
      }
    };
  }

  async function renderConfiguracion() {
    const box = $("#adminContent");
    const audResp = await apiFetch("/api/v1/admin/auditoria?limit=30");
    const aud = await audResp.json();

    box.innerHTML = `
      <div class="panel" style="max-width:520px">
        <h2>Cambiar contraseña administrativa</h2>
        <div id="pwMsg"></div>
        <form id="pwForm">
          <div style="margin-bottom:10px"><label>Contraseña actual</label><input id="pwCurr" type="password" required></div>
          <div style="margin-bottom:12px"><label>Nueva contraseña (mín. 10 caracteres)</label><input id="pwNew" type="password" minlength="10" required></div>
          <button type="submit" class="btn">Actualizar contraseña</button>
        </form>
      </div>
      <div class="panel">
        <h2>Auditoría técnica reciente</h2>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Fecha</th><th>Evento</th><th>Detalle</th><th>IP</th></tr></thead>
            <tbody>
              ${aud.map((a) => `<tr><td>${esc(fmtDate(a.created_at))}</td><td><code>${esc(a.evento)}</code></td><td>${esc(a.detalle)}</td><td>${esc(a.ip_origen)}</td></tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    $("#pwForm").onsubmit = async (e) => {
      e.preventDefault();
      const resp = await apiFetch("/api/v1/admin/password", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          current_password: $("#pwCurr").value,
          new_password: $("#pwNew").value,
        }),
      });
      const b = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        $("#pwMsg").innerHTML = `<div class="alert err">${esc(b.detail || "No se pudo cambiar la contraseña.")}</div>`;
        return;
      }
      $("#pwMsg").innerHTML = `<div class="alert ok">${esc(b.message)}</div>`;
      $("#pwForm").reset();
    };
  }

  init();
})();
