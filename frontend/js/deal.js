(async function () {
  const { $, esc } = UI;
  const id = Number(UI.qs().get("id"));
  const root = $("#deal-root");

  function notFound(msg) {
    root.innerHTML = UI.empty(msg, '<a class="btn btn-sm" href="/pages/deals.html">Browse all deals</a>');
  }

  function render(d) {
    document.title = `${d.title} - DiscoDeal`;
    const visitUrl = d.source_url || d.shop.website_url;
    const prices = d.discounted_price !== null || d.original_price !== null
      ? `<div class="big-prices">${d.original_price !== null && d.original_price !== d.discounted_price ? `<s class="price-old">${UI.money(d.original_price)}</s>` : ""}
         <span class="price-now">${UI.money(d.discounted_price ?? d.original_price)}</span></div>` : "";
    const coupon = d.coupon_code
      ? `<h2>Coupon code</h2><div class="coupon"><code id="code">${esc(d.coupon_code)}</code><button class="btn btn-sm" id="copy">Copy code</button></div>` : "";
    root.innerHTML = `<div class="deal-detail">
      <article class="panel">
        <div class="shop-line">${UI.logo(d.shop)}<a href="/pages/shop.html?id=${d.shop.id}"><strong>${esc(d.shop.name)}</strong></a>
          <span class="badge">${esc(UI.badgeText(d))}</span>${UI.favButton(d)}</div>
        <h1>${esc(d.title)}</h1>
        <p class="muted">${esc(d.category.name)} · ${esc(UI.TYPE[d.deal_type])}</p>
        ${prices}
        ${d.description ? `<h2>About this deal</h2><p class="prewrap">${esc(d.description)}</p>` : ""}
        ${coupon}
        ${d.terms ? `<h2>Terms and conditions</h2><p class="prewrap muted">${esc(d.terms)}</p>` : ""}
        <div class="cta-row">
          ${visitUrl ? `<a class="btn" href="${esc(visitUrl)}" target="_blank" rel="noopener noreferrer">Visit Shop</a>` : ""}
          <a class="btn btn-outline" href="/pages/shop.html?id=${d.shop.id}">More from ${esc(d.shop.name)}</a>
        </div>
      </article>
      <aside class="panel"><h2 style="margin-top:0">Deal details</h2>
        <dl class="facts">
          <div><dt>Status</dt><dd><span class="pill ${esc(d.status)}">${esc(d.status.charAt(0).toUpperCase() + d.status.slice(1))}</span></dd></div>
          <div><dt>Discount</dt><dd>${d.discount_percent > 0 ? d.discount_percent + "%" : esc(UI.TYPE[d.deal_type])}</dd></div>
          <div><dt>Starts</dt><dd>${UI.date(d.start_date)}</dd></div>
          <div><dt>Expires</dt><dd>${UI.date(d.expiry_date)}</dd></div>
          <div><dt>Time left</dt><dd>${esc(UI.expiryText(d))}</dd></div>
          <div><dt>Available</dt><dd>${{ online: "Online", in_store: "In store", both: "Online and in store" }[d.availability]}</dd></div>
        </dl></aside></div>`;

    $("#copy")?.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(d.coupon_code); UI.toast("Coupon code copied"); }
      catch (e) { UI.toast("Press and hold the code to copy it"); }
    });
    loadRelated(d);
  }

  async function loadRelated(d) {
    try {
      const data = await API.get("/api/discounts", { shop_id: d.shop.id, sort: "highest_discount", page_size: 4 });
      const others = data.items.filter(x => x.id !== d.id).slice(0, 3);
      if (!others.length) return;
      $("#related-title").textContent = `More from ${d.shop.name}`;
      $("#related-grid").innerHTML = others.map(UI.dealCard).join("");
      $("#related").hidden = false;
    } catch (e) { /* related deals are optional */ }
  }

  if (!id) return notFound("This deal link is not valid.");
  try {
    render(await API.get(`/api/discounts/${id}`));
  } catch (e) {
    notFound(e.status === 404 ? "This deal is no longer available." : e.message);
  }
})();
