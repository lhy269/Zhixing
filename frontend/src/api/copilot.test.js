import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { chatCopilot } from "./copilot.js";
import { setApiBaseUrl } from "./client.js";

describe("chatCopilot", () => {
  it("sends a POST to /copilot/chat with the correct body", async () => {
    setApiBaseUrl("http://localhost:8765");
    let capturedPath = "";
    let capturedBody = null;

    const mockFetcher = async (url, options) => {
      capturedPath = url;
      capturedBody = JSON.parse(options.body);
      return { ok: true, status: 200, json: async () => ({ success: true, session_id: "s1", intent: "knowledge_qa", answer: "ok", actions: [], evidence_pack: {}, citation_map: {}, report: {}, plan: {} }) };
    };

    try {
      await chatCopilot("default", { message: "方法是什么", source_ids: ["s1"], mode: "qa" }, mockFetcher);
    } catch { /* 忽略 404，只验证 path/body */ }

    assert.ok(capturedPath.includes("/api/workspaces/default/copilot/chat"), capturedPath);
    assert.equal(capturedBody.message, "方法是什么");
    assert.deepEqual(capturedBody.source_ids, ["s1"]);
    assert.equal(capturedBody.mode, "qa");
  });
});
