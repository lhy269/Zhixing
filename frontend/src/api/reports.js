import { request } from "./client.js";

export const listReports = (workspaceId) =>
  request(`/api/workspaces/${workspaceId}/reports?page_size=20`);

export const createReport = (workspaceId, data) =>
  request(`/api/workspaces/${workspaceId}/reports`, {
    method: "POST",
    body: data
  });

export const listTemplates = (workspaceId) =>
  request(`/api/workspaces/${workspaceId}/templates?page_size=20`);

export function uploadTemplate(workspaceId, name, file) {
  const formData = new FormData();
  formData.append("file", file);
  return request(`/api/workspaces/${workspaceId}/templates?name=${encodeURIComponent(name)}`, {
    method: "POST",
    body: formData
  });
}
