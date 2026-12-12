/* DiscoDeal admin shell + shared helpers. Every admin page loads this file.
   It checks that you are an admin, draws the sidebar/top bar, and offers dialogs, forms and pagers. */
const Admin = (() => {
  const { esc, $ } = UI;
  const MENU = [
    ["dashboard", "Dashboard", "fa-gauge-high"], ["discounts", "Manage Discounts", "fa-tags"], ["shops", "Manage Shops", "fa-store"],
    ["categories", "Manage Categories", "fa-layer-group"], ["users", "Manage Users", "fa-users"], ["submissions", "Submitted Deals", "fa-inbox"],
    ["expired", "Expired Discounts", "fa-hourglass-end"], ["reports", "Reports", "fa-chart-pie"], ["settings", "Settings", "fa-gear"],
  ];
  const page = document.body.dataset.admin;
  let resolveReady;
  const ready = new Promise(r => (resolveReady = r));

  function logout() { API.clear(); location.href = "/pages/login.html"; }

  function drawShell(user) {
    const title = (MENU.find(m => m[0] === page) || [0, "Admin"])[1];
    document.title = `${title} - DiscoDeal Admin`;
    $("#admin-root").innerHTML = `
      <div class="adm">
        <aside class="adm-side" id="adm-side" aria-label="Admin menu">
          <a class="adm-brand" href="/admin/dashboard.html">DiscoDeal</a>
          <nav>${MENU.map(([key, label, icon]) => `<a class="adm-link ${key === page ? "active" : ""}" href="/admin/${key}.html" ${key === page ? 'aria-current="page"' : ""}><i class="fa-solid ${icon}"></i>${label}</a>`).join("")}</nav>
          <div class="adm-bottom">
            <a class="adm-link" href="/index.html"><i class="fa-solid fa-arrow-up-right-from-square"></i>View website</a>
            <button class="adm-link" id="adm-logout"><i class="fa-solid fa-right-from-bracket"></i>Logout</button>
          </div>
        </aside>
        <div class="adm-main">
          <header class="adm-top"><button class="adm-menu" id="adm-menu" aria-label="Open menu" aria-expanded="false">&#9776;</button>
            <h1>${esc(title)}</h1><span class="adm-who">Admin<small>${esc(user.full_name)}</small></span></header>
          <main class="adm-content" id="content"></main>
        </div>
      </div>`;
    $("#adm-logout").addEventListener("click", logout);
    $("#adm-menu").addEventListener("click", e => {
      const open = $("#adm-side").classList.toggle("open");
      e.currentTarget.setAttribute("aria-expanded", String(open));
    });
  }

  async function init() {
    if (!API.isLoggedIn()) { location.href = "/pages/login.html?next=" + encodeURIComponent(location.pathname); return; }
    let user;
    try { user = await API.get("/api/auth/me"); }
    catch (e) {
      if (e.status === 401 || e.status === 403) { location.href = "/pages/login.html?next=" + encodeURIComponent(location.pathname); return; }
      $("#admin-root").innerHTML = `<div class="state"><p>${esc(e.message)}</p><button class="btn" onclick="location.reload()">Try again</button></div>`;
      return;
    }
    if (user.role !== "admin") {
      $("#admin-root").innerHTML = `<div class="state"><i class="fa-solid fa-lock"></i><h1>Admin access only</h1><p>Your account does not have permission to open this page.</p><a class="btn" href="/index.html">Back to the website</a></div>`;
      return;
    }
    API.saveUser(user);
    drawShell(user);
    resolveReady(user);
  }

  // ---------- dialogs ----------
  function dialog({ title, body = "", buttons = [], onSubmit, small = false }) {
    const opener = document.activeElement;
    const overlay = document.createElement("div");
    overlay.className = "modal-overlay";
    overlay.innerHTML = `<form class="modal ${small ? "sm" : ""}" role="dialog" aria-modal="true" aria-labelledby="modal-title" novalidate>
      <header><h2 id="modal-title">${esc(title)}</h2><button type="button" class="x" aria-label="Close">&times;</button></header>
      <div class="modal-body"></div><p class="error-text modal-error" role="alert" hidden></p>
      <footer>${buttons.map((b, i) => `<button type="${b.type || "button"}" class="btn ${b.cls || ""}" data-i="${i}">${esc(b.label)}</button>`).join("")}</footer></form>`;
    const form = $("form", overlay), bodyEl = $(".modal-body", overlay), errEl = $(".modal-error", overlay);
    if (typeof body === "string") bodyEl.innerHTML = body; else bodyEl.appendChild(body);
    document.body.appendChild(overlay);

    const api = {
      el: form, body: bodyEl,
      close() { document.removeEventListener("keydown", onKey); overlay.remove(); opener?.focus?.(); },
      error(msg) { errEl.textContent = msg || ""; errEl.hidden = !msg; },
      busy(on) { $$all("button", form).forEach(b => (b.disabled = on)); },
    };
    function onKey(e) {
      if (e.key === "Escape") api.close();
      if (e.key === "Tab") {                                 // keep keyboard focus inside the dialog
        const items = $$all("button, input, select, textarea, a[href]", form).filter(x => !x.disabled && x.offsetParent !== null);
        if (!items.length) return;
        const first = items[0], last = items[items.length - 1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    }
    document.addEventListener("keydown", onKey);
    $(".x", form).addEventListener("click", api.close);

    async function run(fn) {
      api.error(""); api.busy(true);
      try { await fn(api); } catch (err) { api.error(err.message || "Something went wrong."); }
      finally { if (document.body.contains(overlay)) api.busy(false); }
    }
    form.addEventListener("submit", e => { e.preventDefault(); if (onSubmit) run(onSubmit); });
    buttons.forEach((b, i) => {
      if (b.type === "submit") return;
      $(`[data-i="${i}"]`, form).addEventListener("click", () => (b.onClick ? run(b.onClick) : api.close()));
    });
    (form.querySelector("input:not([type=hidden]):not([type=checkbox]), select, textarea") || $(`[data-i="${buttons.length - 1}"]`, form))?.focus();
    return api;
  }
  const $$all = (sel, root) => [...root.querySelectorAll(sel)];

  function confirmBox(message, { okLabel = "Delete", danger = true, title = "Please confirm" } = {}) {
    return new Promise(resolve => {
      let answered = false;
      const done = v => { if (!answered) { answered = true; resolve(v); } };
      const d = dialog({
        title, small: true, body: `<p>${esc(message)}</p>`,
        buttons: [{ label: "Cancel", cls: "btn-light", onClick: a => { a.close(); done(false); } },
                  { label: okLabel, cls: danger ? "btn-danger" : "", onClick: a => { a.close(); done(true); } }],
      });
      d.el.querySelector(".x").addEventListener("click", () => done(false));
      new MutationObserver((_, o) => { if (!document.body.contains(d.el)) { done(false); o.disconnect(); } }).observe(document.body, { childList: true });
    });
  }
  const notice = (message, title = "Notice") => dialog({ title, small: true, body: `<p>${esc(message)}</p>`, buttons: [{ label: "OK" }] });

  // ---------- forms ----------
  function fieldHtml(f, v) {
    const id = "f_" + f.name, val = v ?? "";
    const attrs = ["min", "max", "step", "maxlength", "placeholder"].filter(k => f[k] !== undefined).map(k => `${k}="${esc(f[k])}"`).join(" ");
    const help = f.help ? `<p class="hint">${esc(f.help)}</p>` : "";
    if (f.type === "checkbox") return `<div class="field ${f.wide ? "wide" : ""}"><label class="check"><input type="checkbox" id="${id}" name="${f.name}" ${v ? "checked" : ""}> ${esc(f.label)}</label>${help}</div>`;
    let input;
    if (f.type === "textarea") input = `<textarea id="${id}" name="${f.name}" rows="${f.rows || 3}" ${attrs}>${esc(val)}</textarea>`;
    else if (f.type === "select") input = `<select id="${id}" name="${f.name}">${f.options.map(([ov, ol]) => `<option value="${esc(ov)}" ${String(ov) === String(val) ? "selected" : ""}>${esc(ol)}</option>`).join("")}</select>`;
    else if (f.type === "file") input = `<input type="file" id="${id}" name="${f.name}" accept="image/png,image/jpeg,image/webp">`;
    else input = `<input id="${id}" name="${f.name}" type="${f.type || "text"}" value="${esc(val)}" ${f.datalist ? `list="dl_${f.name}"` : ""} ${attrs}>${f.datalist ? `<datalist id="dl_${f.name}">${f.datalist.map(x => `<option value="${esc(x)}">`).join("")}</datalist>` : ""}`;
    return `<div class="field ${f.wide ? "wide" : ""}"><label for="${id}">${esc(f.label)}${f.required ? " *" : ""}</label>${f.preview || ""}${input}${help}</div>`;
  }

  function collect(form, fields) {
    const out = {};
    fields.forEach(f => {
      const el = form.elements[f.name];
      if (f.type === "checkbox") out[f.name] = el.checked;
      else if (f.type === "number") out[f.name] = el.value.trim() === "" ? null : Number(el.value);
      else if (f.type === "file") out[f.name] = el.files[0] || null;
      else out[f.name] = el.value.trim();
    });
    return out;
  }

  function formDialog({ title, fields, values = {}, submitLabel = "Save", onSubmit, columns = true }) {
    const body = `<div class="${columns ? "form-grid" : ""}">${fields.map(f => fieldHtml(f, values[f.name])).join("")}</div>`;
    const d = dialog({
      title, body, buttons: [{ label: "Cancel", cls: "btn-light" }, { label: submitLabel, type: "submit" }],
      async onSubmit(api) {
        const v = collect(api.el, fields);
        for (const f of fields) {
          if (f.required && (v[f.name] === null || v[f.name] === "")) {
            api.el.elements[f.name].setAttribute("aria-invalid", "true"); api.el.elements[f.name].focus();
            throw new Error(`${f.label} is required.`);
          }
        }
        await onSubmit(v, api);
      },
    });
    d.el.querySelectorAll(".field.wide").forEach(n => (n.style.gridColumn = "1 / -1"));
    return d;
  }

  // ---------- small helpers ----------
  const pill = s => `<span class="pill ${esc(s)}">${esc(s.charAt(0).toUpperCase() + s.slice(1))}</span>`;
  const debounce = (fn, ms = 300) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
  function pager(el, data, go) {
    el.hidden = data.pages <= 1;
    el.innerHTML = `<button class="btn btn-outline btn-sm" ${data.page <= 1 ? "disabled" : ""} data-go="${data.page - 1}">Previous</button><span>Page ${data.page} of ${data.pages} · ${data.total} total</span><button class="btn btn-outline btn-sm" ${data.page >= data.pages ? "disabled" : ""} data-go="${data.page + 1}">Next</button>`;
    el.onclick = e => { const b = e.target.closest("[data-go]"); if (b && !b.disabled) go(Number(b.dataset.go)); };
  }
  async function allShops() {
    let p = 1, out = [];
    for (;;) {
      const d = await API.get("/api/shops", { include_inactive: true, page: p, page_size: 50 });
      out = out.concat(d.items);
      if (p >= d.pages) return out;
      p++;
    }
  }
  const failMsg = e => `<div class="state error"><i class="fa-solid fa-triangle-exclamation"></i><p>${esc(e.message)}</p><button class="btn btn-sm" data-retry>Try again</button></div>`;
  const content = () => $("#content");

  init();
  return { ready, dialog, confirm: confirmBox, notice, formDialog, pill, debounce, pager, allShops, failMsg, content, logout };
})();
