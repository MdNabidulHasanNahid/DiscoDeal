/* Manage Discounts (also used for the Expired Discounts page) */
Admin.ready.then(async () => {
  const { esc } = UI, root = Admin.content();
  const expiredMode = document.body.dataset.admin === "expired";
  const state = { q: "", category_id: "", shop_id: "", status: expiredMode ? "expired" : "all", published: "all", sort: "newest", page: 1 };
  let shops = [], cats = [], request = 0;

  root.innerHTML = `
    <div class="page-head"><div><p>${expiredMode ? "Offers whose expiry date has passed. Renew them by editing the dates, or delete them." : "Add, edit, publish or remove deals shown on the website."}</p></div>
      ${expiredMode ? "" : '<button class="btn" id="add"><i class="fa-solid fa-plus"></i> Add discount</button>'}</div>
    <div class="adm-toolbar">
      <input type="search" id="q" placeholder="Search title, shop, category" aria-label="Search discounts" maxlength="100">
      <select id="f-cat" aria-label="Category"><option value="">All categories</option></select>
      <select id="f-shop" aria-label="Shop"><option value="">All shops</option></select>
      ${expiredMode ? "" : `<select id="f-status" aria-label="Status"><option value="all">Any status</option><option value="active">Active</option><option value="expired">Expired</option><option value="upcoming">Upcoming</option></select>`}
      <select id="f-pub" aria-label="Published"><option value="all">Published or not</option><option value="yes">Published</option><option value="no">Unpublished</option></select>
      <select id="f-sort" aria-label="Sort"><option value="newest">Newest</option><option value="highest_discount">Highest discount</option><option value="lowest_discount">Lowest discount</option><option value="expiring_soon">Expiring soon</option></select>
    </div>
    <section class="adm-card"><div class="table-wrap" id="table"></div><div class="pager" id="pager" hidden></div></section>`;
  const $ = s => root.querySelector(s);

  try {
    [shops, cats] = await Promise.all([Admin.allShops(), API.get("/api/categories")]);
  } catch (e) { root.innerHTML = Admin.failMsg(e); return; }
  $("#f-cat").insertAdjacentHTML("beforeend", cats.map(c => `<option value="${c.id}">${esc(c.name)}</option>`).join(""));
  $("#f-shop").insertAdjacentHTML("beforeend", shops.map(s => `<option value="${s.id}">${esc(s.name)}</option>`).join(""));

  async function load() {
    const mine = ++request, box = $("#table");
    box.innerHTML = UI.skeleton(1, "skeleton");
    try {
      const data = await API.get("/api/discounts", { ...state, page_size: 10 });
      if (mine !== request) return;
      box.innerHTML = data.items.length ? `<table class="adm-table"><thead><tr><th>Deal</th><th>Category</th><th>%</th><th>Price</th><th>Expires</th><th>Status</th><th>Published</th><th>Actions</th></tr></thead><tbody>
        ${data.items.map(d => `<tr data-id="${d.id}">
          <td><div class="cell-main">${UI.logo(d.shop)}<div><strong>${esc(d.title)}</strong><small>${esc(d.shop.name)}${d.coupon_code ? " · code " + esc(d.coupon_code) : ""}</small></div></div></td>
          <td>${esc(d.category.name)}</td><td>${d.discount_percent}%</td><td>${d.discounted_price !== null ? UI.money(d.discounted_price) : "—"}</td>
          <td>${UI.date(d.expiry_date)}</td><td>${Admin.pill(d.status)}</td>
          <td><button class="switch" role="switch" aria-checked="${d.is_published}" aria-label="Published: ${esc(d.title)}" data-act="toggle"></button></td>
          <td><div class="actions"><button class="btn-icon" data-act="edit">${expiredMode ? "Renew / Edit" : "Edit"}</button><button class="btn-icon danger" data-act="delete">Delete</button></div></td></tr>`).join("")}</tbody></table>`
        : UI.empty(expiredMode ? "No expired discounts." : "No discounts match these filters.");
      box._items = Object.fromEntries(data.items.map(d => [d.id, d]));
      Admin.pager($("#pager"), data, p => { state.page = p; load(); });
    } catch (e) {
      if (mine !== request) return;
      box.innerHTML = Admin.failMsg(e); box.querySelector("[data-retry]")?.addEventListener("click", load);
    }
  }

  function fields() {
    return [
      { name: "shop_id", label: "Shop", type: "select", required: true, options: [["", "Choose a shop"], ...shops.map(s => [s.id, s.name + (s.is_active ? "" : " (inactive)")])] },
      { name: "category_id", label: "Category", type: "select", options: [["", "Same as the shop's category"], ...cats.map(c => [c.id, c.name])] },
      { name: "title", label: "Deal title", required: true, maxlength: 200, wide: true },
      { name: "description", label: "Description", type: "textarea", maxlength: 2000, wide: true },
      { name: "discount_percent", label: "Discount %", type: "number", min: 0, max: 100, step: 1, required: true },
      { name: "coupon_code", label: "Coupon code", maxlength: 50 },
      { name: "original_price", label: "Original price (৳)", type: "number", min: 0, step: 0.01 },
      { name: "discounted_price", label: "Discounted price (৳)", type: "number", min: 0, step: 0.01 },
      { name: "deal_type", label: "Deal type", type: "select", options: [["sale", "Sale"], ["coupon", "Coupon"], ["cashback", "Cashback"], ["free_delivery", "Free delivery"]] },
      { name: "availability", label: "Availability", type: "select", options: [["online", "Online"], ["in_store", "In store"], ["both", "Online and in store"]] },
      { name: "start_date", label: "Start date", type: "date", required: true },
      { name: "expiry_date", label: "Expiry date", type: "date", required: true },
      { name: "terms", label: "Terms and conditions", type: "textarea", maxlength: 2000, wide: true },
      { name: "source_url", label: "Source / shop link", type: "url", maxlength: 255, wide: true, placeholder: "https://" },
      { name: "is_published", label: "Published (visible on the website)", type: "checkbox", wide: true },
    ];
  }

  function payload(v) {
    return { ...v, shop_id: Number(v.shop_id), category_id: v.category_id ? Number(v.category_id) : null, coupon_code: v.coupon_code || null,
             description: v.description || null, terms: v.terms || null, source_url: v.source_url || null };
  }

  function open(deal) {
    const today = new Date().toISOString().slice(0, 10);
    const values = deal ? { ...deal, shop_id: deal.shop.id, category_id: deal.category.id }
                        : { deal_type: "sale", availability: "online", is_published: true, start_date: today, discount_percent: 10 };
    Admin.formDialog({
      title: deal ? "Edit discount" : "Add discount", fields: fields(), values, submitLabel: deal ? "Save changes" : "Add discount",
      async onSubmit(v, dlg) {
        await API.request(deal ? `/api/discounts/${deal.id}` : "/api/discounts", { method: deal ? "PUT" : "POST", body: payload(v) });
        dlg.close(); UI.toast(deal ? "Discount updated" : "Discount added"); load();
      },
    });
  }

  $("#add")?.addEventListener("click", () => open(null));
  $("#table").addEventListener("click", async e => {
    const btn = e.target.closest("[data-act]"); if (!btn) return;
    const id = btn.closest("tr").dataset.id, deal = $("#table")._items[id];
    if (btn.dataset.act === "edit") return open(deal);
    if (btn.dataset.act === "toggle") {
      btn.disabled = true;
      try { await API.request(`/api/discounts/${id}/publish`, { method: "PUT", body: { is_published: !deal.is_published } }); UI.toast(deal.is_published ? "Unpublished" : "Published"); }
      catch (err) { UI.toast(err.message); }
      return load();
    }
    if (btn.dataset.act === "delete" && await Admin.confirm(`Delete “${deal.title}”? This cannot be undone.`)) {
      try { await API.request(`/api/discounts/${id}`, { method: "DELETE" }); UI.toast("Discount deleted"); load(); }
      catch (err) { Admin.notice(err.message, "Could not delete"); }
    }
  });

  const setters = { "#f-cat": "category_id", "#f-shop": "shop_id", "#f-status": "status", "#f-pub": "published", "#f-sort": "sort" };
  Object.entries(setters).forEach(([sel, key]) => $(sel)?.addEventListener("change", e => { state[key] = e.target.value; state.page = 1; load(); }));
  $("#q").addEventListener("input", Admin.debounce(e => { state.q = e.target.value.trim(); state.page = 1; load(); }));
  load();
});
