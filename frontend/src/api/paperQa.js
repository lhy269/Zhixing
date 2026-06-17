import { request } from "./client.js";

export const askPaperQuestion = (paperId, workspaceId, question, topK = 5) =>
  request(`/api/papers/${paperId}/qa`, {
    method: "POST",
    body: { workspace_id: workspaceId, question, top_k: topK }
  });

export const listPaperConversation = (paperId) => request(`/api/papers/${paperId}/conversation`);
