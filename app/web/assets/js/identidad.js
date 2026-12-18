(() => {
  "use strict";

  const $ = (sel) => document.querySelector(sel);
  const esc = (s) =>
    String(s ?? "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[c]));

  const FRASE_MIN = 1;
  const FRASE_MAX = 20;
  const INSP_MIN = 10;
  const INSP_MAX = 500;

  function genIdempotencyKey() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID();
    }
    return "idn-" + Date.now() + "-" + Math.random().toString(36).slice(2, 12);
  }

  function createInitialState() {
    return {
      view: "home", // "home" | "form" | "done"
      colaborador: null,
      colaboradorQuery: "",
      alreadyParticipatedMsg: "",
      frase: "",
      inspiracion: "",
      err: {},
      fail: "",
      sending: false,
      last: null,
      idempotencyKey: genIdempotencyKey(),
    };
  }

  let S = createInitialState();

  function go(view, focusSel) {
    S.view = view;
    S.err = {};
    S.fail = "";
    render();
    window.scrollTo({ top: 0 });
    const target = focusSel && document.querySelector(focusSel);
    if (target) target.focus({ preventScroll: false });
  }

  function topBarHTML() {
    return `
      <header class="idn-topbar">
        <div class="idn-topbar-inner">
          <img class="idn-tb-asis" src="/assets/logos/asisfarma.png?v=20261201o" alt="AsisFarma">
          <span class="idn-tb-sep" aria-hidden="true"></span>
          <div class="idn-tb-imp-wrap">
            <span class="idn-tb-brand">IDENTIDAD ASISFARMA</span>
            <span class="idn-accent-bar" aria-hidden="true"></span>
          </div>
        </div>
      </header>
    `;
  }

  function completedCount() {
    let n = 0;
    if (S.colaborador && !S.alreadyParticipatedMsg) n++;
    if (S.frase.trim().length >= FRASE_MIN) n++;
    if (S.inspiracion.trim().length >= INSP_MIN) n++;
    return n;
  }

  function render() {
    const app = $("#app");
    const v = S.view;

    if (v === "home") {
      app.innerHTML = `
        <section class="identidad-landing">
          <button
            type="button"
            class="identidad-flyer-btn"
            id="start"
            aria-label="Haz clic para ingresar a postular tu frase en Identidad AsisFarma"
          >
            <img
              src="/assets/images/identidad_asisfarma_banner.jpg?v=20261218j"
              alt="AsisFarma - ¡Tu voz puede inspirar a toda AsisFarma! Postula tu frase en la plataforma"
            >
          </button>
          <p class="identidad-hint">Haz clic en la imagen para ingresar y postular tu frase institucional</p>
        </section>
      `;
      $("#start").onclick = () => go("form", "#ac_input");
      return;
    }

    if (v === "form") {
      const sel = S.colaborador;
      const doneN = completedCount();
      const pct = Math.round((doneN / 3) * 100);
      const searchIcon = `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>`;

      app.innerHTML = `
        <section class="idn-page">
          ${topBarHTML()}
          <div class="idn-card-wrap">
            <form class="idn-card" id="idnForm" novalidate>
              <h1 class="idn-title">Postula tu consigna institucional</h1>
              <span class="idn-title-bar" aria-hidden="true"></span>
              <p class="idn-sub">Crea una frase corta, poderosa y que inspire.</p>

              <div class="idn-prog-row">
                <div class="idn-prog-track"><div class="idn-prog-fill" id="idnProgFill" style="width:${pct}%"></div></div>
                <span class="idn-prog-sep" aria-hidden="true">|</span>
                <span class="idn-prog-txt">Completa los campos para postular tu frase</span>
                <span class="idn-prog-sep" aria-hidden="true">|</span>
                <strong class="idn-prog-count" id="idnProgCount">${doneN}/3 campos completados</strong>
              </div>

              <div class="idn-field">
                <label for="ac_input">Dime quién eres</label>
                <div class="idn-search-wrap ac-wrap">
                  <span class="idn-search-ico">${searchIcon}</span>
                  <input
                    id="ac_input"
                    type="text"
                    autocomplete="off"
                    placeholder="Busca y selecciona tu nombre"
                    value="${esc(sel ? sel.nombre_completo : S.colaboradorQuery)}"
                    aria-autocomplete="list"
                    aria-expanded="false"
                    aria-controls="ac_list"
                    aria-describedby="e_col"
                    ${S.err.col ? 'aria-invalid="true"' : ""}
                  >
                  <span class="ac-status" id="ac_status" hidden>Buscando…</span>
                  <ul class="ac-list" id="ac_list" role="listbox" hidden></ul>
                </div>
                <p class="e" id="e_col" role="alert">${esc(S.err.col || "")}</p>
                <div class="note" id="ac_notfound" hidden style="margin-top:6px">
                  No encontramos coincidencias activas con ese nombre. Verifica la escritura o contacta al administrador para revisar el maestro de colaboradores.
                </div>
                ${
                  S.alreadyParticipatedMsg
                    ? `<div class="banner" role="alert" style="margin-top:8px">${esc(S.alreadyParticipatedMsg)}</div>`
                    : ""
                }
              </div>

              <div class="idn-two-col">
                <div class="idn-field">
                  <label for="ro_area">Área</label>
                  <input id="ro_area" type="text" readonly class="idn-ro" value="${esc(sel ? sel.area : "-")}">
                </div>
                <div class="idn-field">
                  <label for="ro_ciudad">Ciudad</label>
                  <input id="ro_ciudad" type="text" readonly class="idn-ro" value="${esc(sel ? sel.ciudad : "-")}">
                </div>
              </div>

              <div class="idn-field">
                <label for="fraseInput">Tu consigna institucional</label>
                <div class="idn-ta-wrap">
                  <textarea
                    id="fraseInput"
                    maxlength="${FRASE_MAX}"
                    placeholder="Escribe una frase que inspire y nos una como equipo."
                    aria-describedby="e_frase c_frase"
                    ${S.err.frase ? 'aria-invalid="true"' : ""}
                  >${esc(S.frase)}</textarea>
                  <span class="idn-ta-count" id="c_frase">${S.frase.length}/${FRASE_MAX} caracteres</span>
                </div>
                <p class="e" id="e_frase" role="alert">${esc(S.err.frase || "")}</p>
              </div>

              <div class="idn-field">
                <label for="inspInput">¿Qué te inspiró y por qué tu frase debería ganar?</label>
                <div class="idn-ta-wrap">
                  <textarea
                    id="inspInput"
                    maxlength="${INSP_MAX}"
                    placeholder="Cuéntanos qué significa tu frase y cómo representa a AsisFarma."
                    aria-describedby="e_insp c_insp"
                    ${S.err.insp ? 'aria-invalid="true"' : ""}
                  >${esc(S.inspiracion)}</textarea>
                  <span class="idn-ta-count" id="c_insp">${S.inspiracion.length}/${INSP_MAX} caracteres</span>
                </div>
                <p class="e" id="e_insp" role="alert">${esc(S.err.insp || "")}</p>
              </div>

              <p class="idn-travel-note">Quien proponga la frase ganadora participará por un viaje.</p>

              ${S.fail ? `<div class="banner" role="alert" style="margin-bottom:12px">${esc(S.fail)}</div>` : ""}

              <button
                type="submit"
                class="idn-submit-btn"
                id="sendBtn"
                ${S.sending || S.alreadyParticipatedMsg ? "disabled" : ""}
              >${S.sending ? "Enviando…" : "Postular mi frase"}</button>
            </form>
          </div>
        </section>
      `;
      bindForm();
      return;
    }

    if (v === "done") {
      const r = S.last;
      app.innerHTML = `
        <section class="idn-page">
          ${topBarHTML()}
          <div class="idn-card-wrap">
            <div class="idn-card" style="text-align:center">
              <h1 class="idn-title">¡Gracias por aportar tu voz a AsisFarma!</h1>
              <span class="idn-title-bar" style="margin:8px auto 12px" aria-hidden="true"></span>
              <p>Tu consigna institucional quedó registrada definitivamente.</p>
              <div class="code-pill">Código: ${esc(r.codigo)}</div>
              <div class="note" style="margin:16px 0">
                <strong>Colaborador:</strong> ${esc(r.colaborador_nombre)} (${esc(r.colaborador_area)} · ${esc(r.colaborador_ciudad)})<br><br>
                <strong>Tu consigna:</strong> "${esc(r.frase)}"<br><br>
                <strong>Inspiración:</strong> ${esc(r.inspiracion)}
              </div>
              <button type="button" class="idn-submit-btn" id="goHomeBtn">Volver al inicio</button>
            </div>
          </div>
        </section>
      `;
      $("#goHomeBtn").onclick = () => {
        S = createInitialState();
        render();
      };
    }
  }

  function updateProgressUI() {
    const doneN = completedCount();
    const fill = $("#idnProgFill");
    const cnt = $("#idnProgCount");
    if (fill) fill.style.width = `${Math.round((doneN / 3) * 100)}%`;
    if (cnt) cnt.textContent = `${doneN}/3 campos completados`;
  }

  function bindForm() {
    const input = $("#ac_input");
    const list = $("#ac_list");
    const status = $("#ac_status");
    const notFound = $("#ac_notfound");
    const errEl = $("#e_col");

    let debounceTimer = null;
    let activeAbort = null;
    let results = [];
    let activeIndex = -1;

    function hideList() {
      list.hidden = true;
      input.setAttribute("aria-expanded", "false");
      activeIndex = -1;
    }

    async function selectItem(item) {
      S.colaborador = item;
      S.colaboradorQuery = item.nombre_completo;
      S.err.col = "";
      S.alreadyParticipatedMsg = "";
      hideList();
      try {
        const resp = await fetch(`/api/v1/identidad/estado/${encodeURIComponent(item.public_id)}`);
        const chk = await resp.json();
        if (!resp.ok) {
          S.alreadyParticipatedMsg = chk.detail || "No fue posible validar tu estado de participación.";
        } else if (chk.ya_participo) {
          S.alreadyParticipatedMsg = chk.mensaje;
        }
      } catch {
        S.alreadyParticipatedMsg = "Error de conexión al verificar tu participación.";
      }
      render();
    }

    function renderResults() {
      if (!results.length) {
        list.innerHTML = "";
        hideList();
        return;
      }
      list.innerHTML = results
        .map(
          (item, idx) => `
          <li class="ac-item ${idx === activeIndex ? "active" : ""}" role="option" aria-selected="${idx === activeIndex}" data-idx="${idx}">
            <span class="ac-name">${esc(item.nombre_completo)}</span>
            <span class="ac-meta">${esc(item.area)} · ${esc(item.ciudad)}</span>
          </li>
        `
        )
        .join("");
      list.hidden = false;
      input.setAttribute("aria-expanded", "true");
      list.querySelectorAll(".ac-item").forEach((li) => {
        li.addEventListener("mousedown", (e) => {
          e.preventDefault();
          selectItem(results[Number(li.dataset.idx)]);
        });
      });
    }

    input.addEventListener("input", () => {
      const q = input.value;
      S.colaboradorQuery = q;
      if (S.colaborador && q.trim() !== S.colaborador.nombre_completo) {
        S.colaborador = null;
        S.alreadyParticipatedMsg = "";
        $("#ro_area").value = "-";
        $("#ro_ciudad").value = "-";
        $("#sendBtn").disabled = false;
        updateProgressUI();
      }
      errEl.textContent = "";
      notFound.hidden = true;

      clearTimeout(debounceTimer);
      if (q.trim().length < 3) {
        if (activeAbort) activeAbort.abort();
        status.hidden = true;
        hideList();
        return;
      }

      debounceTimer = setTimeout(async () => {
        if (activeAbort) activeAbort.abort();
        activeAbort = new AbortController();
        status.hidden = false;
        try {
          const resp = await fetch(`/api/v1/colaboradores/buscar?q=${encodeURIComponent(q.trim())}`, {
            signal: activeAbort.signal,
          });
          if (!resp.ok) {
            results = [];
            hideList();
            return;
          }
          const data = await resp.json();
          results = data.items || [];
          activeIndex = -1;
          if (!results.length) {
            hideList();
            notFound.hidden = false;
          } else {
            notFound.hidden = true;
            renderResults();
          }
        } catch (err) {
          if (err.name !== "AbortError") errEl.textContent = "Error de conexión al buscar colaboradores.";
        } finally {
          status.hidden = true;
        }
      }, 300);
    });

    input.addEventListener("keydown", (e) => {
      if (list.hidden || !results.length) return;
      if (e.key === "ArrowDown") {
        e.preventDefault();
        activeIndex = (activeIndex + 1) % results.length;
        renderResults();
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        activeIndex = (activeIndex - 1 + results.length) % results.length;
        renderResults();
      } else if (e.key === "Enter" && activeIndex >= 0) {
        e.preventDefault();
        selectItem(results[activeIndex]);
      } else if (e.key === "Escape") {
        hideList();
      }
    });
    input.addEventListener("blur", () => setTimeout(hideList, 150));

    $("#fraseInput").oninput = (e) => {
      S.frase = e.target.value;
      $("#c_frase").textContent = `${S.frase.length}/${FRASE_MAX} caracteres`;
      updateProgressUI();
    };
    $("#inspInput").oninput = (e) => {
      S.inspiracion = e.target.value;
      $("#c_insp").textContent = `${S.inspiracion.length}/${INSP_MAX} caracteres`;
      updateProgressUI();
    };

    $("#idnForm").onsubmit = async (e) => {
      e.preventDefault();
      if (S.sending) return;

      const errs = {};
      if (!S.colaborador) errs.col = "Debes buscar y seleccionar tu nombre de la lista.";
      const cleanFrase = S.frase.trim().replace(/\s+/g, " ");
      if (cleanFrase.length < FRASE_MIN) errs.frase = "Escribe tu consigna institucional.";
      else if (cleanFrase.length > FRASE_MAX) errs.frase = `La consigna no puede superar los ${FRASE_MAX} caracteres.`;
      const cleanInsp = S.inspiracion.trim().replace(/\s+/g, " ");
      if (cleanInsp.length < INSP_MIN) errs.insp = `Cuéntanos un poco más (mínimo ${INSP_MIN} caracteres).`;

      S.err = errs;
      $("#e_col").textContent = errs.col || "";
      $("#e_frase").textContent = errs.frase || "";
      $("#e_insp").textContent = errs.insp || "";
      if (Object.keys(errs).length || S.alreadyParticipatedMsg) {
        if (errs.col) $("#ac_input").focus();
        else if (errs.frase) $("#fraseInput").focus();
        else if (errs.insp) $("#inspInput").focus();
        return;
      }

      S.sending = true;
      S.fail = "";
      render();

      try {
        const resp = await fetch("/api/v1/identidad", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            colaborador_public_id: S.colaborador.public_id,
            frase: cleanFrase,
            inspiracion: cleanInsp,
            clave_idempotencia: S.idempotencyKey,
          }),
        });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok) {
          S.fail = data.detail || "No se pudo registrar tu consigna. Intenta de nuevo.";
          S.sending = false;
          render();
          return;
        }
        S.last = data;
        S.sending = false;
        go("done");
      } catch {
        S.fail = "Error de conexión al enviar tu consigna.";
        S.sending = false;
        render();
      }
    };
  }

  render();
})();
