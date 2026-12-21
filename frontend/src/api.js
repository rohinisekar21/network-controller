// The only place the dashboard talks to the controller. Everything goes through REST under /api.

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

// FastAPI errors are {"detail": "text"} or, for validation (422), {"detail": [{loc, msg}, ...]}.
function errorMessage(body, status) {
  const detail = body?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => `${d.loc?.[d.loc.length - 1] ?? "input"}: ${d.msg}`).join("; ");
  }
  return `Request failed (${status})`;
}

async function request(method, path, body) {
  const response = await fetch(`/api${path}`, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, errorMessage(data, response.status));
  return data;
}

export const api = {
  listDevices: () => request("GET", "/devices"),
  getDevice: (id) => request("GET", `/devices/${id}`),
  onboardDevice: (ip, name) => request("POST", "/devices", { ip, name: name || null }),
  updateDevice: (id, fields) => request("PUT", `/devices/${id}`, fields),
  deleteDevice: (id) => request("DELETE", `/devices/${id}`),
  getConfig: (id) => request("GET", `/devices/${id}/config`),
  updateConfig: (id, config) => request("PUT", `/devices/${id}/config`, config),
  getHistory: (id) => request("GET", `/devices/${id}/history`),
  getSummary: () => request("GET", "/summary"),
  getMonitor: () => request("GET", "/monitor"),
  getEchoLog: (deviceId, limit = 50) =>
    request("GET", `/echo-log?limit=${limit}${deviceId ? `&device_id=${deviceId}` : ""}`),
};
