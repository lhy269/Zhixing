import assert from "node:assert/strict";
import test from "node:test";
import { getReportSections, reportSourceLabels } from "./report.js";

test("getReportSections keeps backend report sections in order", () => {
  const report = {
    content: [
      { heading: "一、阶段进展", content: "完成文献检索。" },
      { heading: "二、关键结论", content: "方法可迁移但需重新设计实验。" }
    ]
  };

  assert.deepEqual(getReportSections(report), [
    { heading: "一、阶段进展", content: "完成文献检索。" },
    { heading: "二、关键结论", content: "方法可迁移但需重新设计实验。" }
  ]);
});

test("getReportSections provides an empty state when content is missing", () => {
  assert.deepEqual(getReportSections({ content: [] }), [
    { heading: "暂无章节", content: "生成汇报草稿后，这里会展示章节内容。" }
  ]);
});

test("reportSourceLabels uses generic report wording", () => {
  assert.deepEqual(reportSourceLabels(), ["项目目标", "论文笔记", "论文问答", "项目对齐", "任务计划", "代码规划"]);
});
