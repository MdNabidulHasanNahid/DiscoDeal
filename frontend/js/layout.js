/* Injects the SAME header and footer on every public page.
   Usage in a page:  <div id="site-header" data-active="shops"></div> ... <div id="site-footer"></div>
   Then:             <script src="/js/layout.js"></script>
   Edit header/footer HERE only - all pages update together. */
(function () {
  const NAV = [
    ["home", "Home", "/index.html"],
    ["shops", "Shops", "/pages/shops.html"],
    ["categories", "Categories", "/pages/categories.html"],
    ["submit", "Submit Deal", "/pages/submit-deal.html"],
  ];

  function getUser() {
    try { return JSON.parse(sessionStorage.getItem("dd_user") || localStorage.getItem("dd_user")); } catch (e) { return null; }
  }

  function authHtml() {
    const user = getUser();
    if (user) {
      const admin = user.role === "admin" ? '<a href="/admin/dashboard.html">Admin</a>' : "";
      return `${admin}<a href="/pages/profile.html">${escapeHtml(user.full_name.split(" ")[0])}</a>
              <button class="btn btn-light btn-sm" id="logout-btn">Logout</button>`;
    }
    return `<a href="/pages/login.html">Login</a>
            <a class="btn btn-light btn-sm" href="/pages/register.html">Sign Up</a>`;
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function renderHeader(el) {
    const active = el.dataset.active || "";
    const links = NAV.map(([key, label, href]) =>
      `<a href="${href}" class="${key === active ? "active" : ""}">${label}</a>`).join("");
    el.outerHTML = `
      <header class="site-header" id="site-header">
        <div class="container bar">
          <a class="brand" href="/index.html">DiscoDeal</a>
          <nav class="main-nav" aria-label="Main">${links}</nav>
          <form class="header-search" id="header-search" role="search">
            <input type="search" name="q" placeholder="Search deals, shops, categories" aria-label="Search">
          </form>
          <div class="auth-links">${authHtml()}</div>
          <button class="nav-toggle" id="nav-toggle" aria-label="Menu">&#9776;</button>
        </div>
      </header>`;
  }

  function renderFooter(el) {
    el.outerHTML = `
      <footer class="site-footer">
        <div class="container">
          <div class="footer-cols">
            <div><h4>Explore</h4>
              <a href="/pages/deals.html">All Deals</a>
              <a href="/pages/categories.html">Categories</a>
              <a href="/pages/shops.html">Popular Shops</a></div>
            <div><h4>Support</h4>
              <a href="/pages/profile.html">My Account</a>
              <a href="mailto:support@discodeal.local">Contact Us</a></div>
          </div>
          <p class="footer-copy">&copy; ${new Date().getFullYear()} DiscoDeal. All rights reserved.</p>
        </div>
      </footer>`;
  }

  document.addEventListener("DOMContentLoaded", () => {
    const h = document.getElementById("site-header");
    const f = document.getElementById("site-footer");
    if (h) renderHeader(h);
    if (f) renderFooter(f);

    document.getElementById("nav-toggle")?.addEventListener("click", () =>
      document.getElementById("site-header").classList.toggle("open"));

    const searchBox = document.querySelector("#header-search input");
    if (searchBox && location.pathname.endsWith("/deals.html")) searchBox.value = new URLSearchParams(location.search).get("q") || "";

    document.getElementById("header-search")?.addEventListener("submit", e => {
      e.preventDefault();
      const q = new FormData(e.target).get("q").trim();
      if (q) location.href = "/pages/deals.html?q=" + encodeURIComponent(q);
    });

    document.getElementById("logout-btn")?.addEventListener("click", () => {
      ["dd_token", "dd_user"].forEach(k => { localStorage.removeItem(k); sessionStorage.removeItem(k); });
      location.href = "/index.html";
    });
  });
})();
