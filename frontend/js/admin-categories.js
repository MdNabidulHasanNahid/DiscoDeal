/* Manage Categories */
Admin.ready.then(() => {
  const { esc } = UI, root = Admin.content();
  const ICONS = ["fa-solid fa-shirt", "fa-solid fa-laptop", "fa-solid fa-utensils", "fa-solid fa-spray-can-sparkles", "fa-solid fa-basket-shopping", "fa-solid fa-plane", "fa-solid fa-house",
                 "fa-solid fa-book", "fa-solid fa-gamepad", "fa-solid fa-dumbbell", "fa-solid fa-car", "fa-solid fa-gift", "fa-solid fa-paw", "fa-solid fa-music", "fa-solid fa-mobile-screen"];
  root.innerHTML = `<div class="page-head"><p>Categories group deals and shops. Icons use Font Awesome class names.</p><button class="btn" id="add"><i class="fa-solid fa-plus"></i> Create category</button></div>
    <section class="adm-card"><div class="table-wrap" id="table"></div></section>`;
  const box = root.querySelector("#table");
  let items = {};
  const icon = c => c.icon && c.icon.startsWith("/uploads/") ? `<img src="${esc(c.icon)}" alt="" width="22" height="22">` : `<i class="${esc(c.icon || "fa-solid fa-tag")}"></i>`;

  async function load() {
    try {
      const cats = await API.get("/api/categories");
      items = Object.fromEntries(cats.map(c => [c.id, c]));
      box.innerHTML = cats.length ? `<table class="adm-table"><thead><tr><th>Icon</th><th>Name</th><th>Slug</th><th>Active deals</th><th>Shops</th><th>Actions</th></tr></thead><tbody>
        ${cats.map(c => `<tr data-id="${c.id}"><td style="font-size:1.2rem">${icon(c)}</td><td><strong>${esc(c.name)}</strong></td><td>${esc(c.slug)}</td><td>${c.deal_count}</td><td>${c.shop_count}</td>
          <td><div class="actions"><button class="btn-icon" data-act="edit">Edit</button><button class="btn-icon danger" data-act="delete">Delete</button></div></td></tr>`).join("")}</tbody></table>`
        : UI.empty("No categories yet.");
    } catch (e) { box.innerHTML = Admin.failMsg(e); box.querySelector("[data-retry]")?.addEventListener("click", load); }
  }

  function open(cat) {
    Admin.formDialog({
      title: cat ? "Edit category" : "Create category", columns: false, submitLabel: cat ? "Save changes" : "Create category", values: cat || {},
      fields: [
        { name: "name", label: "Category name", required: true, maxlength: 80 },
        { name: "icon", label: "Icon (Font Awesome class)", datalist: ICONS, placeholder: "fa-solid fa-tag", help: "Pick a suggestion or type any class from fontawesome.com/icons. Leave blank for the default tag icon." },
      ],
      async onSubmit(v, dlg) {
        await API.request(cat ? `/api/categories/${cat.id}` : "/api/categories", { method: cat ? "PUT" : "POST", body: { name: v.name, icon: v.icon || null } });
        dlg.close(); UI.toast(cat ? "Category updated" : "Category created"); load();
      },
    });
  }
  root.querySelector("#add").addEventListener("click", () => open(null));
  box.addEventListener("click", async e => {
    const btn = e.target.closest("[data-act]"); if (!btn) return;
    const cat = items[btn.closest("tr").dataset.id];
    if (btn.dataset.act === "edit") return open(cat);
    if (await Admin.confirm(`Delete the category “${cat.name}”?`)) {
      try { await API.request(`/api/categories/${cat.id}`, { method: "DELETE" }); UI.toast("Category deleted"); load(); }
      catch (err) { Admin.notice(err.message, "Could not delete"); }
    }
  });
  load();
});
