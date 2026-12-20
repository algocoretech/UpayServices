import { getRuntimeConfig } from "../config.js";

let _csrfToken = null;

function readCookie(name) {
  const cookies = document.cookie ? document.cookie.split(";") : [];
  for (const raw of cookies) {
    const part = raw.trim();
    if (part.startsWith(name + "=")) {
      return decodeURIComponent(part.slice(name.length + 1));
    }
  }
  return "";
}

export function getApiBaseUrl() {
  return getRuntimeConfig().apiBaseUrl;
}

export function resolveMediaUrl(urlOrPath) {
  if (!urlOrPath) return "";
  if (urlOrPath.startsWith("http://") || urlOrPath.startsWith("https://") || urlOrPath.startsWith("data:")) {
    return urlOrPath;
  }
  const base = getApiBaseUrl();
  return `${base}${urlOrPath.startsWith("/") ? "" : "/"}${urlOrPath}`;
}

async function ensureCsrfToken() {
  const fromCookie = readCookie("csrftoken");
  if (fromCookie) {
    _csrfToken = fromCookie;
    return fromCookie;
  }
  if (_csrfToken) return _csrfToken;
  const base = getApiBaseUrl();
  const resp = await fetch(`${base}/api/admin/auth/csrf/`, {
    method: "GET",
    credentials: "include",
    headers: { Accept: "application/json" },
  });
  const data = await resp.json().catch(() => ({}));
  if (data.csrfToken) {
    _csrfToken = data.csrfToken;
  }
  return _csrfToken || readCookie("csrftoken");
}

export class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

async function request(method, path, body = null, options = {}) {
  const base = getApiBaseUrl();
  if (!base) {
    throw new ApiError("Backend API base URL is not configured.", 0, {});
  }
  const url = path.startsWith("http") ? path : `${base}${path.startsWith("/") ? "" : "/"}${path}`;
  const mergedHeaders = { ...(options.headers || {}) };
  const hasExplicitAccept = Object.keys(mergedHeaders).some((k) => k.toLowerCase() === "accept");
  const headers = hasExplicitAccept
    ? mergedHeaders
    : { Accept: "application/json", ...mergedHeaders };

  const upperMethod = method.toUpperCase();
  if (["POST", "PUT", "PATCH", "DELETE"].includes(upperMethod)) {
    const csrf = await ensureCsrfToken();
    if (csrf) {
      headers["X-CSRFToken"] = csrf;
    }
  }

  let payload = body;
  if (body !== null && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  const resp = await fetch(url, {
    method: upperMethod,
    credentials: "include",
    headers,
    body: payload,
  });

  if (options.rawResponse) {
    if (!resp.ok) {
      if (resp.status === 401 && !options.skipAuthRedirect) {
        window.location.href = "login.html?reason=session_expired";
      }
      const rawText = await resp.text().catch(() => "");
      let parsed = null;
      if (rawText) {
        try {
          parsed = JSON.parse(rawText);
        } catch {
          parsed = null;
        }
      }
      const detailVal =
        parsed?.detail && typeof parsed.detail === "object"
          ? parsed.detail.detail || parsed.detail.message || Object.values(parsed.detail).flat().join(" ")
          : parsed?.detail;
      const msg =
        parsed?.message ||
        detailVal ||
        (rawText && !rawText.trim().startsWith("<") ? rawText.trim().slice(0, 240) : "") ||
        `Request failed (${resp.status})`;
      throw new ApiError(msg, resp.status, parsed || {});
    }
    return resp;
  }

  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    if (resp.status === 401 && !options.skipAuthRedirect) {
      window.location.href = "login.html?reason=session_expired";
    }
    const msg =
      data.detail ||
      data.message ||
      (typeof data === "object" ? Object.values(data).flat().join(" ") : "") ||
      `Request failed (${resp.status})`;
    throw new ApiError(msg, resp.status, data);
  }
  return data;
}

export const api = {
  get: (path, options) => request("GET", path, null, options),
  post: (path, body, options) => request("POST", path, body, options),
  patch: (path, body, options) => request("PATCH", path, body, options),
  put: (path, body, options) => request("PUT", path, body, options),
  delete: (path, options) => request("DELETE", path, null, options),
  upload: (path, formData, options) => request("POST", path, formData, options),
  raw: (method, path, body = null, options = {}) => request(method, path, body, { ...options, rawResponse: true }),
  ensureCsrfToken,
};
