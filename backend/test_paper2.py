from app.tools.document.paper_metadata_pipeline import paper_metadata_pipeline_tool

# 测试第二篇论文（老公指定的）
pdf_path = "C:/Users/25222/Desktop/论文/DAS/Li 等 - 2025 - An open-world semi-supervised recognition method (ODAS) for ϕ -OTDR disturbance signals.pdf"
result = paper_metadata_pipeline_tool.run(pdf_path=pdf_path)

print("=" * 50)
print("Paper 2: An open-world semi-supervised recognition method (ODAS)")
print("=" * 50)
print("Success:", result.success)
if result.success:
    data = result.data
    print("Title:", data.get("title"))
    print("Authors:", data.get("authors"))
    print("DOI:", data.get("doi"))
    print("Published Date:", data.get("published_date"))
    print("Source:", data.get("source"))
    print("Abstract:", data.get("abstract", "")[:200] if data.get("abstract") else None)
else:
    print("Error:", result.error)
