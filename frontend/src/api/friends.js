import { request, openSocket } from "./client";
export const getFriends = () => request("/friends");
export const getFriendRequests = () => request("/friends/requests/all");
export const sendFriendRequest = (body) => request("/friends/requests", { method: "POST", body });
export const approveLegacyRequest = (id, parentPassword) =>
  request(`/friends/requests/${id}/parent-approve`, { method: "POST", body: { parentPassword } });
export const respondToRequest = (id, accept, parentPassword) =>
  request(`/friends/requests/${id}/${accept ? "accept" : "decline"}`, {
    method: "POST",
    body: accept ? { parentPassword } : undefined,
  });
export const cancelRequest = (id) => request(`/friends/requests/${id}`, { method: "DELETE" });
export const removeFriend = (id) => request(`/friends/${id}`, { method: "DELETE" });
export const subscribePresence = (handlers) => openSocket("/presence", handlers);
