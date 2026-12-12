/* Admin dashboard: every number and chart point comes from GET /api/admin/dashboard (MySQL) */
Admin.ready.then(() => {
  const { esc } = UI, root = Admin.content();
  const COLORS = ["#3cc3df", "#ffa929", "#5b6ef0", "#ff8a8a"];
  let days = 7;

  const growth = g => g === null || g === undefined ? `<span class="delta">No data last month</span>`
    : `<span class="delta ${g >= 0 ? "up" : "down"}">${g >= 0 ? "↑" : "↓"} ${Math.abs(g)}% vs last month</span>`;

  function stat(icon, label, value, extra = "", href = "") {
    const tag = href ? "a" : "div";
    return `<${tag} class="stat" ${href ? `href="${href}"` : ""}><span class="ico"><i class="fa-solid ${icon}"></i></span>
      <div><div class="lbl">${label}</div><div class="num">${value}</div></div>${extra}</${tag}>`;
  }

  function lineChart(points) {
    const W = 640, H = 230, L = 38, R = 12, T = 12, B = 28;
    const max = Math.max(...points.map(p => p.total), 1);
    const step = max <= 5 ? 1 : Math.pow(10, Math.floor(Math.log10(max / 4))) * ([1, 2, 5].find(m => max / 4 <= m * Math.pow(10, Math.floor(Math.log10(max / 4)))) || 10);
    const top = Math.ceil(max / step) * step;
    const x = i => L + (points.length === 1 ? 0 : i * (W - L - R) / (points.length - 1));
    const y = v => T + (H - T - B) * (1 - v / top);
    const grid = []; for (let v = 0; v <= top; v += step) grid.push(`<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="#e8e0d6"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end" font-size="11" fill="#6d605b">${v}</text>`);
    const line = points.map((p, i) => `${i ? "L" : "M"}${x(i)},${y(p.total)}`).join(" ");
    const area = `${line} L${x(points.length - 1)},${y(0)} L${x(0)},${y(0)} Z`;
    const every = Math.ceil(points.length / 7);
    const labels = points.map((p, i) => i % every === 0 || i === points.length - 1
      ? `<text x="${x(i)}" y="${H - 8}" text-anchor="${i === points.length - 1 ? "end" : i === 0 ? "start" : "middle"}" font-size="11" fill="#6d605b">${new Date(p.date + "T00:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short" })}</text>` : "").join("");
    const dots = points.map((p, i) => `<circle cx="${x(i)}" cy="${y(p.total)}" r="3.5" fill="#7b5e57"><title>${UI.date(p.date)}: ${p.total} discounts</title></circle>`).join("");
    return `<svg class="svg-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Total discounts over the last ${points.length} days">${grid.join("")}<path d="${area}" fill="#7b5e57" fill-opacity=".12"/><path d="${line}" fill="none" stroke="#7b5e57" stroke-width="2.5"/>${dots}${labels}</svg>`;
  }

  function donut(items) {
    const total = items.reduce((s, i) => s + i.count, 0);
    if (!total) return `<p class="muted">No discounts yet.</p>`;
    const r = 56, c = 2 * Math.PI * r; let offset = 0;
    const segs = items.map((it, i) => {
      const len = it.count / total * c;
      const seg = `<circle r="${r}" cx="80" cy="80" fill="none" stroke="${COLORS[i % COLORS.length]}" stroke-width="26" stroke-dasharray="${len} ${c - len}" stroke-dashoffset="${-offset}" transform="rotate(-90 80 80)"><title>${esc(it.name)}: ${it.count}</title></circle>`;
      offset += len; return seg;
    }).join("");
    return `<div class="donut-wrap"><svg viewBox="0 0 160 160" width="170" height="170" role="img" aria-label="Discounts by category">${segs}
      <text x="80" y="76" text-anchor="middle" font-size="11" fill="#6d605b">Discounts</text><text x="80" y="96" text-anchor="middle" font-size="18" font-weight="700">${total}</text></svg>
      <ul class="legend">${items.map((it, i) => `<li><i style="background:${COLORS[i % COLORS.length]}"></i>${esc(it.name)} <strong>${it.count}</strong></li>`).join("")}</ul></div>`;
  }

  async function load() {
    root.innerHTML = `<div class="stat-cards">${UI.skeleton(4, "stat skeleton")}</div>`;
    try {
      const d = await API.get("/api/admin/dashboard", { days });
      const c = d.cards, g = d.growth_vs_last_month;
      root.innerHTML = `
        <div class="stat-cards">
          ${stat("fa-tag", "Total Discounts", c.total_discounts, growth(g.discounts), "/admin/discounts.html")}
          ${stat("fa-circle-check", "Active Discounts", c.active_discounts, "", "/admin/discounts.html")}
          ${stat("fa-hourglass-end", "Expired Discounts", c.expired_discounts, "", "/admin/expired.html")}
          ${stat("fa-store", "Total Shops", c.total_shops, growth(g.shops), "/admin/shops.html")}
          ${stat("fa-layer-group", "Total Categories", c.total_categories, "", "/admin/categories.html")}
          ${stat("fa-users", "Registered Users", c.registered_users, growth(g.users), "/admin/users.html")}
          ${stat("fa-inbox", "Pending Submissions", c.pending_submissions, "", "/admin/submissions.html")}
        </div>
        <div class="charts">
          <section class="adm-card"><div class="chart-head"><h2>Overview</h2>
            <select id="range" aria-label="Time range"><option value="7">Last 7 days</option><option value="30">Last 30 days</option><option value="90">Last 90 days</option></select></div>
            ${lineChart(d.discounts_over_time)}</section>
          <section class="adm-card"><h2>Discounts by category</h2>${donut(d.category_breakdown)}</section>
        </div>
        <section class="adm-card"><div class="chart-head"><h2>Recent Discounts</h2><a class="btn btn-sm" href="/admin/discounts.html">View Details</a></div>
          <div class="table-wrap"><table class="adm-table"><thead><tr><th>Discount</th><th>Shop</th><th>Category</th><th>Discount %</th><th>Status</th></tr></thead><tbody>
          ${d.recent_discounts.map(r => `<tr><td>${esc(r.title)}</td><td><div class="cell-main">${UI.logo({ name: r.shop_name, logo_url: r.shop_logo_url })}${esc(r.shop_name)}</div></td>
            <td>${esc(r.category_name)}</td><td>${r.discount_percent}%</td><td>${Admin.pill(r.is_published ? r.status : "unpublished")}</td></tr>`).join("") || `<tr><td colspan="5" class="muted">No discounts yet.</td></tr>`}
          </tbody></table></div></section>`;
      document.getElementById("range").value = String(days);
      document.getElementById("range").addEventListener("change", e => { days = Number(e.target.value); load(); });
    } catch (e) {
      root.innerHTML = Admin.failMsg(e);
      root.querySelector("[data-retry]")?.addEventListener("click", load);
    }
  }
  load();
});
