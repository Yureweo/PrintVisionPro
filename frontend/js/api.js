// Set window.PRINTMANAGER_API before importing this module to override the API origin.
const DEFAULT_API = window.location.port === "8080"
  ? "http://127.0.0.1:5000/api/v1"
  : `${window.location.origin}/api/v1`;
const BASE = window.PRINTMANAGER_API || DEFAULT_API;
let csrfToken = null;

async function request(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = {Accept: "application/json", ...(options.body ? {"Content-Type": "application/json"} : {}), ...(options.headers || {})};
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    if (!csrfToken) {
      const tokenResponse = await fetch(BASE + "/csrf-token", {credentials: "include"});
      if (!tokenResponse.ok) throw new Error("Could not obtain CSRF token");
      csrfToken = (await tokenResponse.json()).csrf_token;
    }
    headers["X-CSRFToken"] = csrfToken;
  }
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), options.timeout || 15000);
  try {
    const response = await fetch(BASE + path, {
      credentials: "include", ...options, method, headers, signal: options.signal || controller.signal,
    });
    if (response.status === 204) return {data: null};
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      if (response.status === 401) window.dispatchEvent(new CustomEvent("printmanager:unauthorized"));
      throw new Error(payload?.error?.message || `API request failed (${response.status})`);
    }
    return payload;
  } catch (error) {
    if (error.name === "AbortError") throw new Error("Request timed out. Please try again.");
    throw error;
  } finally {
    clearTimeout(timeout);
  }
}

export const api = Object.assign(request, {
  get: (path, options) => request(path, {...options, method: "GET"}),
  post: (path, body, options) => request(path, {...options, method: "POST", body: JSON.stringify(body ?? {})}),
  put: (path, body, options) => request(path, {...options, method: "PUT", body: JSON.stringify(body ?? {})}),
  patch: (path, body, options) => request(path, {...options, method: "PATCH", body: JSON.stringify(body ?? {})}),
  delete: (path, options) => request(path, {...options, method: "DELETE"}),
});
