/* Submit Deal page */
(async function () {
  const { $, esc } = UI;
  const form = $("#deal-form"), gate = $("#gate");

  if (!API.isLoggedIn()) {
    gate.hidden = false;
    gate.innerHTML = `<div class="panel state"><i class="fa-solid fa-lock"></i><p>Please log in to submit a deal.</p>
      <a class="btn" href="/pages/login.html?next=/pages/submit-deal.html">Login</a>
      <a class="btn btn-outline" href="/pages/register.html?next=/pages/submit-deal.html">Create account</a></div>`;
    return;
  }

  const iso = d => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const today = iso(new Date());
  function resetDates() {
    $("#start_date").value = today;
    $("#expiry_date").value = iso(new Date(Date.now() + 14 * 864e5));
    $("#expiry_date").min = today;
  }

  try {
    const [cats, shops] = await Promise.all([API.get("/api/categories"), API.get("/api/shops", { page_size: 50 })]);
    $("#category_id").insertAdjacentHTML("beforeend", cats.map(c => `<option value="${c.id}">${esc(c.name)}</option>`).join(""));
    $("#shop-list").innerHTML = shops.items.map(s => `<option value="${esc(s.name)}">`).join("");
  } catch (e) { UI.toast(e.message); }
  resetDates();
  form.hidden = false;

  function fail(msg, field) {
    const el = $("#form-error");
    el.textContent = msg; el.hidden = !msg;
    form.querySelectorAll("[aria-invalid]").forEach(i => i.removeAttribute("aria-invalid"));
    if (field) { const f = $("#" + field); f.setAttribute("aria-invalid", "true"); f.focus(); }
    return false;
  }
  const num = id => { const v = $("#" + id).value.trim(); return v === "" ? null : Number(v); };

  form.addEventListener("submit", async e => {
    e.preventDefault();
    const body = {
      shop_name: $("#shop_name").value.trim(), title: $("#title").value.trim(), category_id: Number($("#category_id").value) || null,
      discount_percent: num("discount_percent"), original_price: num("original_price"), discounted_price: num("discounted_price"),
      coupon_code: $("#coupon_code").value.trim() || null, description: $("#description").value.trim() || null,
      start_date: $("#start_date").value, expiry_date: $("#expiry_date").value, source_url: $("#source_url").value.trim() || null,
    };
    if (body.shop_name.length < 2) return fail("Enter the shop name.", "shop_name");
    if (body.title.length < 3) return fail("Enter a deal title (at least 3 characters).", "title");
    if (!body.category_id) return fail("Choose a category.", "category_id");
    if (body.discount_percent === null || body.discount_percent < 0 || body.discount_percent > 100) return fail("Discount must be between 0 and 100.", "discount_percent");
    if (body.original_price !== null && body.discounted_price !== null && body.discounted_price > body.original_price) return fail("Discounted price cannot be higher than the original price.", "discounted_price");
    if (!body.start_date || !body.expiry_date) return fail("Choose the start and expiry dates.", "start_date");
    if (body.expiry_date < body.start_date) return fail("Expiry date cannot be before the start date.", "expiry_date");
    if (body.expiry_date < today) return fail("This deal has already expired.", "expiry_date");
    if (body.source_url && !/^https?:\/\/.+/i.test(body.source_url)) return fail("The source link must start with http:// or https://", "source_url");
    fail("");
    const btn = $("#submit"); btn.disabled = true; btn.textContent = "Submitting…";
    try {
      await API.request("/api/submissions", { method: "POST", body });
      form.hidden = true; $("#done").hidden = false; form.reset(); resetDates();
    } catch (err) {
      fail(err.message);
    } finally { btn.disabled = false; btn.textContent = "Submit for review"; }
  });
  $("#another").addEventListener("click", () => { $("#done").hidden = true; form.hidden = false; window.scrollTo({ top: 0 }); });
})();
