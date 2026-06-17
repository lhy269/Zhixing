import { request } from "./client.js";

export const listCodeContexts = (workspaceId) =>
  request(`/api/workspaces/${workspaceId}/code-context?page_size=20`);

export const createCodeContext = (workspaceId, data) =>
  request(`/api/workspaces/${workspaceId}/code-context`, {
    method: "POST",
    body: data
  });

export const listCodePlans = (workspaceId) =>
  request(`/api/workspaces/${workspaceId}/code-plan?page_size=20`);

export const createCodePlan = (workspaceId, data) =>
  request(`/api/workspaces/${workspaceId}/code-plan`, {
    method: "POST",
    body: data
  });
