from app.tools.document.paper_metadata_pipeline import paper_metadata_pipeline_tool

pdf_path = "C:/Users/25222/Desktop/论文/DAS/Li 等 - 2025 - An open-world semi-supervised recognition method (ODAS) for ϕ -OTDR disturbance signals.pdf"
result = paper_metadata_pipeline_tool.run(pdf_path=pdf_path)

print("Pipeline Result:")
print("  published_date:", result.data.get("published_date"))
print("  source:", result.data.get("source"))
print("  title:", result.data.get("title"))
print("  authors:", result.data.get("authors"))
