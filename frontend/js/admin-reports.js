/* Reports: all figures from GET /api/admin/reports */
Admin.ready.then(async () => {
  const { esc } = UI, root = Admin.content();
  root.innerHTML = `<div class="state"><p>Loading reports…</p></div>`;
  async function load() {
    try {
      const r = await API.get("/api/admin/reports");
      const maxCat = Math.max(...r.discounts_by_category.map(c => c.total), 1);
      const maxViews = Math.max(...r.popular_shops.map(s => s.views + s.favorites), 1);
      const a = r.active_vs_expired, aTotal = Math.max(a.active + a.expired + a.upcoming + a.unpublished, 1), s = r.submissions;
      const decided = s.approved + s.rejected;
      const pct = n => (n / aTotal * 100).toFixed(1);
      root.innerHTML = `<div class="report-grid">
        <section class="adm-card"><h2>Total discounts by category</h2>
          ${r.discounts_by_category.map(c => `<div class="bar-row"><span>${esc(c.category)}</span><div class="bar" title="${c.active} active of ${c.total}"><i style="width:${c.active / maxCat * 100}%;background:#2e7d32"></i><i style="width:${(c.total - c.active) / maxCat * 100}%;background:#b9aea4"></i></div><span>${c.active}/${c.total}</span></div>`).join("") || '<p class="muted">No data.</p>'}
          <p class="hint"><span style="color:#2e7d32">■</span> active now &nbsp; <span style="color:#b9aea4">■</span> other</p></section>

        <section class="adm-card"><h2>Active versus expired</h2>
          <div class="bar" style="height:22px;margin-bottom:14px" role="img" aria-label="Active ${a.active}, expired ${a.expired}, upcoming ${a.upcoming}, unpublished ${a.unpublished}">
            <i style="width:${pct(a.active)}%;background:#2e7d32"></i><i style="width:${pct(a.expired)}%;background:#b3261e"></i><i style="width:${pct(a.upcoming)}%;background:#6d605b"></i><i style="width:${pct(a.unpublished)}%;background:#b9aea4"></i></div>
          <div class="big-nums"><div><b>${a.active}</b><span class="muted">Active</span></div><div><b>${a.expired}</b><span class="muted">Expired</span></div><div><b>${a.upcoming}</b><span class="muted">Upcoming</span></div></div>
          <p class="muted">Unpublished (hidden): ${a.unpublished}</p></section>

        <section class="adm-card"><h2>Most popular shops</h2>
          <div class="table-wrap"><table class="adm-table"><thead><tr><th>#</th><th>Shop</th><th>Deals</th><th>Views</th><th>Favorites</th></tr></thead><tbody>
          ${r.popular_shops.map((sh, i) => `<tr><td>${i + 1}</td><td><div class="cell-main">${UI.logo(sh)}<div><strong>${esc(sh.name)}</strong><div class="bar" style="width:120px;height:6px;margin-top:4px"><i style="width:${(sh.views + sh.favorites) / maxViews * 100}%;background:var(--c-mauve)"></i></div></div></div></td><td>${sh.deals}</td><td>${sh.views}</td><td>${sh.favorites}</td></tr>`).join("") || '<tr><td colspan="5" class="muted">No data.</td></tr>'}
          </tbody></table></div></section>

        <section class="adm-card"><h2>User submission statistics</h2>
          <div class="big-nums"><div><b>${s.pending}</b><span class="muted">Pending</span></div><div><b>${s.approved}</b><span class="muted">Approved</span></div><div><b>${s.rejected}</b><span class="muted">Rejected</span></div></div>
          <p class="muted" style="margin-bottom:10px">Total ${s.total} · approval rate ${decided ? Math.round(s.approved / decided * 100) + "%" : "n/a"}</p>
          <h2 style="font-size:.92rem">Top submitters</h2>
          ${s.top_submitters.length ? `<ol style="padding-left:20px">${s.top_submitters.map(u => `<li>${esc(u.name)} — ${u.submissions} ${u.submissions === 1 ? "deal" : "deals"}</li>`).join("")}</ol>` : '<p class="muted">No submissions yet.</p>'}</section>
      </div>`;
    } catch (e) { root.innerHTML = Admin.failMsg(e); root.querySelector("[data-retry]")?.addEventListener("click", load); }
  }
  load();
});
