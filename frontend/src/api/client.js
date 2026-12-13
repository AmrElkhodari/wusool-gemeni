export const API_BASE = (import.meta.env.VITE_API_URL || "/api").replace(/\/$/, "");
export const WS_BASE = (
  import.meta.env.VITE_WS_URL ||
  new URL(API_BASE.replace(/\/api$/, "/ws"), location.href).href.replace(/^http/, "ws")
).replace(/\/$/, "");

// ___BACKEND (Auth): التوكن بيتخزن بعد تسجيل الدخول (JWT مثلاً). عدّلي المكان/الطريقة لو الباك بيستخدم cookies.
export const getToken = () => localStorage.getItem("wusool-token");
export const setToken = (t) => localStorage.setItem("wusool-token", t);
export const clearToken = () => localStorage.removeItem("wusool-token");

export async function request(path, { method = "GET", body, form, signal, raw } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body) headers["Content-Type"] = "application/json";
  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: form || (body ? JSON.stringify(body) : undefined),
    signal,
  });
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    if (res.status === 401 && token && token === getToken() && !data?.code) {
      clearToken();
      window.dispatchEvent(new Event("wusool:unauthorized"));
    }
    const err = new Error(typeof data?.detail === "string" ? data.detail : `API ${res.status}`);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  if (raw) return res; // للصوت (blob)
  return res.status === 204 ? null : res.json();
}

// ___BACKEND (Realtime): WebSocket عام. بنستخدمه للـ presence وغرفة الجلسة.
export function openSocket(path, handlers = {}) {
  const ws = new WebSocket(`${WS_BASE}${path}?token=${encodeURIComponent(getToken() || "")}`);
  ws.onopen = () => handlers.onOpen?.();
  ws.onclose = () => handlers.onClose?.();
  ws.onerror = (e) => handlers.onError?.(e);
  ws.onmessage = (e) => {
    try {
      handlers.onEvent?.(JSON.parse(e.data));
    } catch {
      /* تجاهل رسائل مش JSON */
    }
  };
  return {
    send(obj) {
      if (ws.readyState !== WebSocket.OPEN) return false;
      ws.send(JSON.stringify(obj));
      return true;
    },
    close() {
      ws.onopen = ws.onclose = ws.onerror = ws.onmessage = null;
      ws.close();
    },
  };
}
