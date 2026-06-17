import { request } from "./client.js";

/**
 * 调用 Copilot 统一聊天接口。
 * @param {string} workspaceId
 * @param {{message:string, session_id?:string, source_ids?:string[], mode?:string, top_k?:number, use_writing_style?:boolean, requirements?:string}} payload
 * @param {Function} [fetcher] 可选，用于测试注入
 * @returns {Promise<{success:boolean, session_id:string, intent:string, answer:string, actions:Array, evidence_pack:object, citation_map:object, report:object, plan:object}>}
 */
export const chatCopilot = (workspaceId, payload, fetcher) =>
  request(`/api/workspaces/${workspaceId}/copilot/chat`, {
    method: "POST",
    body: payload,
  }, fetcher);
