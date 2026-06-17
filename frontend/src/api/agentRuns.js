import { request } from "./client.js";

export const listAgentRuns = (workspaceId) =>
  request(`/api/agent/runs?workspace_id=${encodeURIComponent(workspaceId)}&page_size=10`);
