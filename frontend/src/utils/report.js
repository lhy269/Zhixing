export function getReportSections(report) {
  if (!report?.content?.length) {
    return [{ heading: "暂无章节", content: "生成汇报草稿后，这里会展示章节内容。" }];
  }
  return report.content.map((section) => ({
    heading: section.heading,
    content: section.content
  }));
}

export function reportSourceLabels() {
  return ["项目目标", "论文笔记", "论文问答", "项目对齐", "任务计划", "代码规划"];
}
