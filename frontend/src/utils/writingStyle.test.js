import assert from "node:assert/strict";
import test from "node:test";
import { styleProfileSummary } from "./writingStyle.js";

test("styleProfileSummary renders tone and rules", () => {
  const summary = styleProfileSummary({
    tone: "正式技术汇报",
    rules: ["结论先行", "条目化"]
  });

  assert.equal(summary.tone, "正式技术汇报");
  assert.equal(summary.rulesText, "结论先行、条目化");
});

test("styleProfileSummary handles missing profile", () => {
  const summary = styleProfileSummary(null);

  assert.equal(summary.tone, "尚未学习");
  assert.equal(summary.rulesText, "上传写作样例后生成风格画像。");
});
