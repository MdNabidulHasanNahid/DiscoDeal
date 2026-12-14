/* Auto-fetch settings window (Manage Shops > Auto-fetch).
   Lets the admin tell DiscoDeal where a shop's offers page is and how to read it,
   try it with "Test" (saves nothing), save it, and fetch right now. */
const AutoFetch = (() => {
  const { esc } = UI;

  const FIELDS = [
    ["list_url", "Offers page URL", "url", "The shop's sale / offers page, e.g. https://shop.com/sale", true],
    ["item_selector", "Product box", "text", "One box per product, e.g. .product-card", true],
    ["title_selector", "Title (inside the box)", "text", "e.g. .product-name or h3", true],
    ["price_selector", "Sale price", "text", "e.g. .price-now"],
    ["old_price_selector", "Old (crossed-out) price", "text", "e.g. .price-was"],
    ["percent_selector", "Discount badge", "text", "e.g. .badge-off. Leave empty to calculate from the prices"],
    ["link_selector", "Product link", "text", "e.g. a.product-link. Empty = first link in the box"],
    ["coupon_selector", "Coupon code", "text", "Optional"],
    ["default_days", "Keep deals for (days)", "number", "Expiry date, since shops rarely show one. Renewed on every fetch"],
    ["min_percent", "Ignore discounts below (%)", "number", "0 = also save items with no discount"],
    ["interval_hours", "Fetch every (hours)", "number", "Be polite: 6–24 hours is plenty"],
  ];
  const DEMO = {
    list_url: location.origin + "/demo-shop/offers.html", item_selector: ".product-card", title_selector: ".product-name",
    price_selector: ".price-now", old_price_selector: ".price-was", percent_selector: ".badge-off",
    link_selector: "a.product-link", coupon_selector: ".coupon",
  };

  const input = ([name, label, type, hint, req], v) => `<div class="field ${["list_url"].includes(name) ? "wide" : ""}">
      <label for="af_${name}">${esc(label)}${req ? " *" : ""}</label>
      <input id="af_${name}" name="${name}" type="${type}" value="${esc(v[name] ?? "")}" ${type === "number" ? 'min="0" max="168"' : 'maxlength="500"'}>
      <p class="hint">${esc(hint)}</p></div>`;
  const check = (name, label, hint, v) => `<div class="field wide"><label class="check"><input type="checkbox" name="${name}" ${v[name] ? "checked" : ""}> ${esc(label)}</label><p class="hint">${esc(hint)}</p></div>`;

  function money(n) { return n == null ? "—" : "৳" + Number(n).toLocaleString("en-IN"); }

  function resultHtml(r) {
    const rows = r.items.map(i => `<tr><td>${esc(i.title)}${i.coupon ? `<br><small>Code: ${esc(i.coupon)}</small>` : ""}</td>
      <td>${money(i.price)}</td><td>${money(i.old_price)}</td><td><strong>${i.percent}%</strong></td></tr>`).join("");
    return `<p><strong>${r.found}</strong> products found, <strong>${r.usable}</strong> will be saved as deals.</p>
      ${r.hint ? `<p class="error-text">${esc(r.hint)}</p>` : ""}
      ${rows ? `<div class="table-wrap"><table class="adm-table"><thead><tr><th>Title</th><th>Price</th><th>Was</th><th>Off</th></tr></thead><tbody>${rows}</tbody></table></div>` : ""}`;
  }

  function open(shop, existing, onChange) {
    const v = existing || { list_url: shop.website_url || "", default_days: 7, min_percent: 1, interval_hours: 12, is_enabled: true, auto_publish: false };
    const last = existing && existing.last_run_at
      ? `<p class="af-last ${existing.last_status === "ok" ? "" : "error-text"}">Last fetch ${esc(new Date(existing.last_run_at).toLocaleString())}: ${esc(existing.last_message || "")}</p>` : "";
    const body = `
      <p class="hint" style="margin-bottom:12px">DiscoDeal reads deals straight from ${esc(shop.name)}'s website. To find the selectors: open the shop's sale page in Chrome,
        right-click a product &gt; <em>Inspect</em>, and copy the class names (add a dot in front, e.g. <code>.product-card</code>).
        Pages that load products with JavaScript cannot be read. Check the shop's terms of use first.</p>
      ${last}
      <button type="button" class="btn btn-light btn-sm" id="af-demo">Fill in the demo shop settings</button>
      <div class="form-grid" style="margin-top:12px">
        ${FIELDS.map(f => input(f, v)).join("")}
        ${check("auto_publish", "Publish fetched deals immediately", "Off = they arrive unpublished; review them in Manage Discounts first (recommended)", v)}
        ${check("is_enabled", "Fetch automatically on the schedule", "Off = only when you press Fetch now", v)}
      </div>
      <div id="af-result" aria-live="polite"></div>`;

    const buttons = [{ label: "Cancel", cls: "btn-light" }];
    if (existing) buttons.push({ label: "Remove", cls: "btn-danger", onClick: remove });
    buttons.push({ label: "Test (no saving)", cls: "btn-outline", onClick: test }, { label: "Save", onClick: save }, { label: "Save & fetch now", type: "submit" });
    const dlg = Admin.dialog({ title: `Auto-fetch · ${shop.name}`, body, buttons, onSubmit: saveAndRun });
    dlg.el.style.maxWidth = "760px";
    dlg.el.querySelectorAll(".field.wide").forEach(n => (n.style.gridColumn = "1 / -1"));
    const result = dlg.el.querySelector("#af-result");

    dlg.el.querySelector("#af-demo").addEventListener("click", () => {
      Object.entries(DEMO).forEach(([k, val]) => (dlg.el.elements[k].value = val));
      dlg.el.elements.min_percent.value = 5;
    });

    function values() {
      const out = {};
      FIELDS.forEach(([name, label, type, , req]) => {
        const raw = dlg.el.elements[name].value.trim();
        if (req && !raw) { dlg.el.elements[name].focus(); throw new Error(`${label} is required.`); }
        out[name] = type === "number" ? (raw === "" ? undefined : Number(raw)) : raw || null;
      });
      out.auto_publish = dlg.el.elements.auto_publish.checked;
      out.is_enabled = dlg.el.elements.is_enabled.checked;
      return out;
    }
    async function test() {
      result.innerHTML = `<p class="hint">Downloading the page…</p>`;
      try { result.innerHTML = resultHtml(await API.request("/api/admin/scrapers/test", { method: "POST", body: values() })); }
      catch (e) { result.innerHTML = ""; throw e; }
    }
    const put = () => API.request(`/api/admin/scrapers/${shop.id}`, { method: "PUT", body: values() });
    async function save(d) { await put(); d.close(); UI.toast("Auto-fetch settings saved"); onChange(); }
    async function saveAndRun(d) {
      await put();
      result.innerHTML = `<p class="hint">Fetching deals from ${esc(shop.name)}…</p>`;
      const r = await API.request(`/api/admin/scrapers/${shop.id}/run`, { method: "POST" });
      onChange();
      if (r.status !== "ok") { result.innerHTML = ""; throw new Error(r.message); }
      d.close();
      Admin.notice(r.message + (values().auto_publish ? "" : " New deals are unpublished: publish them in Manage Discounts."), "Fetch finished");
    }
    async function remove(d) {
      if (!await Admin.confirm(`Stop auto-fetching ${shop.name}? Deals already fetched are kept.`, { okLabel: "Remove" })) return;
      await API.request(`/api/admin/scrapers/${shop.id}`, { method: "DELETE" });
      d.close(); UI.toast("Auto-fetch removed"); onChange();
    }
  }

  return { open };
})();
