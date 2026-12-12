/* Talks to the FastAPI backend. Every page uses this one helper. */
const API = {
  // "Remember me" ticked -> localStorage (stays after closing the browser); otherwise sessionStorage (cleared on close)
  token() { return sessionStorage.getItem("dd_token") || localStorage.getItem("dd_token"); },
  isLoggedIn() { return !!this.token(); },
  user() { try { return JSON.parse(sessionStorage.getItem("dd_user") || localStorage.getItem("dd_user")); } catch (e) { return null; } },
  save(token, user, remember) {
    this.clear();
    const store = remember ? localStorage : sessionStorage;
    store.setItem("dd_token", token);
    store.setItem("dd_user", JSON.stringify(user));
  },
  saveUser(user) {
    const store = localStorage.getItem("dd_token") ? localStorage : sessionStorage;
    store.setItem("dd_user", JSON.stringify(user));
  },
  clear() { ["dd_token", "dd_user"].forEach(k => { localStorage.removeItem(k); sessionStorage.removeItem(k); }); },
  async upload(file, kind = "logos") {
    const form = new FormData();
    form.append("file", file);
    let res;
    try {
      res = await fetch(`/api/uploads/image?kind=${kind}`, { method: "POST", headers: { Authorization: "Bearer " + this.token() }, body: form });
    } catch (e) { throw new Error("Cannot reach the server."); }
    const data = await res.json().catch(() => null);
    if (!res.ok) throw new Error(API.messageFrom(data, res.status));
    return data.url;
  },

  async request(path, { method = "GET", body, params } = {}) {
    let url = path;
    if (params) {
      const qs = new URLSearchParams();
      Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== "") qs.set(k, v); });
      if (qs.toString()) url += "?" + qs.toString();
    }
    const headers = {};
    if (body !== undefined) headers["Content-Type"] = "application/json";
    const token = this.token();
    if (token) headers["Authorization"] = "Bearer " + token;

    let res;
    try {
      res = await fetch(url, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
    } catch (e) {
      throw new Error("Cannot reach the server. Check that it is running and try again.");
    }
    let data = null;
    try { data = await res.json(); } catch (e) { /* empty body */ }

    if (!res.ok) {
      if (res.status === 401 && token) {          // expired or invalid login
        API.clear();
      }
      const err = new Error(API.messageFrom(data, res.status));
      err.status = res.status;
      throw err;
    }
    return data;
  },

  get(path, params) { return this.request(path, { params }); },

  messageFrom(data, status) {
    const detail = data && data.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail.length) {            // validation errors
      const first = detail[0];
      const field = (first.loc || []).filter(p => p !== "body").slice(-1)[0];
      const text = String(first.msg || "Invalid value").replace(/^Value error, /, "");
      return field && !text.toLowerCase().includes(String(field).toLowerCase()) ? `${field.replace(/_/g, " ")}: ${text}` : text;
    }
    return status >= 500 ? "Something went wrong on the server. Please try again." : "Request failed.";
  },
};
