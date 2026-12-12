/* Submitted Deals: review, approve, reject */
Admin.ready.then(() => {
  const { esc } = UI, root = Admin.content();
  const state = { status: "pending", q: "", page: 1 };
  let request = 0;
  root.innerHTML = `<div class="page-head"><p>Deals suggested by users. Approving creates a real deal (and the shop, if it is new).</p></div>
    <div class="tabs" role="tablist">${["pending", "approved", "rejected", ""].map(s => `<button class="chip ${s === "pending" ? "active" : ""}" data-status="${s}" role="tab">${s ? s[0].toUpperCase() + s.slice(1) : "All"}</button>`).join("")}</div>
    <div class="adm-toolbar"><input type="search" id="q" placeholder="Search title or shop" aria-label="Search submissions" maxlength="100"></div>
    <section class="adm-card"><div class="table-wrap" id="table"></div><div class="pager" id="pager" hidden></div></section>`;
  const $ = s => root.querySelector(s);

  async function load() {
    const mine = ++request, box = $("#table");
    box.innerHTML = UI.skeleton(1, "skeleton");
    try {
      const data = await API.get("/api/submissions", { ...state, page_size: 10 });
      if (mine !== request) return;
      box.innerHTML = data.items.length ? `<table class="adm-table"><thead><tr><th>Deal</th><th>Submitted by</th><th>Category</th><th>%</th><th>Expires</th><th>Status</th><th>Actions</th></tr></thead><tbody>
        ${data.items.map(s => `<tr data-id="${s.id}"><td><strong>${esc(s.title)}</strong><small class="muted" style="display:block">${esc(s.shop_name)}</small></td>
          <td>${s.submitted_by ? esc(s.submitted_by.full_name) + `<small class="muted" style="display:block">${esc(s.submitted_by.email)}</small>` : "—"}</td>
          <td>${esc(s.category ? s.category.name : "—")}</td><td>${s.discount_percent}%</td><td>${UI.date(s.expiry_date)}</td><td>${Admin.pill(s.status)}</td>
          <td><button class="btn-icon" data-act="review">${s.status === "pending" ? "Review" : "View"}</button></td></tr>`).join("")}</tbody></table>`
        : UI.empty("No submissions here.");
      box._items = Object.fromEntries(data.items.map(s => [s.id, s]));
      Admin.pager($("#pager"), data, p => { state.page = p; load(); });
    } catch (e) { if (mine !== request) return; box.innerHTML = Admin.failMsg(e); box.querySelector("[data-retry]")?.addEventListener("click", load); }
  }

  function review(s) {
    const pending = s.status === "pending";
    const link = u => u ? `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(u)}</a>` : "—";
    const body = `<dl class="kv"><dt>Title</dt><dd>${esc(s.title)}</dd><dt>Shop</dt><dd>${esc(s.shop_name)}</dd><dt>Category</dt><dd>${esc(s.category ? s.category.name : "—")}</dd>
      <dt>Discount</dt><dd>${s.discount_percent}%</dd><dt>Prices</dt><dd>${s.original_price !== null ? UI.money(s.original_price) : "—"} → ${s.discounted_price !== null ? UI.money(s.discounted_price) : "—"}</dd>
      <dt>Coupon code</dt><dd>${esc(s.coupon_code || "—")}</dd><dt>Dates</dt><dd>${UI.date(s.start_date)} to ${UI.date(s.expiry_date)}</dd>
      <dt>Description</dt><dd>${esc(s.description || "—")}</dd><dt>Source</dt><dd>${link(s.source_url)}</dd>
      <dt>Submitted by</dt><dd>${s.submitted_by ? esc(s.submitted_by.full_name + " (" + s.submitted_by.email + ")") : "—"}</dd><dt>Status</dt><dd>${Admin.pill(s.status)}</dd>
      ${!pending && s.admin_note ? `<dt>Admin note</dt><dd>${esc(s.admin_note)}</dd>` : ""}${s.discount_id ? `<dt>Live deal</dt><dd><a href="/pages/deal.html?id=${s.discount_id}" target="_blank">Open deal #${s.discount_id}</a></dd>` : ""}</dl>
      ${pending ? `<div class="field" style="margin-top:14px"><label for="note">Note to the submitter (optional)</label><textarea id="note" rows="2" maxlength="500"></textarea></div>
      <label class="check"><input type="checkbox" id="publish" checked> Publish the deal immediately when approving</label>` : ""}`;
    const decide = kind => async dlg => {
      const note = dlg.el.querySelector("#note").value.trim() || null;
      await API.request(`/api/submissions/${s.id}/${kind}`, { method: "PUT", body: { admin_note: note, publish: dlg.el.querySelector("#publish").checked } });
      dlg.close(); UI.toast(kind === "approve" ? "Deal approved" : "Submission rejected"); load();
    };
    Admin.dialog({ title: pending ? "Review submission" : "Submission details", body,
      buttons: pending ? [{ label: "Close", cls: "btn-light" }, { label: "Reject", cls: "btn-danger", onClick: decide("reject") }, { label: "Approve", onClick: decide("approve") }] : [{ label: "Close" }] });
  }

  $("#table").addEventListener("click", e => { const b = e.target.closest("[data-act]"); if (b) review($("#table")._items[b.closest("tr").dataset.id]); });
  root.querySelector(".tabs").addEventListener("click", e => {
    const c = e.target.closest(".chip"); if (!c) return;
    state.status = c.dataset.status; state.page = 1;
    root.querySelectorAll(".tabs .chip").forEach(x => x.classList.toggle("active", x === c)); load();
  });
  $("#q").addEventListener("input", Admin.debounce(e => { state.q = e.target.value.trim(); state.page = 1; load(); }));
  load();
});
