import assert from "node:assert/strict";
import test from "node:test";
import {
  alignmentSections,
  codePlanSummary,
  latestItem,
  taskStatusLabel
} from "./planning.js";

test("alignmentSections maps backend groups to user-facing labels", () => {
  const alignment = {
    reference_points: [{ title: "可借鉴方法", description: "使用 unknown rejection。" }],
    non_applicable: [],
    extension_directions: [],
    risks: [],
    priorities: []
  };

  const sections = alignmentSections(alignment);

  assert.equal(sections[0].label, "可借鉴点");
  assert.equal(sections[0].items[0].title, "可借鉴方法");
  assert.equal(sections[1].label, "不适合点");
});

test("taskStatusLabel uses workflow labels", () => {
  assert.equal(taskStatusLabel("pending"), "待处理");
  assert.equal(taskStatusLabel("in_progress"), "进行中");
  assert.equal(taskStatusLabel("completed"), "已完成");
});

test("latestItem returns first item from backend list order", () => {
  assert.equal(latestItem([{ id: "new" }, { id: "old" }]).id, "new");
  assert.equal(latestItem([]), null);
});

test("codePlanSummary reports suggestion and step counts", () => {
  assert.deepEqual(
    codePlanSummary({
      file_suggestions: [{ file_path: "src/a.py" }, { file_path: "src/b.py" }],
      implementation_steps: [{ title: "step" }]
    }),
    { files: 2, steps: 1 }
  );
});
