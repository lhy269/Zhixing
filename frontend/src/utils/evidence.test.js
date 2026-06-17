import assert from "node:assert/strict";
import test from "node:test";
import { resolveEvidenceChunks } from "./evidence.js";

const chunks = [
  {
    id: "chunk-1",
    section_title: "Introduction",
    page_start: 1,
    page_end: 2,
    text: "This paper studies intrusion detection."
  },
  {
    id: "chunk-2",
    section_title: "Experiments",
    page_start: 7,
    page_end: 8,
    text: "The experiments compare unknown rejection baselines."
  }
];

test("resolveEvidenceChunks keeps evidence id order", () => {
  const evidence = resolveEvidenceChunks(
    { evidence_chunk_ids: ["chunk-2", "chunk-1"] },
    chunks
  );
  assert.deepEqual(evidence.map((item) => item.id), ["chunk-2", "chunk-1"]);
  assert.equal(evidence[0].pageLabel, "第 7-8 页");
});

test("resolveEvidenceChunks keeps missing evidence ids visible", () => {
  assert.deepEqual(resolveEvidenceChunks({ evidence_chunk_ids: ["missing"] }, chunks), [
    {
      id: "missing",
      pageLabel: "页码未知",
      sectionTitle: "未知章节",
      text: "未在当前原文片段中找到该证据。"
    }
  ]);
});
