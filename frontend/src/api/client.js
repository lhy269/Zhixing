let apiBaseUrl = "http://localhost:8000";

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function setApiBaseUrl(value) {
  apiBaseUrl = value.replace(/\/$/, "");
}

export function getApiBaseUrl() {
  if (typeof window !== "undefined") {
    return window.ZHIXING_API_BASE || window.localStorage.getItem("zhixing_api_base") || apiBaseUrl;
  }
  return apiBaseUrl;
}

function toUrl(path) {
  if (path.startsWith("http")) return path;
  return `${getApiBaseUrl()}${path}`;
}

async function errorMessage(response) {
  try {
    const payload = await response.json();
    if (typeof payload.detail === "string") return payload.detail;
    if (Array.isArray(payload.detail)) {
      return payload.detail.map((item) => item.msg || String(item)).join("；");
    }
    if (payload.message) return String(payload.message);
  } catch {
    return response.statusText || "请求失败";
  }
  return response.statusText || "请求失败";
}

export async function request(path, options = {}, fetcher = fetch) {
  const headers = new Headers(options.headers);
  let body = options.body;

  if (body && !(body instanceof FormData) && typeof body !== "string" && !(body instanceof Blob)) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(body);
  }

  const response = await fetcher(toUrl(path), { ...options, headers, body });
  if (!response.ok) {
    throw new ApiError(response.status, await errorMessage(response));
  }
  if (response.status === 204) return undefined;
  return response.json();
}
