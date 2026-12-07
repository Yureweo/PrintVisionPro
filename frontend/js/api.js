// Override PRINTMANAGER_API before loading this module only when required.
// Same-origin Flask hosting needs no CORS; the optional port-8080 static server
// talks to the local API explicitly.
const DEFAULT_API = window.location.port === '8080'
  ? 'http://127.0.0.1:5000/api/v1'
  : `${window.location.origin}/api/v1`;
const BASE = window.PRINTMANAGER_API || DEFAULT_API;
let csrfToken = null;

export async function api(path, options = {}) {
  const method = (options.method || 'GET').toUpperCase();
  const headers = {'Content-Type': 'application/json', ...(options.headers || {})};
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    if (!csrfToken) {
      const tokenResponse = await fetch(BASE + '/csrf-token', {credentials: 'include'});
      if (!tokenResponse.ok) throw new Error('Could not obtain CSRF token');
      csrfToken = (await tokenResponse.json()).csrf_token;
    }
    headers['X-CSRFToken'] = csrfToken;
  }
  const response = await fetch(BASE + path, {
    credentials: 'include',
    ...options,
    method,
    headers,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data?.error?.message || `API request failed (${response.status})`);
  }
  return data;
}
