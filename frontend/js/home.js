(function () {
  const { $, $$, esc } = UI;
  const dealsEl = $("#trending");
  let dealsRequest = 0;

  async function loadCategories() {
    try {
      const cats = await API.get("/api/categories");
      $("#category-row").innerHTML = cats.map(c => UI.categoryTile(c)).join("");
    } catch (e) {
      $("#category-row").innerHTML = "";
    }
  }

  async function loadDeals(range) {
    const mine = ++dealsRequest;                       // ignore slow answers from an older click
    dealsEl.innerHTML = UI.skeleton(6);
    try {
      const data = await API.get("/api/discounts", { ...UI.RANGES[range], sort: "popular", page_size: 6 });
      if (mine !== dealsRequest) return;
      dealsEl.innerHTML = data.items.length
        ? data.items.map(UI.dealCard).join("")
        : UI.empty("No deals in this range right now.", '<button class="btn btn-sm" id="show-all">Show all deals</button>');
      $("#show-all")?.addEventListener("click", () => selectRange("all"));
    } catch (e) {
      if (mine !== dealsRequest) return;
      dealsEl.innerHTML = UI.errorState(e.message);
      $("#retry")?.addEventListener("click", () => loadDeals(range));
    }
  }

  function selectRange(range) {
    $$("#pct-chips .chip").forEach(c => c.classList.toggle("active", c.dataset.range === range));
    loadDeals(range);
  }

  async function loadShops() {
    const el = $("#popular-shops");
    try {
      const data = await API.get("/api/shops", { sort: "deals", page_size: 6 });
      el.innerHTML = data.items.length ? data.items.map(UI.shopCard).join("") : UI.empty("No shops yet.");
    } catch (e) {
      el.innerHTML = UI.errorState(e.message, "retry-shops");
      $("#retry-shops")?.addEventListener("click", loadShops);
    }
  }

  $("#pct-chips").addEventListener("click", e => {
    const chip = e.target.closest(".chip");
    if (chip) selectRange(chip.dataset.range);
  });

  loadCategories();
  loadDeals("all");
  loadShops();
})();
