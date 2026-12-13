import { request } from "./client";
export const getCatalog = () => request("/study/catalog");
export const findLesson = (body) => request("/study/lesson", { method: "POST", body });
export const getExplanation = (body) => request("/study/explain", { method: "POST", body });
export const getExercises = (body) => request("/study/exercises", { method: "POST", body });
export const checkExercise = (id, answerId, activeSeconds) =>
  request(`/exercises/${id}/check`, { method: "POST", body: { answerId, activeSeconds } });
