import { request } from "./client";
export const getProgress = () => request("/progress");
export const completeLesson = (id, activeSeconds) =>
  request("/progress/activities", {
    method: "POST",
    body: { activityId: `lesson:${id}`, activeSeconds },
  });
