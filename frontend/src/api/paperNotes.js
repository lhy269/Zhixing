import { request } from "./client.js";

export const listPaperNotes = (paperId) => request(`/api/papers/${paperId}/notes`);

export const generatePaperNote = (paperId, workspaceGoal, regenerate = false) =>
  request(`/api/papers/${paperId}/structure`, {
    method: "POST",
    body: { workspace_goal: workspaceGoal || undefined, regenerate }
  });
