(function () {
  const { $ } = UI;
  const params = UI.qs();
  const state = { q: params.get("q") || "", category_id: params.get("category_id") || "", page: Number(params.get("page")) || 1 };
  let request = 0, timer;

  function syncUrl() {
    const p = new URLSearchParams();
    if (state.q) p.set("q", state.q);
    if (state.category_id) p.set("category_id", state.category_id);
    if (state.page > 1) p.set("page", state.page);
    history.replaceState(null, "", location.pathname + (p.toString() ? "?" + p : ""));
  }

  async function load() {
    const mine = ++request, grid = $("#shop-grid");
    grid.innerHTML = UI.skeleton(6, "shop-card");
    syncUrl();
    try {
      const data = await API.get("/api/shops", { q: state.q, category_id: state.category_id, page: state.page, page_size: 9 });
      if (mine !== request) return;
      grid.innerHTML = data.items.length ? data.items.map(UI.shopCard).join("")
        : UI.empty("No shops match your search.", '<button class="btn btn-sm" id="clear">Clear search</button>');
      $("#clear")?.addEventListener("click", () => { state.q = ""; state.category_id = ""; state.page = 1; $("#shop-q").value = ""; $("#shop-cat").value = ""; load(); });
      $("#pager").hidden = data.pages <= 1;
      $("#page-info").textContent = `Page ${data.page} of ${data.pages}`;
      $("#prev").disabled = data.page <= 1;
      $("#next").disabled = data.page >= data.pages;
    } catch (e) {
      if (mine !== request) return;
      grid.innerHTML = UI.errorState(e.message);
      $("#retry")?.addEventListener("click", load);
    }
  }

  async function loadCategoryOptions() {
    try {
      const cats = await API.get("/api/categories");
      $("#shop-cat").insertAdjacentHTML("beforeend", cats.map(c => `<option value="${c.id}">${UI.esc(c.name)}</option>`).join(""));
      $("#shop-cat").value = state.category_id;
    } catch (e) { /* the filter just stays on "All categories" */ }
  }

  $("#shop-q").value = state.q;
  $("#shop-filters").addEventListener("submit", e => e.preventDefault());
  $("#shop-q").addEventListener("input", e => {
    clearTimeout(timer);
    timer = setTimeout(() => { state.q = e.target.value.trim(); state.page = 1; load(); }, 300);
  });
  $("#shop-cat").addEventListener("change", e => { state.category_id = e.target.value; state.page = 1; load(); });
  $("#prev").addEventListener("click", () => { state.page--; load(); window.scrollTo({ top: 0 }); });
  $("#next").addEventListener("click", () => { state.page++; load(); window.scrollTo({ top: 0 }); });

  loadCategoryOptions();
  load();
})();
