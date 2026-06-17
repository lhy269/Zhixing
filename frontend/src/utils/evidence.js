function pageLabel(chunk) {
  if (chunk.page_start && chunk.page_end && chunk.page_start !== chunk.page_end) {
    return `第 ${chunk.page_start}-${chunk.page_end} 页`;
  }
  if (chunk.page_start) return `第 ${chunk.page_start} 页`;
  return "页码未知";
}

export function resolveEvidenceChunks(field, chunks = []) {
  return field.evidence_chunk_ids.map((chunkId) => {
    const chunk = chunks.find((item) => item.id === chunkId);
    if (!chunk) {
      return {
        id: chunkId,
        pageLabel: "页码未知",
        sectionTitle: "未知章节",
        text: "未在当前原文片段中找到该证据。"
      };
    }
    return {
      id: chunk.id,
      pageLabel: pageLabel(chunk),
      sectionTitle: chunk.section_title || "未标注章节",
      text: chunk.text
    };
  });
}
