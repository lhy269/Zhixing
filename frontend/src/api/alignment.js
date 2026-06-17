import { request } from "./client.js";

export const createAlignment = (workspaceId) =>
  request(`/api/workspaces/${workspaceId}/alignment`, { method: "POST" });

export const listAlignments = (workspaceId) =>
  request(`/api/workspaces/${workspaceId}/alignment?page_size=20`);
