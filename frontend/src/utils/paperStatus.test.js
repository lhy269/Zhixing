import assert from "node:assert/strict";
import test from "node:test";
import { derivePaperStatus, formatStatusLabel } from "./paperStatus.js";

test("derivePaperStatus marks a paper as not indexed when it has no chunks", () => {
  assert.deepEqual(derivePaperStatus({ id: "paper-1" }, [], []), {
    indexStatus: "not_indexed",
    hasNotes: false,
    hasQa: false
  });
});

test("derivePaperStatus marks indexed and noted when chunks and notes exist", () => {
  assert.deepEqual(
    derivePaperStatus({ id: "paper-1" }, [{ id: "chunk-1" }], [{ status: "completed" }]),
    { indexStatus: "indexed", hasNotes: true, hasQa: false }
  );
});

test("formatStatusLabel uses Chinese workflow labels", () => {
  assert.equal(formatStatusLabel("not_indexed"), "未索引");
  assert.equal(formatStatusLabel("indexing"), "索引中");
  assert.equal(formatStatusLabel("indexed"), "已索引");
  assert.equal(formatStatusLabel("failed"), "索引失败");
});
