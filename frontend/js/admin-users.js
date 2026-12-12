/* Manage Users */
Admin.ready.then(me => {
  const { esc } = UI, root = Admin.content();
  const state = { q: "", role: "", is_active: "", page: 1 };
  let request = 0;
  root.innerHTML = `<div class="page-head"><p>View registered accounts and activate or deactivate them.</p></div>
    <div class="adm-toolbar"><input type="search" id="q" placeholder="Search name or email" aria-label="Search users" maxlength="100">
      <select id="f-role" aria-label="Role"><option value="">All roles</option><option value="user">Users</option><option value="admin">Admins</option></select>
      <select id="f-active" aria-label="Status"><option value="">Any status</option><option value="true">Active</option><option value="false">Deactivated</option></select></div>
    <section class="adm-card"><div class="table-wrap" id="table"></div><div class="pager" id="pager" hidden></div></section>`;
  const $ = s => root.querySelector(s);

  async function load() {
    const mine = ++request, box = $("#table");
    box.innerHTML = UI.skeleton(1, "skeleton");
    try {
      const data = await API.get("/api/admin/users", { ...state, page_size: 10 });
      if (mine !== request) return;
      box.innerHTML = data.items.length ? `<table class="adm-table"><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Submissions</th><th>Favorites</th><th>Joined</th><th>Status</th><th>Actions</th></tr></thead><tbody>
        ${data.items.map(u => `<tr data-id="${u.id}"><td><strong>${esc(u.full_name)}</strong></td><td>${esc(u.email)}</td><td>${Admin.pill(u.role)}</td><td>${u.submissions_count}</td><td>${u.favorites_count}</td>
          <td>${UI.date(u.created_at.slice(0, 10))}</td><td>${Admin.pill(u.is_active ? "active" : "deactivated")}</td>
          <td><div class="actions"><button class="btn-icon" data-act="view">View</button>
            ${u.id === me.id ? '<span class="muted">You</span>' : `<button class="btn-icon ${u.is_active ? "danger" : ""}" data-act="status">${u.is_active ? "Deactivate" : "Activate"}</button>`}</div></td></tr>`).join("")}</tbody></table>`
        : UI.empty("No users match your search.");
      box._items = Object.fromEntries(data.items.map(u => [u.id, u]));
      Admin.pager($("#pager"), data, p => { state.page = p; load(); });
    } catch (e) { if (mine !== request) return; box.innerHTML = Admin.failMsg(e); box.querySelector("[data-retry]")?.addEventListener("click", load); }
  }

  $("#table").addEventListener("click", async e => {
    const btn = e.target.closest("[data-act]"); if (!btn) return;
    const u = $("#table")._items[btn.closest("tr").dataset.id];
    if (btn.dataset.act === "view") {
      return Admin.dialog({ title: "User details", small: true, buttons: [{ label: "Close" }],
        body: `<dl class="kv"><dt>Name</dt><dd>${esc(u.full_name)}</dd><dt>Email</dt><dd>${esc(u.email)}</dd><dt>Role</dt><dd>${esc(u.role)}</dd>
          <dt>Status</dt><dd>${u.is_active ? "Active" : "Deactivated"}</dd><dt>Joined</dt><dd>${UI.date(u.created_at.slice(0, 10))}</dd>
          <dt>Submitted deals</dt><dd>${u.submissions_count}</dd><dt>Saved favorites</dt><dd>${u.favorites_count}</dd></dl>` });
    }
    const activate = !u.is_active;
    if (!activate && !await Admin.confirm(`Deactivate ${u.full_name}? They will be signed out and unable to log in.`, { okLabel: "Deactivate" })) return;
    try { await API.request(`/api/admin/users/${u.id}/status`, { method: "PUT", body: { is_active: activate } }); UI.toast(activate ? "Account activated" : "Account deactivated"); load(); }
    catch (err) { Admin.notice(err.message, "Could not update"); }
  });
  $("#f-role").addEventListener("change", e => { state.role = e.target.value; state.page = 1; load(); });
  $("#f-active").addEventListener("change", e => { state.is_active = e.target.value; state.page = 1; load(); });
  $("#q").addEventListener("input", Admin.debounce(e => { state.q = e.target.value.trim(); state.page = 1; load(); }));
  load();
});
