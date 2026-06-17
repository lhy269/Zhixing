export function styleProfileSummary(profile) {
  if (!profile) {
    return {
      tone: "尚未学习",
      structure: "",
      sentenceStyle: "",
      phrasesText: "",
      rulesText: "上传写作样例后生成风格画像。",
      avoidText: ""
    };
  }

  return {
    tone: profile.tone || "未识别",
    structure: profile.structure || "",
    sentenceStyle: profile.sentence_style || "",
    phrasesText: (profile.phrases || []).join("、"),
    rulesText: (profile.rules || []).join("、") || "暂无明确规则",
    avoidText: (profile.avoid || []).join("、")
  };
}
