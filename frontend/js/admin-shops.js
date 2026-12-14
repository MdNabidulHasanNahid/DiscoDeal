/* Manage Shops */
Admin.ready.then(async () => {
  const { esc } = UI, root = Admin.content();
  const state = { q: "", category_id: "", page: 1 };
  let cats = [], request = 0, scrapers = {};

  root.innerHTML = `
    <div class="page-head"><p>Add shops, upload logos, and hide or remove shops.</p><button class="btn" id="add"><i class="fa-solid fa-plus"></i> Add shop</button></div>
    <div class="adm-toolbar"><input type="search" id="q" placeholder="Search shops" aria-label="Search shops" maxlength="100">
      <select id="f-cat" aria-label="Category"><option value="">All categories</option></select></div>
    <section class="adm-card"><div class="table-wrap" id="table"></div><div class="pager" id="pager" hidden></div></section>`;
  const $ = s => root.querySelector(s);
  try { cats = await API.get("/api/categories"); } catch (e) { root.innerHTML = Admin.failMsg(e); return; }
  $("#f-cat").insertAdjacentHTML("beforeend", cats.map(c => `<option value="${c.id}">${esc(c.name)}</option>`).join(""));

  async function load() {
    const mine = ++request, box = $("#table");
    box.innerHTML = UI.skeleton(1, "skeleton");
    try {
      const [data, fetchers] = await Promise.all([
        API.get("/api/shops", { ...state, include_inactive: true, page_size: 10 }),
        API.get("/api/admin/scrapers").catch(() => []),
      ]);
      if (mine !== request) return;
      scrapers = Object.fromEntries(fetchers.map(f => [f.shop_id, f]));
      box.innerHTML = data.items.length ? `<table class="adm-table"><thead><tr><th>Shop</th><th>Category</th><th>Active deals</th><th>Website</th><th>Auto-fetch</th><th>Status</th><th>Actions</th></tr></thead><tbody>
        ${data.items.map(s => `<tr data-id="${s.id}"><td><div class="cell-main">${UI.logo(s)}<strong>${esc(s.name)}</strong></div></td>
          <td>${esc(s.category ? s.category.name : "—")}</td><td>${s.active_deals_count}</td>
          <td>${s.website_url ? `<a href="${esc(s.website_url)}" target="_blank" rel="noopener noreferrer">${esc(s.website_url.replace(/^https?:\/\//, ""))}</a>` : "—"}</td>
          <td>${fetchCell(scrapers[s.id])}</td>
          <td>${Admin.pill(s.is_active ? "active" : "inactive")}</td>
          <td><div class="actions"><button class="btn-icon" data-act="edit">Edit</button><button class="btn-icon" data-act="fetch">Auto-fetch</button><button class="btn-icon" data-act="active">${s.is_active ? "Deactivate" : "Activate"}</button><button class="btn-icon danger" data-act="delete">Delete</button></div></td></tr>`).join("")}</tbody></table>`
        : UI.empty("No shops match your search.");
      box._items = Object.fromEntries(data.items.map(s => [s.id, s]));
      Admin.pager($("#pager"), data, p => { state.page = p; load(); });
    } catch (e) { if (mine !== request) return; box.innerHTML = Admin.failMsg(e); box.querySelector("[data-retry]")?.addEventListener("click", load); }
  }

  function fetchCell(f) {
    if (!f) return `<span class="muted">Off</span>`;
    const label = !f.last_status ? "Not run yet" : f.last_status === "ok" ? `OK · ${f.last_found} found` : f.last_status === "blocked" ? "Blocked" : "Error";
    const cls = !f.last_status ? "pending" : f.last_status === "ok" ? "approved" : "rejected";
    return `<span class="pill ${cls}" title="${esc(f.last_message || "")}">${esc(label)}</span>${f.is_enabled ? "" : `<br><small class="muted">manual only</small>`}`;
  }

  const bodyFor = (s, over = {}) => ({ name: s.name, category_id: s.category ? s.category.id : null, description: s.description || null,
    logo_url: s.logo_url || null, website_url: s.website_url || null, is_active: s.is_active, ...over });

  function open(shop) {
    const preview = shop && shop.logo_url ? `<div class="logo-preview">${UI.logo(shop)}<label class="check"><input type="checkbox" name="remove_logo"> Remove current logo</label></div>` : "";
    const fields = [
      { name: "name", label: "Shop name", required: true, maxlength: 120, wide: true },
      { name: "category_id", label: "Category", type: "select", options: [["", "No category"], ...cats.map(c => [c.id, c.name])] },
      { name: "website_url", label: "Website URL", type: "url", placeholder: "https://", maxlength: 255 },
      { name: "description", label: "Short description", type: "textarea", maxlength: 500, wide: true },
      { name: "logo", label: "Logo (PNG, JPG or WEBP, max 2 MB)", type: "file", wide: true, preview },
      { name: "is_active", label: "Active (visible on the website)", type: "checkbox", wide: true },
    ];
    Admin.formDialog({
      title: shop ? "Edit shop" : "Add shop", fields, submitLabel: shop ? "Save changes" : "Add shop",
      values: shop ? { ...shop, category_id: shop.category ? shop.category.id : "" } : { is_active: true },
      async onSubmit(v, dlg) {
        let logo = shop ? shop.logo_url : null;
        if (dlg.el.elements.remove_logo?.checked) logo = null;
        if (v.logo) logo = await API.upload(v.logo, "logos");
        const body = { name: v.name, category_id: v.category_id ? Number(v.category_id) : null, description: v.description || null,
                       logo_url: logo, website_url: v.website_url || null, is_active: v.is_active };
        await API.request(shop ? `/api/shops/${shop.id}` : "/api/shops", { method: shop ? "PUT" : "POST", body });
        dlg.close(); UI.toast(shop ? "Shop updated" : "Shop added"); load();
      },
    });
  }

  $("#add").addEventListener("click", () => open(null));
  $("#table").addEventListener("click", async e => {
    const btn = e.target.closest("[data-act]"); if (!btn) return;
    const id = btn.closest("tr").dataset.id, shop = $("#table")._items[id];
    if (btn.dataset.act === "edit") return open(shop);
    if (btn.dataset.act === "fetch") return AutoFetch.open(shop, scrapers[id], load);
    if (btn.dataset.act === "active") {
      try { await API.request(`/api/shops/${id}`, { method: "PUT", body: bodyFor(shop, { is_active: !shop.is_active }) }); UI.toast(shop.is_active ? "Shop deactivated" : "Shop activated"); load(); }
      catch (err) { Admin.notice(err.message, "Could not update"); }
      return;
    }
    if (btn.dataset.act === "delete") {
      if (!await Admin.confirm(`Delete “${shop.name}”?`)) return;
      try { await API.request(`/api/shops/${id}`, { method: "DELETE" }); UI.toast("Shop deleted"); load(); }
      catch (err) {
        if (err.status === 409 && await Admin.confirm(err.message + " Delete the shop and all of its deals?", { okLabel: "Delete shop and deals", title: "Shop has deals" })) {
          try { await API.request(`/api/shops/${id}?force=true`, { method: "DELETE" }); UI.toast("Shop and its deals deleted"); load(); }
          catch (e2) { Admin.notice(e2.message, "Could not delete"); }
        } else if (err.status !== 409) Admin.notice(err.message, "Could not delete");
      }
    }
  });
  $("#f-cat").addEventListener("change", e => { state.category_id = e.target.value; state.page = 1; load(); });
  $("#q").addEventListener("input", Admin.debounce(e => { state.q = e.target.value.trim(); state.page = 1; load(); }));
  load();
});
