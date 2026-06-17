import assert from "node:assert/strict";
import test from "node:test";
import { ApiError, request, setApiBaseUrl } from "./client.js";

test("request turns backend detail strings into ApiError", async () => {
  setApiBaseUrl("");
  const fetcher = async () =>
    new Response(JSON.stringify({ detail: "论文尚未索引，请先索引论文" }), { status: 400 });

  await assert.rejects(() => request("/api/papers/paper-1/structure", {}, fetcher), {
    name: "ApiError",
    status: 400,
    message: "论文尚未索引，请先索引论文"
  });
});

test("request returns json responses", async () => {
  setApiBaseUrl("");
  const fetcher = async () => new Response(JSON.stringify({ status: "healthy" }), { status: 200 });
  assert.deepEqual(await request("/health", {}, fetcher), { status: "healthy" });
});

test("ApiError exposes status code", () => {
  const error = new ApiError(422, "结构化笔记校验失败");
  assert.equal(error.status, 422);
  assert.equal(error.message, "结构化笔记校验失败");
});
