const TOKEN_KEY = "pingpulse_token";

export function getStoredToken() {
  try {
    return localStorage.getItem(TOKEN_KEY) || "";
  } catch {
    return "";
  }
}

export function setStoredToken(token) {
  try {
    if (token) {
      localStorage.setItem(TOKEN_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
  } catch {
    // Ignore storage errors in restricted contexts
  }
}

export class ApiError extends Error {
  constructor(message, status, data = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

function extractErrorMessage(data, status) {
  if (!data) {
    return status === 0
      ? "Cannot reach the PingPulse API. Is the backend server running?"
      : `Request failed (HTTP ${status})`;
  }
  if (typeof data === "string") return data;
  if (data.detail) return String(data.detail);
  if (Array.isArray(data.non_field_errors) && data.non_field_errors.length) {
    return String(data.non_field_errors[0]);
  }
  // Flatten first DRF field error into a human-friendly sentence
  for (const [field, val] of Object.entries(data)) {
    if (Array.isArray(val) && val.length) {
      return `${field.replace(/_/g, " ")}: ${val[0]}`;
    }
    if (typeof val === "string") {
      return `${field.replace(/_/g, " ")}: ${val}`;
    }
  }
  return `Request failed (HTTP ${status})`;
}

export async function apiRequest(path, options = {}) {
  const { method = "GET", body, auth = true, signal } = options;
  const headers = { Accept: "application/json" };

  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  if (auth) {
    const token = getStoredToken();
    if (token) {
      headers.Authorization = `Token ${token}`;
    }
  }

  let response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal,
    });
  } catch (err) {
    if (err.name === "AbortError") throw err;
    throw new ApiError(extractErrorMessage(null, 0), 0);
  }

  if (response.status === 204) {
    return null;
  }

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json().catch(() => null)
    : await response.text().catch(() => null);

  if (!response.ok) {
    throw new ApiError(extractErrorMessage(data, response.status), response.status, data);
  }

  return data;
}

export const api = {
  get: (path, opts) => apiRequest(path, { ...opts, method: "GET" }),
  post: (path, body, opts) => apiRequest(path, { ...opts, method: "POST", body }),
  put: (path, body, opts) => apiRequest(path, { ...opts, method: "PUT", body }),
  del: (path, opts) => apiRequest(path, { ...opts, method: "DELETE" }),
};
