import { request, setToken, getToken, clearToken } from "./client";

export const hasSession = () => Boolean(getToken());
async function authenticate(path, body) {
  const data = await request(path, { method: "POST", body });
  setToken(data.token);
  return data;
}
export const signUp = (body) => authenticate("/auth/register", body);
export const login = (body) => authenticate("/auth/login", body);
export const selectChild = (id, parentPassword) =>
  authenticate(`/auth/children/${id}/select`, { parentPassword });
export const getMe = () => request("/me");
export const getChildren = () => request("/children");
export const checkUsername = (username) =>
  request(`/users/check-username?u=${encodeURIComponent(username)}`);
export const createChild = (body) => request("/children", { method: "POST", body });
export const saveSettings = (body) => request("/me/settings", { method: "PATCH", body });
export const saveParent = (body) => request("/parent/settings", { method: "PATCH", body });

export async function logout() {
  try {
    if (getToken()) await request("/auth/logout", { method: "POST" });
  } finally {
    clearToken();
  }
}
