export function alignmentSections(alignment) {
  return [
    { key: "reference_points", label: "可借鉴点", items: alignment?.reference_points || [] },
    { key: "non_applicable", label: "不适合点", items: alignment?.non_applicable || [] },
    { key: "extension_directions", label: "扩展方向", items: alignment?.extension_directions || [] },
    { key: "risks", label: "潜在风险", items: alignment?.risks || [] },
    { key: "priorities", label: "下一步优先级", items: alignment?.priorities || [] }
  ];
}

export function taskStatusLabel(status) {
  return {
    pending: "待处理",
    in_progress: "进行中",
    completed: "已完成"
  }[status] || status || "未知";
}

export function latestItem(items) {
  return items?.length ? items[0] : null;
}

export function codePlanSummary(plan) {
  return {
    files: plan?.file_suggestions?.length || 0,
    steps: plan?.implementation_steps?.length || 0
  };
}
