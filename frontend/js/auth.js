/* Login and register pages */
(function () {
  const { $ } = UI;

  // Only allow redirects to pages on this site (stops "?next=https://evil.com")
  function safeNext(value) {
    return value && value.startsWith("/") && !value.startsWith("//") && !value.includes("\\") ? value : null;
  }
  const next = safeNext(UI.qs().get("next"));
  const nextSuffix = next ? "?next=" + encodeURIComponent(next) : "";
  $("#tab-login").href += nextSuffix;
  $("#tab-register").href += nextSuffix;
  $(".switch a").href += nextSuffix;

  function goAfterLogin(user) {
    location.href = next || (user.role === "admin" ? "/admin/dashboard.html" : "/index.html");
  }

  if (API.isLoggedIn() && API.user()) goAfterLogin(API.user());

  function setError(msg, field) {
    const el = $("#form-error");
    el.textContent = msg || "";
    el.hidden = !msg;
    document.querySelectorAll("input").forEach(i => i.removeAttribute("aria-invalid"));
    if (field && $("#" + field)) { $("#" + field).setAttribute("aria-invalid", "true"); $("#" + field).focus(); }
  }

  function validEmail(v) { return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v); }

  async function submit(path, body, remember, button, label) {
    button.disabled = true; button.textContent = "Please wait…";
    try {
      const data = await API.request(path, { method: "POST", body });
      API.save(data.access_token, data.user, remember);
      goAfterLogin(data.user);
    } catch (e) {
      setError(e.message);
      button.disabled = false; button.textContent = label;
    }
  }

  $("#forgot")?.addEventListener("click", () =>
    UI.toast("Password reset by email is not set up yet. Please contact support@discodeal.local."));

  $("#login-form")?.addEventListener("submit", e => {
    e.preventDefault();
    const email = $("#email").value.trim(), password = $("#password").value;
    if (!validEmail(email)) return setError("Enter a valid email address.", "email");
    if (!password) return setError("Enter your password.", "password");
    setError("");
    submit("/api/auth/login", { email, password }, $("#remember").checked, $("#submit"), "Login");
  });

  $("#register-form")?.addEventListener("submit", e => {
    e.preventDefault();
    const full_name = $("#full_name").value.trim().replace(/\s+/g, " "), email = $("#email").value.trim();
    const password = $("#password").value, confirm_password = $("#confirm_password").value;
    if (full_name.length < 2) return setError("Enter your full name.", "full_name");
    if (!validEmail(email)) return setError("Enter a valid email address.", "email");
    if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) return setError("Password needs at least 8 characters, with a letter and a number.", "password");
    if (password !== confirm_password) return setError("Passwords do not match.", "confirm_password");
    setError("");
    submit("/api/auth/register", { full_name, email, password, confirm_password }, true, $("#submit"), "Create Account");
  });
})();
