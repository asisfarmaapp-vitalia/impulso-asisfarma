(() => {
  "use strict";
  const form = document.getElementById("loginForm");
  const alertBox = document.getElementById("loginAlert");
  const btn = document.getElementById("loginBtn");

  // If already logged in, redirect to /admin
  fetch("/api/v1/admin/session").then((r) => {
    if (r.ok) window.location.replace("/admin");
  }).catch(() => {});

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    alertBox.hidden = true;
    btn.disabled = true;
    btn.textContent = "Verificando…";

    const usuario = document.getElementById("usuario").value.trim();
    const password = document.getElementById("password").value;

    try {
      const resp = await fetch("/api/v1/admin/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ usuario, password }),
      });
      if (!resp.ok) {
        const body = await resp.json().catch(() => ({}));
        alertBox.textContent = body.detail || "No fue posible iniciar sesión.";
        alertBox.hidden = false;
        return;
      }
      window.location.replace("/admin");
    } catch {
      alertBox.textContent = "Error de conexión con el servidor.";
      alertBox.hidden = false;
    } finally {
      btn.disabled = false;
      btn.textContent = "Ingresar";
    }
  });
})();
