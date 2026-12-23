export const API_BASE = "http://localhost:8000";
export const WS_BASE = "ws://localhost:8000";

export async function apiFetch(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  if (!res.ok) {
    const err = await res.text();
    throw new Error(err || "Ошибка запроса");
  }
  return res.json();
}