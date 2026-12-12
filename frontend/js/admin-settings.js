/* Settings: admin account, password, activity log */
Admin.ready.then(me => {
  const { esc } = UI, root = Admin.content();
  let logPage = 1;
  root.innerHTML = `<div class="report-grid">
    <section class="adm-card"><h2>Account</h2><form id="acct" novalidate>
      <div class="field"><label for="full_name">Full name</label><input id="full_name" maxlength="100" value="${esc(me.full_name)}"></div>
      <div class="field"><label for="email">Email</label><input id="email" type="email" value="${esc(me.email)}"></div>
      <p class="error-text" id="acct-err" role="alert" hidden></p><button class="btn" type="submit">Save changes</button></form></section>
    <section class="adm-card"><h2>Change password</h2><form id="pw" novalidate>
      <div class="field"><label for="cur">Current password</label><input id="cur" type="password" autocomplete="current-password"></div>
      <div class="field"><label for="new">New password</label><input id="new" type="password" autocomplete="new-password"><p class="hint">At least 8 characters, with a letter and a number.</p></div>
      <div class="field"><label for="conf">Confirm new password</label><input id="conf" type="password" autocomplete="new-password"></div>
      <p class="error-text" id="pw-err" role="alert" hidden></p><button class="btn" type="submit">Update password</button></form></section>
  </div>
  <section class="adm-card" style="margin-top:16px"><h2>Recent admin activity</h2><div class="table-wrap" id="log"></div><div class="pager" id="log-pager" hidden></div></section>`;
  const $ = s => root.querySelector(s);
  const err = (id, m) => { const el = $(id); el.textContent = m || ""; el.hidden = !m; };

  $("#acct").addEventListener("submit", async e => {
    e.preventDefault(); err("#acct-err", "");
    try {
      const u = await API.request("/api/auth/me", { method: "PUT", body: { full_name: $("#full_name").value.trim(), email: $("#email").value.trim() } });
      API.saveUser(u); document.querySelector(".adm-who small").textContent = u.full_name; UI.toast("Account updated");
    } catch (x) { err("#acct-err", x.message); }
  });
  $("#pw").addEventListener("submit", async e => {
    e.preventDefault(); err("#pw-err", "");
    const body = { current_password: $("#cur").value, new_password: $("#new").value, confirm_password: $("#conf").value };
    if (body.new_password !== body.confirm_password) return err("#pw-err", "Passwords do not match.");
    try { await API.request("/api/auth/change-password", { method: "PUT", body }); e.target.reset(); UI.toast("Password updated"); }
    catch (x) { err("#pw-err", x.message); }
  });

  async function loadLog() {
    try {
      const d = await API.get("/api/admin/logs", { page: logPage, page_size: 10 });
      $("#log").innerHTML = d.items.length ? `<table class="adm-table"><thead><tr><th>When</th><th>Admin</th><th>Action</th><th>Item</th><th>Details</th></tr></thead><tbody>
        ${d.items.map(l => `<tr><td>${esc(new Date(l.created_at.replace(" ", "T") + (/[zZ]|[+-]\d\d:?\d\d$/.test(l.created_at) ? "" : "Z")).toLocaleString("en-GB"))}</td><td>${esc(l.admin || "—")}</td><td>${esc(l.action)}</td><td>${esc(l.entity_type)}${l.entity_id ? " #" + l.entity_id : ""}</td><td>${esc(l.details || "")}</td></tr>`).join("")}</tbody></table>` : UI.empty("No activity recorded yet.");
      Admin.pager($("#log-pager"), d, p => { logPage = p; loadLog(); });
    } catch (x) { $("#log").innerHTML = Admin.failMsg(x); $("#log").querySelector("[data-retry]")?.addEventListener("click", loadLog); }
  }
  loadLog();
});
