import { request } from "./client";
export const sendChatMessage = (body, signal) =>
  request("/chat/messages", { method: "POST", body, signal });
export const getChatHistory = ({ lessonId, subject }) =>
  request(`/chat/history?${new URLSearchParams({ lessonId, subject, includeThread: true })}`);
