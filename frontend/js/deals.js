(function () {
  const { $, $$, esc } = UI;
  const DEFAULTS = { q: "", category: "", pct: "all", type: "", avail: "", status: "active", sort: "newest" };
  const params = UI.qs();
  const state = Object.fromEntries(Object.entries(DEFAULTS).map(([k, v]) => [k, params.get(k) || v]));
  let page = 1, request = 0, categories = [];

  function syncUrl() {
    const p = new URLSearchParams();
    Object.entries(state).forEach(([k, v]) => { if (v && v !== DEFAULTS[k]) p.set(k, v); });
    history.replaceState(null, "", location.pathname + (p.toString() ? "?" + p : ""));
  }

  function title() {
    const cat = categories.find(c => c.slug === state.category);
    if (cat) return cat.name;
    if (state.q) return `Results for “${state.q}”`;
    return state.status === "expired" ? "Expired deals" : "All deals";
  }

  function renderControls() {
    $("#page-title").textContent = title();
    document.title = title() + " - DiscoDeal";
    $$("#strip .cat-tile").forEach(t => t.classList.toggle("active", t.dataset.slug === state.category));
    ["pct", "type", "avail", "status"].forEach(name => {
      const radio = $(`input[name="${name}"][value="${state[name]}"]`);
      if (radio) radio.checked = true;
    });
    $("#sort").value = state.sort;
    $("#q-tag").innerHTML = state.q ? `<span class="tag">“${esc(state.q)}” <button type="button" id="clear-q" aria-label="Clear search">×</button></span>` : "";
    $("#clear-q")?.addEventListener("click", () => { state.q = ""; const box = $("#header-search input"); if (box) box.value = ""; apply(); });
  }

  async function load(reset) {
    const mine = ++request, grid = $("#deal-grid"), more = $("#more");
    if (reset) { page = 1; grid.innerHTML = UI.skeleton(6); more.hidden = true; }
    try {
      const data = await API.get("/api/discounts", {
        q: state.q, category: state.category, deal_type: state.type, availability: state.avail, status: state.status,
        sort: state.sort, ...UI.RANGES[state.pct], page, page_size: 9,
      });
      if (mine !== request) return;
      const html = data.items.map(UI.dealCard).join("");
      if (reset) grid.innerHTML = html || UI.empty("No deals match these filters.", '<button class="btn btn-sm" id="reset">Clear all filters</button>');
      else grid.insertAdjacentHTML("beforeend", html);
      $("#reset")?.addEventListener("click", clearAll);
      $("#count").textContent = `${data.total} ${data.total === 1 ? "deal" : "deals"} found`;
      more.hidden = data.page >= data.pages;
    } catch (e) {
      if (mine !== request) return;
      grid.innerHTML = UI.errorState(e.message);
      $("#retry")?.addEventListener("click", () => load(true));
    }
  }

  function apply() { syncUrl(); renderControls(); load(true); }
  function clearAll() { Object.assign(state, DEFAULTS); const box = $("#header-search input"); if (box) box.value = ""; apply(); }

  async function loadCategories() {
    try {
      categories = await API.get("/api/categories");
      $("#strip").innerHTML = categories.map(c => UI.categoryTile(c, { href: "#" })).join("");
      renderControls();
    } catch (e) { /* the category strip is optional */ }
  }

  $("#strip").addEventListener("click", e => {
    const tile = e.target.closest(".cat-tile");
    if (!tile) return;
    e.preventDefault();
    state.category = state.category === tile.dataset.slug ? "" : tile.dataset.slug;
    apply();
  });
  $("#filters").addEventListener("change", e => {
    if (e.target.name in DEFAULTS) { state[e.target.name] = e.target.value; apply(); }
  });
  $("#sort").addEventListener("change", e => { state.sort = e.target.value; apply(); });
  $("#clear-filters").addEventListener("click", clearAll);
  $("#more").addEventListener("click", () => { page++; load(false); });
  $("#filters-toggle").addEventListener("click", e => {
    const open = $("#filters").classList.toggle("open");
    e.currentTarget.setAttribute("aria-expanded", String(open));
  });

  renderControls();
  load(true);
  loadCategories();
})();
