/* My Account page: profile, submissions, favorites, change password */
(async function () {
  const { $, $$, esc } = UI;
  const gate = $("#gate");
  if (!API.isLoggedIn()) {
    gate.hidden = false;
    gate.innerHTML = `<div class="panel state"><i class="fa-solid fa-lock"></i><p>Please log in to see your account.</p>
      <a class="btn" href="/pages/login.html?next=/pages/profile.html">Login</a></div>`;
    return;
  }

  let me;
  try { me = await API.get("/api/auth/me"); }
  catch (e) {
    gate.hidden = false;
    gate.innerHTML = `<div class="panel state"><p>${esc(e.status === 401 ? "Your session expired. Please log in again." : e.message)}</p><a class="btn" href="/pages/login.html?next=/pages/profile.html">Login</a></div>`;
    return;
  }
  API.saveUser(me);
  $("#account").hidden = false;

  function fillProfile() {
    $("#welcome").textContent = `Signed in as ${me.email}` + (me.role === "admin" ? " (administrator)" : "");
    $("#full_name").value = me.full_name; $("#email").value = me.email;
    $("#member-since").textContent = "Member since " + UI.date(me.created_at.slice(0, 10));
  }
  fillProfile();

  function msg(id, text) { const el = $(id); el.textContent = text || ""; el.hidden = !text; }

  // ---- tabs
  const loaded = {};
  function show(tab) {
    $$(".tabs .chip").forEach(c => c.classList.toggle("active", c.dataset.tab === tab));
    ["profile", "submissions", "favorites", "password"].forEach(t => $("#tab-" + t).hidden = t !== tab);
    if (tab === "submissions") loadSubmissions();
    if (tab === "favorites") loadFavorites();
    history.replaceState(null, "", "#" + tab);
  }
  $(".tabs").addEventListener("click", e => { const c = e.target.closest(".chip"); if (c) show(c.dataset.tab); });

  // ---- profile form
  $("#profile-form").addEventListener("submit", async e => {
    e.preventDefault(); msg("#profile-error", "");
    const body = { full_name: $("#full_name").value.trim(), email: $("#email").value.trim() };
    if (body.full_name.length < 2) return msg("#profile-error", "Enter your full name.");
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(body.email)) return msg("#profile-error", "Enter a valid email address.");
    try {
      me = await API.request("/api/auth/me", { method: "PUT", body });
      API.saveUser(me); fillProfile(); UI.toast("Profile updated");
      const authLink = document.querySelector(".auth-links a[href='/pages/profile.html']"); if (authLink) authLink.textContent = me.full_name.split(" ")[0];
    } catch (err) { msg("#profile-error", err.message); }
  });

  // ---- password form
  $("#password-form").addEventListener("submit", async e => {
    e.preventDefault(); msg("#password-error", "");
    const body = { current_password: $("#current_password").value, new_password: $("#new_password").value, confirm_password: $("#confirm_password").value };
    if (!body.current_password) return msg("#password-error", "Enter your current password.");
    if (body.new_password.length < 8 || !/[A-Za-z]/.test(body.new_password) || !/\d/.test(body.new_password)) return msg("#password-error", "New password needs at least 8 characters, with a letter and a number.");
    if (body.new_password !== body.confirm_password) return msg("#password-error", "Passwords do not match.");
    try {
      await API.request("/api/auth/change-password", { method: "PUT", body });
      e.target.reset(); UI.toast("Password updated");
    } catch (err) { msg("#password-error", err.message); }
  });

  // ---- submissions
  let subPage = 1;
  async function loadSubmissions() {
    const box = $("#sub-list");
    box.innerHTML = UI.skeleton(2, "sub-card");
    try {
      const data = await API.get("/api/submissions", { page: subPage, page_size: 6 });
      box.innerHTML = data.items.length ? data.items.map(s => `<article class="sub-card">
        <div><h3>${esc(s.title)}</h3><p class="muted">${esc(s.shop_name)} · ${esc(s.category ? s.category.name : "No category")} · ${s.discount_percent}% off · expires ${UI.date(s.expiry_date)}</p></div>
        <span class="pill ${esc(s.status)}">${esc(s.status.charAt(0).toUpperCase() + s.status.slice(1))}</span>
        ${s.admin_note ? `<p class="note"><strong>Admin note:</strong> ${esc(s.admin_note)}</p>` : ""}
        ${s.status === "approved" && s.discount_id ? `<p class="muted"><a class="deal-link" href="/pages/deal.html?id=${s.discount_id}">View the live deal →</a></p>` : ""}
        <p class="muted">Submitted ${UI.date(s.created_at.slice(0, 10))}</p></article>`).join("")
        : UI.empty("You have not submitted any deals yet.", '<a class="btn btn-sm" href="/pages/submit-deal.html">Submit a deal</a>');
      $("#sub-pager").hidden = data.pages <= 1;
      $("#sub-info").textContent = `Page ${data.page} of ${data.pages}`;
      $("#sub-prev").disabled = data.page <= 1; $("#sub-next").disabled = data.page >= data.pages;
    } catch (err) { box.innerHTML = UI.errorState(err.message); $("#retry")?.addEventListener("click", loadSubmissions); }
  }
  $("#sub-prev").addEventListener("click", () => { subPage--; loadSubmissions(); });
  $("#sub-next").addEventListener("click", () => { subPage++; loadSubmissions(); });

  // ---- favorites
  async function loadFavorites() {
    const grid = $("#fav-grid");
    try {
      const deals = await API.get("/api/favorites");
      grid.innerHTML = deals.length ? deals.map(UI.dealCard).join("") : UI.empty("No saved deals yet. Tap the heart on a deal to save it.", '<a class="btn btn-sm" href="/pages/deals.html">Browse deals</a>');
    } catch (err) { grid.innerHTML = UI.errorState(err.message); $("#retry")?.addEventListener("click", loadFavorites); }
  }
  $("#fav-grid").addEventListener("click", e => { if (e.target.closest(".fav-btn")) setTimeout(loadFavorites, 700); });

  const first = location.hash.slice(1);
  show(["profile", "submissions", "favorites", "password"].includes(first) ? first : "profile");
})();
