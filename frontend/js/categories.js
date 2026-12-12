(async function () {
  const grid = UI.$("#cat-grid");
  async function load() {
    grid.innerHTML = UI.skeleton(6, "cat-tile big");
    try {
      const cats = await API.get("/api/categories");
      grid.innerHTML = cats.length ? cats.map(c => UI.categoryTile(c, { big: true })).join("") : UI.empty("No categories yet.");
    } catch (e) {
      grid.innerHTML = UI.errorState(e.message);
      UI.$("#retry")?.addEventListener("click", load);
    }
  }
  load();
})();
