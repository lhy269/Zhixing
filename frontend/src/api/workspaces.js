import { request } from "./client.js";

export const listWorkspaces = () => request("/api/workspaces");
export const getWorkspace = (workspaceId) => request(`/api/workspaces/${workspaceId}`);
export const createWorkspace = (data) =>
  request("/api/workspaces", { method: "POST", body: data });
