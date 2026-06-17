import { request } from "./client.js";

export const getWritingStyle = (workspaceId) =>
  request(`/api/workspaces/${workspaceId}/writing-style`);

export function uploadWritingSample(workspaceId, file) {
  const formData = new FormData();
  formData.append("file", file);
  return request(`/api/workspaces/${workspaceId}/writing-style/samples`, {
    method: "POST",
    body: formData
  });
}
