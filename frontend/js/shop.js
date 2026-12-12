(async function () {
  const { $, $$, esc } = UI;
  const id = Number(UI.qs().get("id"));
  const info = $("#shop-info"), grid = $("#shop-deals"), more = $("#more");
  const state = { status: "active", page: 1 };
  let request = 0;

  function notFound(msg) {
    info.innerHTML = `<div class="state">${UI.empty(msg, '<a class="btn btn-sm" href="/pages/shops.html">Browse all shops</a>')}</div>`;
    $(".tabs").hidden = true;
  }

  async function loadShop() {
    if (!id) return notFound("This shop link is not valid.");
    try {
      const s = await API.get(`/api/shops/${id}`);
      document.title = `${s.name} - DiscoDeal`;
      info.innerHTML = `<section class="shop-hero">${UI.logo(s, "lg")}<div>
        <h1>${esc(s.name)}</h1>
        <p class="muted">${esc(s.category ? s.category.name : "Shop")} · ${s.active_deals_count} active ${s.active_deals_count === 1 ? "deal" : "deals"}</p>
        <p>${esc(s.description || "")}</p>
        <div class="links">${s.website_url ? `<a class="btn btn-outline btn-sm" href="${esc(s.website_url)}" target="_blank" rel="noopener noreferrer"><i class="fa-solid fa-arrow-up-right-from-square"></i> ${esc(s.website_url.replace(/^https?:\/\//, ""))}</a>` : ""}</div>
      </div></section>`;
      loadDeals(true);
    } catch (e) {
      notFound(e.status === 404 ? "We could not find this shop." : e.message);
    }
  }

  async function loadDeals(reset) {
    const mine = ++request;
    if (reset) { state.page = 1; grid.innerHTML = UI.skeleton(3); more.hidden = true; }
    try {
      const data = await API.get("/api/discounts", { shop_id: id, status: state.status, sort: state.status === "expired" ? "newest" : "highest_discount", page: state.page, page_size: 6 });
      if (mine !== request) return;
      const html = data.items.map(UI.dealCard).join("");
      if (reset) grid.innerHTML = html || UI.empty(state.status === "active" ? "No active offers from this shop right now." : "No past offers to show.");
      else grid.insertAdjacentHTML("beforeend", html);
      more.hidden = data.page >= data.pages;
    } catch (e) {
      if (mine !== request) return;
      grid.innerHTML = UI.errorState(e.message);
      $("#retry")?.addEventListener("click", () => loadDeals(true));
    }
  }

  $(".tabs").addEventListener("click", e => {
    const tab = e.target.closest(".chip");
    if (!tab) return;
    state.status = tab.dataset.status;
    $$(".tabs .chip").forEach(t => t.classList.toggle("active", t === tab));
    loadDeals(true);
  });
  more.addEventListener("click", () => { state.page++; loadDeals(false); });

  loadShop();
})();
