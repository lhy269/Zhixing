from app.tools.document.paper_metadata_pipeline import paper_metadata_pipeline_tool

# 测试第一篇论文
pdf_path = "uploads/pdfs/A Review of Fault Detecting Devices for Belt Conveyor Idlers.pdf"
result = paper_metadata_pipeline_tool.run(pdf_path=pdf_path)

print("=" * 50)
print("Paper 1: A Review of Fault Detecting Devices")
print("=" * 50)
print("Success:", result.success)
if result.success:
    data = result.data
    print("Title:", data.get("title"))
    print("Authors:", data.get("authors"))
    print("DOI:", data.get("doi"))
    print("Published Date:", data.get("published_date"))
    print("Source:", data.get("source"))
    print("Abstract:", data.get("abstract", "")[:100] if data.get("abstract") else None)
else:
    print("Error:", result.error)
