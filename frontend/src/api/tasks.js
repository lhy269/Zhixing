import { request } from "./client.js";

export const createTaskPlan = (workspaceId) =>
  request(`/api/workspaces/${workspaceId}/tasks`, { method: "POST" });

export const listTaskPlans = (workspaceId) =>
  request(`/api/workspaces/${workspaceId}/tasks?page_size=20`);

export const updateTaskItemStatus = (workspaceId, planId, itemId, status) =>
  request(`/api/workspaces/${workspaceId}/tasks/${planId}/items/${itemId}`, {
    method: "PUT",
    body: { status }
  });
