from app.tools.document.paper_metadata_pipeline import paper_metadata_pipeline_tool

result = paper_metadata_pipeline_tool.run(pdf_path="uploads/pdfs/A Review of Fault Detecting Devices for Belt Conveyor Idlers.pdf")
print("Success:", result.success)
if result.success:
    data = result.data
    print("Keys:", list(data.keys()))
    print("Title:", data.get("title"))
    print("Authors:", data.get("authors"))
    print("DOI:", data.get("doi"))
    print("Source:", data.get("source"))
    print("Abstract:", data.get("abstract", "")[:100] if data.get("abstract") else None)
    print("Tool Called:", data.get("tool_called"))
else:
    print("Error:", result.error)
