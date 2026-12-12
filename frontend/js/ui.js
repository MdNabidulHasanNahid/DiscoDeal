/* Shared page helpers: safe HTML, prices, dates, deal/shop cards, favorites, toasts. */
const UI = (() => {
  const TYPE = { coupon: "Coupon", sale: "Sale", cashback: "Cashback", free_delivery: "Free Delivery" };
  const RANGES = { all: {}, "20": { max_percent: 20 }, "20-50": { min_percent: 20, max_percent: 50 }, "50": { min_percent: 50 } };

  // Everything that comes from the database goes through esc() so it can never run as HTML/script.
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const qs = () => new URLSearchParams(location.search);

  function money(n) {
    if (n === null || n === undefined) return "";
    return "৳" + new Intl.NumberFormat("en-IN", { maximumFractionDigits: Number.isInteger(n) ? 0 : 2 }).format(n);
  }

  function date(iso) {
    if (!iso) return "";
    return new Date(iso + "T00:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
  }

  function expiryText(d) {
    if (d.status === "expired") return "Expired";
    if (d.status === "upcoming") return "Starts " + date(d.start_date);
    if (d.days_left === 0) return "Ends today";
    if (d.days_left === 1) return "Ends tomorrow";
    return `Ends in ${d.days_left} days`;
  }

  const badgeText = d => (d.discount_percent > 0 ? `${d.discount_percent}% OFF` : TYPE[d.deal_type] || "Deal");

  function priceHtml(d) {
    if (d.discounted_price === null && d.original_price === null) return "";
    const old = d.original_price !== null && d.original_price !== d.discounted_price ? `<s class="price-old">${money(d.original_price)}</s>` : "";
    return `<p class="price">${old}<span class="price-now">${money(d.discounted_price ?? d.original_price)}</span></p>`;
  }

  function favButton(d) {
    return `<button type="button" class="fav-btn ${d.is_favorite ? "on" : ""}" data-id="${d.id}" aria-pressed="${d.is_favorite}" aria-label="Save this deal">
      <i class="${d.is_favorite ? "fa-solid" : "fa-regular"} fa-heart"></i></button>`;
  }

  function dealCard(d) {
    const url = `/pages/deal.html?id=${d.id}`;
    const cls = d.status === "expired" ? "expired" : d.days_left <= 2 && d.status === "active" ? "soon" : "";
    return `<article class="deal-card">
      <div class="deal-top">
        <a class="deal-shop" href="/pages/shop.html?id=${d.shop.id}">${esc(d.shop.name)}</a>
        <span class="badge">${esc(badgeText(d))}</span>${favButton(d)}
      </div>
      <p class="deal-meta">${esc(d.category.name)} · ${esc(TYPE[d.deal_type] || "")}</p>
      <h3 class="deal-title"><a href="${url}">${esc(d.title)}</a></h3>
      ${priceHtml(d)}
      <div class="deal-foot"><span class="deal-expiry ${cls}">${esc(expiryText(d))}</span><a class="deal-link" href="${url}">View deal →</a></div>
    </article>`;
  }

  function logo(shop, size = "") {
    return shop.logo_url
      ? `<img class="shop-logo ${size}" src="${esc(shop.logo_url)}" alt="${esc(shop.name)} logo" loading="lazy">`
      : `<span class="shop-logo ${size} placeholder" aria-hidden="true">${esc(shop.name.charAt(0).toUpperCase())}</span>`;
  }

  function shopCard(s) {
    const visit = s.website_url ? `<a class="btn btn-outline btn-sm" href="${esc(s.website_url)}" target="_blank" rel="noopener noreferrer">Visit Shop</a>` : "";
    return `<article class="shop-card">
      <div class="shop-head">${logo(s)}<div><h3><a href="/pages/shop.html?id=${s.id}">${esc(s.name)}</a></h3>
        <p class="muted">${esc(s.category ? s.category.name : "Shop")}</p></div></div>
      <p class="shop-desc">${esc(s.description || "")}</p>
      <p class="shop-count"><strong>${s.active_deals_count}</strong> active ${s.active_deals_count === 1 ? "deal" : "deals"}</p>
      <div class="shop-actions">${visit}<a class="btn btn-sm" href="/pages/shop.html?id=${s.id}">View Deals</a></div>
    </article>`;
  }

  function categoryTile(c, { big = false, active = false, href } = {}) {
    const link = href || `/pages/deals.html?category=${encodeURIComponent(c.slug)}`;
    const icon = c.icon && c.icon.startsWith("/uploads/") ? `<img src="${esc(c.icon)}" alt="">` : `<i class="${esc(c.icon || "fa-solid fa-tag")}"></i>`;
    return `<a class="cat-tile ${big ? "big" : ""} ${active ? "active" : ""}" href="${link}" data-slug="${esc(c.slug)}">
      ${icon}<span class="cat-name">${esc(c.name)}</span>
      ${big ? `<span class="cat-count">${c.deal_count} ${c.deal_count === 1 ? "deal" : "deals"}</span>` : ""}</a>`;
  }

  const skeleton = (n, cls = "deal-card") => Array.from({ length: n }, () => `<div class="${cls} skeleton" aria-hidden="true"></div>`).join("");

  function empty(msg, actionHtml = "") {
    return `<div class="state"><i class="fa-regular fa-face-frown"></i><p>${esc(msg)}</p>${actionHtml}</div>`;
  }

  function errorState(msg, retryId = "retry") {
    return `<div class="state error"><i class="fa-solid fa-triangle-exclamation"></i><p>${esc(msg)}</p><button class="btn btn-sm" id="${retryId}">Try again</button></div>`;
  }

  let toastTimer;
  function toast(message) {
    $(".toast")?.remove();
    const el = document.createElement("div");
    el.className = "toast";
    el.setAttribute("role", "status");
    el.textContent = message;
    document.body.appendChild(el);
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.remove(), 2600);
  }

  // One click handler for every heart button on every page
  document.addEventListener("click", async e => {
    const btn = e.target.closest(".fav-btn");
    if (!btn) return;
    e.preventDefault();
    if (!API.isLoggedIn()) {
      location.href = "/pages/login.html?next=" + encodeURIComponent(location.pathname + location.search);
      return;
    }
    const on = btn.classList.contains("on");
    btn.disabled = true;
    try {
      await API.request(`/api/favorites/${btn.dataset.id}`, { method: on ? "DELETE" : "POST" });
      btn.classList.toggle("on", !on);
      btn.setAttribute("aria-pressed", String(!on));
      btn.querySelector("i").className = `${on ? "fa-regular" : "fa-solid"} fa-heart`;
      toast(on ? "Removed from favorites" : "Saved to favorites");
    } catch (err) {
      toast(err.message);
    } finally {
      btn.disabled = false;
    }
  });

  return { TYPE, RANGES, esc, $, $$, qs, money, date, expiryText, badgeText, priceHtml, favButton, dealCard, shopCard,
           categoryTile, logo, skeleton, empty, errorState, toast };
})();
