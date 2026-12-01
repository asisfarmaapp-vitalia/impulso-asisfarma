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

  const RULE =
    "Las historias serán revisadas por un comité, considerando su conexión con los valores de Asisfarma.";

  const STORY_MIN = 80;
  const STORY_MAX = 1200;
  const THANKS_MAX = 500;
  const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;

  function genIdempotencyKey() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID();
    }
    return "imp-" + Date.now() + "-" + Math.random().toString(36).slice(2, 12);
  }

  function createInitialState() {
    return {
      view: "home",
      postulante: null, // { public_id, nombre_completo, area, ciudad }
      nominado: null,
      postulanteQuery: "",
      nominadoQuery: "",
      story: "",
      thanks: "",
      real: false,
      consent: false,
      imageMode: "none", // "none" | "upload" | "avatar" | "ilustracion" | "gif"
      photoFile: null,
      photoPreviewUrl: null,
      galleryItem: null, // { public_id, tipo, categoria, nombre, url }
      galleryData: null, // { categorias, items }
      galleryCategory: "Todas",
      giphyQuery: "",
      giphyItems: null,
      giphyEnabled: true,
      giphyProvider: "",
      giphySelectedId: null,
      idempotencyKey: genIdempotencyKey(),
      err: {},
      sending: false,
      fail: "",
      pdfError: "",
      last: null,
      showCard: false,
    };
  }

  let S = createInitialState();

  function headHTML() {
    return `
      <img class="asis" src="/assets/logos/asisfarma.png?v=20261201o" alt="Asisfarma, una dosis de vida">
      <img class="imp" src="/assets/logos/impulso.png" alt="IMPULSO">
      <p class="slogan">Una dosis de vida para seguir alcanzando metas, juntos.</p>
    `;
  }

  function progHTML(step) {
    return `
      <div class="prog" role="group" aria-label="Progreso">
        <span class="bar on"></span>
        <span class="bar ${step >= 2 ? "on" : ""}"></span>
        <span class="bar ${step >= 3 ? "on" : ""}"></span>
        <span class="bar ${step >= 4 ? "on" : ""}"></span>
        <span>Paso ${step} de 4</span>
      </div>
    `;
  }

  function go(view, focusSel) {
    S.view = view;
    S.err = {};
    S.fail = "";
    render();
    window.scrollTo({ top: 0 });
    const target = focusSel && document.querySelector(focusSel);
    if (target) {
      target.focus({ preventScroll: false });
    } else {
      const h = document.querySelector("h1, h2");
      if (h) {
        h.tabIndex = -1;
        h.focus({ preventScroll: true });
      }
    }
  }

  function extract(text, maxLen) {
    const clean = (text || "").trim().replace(/\s+/g, " ");
    if (clean.length <= maxLen) return clean;
    const cut = clean.lastIndexOf(" ", maxLen);
    return clean.slice(0, cut > 40 ? cut : maxLen) + "…";
  }

  function cardHTML(data) {
    const targetName = data ? data.nominado_nombre : S.nominado?.nombre_completo || "";
    const targetMeta = data
      ? `${data.nominado_area} · ${data.nominado_ciudad}`
      : S.nominado
        ? `${S.nominado.area} · ${S.nominado.ciudad}`
        : "";
    const senderName = data ? data.postulante_nombre : S.postulante?.nombre_completo || "";
    const storyText = data ? data.historia : S.story.trim();
    const thanksText = data ? data.gracias_opcional : S.thanks.trim();

    let imgSrc = null;
    if (!data) {
      if (S.imageMode === "upload" && S.photoPreviewUrl) imgSrc = S.photoPreviewUrl;
      else if (["avatar", "ilustracion", "gif"].includes(S.imageMode) && S.galleryItem) imgSrc = S.galleryItem.url;
    } else if (S.lastImagePreview) {
      imgSrc = S.lastImagePreview;
    }

    const laurelSVG = (flip = false) => `
      <svg class="rec-laurel ${flip ? "flip" : ""}" viewBox="0 0 48 64" width="38" height="50" aria-hidden="true">
        <path d="M36 58C20 50 12 35 14 14" fill="none" stroke="#D4A237" stroke-width="2.4" stroke-linecap="round"/>
        <path d="M14 14c-6 1-10-3-8-8 5 0 9 3 8 8zm-1 10c-7 0-10-4-8-9 5 1 9 4 8 9zm1 10c-7 0-10-5-7-9 5 1 9 4 7 9zm4 9c-7 1-10-3-7-8 5 1 8 4 7 8zm6 8c-6 2-10-1-7-7 5 1 8 3 7 7z" fill="#D4A237"/>
        <path d="M16 18c5-4 10-3 11 2-5 3-9 2-11-2zm0 10c5-3 10-2 11 3-5 2-9 1-11-3zm3 10c5-3 10-1 10 4-5 2-9 0-10-4zm5 8c5-2 10 0 9 5-5 1-8-1-9-5z" fill="#E3B954"/>
      </svg>
    `;

    const pinSVG = `<svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor" aria-hidden="true"><path d="M12 2a7 7 0 0 0-7 7c0 5.25 7 13 7 13s7-7.75 7-13a7 7 0 0 0-7-7zm0 9.5A2.5 2.5 0 1 1 14.5 9 2.5 2.5 0 0 1 12 11.5z"/></svg>`;
    const heartSVG = `<svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="#007FA3" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 21s-7-4.5-9.2-8.7C1.2 9.1 2.9 5 6.8 5c2.1 0 3.7 1.1 5.2 2.8C13.5 6.1 15.1 5 17.2 5c3.9 0 5.6 4.1 4 7.3C19 16.5 12 21 12 21z"/></svg>`;

    return `
      <article class="card rec-card" aria-label="Tarjeta de agradecimiento">
        <svg class="rec-wave-tl" viewBox="0 0 240 130" preserveAspectRatio="none" aria-hidden="true">
          <path d="M0 0h210C150 22 72 64 0 120Z" fill="#00549F"/>
          <path d="M0 0h165C110 26 55 58 0 100Z" fill="#00AFD9" opacity="0.65"/>
          <path d="M210 0C148 22 70 64 0 120" fill="none" stroke="#D4A237" stroke-width="4"/>
        </svg>
        <svg class="rec-wave-tr" viewBox="0 0 240 130" preserveAspectRatio="none" aria-hidden="true">
          <path d="M240 0H30C90 22 168 64 240 120Z" fill="#00549F"/>
          <path d="M240 0H75C130 26 185 58 240 100Z" fill="#00AFD9" opacity="0.65"/>
          <path d="M30 0C92 22 170 64 240 120" fill="none" stroke="#D4A237" stroke-width="4"/>
        </svg>

        <div class="rec-inner">
          <img class="rec-asis" src="/assets/logos/asisfarma.png?v=20261201r" alt="Asisfarma">
          <div class="rec-laurel-row">
            ${laurelSVG(false)}
            <img class="logo" src="/assets/logos/impulso.png?v=20261201r" alt="IMPULSO">
            ${laurelSVG(true)}
          </div>

          <div class="rec-badge">★ RECONOCIMIENTO ESPECIAL ★</div>

          <div class="rec-thanks-label"><span>GRACIAS A TI</span></div>
          <div class="nm">${esc(targetName)}</div>
          ${targetMeta ? `<div class="rec-loc-pill">${pinSVG}<span>${esc(targetMeta)}</span></div>` : ""}

          <div class="rec-body ${imgSrc ? "has-img" : ""}">
            ${imgSrc ? `<div class="rec-media"><img class="ph" src="${esc(imgSrc)}" alt="Imagen compartida con el reconocimiento"></div>` : ""}
            <div class="rec-texts">
              <div class="rec-quote-box">
                <span class="rec-qmark open" aria-hidden="true">“</span>
                <blockquote>${esc(storyText)}</blockquote>
                <span class="rec-qmark close" aria-hidden="true">”</span>
              </div>
              ${
                thanksText
                  ? `<div class="rec-extra-box">
                      <div class="rec-extra-icon">${heartSVG}</div>
                      <div class="rec-extra-content">
                        <strong>Gracias a ti, este año pude…</strong>
                        <p>${esc(thanksText)}</p>
                      </div>
                    </div>`
                  : ""
              }
            </div>
          </div>

          <div class="rec-sig">
            <div class="rec-sig-pre">Con gratitud,</div>
            <div class="rec-sig-name"><span>${esc(senderName)}</span></div>
          </div>
        </div>

        <div class="rec-footer-wave">
          <svg class="rec-wave-bot" viewBox="0 0 800 90" preserveAspectRatio="none" aria-hidden="true">
            <path d="M0 32C180 6 390 52 800 12V90H0Z" fill="#00AFD9"/>
            <path d="M0 44C210 18 430 58 800 22V90H0Z" fill="#00549F"/>
            <path d="M0 32C180 6 390 52 800 12" fill="none" stroke="#D4A237" stroke-width="4.5"/>
          </svg>
          <p class="rec-footer-slogan">Una dosis de vida para seguir alcanzando metas, juntos.</p>
        </div>
      </article>
    `;
  }

  function render() {
    const app = $("#app");
    const ill = $("#ill");
    const v = S.view;
    ill.classList.toggle("small", v !== "home");

    if (v === "home") {
      ill.hidden = true;
      const handshakeIcon = `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 17l-1.5 1.5a2.1 2.1 0 0 1-3-3L9 13l-2-2a2.1 2.1 0 0 1 3-3l2 2 2-2a2.1 2.1 0 0 1 3 3l-2 2 2.5 2.5a2.1 2.1 0 0 1-3 3L13 17"/><path d="M2 12l4-4 3 3M22 12l-4-4-3 3"/></svg>`;
      const teamIcon = `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17 21v-2a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v2"/><circle cx="10" cy="7" r="3.5"/><path d="M22 21v-2a3.5 3.5 0 0 0-3-3.4"/><path d="M16.5 3.8a3.5 3.5 0 0 1 0 6.8"/></svg>`;
      const starIcon = `<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>`;
      const sendIcon = `<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true"><path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/></svg>`;
      const raysSVG = (flip = false) => `<svg class="home-rays ${flip ? "flip" : ""}" viewBox="0 0 26 26" width="24" height="24" aria-hidden="true"><path d="M22 7L12 10M24 13L13 13M22 19L12 16" stroke="#F4C430" stroke-width="3" stroke-linecap="round"/></svg>`;
      const trophySVG = `<svg class="home-trophy" viewBox="0 0 92 84" width="88" height="80" aria-hidden="true"><ellipse cx="44" cy="42" rx="34" ry="27" fill="#FFFFFF" stroke="#00549F" stroke-width="2.2"/><path d="M25 63 L17 75 L34 67 Z" fill="#FFFFFF" stroke="#00549F" stroke-width="2.2" stroke-linejoin="round"/><path d="M32 25h24v14a12 12 0 0 1-24 0V25z" fill="#F4B400" stroke="#D99B00" stroke-width="1.5"/><path d="M32 29h-6a5 5 0 0 0 0 10h6M56 29h6a5 5 0 0 1 0 10h-6" fill="none" stroke="#F4B400" stroke-width="3"/><rect x="41" y="50" width="6" height="7" fill="#D99B00"/><rect x="34" y="56" width="20" height="5" rx="2" fill="#D99B00"/><polygon points="44 29 46 33 50.5 33.7 47.2 36.8 48 41.2 44 39.1 40 41.2 40.8 36.8 37.5 33.7 42 33" fill="#B87400"/><path d="M74 16l8-6M78 24l10-1" stroke="#F4C430" stroke-width="3" stroke-linecap="round"/></svg>`;
      const heartSVG = `<svg class="home-heart" viewBox="0 0 56 48" width="52" height="44" fill="none" aria-hidden="true"><path d="M24 41s-13-8.2-16.8-15.8C4.3 19.5 7.5 11.5 14.7 11.5c3.8 0 6.8 2 9.3 5.1 2.5-3.1 5.5-5.1 9.3-5.1 7.2 0 10.4 8 7.5 13.7C37 32.8 24 41 24 41z" stroke="#00549F" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/><path d="M40 8l6-5M44 15l8-1" stroke="#F4C430" stroke-width="2.8" stroke-linecap="round"/></svg>`;
      const cursorSVG = `<svg class="home-cursor" viewBox="0 0 32 32" width="28" height="28" aria-hidden="true"><path d="M12 4v14l3.6-3.2 2.9 6.5 2.5-1.1-2.9-6.5L23 13z" fill="#FFFFFF" stroke="#16324F" stroke-width="1.6" stroke-linejoin="round"/><path d="M7 8L4 5M12 3V0M17 5l3-3" stroke="#16324F" stroke-width="1.6" stroke-linecap="round"/></svg>`;

      app.innerHTML = `
        <section class="home-hero">
          <svg class="home-corner-tl" viewBox="0 0 280 130" preserveAspectRatio="none" aria-hidden="true">
            <path d="M0 0h255C180 26 92 66 0 116Z" fill="#00549F"/>
            <path d="M0 0h195C130 30 66 62 0 98Z" fill="#00AFD9" opacity="0.72"/>
            <path d="M255 0C180 26 92 66 0 116" fill="none" stroke="#7BB62D" stroke-width="5"/>
          </svg>
          <svg class="home-corner-tr" viewBox="0 0 260 120" preserveAspectRatio="none" aria-hidden="true">
            <path d="M260 0H30C105 24 180 58 260 102Z" fill="#00AFD9" opacity="0.22"/>
          </svg>

          <div class="wrap home-wrap">
            ${headHTML()}

            <div class="home-stage">
              ${trophySVG}
              <div class="home-highlight-row">
                ${raysSVG(false)}
                <span class="home-highlight">Todos tenemos a alguien que nos impulsa</span>
                ${raysSVG(true)}
              </div>
              <div class="home-title-row">
                <h1 class="home-title">¿Qué compañero te impulsa<br>a crecer y alcanzar nuevas metas?</h1>
                ${heartSVG}
              </div>
            </div>

            <ul class="home-points" aria-label="Motivos para reconocer">
              <li>
                <span class="hp-ico">${handshakeIcon}</span>
                <span>Esa persona que <strong>comparte sus conocimientos</strong> y contribuye a tu crecimiento personal y profesional.</span>
              </li>
              <li>
                <span class="hp-ico">${teamIcon}</span>
                <span>Quien te brinda su <strong>apoyo y colaboración</strong> para superar los retos del día a día.</span>
              </li>
              <li>
                <span class="hp-ico">${starIcon}</span>
                <span>Quien, con su <strong>actitud positiva, compromiso y compañerismo</strong>, fortalece nuestro equipo y hace la diferencia.</span>
              </li>
            </ul>

            <p class="home-cta-pre">Hoy es tu oportunidad de decirle:</p>
            <div class="home-ribbon-row">
              ${raysSVG(false)}
              <span class="home-ribbon">¡Gracias por impulsarme!</span>
              ${raysSVG(true)}
            </div>

            <div class="home-cta-wrap">
              <button type="button" class="btn home-cta-btn" id="start">${sendIcon}<span>Reconocer a quien me impulsa</span></button>
              ${cursorSVG}
            </div>
            <p class="home-cta-sub">Elige a esa persona, cuéntanos tu historia y dedícale<br>un reconocimiento especial.</p>
          </div>

          <div class="home-bottom-ill" aria-hidden="true"></div>
        </section>
      `;
      $("#start").onclick = () => go("s1", "#ac_input");
      return;
    }
    ill.hidden = false;

    if (v === "s1" || v === "s2") {
      const isPostulante = v === "s1";
      const title = isPostulante ? "¡Hola! Dime, ¿quién eres?" : "¿A quién quieres reconocer?";
      const subtitle = "Escribe tu nombre completo y selecciónalo de la lista.";
      const selected = isPostulante ? S.postulante : S.nominado;
      const queryVal = isPostulante ? S.postulanteQuery : S.nominadoQuery;

      app.innerHTML = `
        <section class="step-shell">
          <svg class="home-corner-tl" viewBox="0 0 280 130" preserveAspectRatio="none" aria-hidden="true">
            <path d="M0 0h255C180 26 92 66 0 116Z" fill="#00549F"/>
            <path d="M0 0h195C130 30 66 62 0 98Z" fill="#00AFD9" opacity="0.72"/>
            <path d="M255 0C180 26 92 66 0 116" fill="none" stroke="#7BB62D" stroke-width="5"/>
          </svg>
          <svg class="home-corner-tr" viewBox="0 0 260 120" preserveAspectRatio="none" aria-hidden="true">
            <path d="M260 0H30C105 24 180 58 260 102Z" fill="#00AFD9" opacity="0.22"/>
          </svg>
          <div class="wrap compact step-wrap">
          ${headHTML()}
          ${progHTML(isPostulante ? 1 : 2)}
          <h2>${title}</h2>
          <p class="mut">${isPostulante ? subtitle : "Busca el nombre completo de tu compañero o compañera de Asisfarma y selecciónalo de la lista."}</p>
          <form class="form" id="stepForm" novalidate>
            <fieldset>
              <legend>${isPostulante ? "Tus datos" : "Tu compañero o compañera"}</legend>
              ${
                selected
                  ? `
                  <div class="selected-badge">
                    <div>
                      <strong>${esc(selected.nombre_completo)}</strong>
                      <span class="mut">${esc(selected.area)} · ${esc(selected.ciudad)}</span>
                    </div>
                    <button type="button" class="btn sec sm" id="clearCol">Cambiar</button>
                  </div>
                `
                  : ""
              }
              <div class="grid" ${selected ? "hidden" : ""}>
                <div class="full">
                  <label for="ac_input">Nombre completo</label>
                  <div class="ac-wrap">
                    <input
                      id="ac_input"
                      type="text"
                      autocomplete="off"
                      placeholder="Escribe al menos 3 letras de tu nombre o apellido…"
                      value="${esc(selected ? selected.nombre_completo : queryVal)}"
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
                  <div class="note" id="ac_notfound" hidden style="margin-top:8px">
                    No encontramos coincidencias activas con ese nombre. Verifica la escritura o contacta al administrador de IMPULSO para revisar el maestro de colaboradores.
                  </div>
                </div>
                <div>
                  <label for="ro_area">Área o equipo</label>
                  <input id="ro_area" type="text" readonly class="readonly-field" value="${esc(selected ? selected.area : "")}" placeholder="Se cargará automáticamente">
                </div>
                <div>
                  <label for="ro_ciudad">Ciudad o sede</label>
                  <input id="ro_ciudad" type="text" readonly class="readonly-field" value="${esc(selected ? selected.ciudad : "")}" placeholder="Se cargará automáticamente">
                </div>
              </div>
            </fieldset>
            <div class="actions">
              <button type="button" class="btn sec" id="btnBack">Volver</button>
              <button type="submit" class="btn" id="btnNext" ${selected ? "" : "disabled"}>Continuar</button>
            </div>
          </form>
          </div>
        </section>
      `;
      bindCollaboratorStep(isPostulante);
      return;
    }

    if (v === "s3") {
      app.innerHTML = `
        <section class="step-shell">
          <svg class="home-corner-tl" viewBox="0 0 280 130" preserveAspectRatio="none" aria-hidden="true">
            <path d="M0 0h255C180 26 92 66 0 116Z" fill="#00549F"/>
            <path d="M0 0h195C130 30 66 62 0 98Z" fill="#00AFD9" opacity="0.72"/>
            <path d="M255 0C180 26 92 66 0 116" fill="none" stroke="#7BB62D" stroke-width="5"/>
          </svg>
          <svg class="home-corner-tr" viewBox="0 0 260 120" preserveAspectRatio="none" aria-hidden="true">
            <path d="M260 0H30C105 24 180 58 260 102Z" fill="#00AFD9" opacity="0.22"/>
          </svg>
          <div class="wrap compact step-wrap">
          ${headHTML()}
          ${progHTML(3)}
          <h2>La historia que quieres agradecer</h2>
          <p class="mut">Reconociendo a <strong>${esc(S.nominado.nombre_completo)}</strong> (${esc(S.nominado.area)} · ${esc(S.nominado.ciudad)})</p>
          <form class="form" id="f3" novalidate>
            <fieldset>
              <label for="story">Tú me impulsas porque…</label>
              <p class="hint" id="h_story">Cuéntanos una situación concreta: qué hizo esa persona y cómo te ayudó a avanzar.</p>
              <textarea id="story" maxlength="${STORY_MAX}" aria-describedby="h_story e_story c_story" ${S.err.story ? 'aria-invalid="true"' : ""}>${esc(S.story)}</textarea>
              <div class="count" id="c_story"></div>
              <p class="e" id="e_story" role="alert">${esc(S.err.story || "")}</p>
            </fieldset>

            <fieldset>
              <label for="thanks">Gracias a ti, este año pude… <span class="mut">(opcional)</span></label>
              <textarea id="thanks" maxlength="${THANKS_MAX}" style="min-height:90px" aria-describedby="c_thanks">${esc(S.thanks)}</textarea>
              <div class="count" id="c_thanks"></div>
            </fieldset>

            <label class="chk">
              <input type="checkbox" id="real" ${S.real ? "checked" : ""} aria-describedby="e_real">
              <span>Confirmo que esta historia es real y que la comparto con respeto.</span>
            </label>
            <p class="e" id="e_real" role="alert">${esc(S.err.real || "")}</p>

            <label class="chk">
              <input type="checkbox" id="consent" ${S.consent ? "checked" : ""}>
              <span>Autorizo que mi nombre y mi relato se utilicen en la comunicación interna y en la celebración de Asisfarma</span>
            </label>

            <p class="note">Si tu historia se divulga con la imagen o identidad de tu compañero, se requerirá su autorización cuando corresponda. Ninguna historia se publica automáticamente. ${RULE}</p>

            <div class="actions">
              <button type="button" class="btn sec" id="b2">Volver</button>
              <button type="submit" class="btn">Continuar</button>
            </div>
          </form>
          </div>
        </section>
      `;
      bindStoryStep();
      return;
    }

    if (v === "s4") {
      const camIco = `<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>`;
      const avaIco = `<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 20c0-4 3.6-7 8-7s8 3 8 7"/></svg>`;
      const gifIco = `<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="4" width="20" height="16" rx="3"/><path d="M7 10h2v4H7a2 2 0 0 1 0-4zm5 0v4m3-4h3m-3 2h2"/></svg>`;
      const noneIco = `<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 2l2.4 7.4H22l-6.2 4.5 2.4 7.4L12 16.8l-6.2 4.5 2.4-7.4L2 9.4h7.6z"/></svg>`;

      app.innerHTML = `
        <section class="step-shell">
          <svg class="home-corner-tl" viewBox="0 0 280 130" preserveAspectRatio="none" aria-hidden="true">
            <path d="M0 0h255C180 26 92 66 0 116Z" fill="#00549F"/>
            <path d="M0 0h195C130 30 66 62 0 98Z" fill="#00AFD9" opacity="0.72"/>
            <path d="M255 0C180 26 92 66 0 116" fill="none" stroke="#7BB62D" stroke-width="5"/>
          </svg>
          <svg class="home-corner-tr" viewBox="0 0 260 120" preserveAspectRatio="none" aria-hidden="true">
            <path d="M260 0H30C105 24 180 58 260 102Z" fill="#00AFD9" opacity="0.22"/>
          </svg>
          <div class="wrap compact step-wrap">
            ${headHTML()}
            ${progHTML(4)}
            <h2>¡Dale un toque especial a tu reconocimiento!</h2>
            <p class="mut">Agrega una fotografía, un avatar o un GIF divertido para hacer único tu agradecimiento a <strong>${esc(S.nominado.nombre_completo)}</strong>.</p>
            <div class="form">
              <div class="img-choice-grid" role="tablist" aria-label="Elige cómo personalizar tu tarjeta">
                <button type="button" class="img-choice-card ${S.imageMode === "upload" ? "active" : ""}" data-mode="upload">
                  <span class="ic-ico">${camIco}</span>
                  <strong>Subir fotografía</strong>
                  <span>Comparte una foto o recuerdo</span>
                </button>
                <button type="button" class="img-choice-card ${S.imageMode === "avatar" ? "active" : ""}" data-mode="avatar">
                  <span class="ic-ico">${avaIco}</span>
                  <strong>Avatares</strong>
                  <span>Elige un personaje IMPULSO</span>
                </button>
                <button type="button" class="img-choice-card ${S.imageMode === "gif" ? "active" : ""}" data-mode="gif">
                  <span class="ic-ico">${gifIco}</span>
                  <strong>GIFs</strong>
                  <span>Agrega una reacción animada</span>
                </button>
                <button type="button" class="img-choice-card ${S.imageMode === "none" ? "active" : ""}" data-mode="none">
                  <span class="ic-ico">${noneIco}</span>
                  <strong>Sin imagen</strong>
                  <span>Diseño clásico oficial</span>
                </button>
              </div>
              <div class="photo" id="imgPanel" style="margin-top:14px"></div>
              <p class="e" id="e_pic" role="alert">${esc(S.err.pic || "")}</p>
              <div class="actions">
                <button type="button" class="btn sec" id="b3">Volver</button>
                <button type="button" class="btn" id="toPrev">Revisar mi nominación</button>
              </div>
            </div>
          </div>
        </section>
      `;
      bindImageStep();
      return;
    }

    if (v === "prev") {
      app.innerHTML = `
        <div class="wrap compact">
          ${cardHTML(null)}
          ${S.fail ? `<div class="banner" role="alert">${esc(S.fail)}</div>` : ""}
          <div class="actions">
            <button type="button" class="btn sec" id="ed" ${S.sending ? "disabled" : ""}>Editar</button>
            <button type="button" class="btn" id="send" ${S.sending ? "disabled" : ""}>${S.sending ? "Enviando…" : "Enviar reconocimiento"}</button>
          </div>
          <p class="mut" style="margin-top:16px">${RULE}</p>
        </div>
      `;
      $("#ed").onclick = () => go("s4");
      $("#send").onclick = submitPostulacion;
      return;
    }

    if (v === "done") {
      const r = S.last;
      app.innerHTML = `
        <div class="wrap compact">
          ${headHTML()}
          <h2 style="margin-top:24px">¡Gracias por darle impulso a alguien más!</h2>
          <p>Tu reconocimiento fue registrado definitivamente en IMPULSO – Asisfarma.</p>
          <div class="code-pill">Código: ${esc(r.codigo)}</div>
          <div class="note" style="margin:16px 0">
            <strong>Resumen</strong><br>
            Nominado/a: ${esc(r.nominado_nombre)} · ${esc(r.nominado_area)} · ${esc(r.nominado_ciudad)}<br>
            Reconoce: ${esc(r.postulante_nombre)} · ${esc(r.postulante_area)} · ${esc(r.postulante_ciudad)}<br>
            Extracto: ${esc(extract(r.historia, 140))}
          </div>
          ${S.pdfError ? `<div class="banner" role="alert">${esc(S.pdfError)}</div>` : ""}
          <div class="actions" style="justify-content:center">
            <button type="button" class="btn" id="dlPdf">Descargar tarjeta PDF</button>
            <button type="button" class="btn sec" id="seeCard" aria-expanded="${S.showCard}">${S.showCard ? "Ocultar tarjeta" : "Ver mi agradecimiento"}</button>
            <button type="button" class="btn sec" id="another">Realizar otro reconocimiento</button>
          </div>
          <div id="cardbox" aria-live="polite">${S.showCard ? cardHTML(r) : ""}</div>
        </div>
      `;
      $("#seeCard").onclick = () => {
        S.showCard = !S.showCard;
        render();
        if (S.showCard) $("#cardbox").scrollIntoView({ behavior: "smooth" });
      };
      $("#dlPdf").onclick = () => downloadPdf(r.pdf_token, r.codigo);
      $("#another").onclick = () => {
        if (S.photoPreviewUrl) URL.revokeObjectURL(S.photoPreviewUrl);
        S = createInitialState();
        go("s1", "#ac_input");
      };
    }
  }

  function bindCollaboratorStep(isPostulante) {
    const input = $("#ac_input");
    const list = $("#ac_list");
    const status = $("#ac_status");
    const notFound = $("#ac_notfound");
    const errEl = $("#e_col");
    let debounceTimer = null;
    let activeAbort = null;
    let results = [];
    let activeIndex = -1;

    $("#btnBack").onclick = () => go(isPostulante ? "home" : "s1", isPostulante ? "#start" : "#ac_input");

    const clearBtn = $("#clearCol");
    if (clearBtn) {
      clearBtn.onclick = () => {
        if (isPostulante) {
          S.postulante = null;
          S.postulanteQuery = "";
          // If nominado was set previously, keep unless identical
        } else {
          S.nominado = null;
          S.nominadoQuery = "";
        }
        render();
        $("#ac_input").focus();
      };
    }

    function hideList() {
      list.hidden = true;
      input.setAttribute("aria-expanded", "false");
      activeIndex = -1;
    }

    function selectItem(item) {
      if (isPostulante) {
        S.postulante = item;
        S.postulanteQuery = item.nombre_completo;
        if (S.nominado && S.nominado.public_id === item.public_id) {
          S.nominado = null;
          S.nominadoQuery = "";
        }
      } else {
        S.nominado = item;
        S.nominadoQuery = item.nombre_completo;
      }
      S.err = {};
      render();
      $("#btnNext").focus();
    }

    function renderResults() {
      if (!results.length) {
        hideList();
        return;
      }
      list.innerHTML = results
        .map(
          (item, idx) => `
          <li class="ac-item ${idx === activeIndex ? "active" : ""}" role="option" data-idx="${idx}" aria-selected="${idx === activeIndex}">
            <span class="ac-name">${esc(item.nombre_completo)}</span>
            <span class="ac-meta">${esc(item.area)} · ${esc(item.ciudad)}</span>
          </li>
        `
        )
        .join("");
      list.hidden = false;
      input.setAttribute("aria-expanded", "true");

      list.querySelectorAll(".ac-item").forEach((el) => {
        el.addEventListener("mousedown", (ev) => {
          ev.preventDefault();
          const idx = Number(el.dataset.idx);
          if (results[idx]) selectItem(results[idx]);
        });
      });
    }

    input.addEventListener("input", () => {
      const val = input.value;
      if (isPostulante) {
        S.postulanteQuery = val;
        if (S.postulante && S.postulante.nombre_completo !== val) {
          S.postulante = null;
          $("#ro_area").value = "";
          $("#ro_ciudad").value = "";
          $("#btnNext").disabled = true;
        }
      } else {
        S.nominadoQuery = val;
        if (S.nominado && S.nominado.nombre_completo !== val) {
          S.nominado = null;
          $("#ro_area").value = "";
          $("#ro_ciudad").value = "";
          $("#btnNext").disabled = true;
        }
      }

      errEl.textContent = "";
      notFound.hidden = true;
      clearTimeout(debounceTimer);
      if (activeAbort) activeAbort.abort();

      const trimmed = val.trim();
      if (trimmed.length < 3) {
        results = [];
        hideList();
        status.hidden = true;
        return;
      }

      debounceTimer = setTimeout(async () => {
        activeAbort = new AbortController();
        status.hidden = false;
        try {
          const params = new URLSearchParams({ q: trimmed });
          if (!isPostulante && S.postulante) {
            params.set("exclude", S.postulante.public_id);
          }
          const resp = await fetch(`/api/v1/colaboradores/buscar?${params.toString()}`, {
            signal: activeAbort.signal,
          });
          if (!resp.ok) {
            const errBody = await resp.json().catch(() => ({}));
            errEl.textContent = errBody.detail || "No pudimos consultar la lista. Intenta de nuevo.";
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
          if (err.name !== "AbortError") {
            errEl.textContent = "Error de conexión al buscar colaboradores.";
          }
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

    input.addEventListener("blur", () => {
      setTimeout(hideList, 150);
    });

    $("#stepForm").onsubmit = (e) => {
      e.preventDefault();
      const sel = isPostulante ? S.postulante : S.nominado;
      if (!sel) {
        S.err.col = "Debes seleccionar un colaborador válido de la lista.";
        errEl.textContent = S.err.col;
        input.setAttribute("aria-invalid", "true");
        input.focus();
        return;
      }
      if (!isPostulante && S.postulante && S.postulante.public_id === sel.public_id) {
        S.err.col = "Aquí va un compañero o compañera, no tú. ¡Piensa en quien te impulsa!";
        errEl.textContent = S.err.col;
        input.focus();
        return;
      }
      go(isPostulante ? "s2" : "s3", isPostulante ? "#ac_input" : "#story");
    };
  }

  async function ensureGalleryLoaded() {
    if (S.galleryData) return S.galleryData;
    const resp = await fetch("/api/v1/galeria");
    if (!resp.ok) throw new Error("No se pudo cargar la galería local.");
    S.galleryData = await resp.json();
    return S.galleryData;
  }

  function renderImagePanel() {
    const panel = $("#imgPanel");
    if (!panel) return;
    const mode = S.imageMode;

    if (mode === "none") {
      panel.innerHTML = `<p class="hint" style="margin:0">Tu tarjeta se generará sin imagen adicional, conservando el diseño oficial de IMPULSO.</p>`;
      return;
    }

    if (mode === "upload") {
      panel.innerHTML = `
        <label for="pic">Fotografía propia <span class="mut">(JPG o PNG, hasta 5 MB)</span></label>
        <input id="pic" type="file" accept="image/jpeg,image/png" aria-describedby="e_pic">
        <div id="pbox"></div>
        <p class="hint">Comparte únicamente imágenes que tengas autorización para utilizar.</p>
      `;
      const pbox = $("#pbox");
      if (S.photoPreviewUrl) {
        pbox.innerHTML = `
          <img class="preview-img" src="${esc(S.photoPreviewUrl)}" alt="Vista previa de la fotografía">
          <button type="button" class="btn sec sm" id="rmPhoto">Retirar fotografía</button>
        `;
        $("#rmPhoto").onclick = () => {
          URL.revokeObjectURL(S.photoPreviewUrl);
          S.photoFile = null;
          S.photoPreviewUrl = null;
          renderImagePanel();
        };
      }
      $("#pic").onchange = (ev) => {
        const f = ev.target.files[0];
        const er = $("#e_pic");
        er.textContent = "";
        if (!f) return;
        if (!["image/jpeg", "image/png"].includes(f.type)) {
          er.textContent = "Formato no válido. Usa una imagen JPG o PNG.";
          ev.target.value = "";
          return;
        }
        if (f.size > MAX_UPLOAD_BYTES) {
          er.textContent = "La imagen pesa más de 5 MB. Elige una más liviana.";
          ev.target.value = "";
          return;
        }
        if (S.photoPreviewUrl) URL.revokeObjectURL(S.photoPreviewUrl);
        S.photoFile = f;
        S.photoPreviewUrl = URL.createObjectURL(f);
        S.galleryItem = null;
        renderImagePanel();
      };
      return;
    }

    if (mode === "gif") {
      const selectedGif = S.galleryItem && S.galleryItem.tipo === "gif" ? S.galleryItem : null;
      panel.innerHTML = `
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:10px">
          <input id="giphyQ" type="search" value="${esc(S.giphyQuery)}" placeholder="Buscar GIFs (ej. gracias, aplausos, equipo)…" style="flex:1;min-width:200px">
          <button type="button" class="btn sec sm" id="giphyBtn">Buscar GIF</button>
        </div>
        ${
          selectedGif
            ? `<div style="display:flex;align-items:center;gap:12px;background:#fff;border:1.5px solid var(--cyan);border-radius:12px;padding:8px 12px;margin-bottom:10px">
                <img src="${esc(selectedGif.url)}" alt="${esc(selectedGif.nombre)}" style="width:56px;height:56px;object-fit:cover;border-radius:8px">
                <div style="flex:1;min-width:0">
                  <div style="font-weight:700;font-size:.9rem">GIF seleccionado</div>
                  <div class="mut" style="font-size:.82rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(selectedGif.nombre)}</div>
                </div>
                <button type="button" class="btn sec sm" id="rmGif">Quitar</button>
              </div>`
            : ""
        }
        <div id="giphyGrid"><p class="hint">Cargando GIFs…</p></div>
        <p class="hint" id="gifAttrib" style="margin-top:8px;font-size:.78rem">${S.giphyProvider ? `Powered by ${esc(S.giphyProvider)} · ` : ""}Solo contenido apto para entorno corporativo.</p>
      `;

      if ($("#rmGif")) {
        $("#rmGif").onclick = () => {
          S.galleryItem = null;
          S.giphySelectedId = null;
          renderImagePanel();
        };
      }

      const loadGiphy = async (query) => {
        const grid = $("#giphyGrid");
        if (!grid) return;
        grid.innerHTML = `<p class="hint">Buscando GIFs…</p>`;
        try {
          const resp = await fetch(`/api/v1/galeria/giphy/buscar?q=${encodeURIComponent(query || "")}&limit=12`);
          if (!resp.ok) throw new Error("GIPHY error");
          const data = await resp.json();
          S.giphyEnabled = Boolean(data.enabled);
          S.giphyProvider = data.provider || "";
          S.giphyItems = data.items || [];
          const attrib = $("#gifAttrib");
          if (attrib) {
            attrib.textContent = `${S.giphyProvider ? `Powered by ${S.giphyProvider} · ` : ""}Solo contenido apto para entorno corporativo.`;
          }
          renderGiphyResults();
        } catch {
          grid.innerHTML = `<p class="e">No pudimos consultar el buscador de GIFs en este momento. Intenta de nuevo.</p>`;
        }
      };

      const renderGiphyResults = () => {
        const grid = $("#giphyGrid");
        if (!grid) return;
        const items = S.giphyItems || [];
        if (!S.giphyEnabled) {
          grid.innerHTML = `<p class="hint">El buscador de GIFs no está configurado.</p>`;
          return;
        }
        if (!items.length) {
          grid.innerHTML = `<p class="hint">No encontramos GIFs con esa búsqueda. Prueba otra palabra como "gracias" o "equipo".</p>`;
          return;
        }
        grid.innerHTML = `
          <div class="gallery-grid">
            ${items
              .map(
                (g) => `
              <button type="button" class="gal-card ${S.giphySelectedId === g.id ? "selected" : ""}" data-gid="${esc(g.id)}" data-gtitle="${esc(g.title)}" data-gurl="${esc(g.download_url)}">
                <img src="${esc(g.preview_url)}" alt="${esc(g.title)}" loading="lazy">
                <span>${esc(g.title)}</span>
              </button>
            `
              )
              .join("")}
          </div>
        `;
        grid.querySelectorAll(".gal-card").forEach((btn) => {
          btn.onclick = async () => {
            const gid = btn.dataset.gid;
            const gtitle = btn.dataset.gtitle;
            const gurl = btn.dataset.gurl;
            const er = $("#e_pic");
            if (er) er.textContent = "";
            btn.disabled = true;
            try {
              const resp = await fetch("/api/v1/galeria/giphy/seleccionar", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ giphy_id: gid, title: gtitle, url: gurl }),
              });
              const sel = await resp.json();
              if (!resp.ok) {
                if (er) er.textContent = sel.detail || "No se pudo seleccionar este GIF.";
                btn.disabled = false;
                return;
              }
              S.galleryItem = sel;
              S.giphySelectedId = gid;
              if (S.photoPreviewUrl) URL.revokeObjectURL(S.photoPreviewUrl);
              S.photoFile = null;
              S.photoPreviewUrl = null;
              renderImagePanel();
            } catch {
              if (er) er.textContent = "Error de conexión al guardar el GIF seleccionado.";
              btn.disabled = false;
            }
          };
        });
      };

      $("#giphyBtn").onclick = () => {
        S.giphyQuery = ($("#giphyQ").value || "").trim();
        loadGiphy(S.giphyQuery);
      };
      $("#giphyQ").addEventListener("keydown", (ev) => {
        if (ev.key === "Enter") {
          ev.preventDefault();
          S.giphyQuery = ($("#giphyQ").value || "").trim();
          loadGiphy(S.giphyQuery);
        }
      });

      if (S.giphyItems === null) {
        loadGiphy(S.giphyQuery);
      } else {
        renderGiphyResults();
      }
      return;
    }

    // Gallery mode: avatar | ilustracion
    panel.innerHTML = `<p class="hint">Cargando galería local…</p>`;
    ensureGalleryLoaded()
      .then((data) => {
        const itemsByType = (data.items || []).filter((it) => it.tipo === mode);
        const cats = ["Todas", ...new Set(itemsByType.map((it) => it.categoria))];
        if (!cats.includes(S.galleryCategory)) S.galleryCategory = "Todas";
        const filtered =
          S.galleryCategory === "Todas"
            ? itemsByType
            : itemsByType.filter((it) => it.categoria === S.galleryCategory);

        panel.innerHTML = `
          <div style="display:flex;gap:10px;align-items:center;justify-content:space-between;flex-wrap:wrap">
            <label for="galCat" style="margin:0">Categoría</label>
            <select id="galCat" style="max-width:240px">
              ${cats.map((c) => `<option value="${esc(c)}" ${c === S.galleryCategory ? "selected" : ""}>${esc(c)}</option>`).join("")}
            </select>
          </div>
          ${
            filtered.length
              ? `<div class="gallery-grid">
                  ${filtered
                    .map(
                      (it) => `
                    <button type="button" class="gal-card ${S.galleryItem?.public_id === it.public_id ? "selected" : ""}" data-pid="${esc(it.public_id)}">
                      <img src="${esc(it.url)}" alt="${esc(it.nombre)}" loading="lazy">
                      <span>${esc(it.nombre)}</span>
                    </button>
                  `
                    )
                    .join("")}
                </div>`
              : `<p class="hint">No hay recursos activos en esta categoría.</p>`
          }
        `;
        $("#galCat").onchange = (e) => {
          S.galleryCategory = e.target.value;
          renderImagePanel();
        };
        panel.querySelectorAll(".gal-card").forEach((btn) => {
          btn.onclick = () => {
            const pid = btn.dataset.pid;
            const found = itemsByType.find((x) => x.public_id === pid);
            if (found) {
              S.galleryItem = found;
              if (S.photoPreviewUrl) URL.revokeObjectURL(S.photoPreviewUrl);
              S.photoFile = null;
              S.photoPreviewUrl = null;
              renderImagePanel();
            }
          };
        });
      })
      .catch(() => {
        panel.innerHTML = `<p class="e">No se pudo cargar la galería en este momento.</p>`;
      });
  }

  function bindStoryStep() {
    const updateCounts = () => {
      $("#c_story").textContent = `${S.story.length} / ${STORY_MAX} caracteres (mínimo ${STORY_MIN})`;
      $("#c_thanks").textContent = `${S.thanks.length} / ${THANKS_MAX}`;
    };
    updateCounts();

    $("#story").oninput = (e) => {
      S.story = e.target.value;
      updateCounts();
    };
    $("#thanks").oninput = (e) => {
      S.thanks = e.target.value;
      updateCounts();
    };
    $("#real").onchange = (e) => {
      S.real = e.target.checked;
    };
    $("#consent").onchange = (e) => {
      S.consent = e.target.checked;
    };
    $("#b2").onclick = () => go("s2", "#ac_input");

    $("#f3").onsubmit = (e) => {
      e.preventDefault();
      const errs = {};
      const len = S.story.trim().length;
      if (len < STORY_MIN) {
        errs.story = `Cuéntanos un poco más: faltan ${STORY_MIN - len} caracteres para llegar al mínimo de ${STORY_MIN}.`;
      }
      if (!S.real) {
        errs.real = "Para continuar, confirma que tu historia es real.";
      }
      S.err = errs;
      $("#e_story").textContent = errs.story || "";
      $("#e_real").textContent = errs.real || "";
      $("#story").toggleAttribute("aria-invalid", !!errs.story);
      const keys = Object.keys(errs);
      if (keys.length) {
        document.getElementById(keys[0]).focus();
      } else {
        go("s4");
      }
    };
  }

  function bindImageStep() {
    renderImagePanel();
    document.querySelectorAll(".img-choice-card").forEach((btn) => {
      btn.onclick = () => {
        S.imageMode = btn.dataset.mode;
        S.galleryCategory = "Todas";
        if (S.imageMode === "none") {
          if (S.photoPreviewUrl) URL.revokeObjectURL(S.photoPreviewUrl);
          S.photoFile = null;
          S.photoPreviewUrl = null;
          S.galleryItem = null;
        }
        document.querySelectorAll(".img-choice-card").forEach((b) => b.classList.toggle("active", b === btn));
        renderImagePanel();
      };
    });
    $("#b3").onclick = () => go("s3", "#story");
    $("#toPrev").onclick = () => go("prev");
  }

  async function submitPostulacion() {
    if (S.sending) return;
    S.sending = true;
    S.fail = "";
    render();

    try {
      const fd = new FormData();
      fd.append("postulante_public_id", S.postulante.public_id);
      fd.append("nominado_public_id", S.nominado.public_id);
      fd.append("historia", S.story.trim());
      if (S.thanks.trim()) fd.append("gracias_opcional", S.thanks.trim());
      fd.append("real_confirmado", String(S.real));
      fd.append("consentimiento_comunicacion", String(S.consent));
      fd.append("clave_idempotencia", S.idempotencyKey);

      if (S.imageMode === "upload" && S.photoFile) {
        fd.append("foto", S.photoFile);
        S.lastImagePreview = S.photoPreviewUrl;
      } else if (["avatar", "ilustracion", "gif"].includes(S.imageMode) && S.galleryItem) {
        fd.append("galeria_imagen_public_id", S.galleryItem.public_id);
        S.lastImagePreview = S.galleryItem.url;
      } else {
        S.lastImagePreview = null;
      }

      const resp = await fetch("/api/v1/postulaciones", {
        method: "POST",
        body: fd,
      });

      if (!resp.ok) {
        const errBody = await resp.json().catch(() => ({}));
        S.fail = errBody.detail || "No pudimos registrar tu reconocimiento. Intenta nuevamente.";
        S.sending = false;
        render();
        return;
      }

      const data = await resp.json();
      S.last = data;
      S.sending = false;
      S.showCard = false;
      S.pdfError = "";
      go("done");
    } catch {
      S.fail = "Error de conexión. Verifica tu red e intenta de nuevo.";
      S.sending = false;
      render();
    }
  }

  async function downloadPdf(token, codigo) {
    const btn = $("#dlPdf");
    if (!btn) return;
    btn.disabled = true;
    btn.textContent = "Generando PDF…";
    S.pdfError = "";
    try {
      const resp = await fetch(`/api/v1/postulaciones/pdf/${encodeURIComponent(token)}`);
      if (!resp.ok) {
        const errBody = await resp.json().catch(() => ({}));
        S.pdfError =
          (errBody.detail || "No fue posible generar el PDF en este momento.") +
          " Tu reconocimiento ya quedó registrado; puedes reintentar la descarga.";
        render();
        return;
      }
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `IMPULSO_${codigo}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 2500);
    } catch {
      S.pdfError =
        "Error de conectividad al descargar el PDF. Tu reconocimiento ya quedó guardado; intenta descargarlo nuevamente.";
      render();
    } finally {
      const currentBtn = $("#dlPdf");
      if (currentBtn) {
        currentBtn.disabled = false;
        currentBtn.textContent = "Descargar tarjeta PDF";
      }
    }
  }

  render();
})();
