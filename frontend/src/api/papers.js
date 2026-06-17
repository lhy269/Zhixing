import { request } from "./client.js";

export const searchPapers = (query, provider = "openalex", maxResults = 10) =>
  request("/api/papers/search", {
    method: "POST",
    body: { query, provider, max_results: maxResults }
  });

export const listWorkspacePapers = (workspaceId) =>
  request(`/api/workspaces/${workspaceId}/papers`);

export const getPaper = (paperId) => request(`/api/papers/${paperId}`);

export const createWorkspacePaper = (workspaceId, paper) =>
  request(`/api/workspaces/${workspaceId}/papers`, { method: "POST", body: paper });

export function uploadPdf(file) {
  const formData = new FormData();
  formData.append("file", file);
  return request("/api/papers/upload", { method: "POST", body: formData });
}

export const indexPaper = (paperId) => request(`/api/papers/${paperId}/index`, { method: "POST" });
export const listPaperChunks = (paperId) => request(`/api/papers/${paperId}/chunks`);
