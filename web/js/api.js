/* Fetch wrapper with anti-CSRF header, HTML escaping, toast, and short content hashing */

export const WIKI_CLIENT_HEADER = "workbench";

export async function api(url, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = { ...(options.headers || {}) };
  if (method === "POST" || method === "PUT" || method === "DELETE" || method === "PATCH") {
    headers["X-Wiki-Client"] = WIKI_CLIENT_HEADER;
    if (!headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
  }
  const resp = await fetch(url, { ...options, method, headers });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.error || `HTTP ${resp.status}`);
  }
  return data;
}

export function escHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function showToast(msg) {
  const el = document.getElementById("toast");
  if (!el) return;
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(el._timer);
  el._timer = setTimeout(() => el.classList.add("hidden"), 3000);
}

/**
 * Deterministic 32-bit FNV-1a short hex hash for stable checklist item keys.
 */
export function hashText(text) {
  const str = String(text || "").trim().toLowerCase();
  let h = 0x811c9dc5;
  for (let i = 0; i < str.length; i++) {
    h ^= str.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h.toString(16).padStart(8, "0");
}
