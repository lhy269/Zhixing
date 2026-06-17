export function derivePaperStatus(_paper, chunks = [], notes = [], hasQa = false) {
  return {
    indexStatus: chunks.length > 0 ? "indexed" : "not_indexed",
    hasNotes: notes.some((note) => note.status === "completed" || Boolean(note.overall_summary)),
    hasQa
  };
}

export function formatStatusLabel(status) {
  return {
    not_indexed: "未索引",
    indexing: "索引中",
    indexed: "已索引",
    failed: "索引失败"
  }[status];
}
