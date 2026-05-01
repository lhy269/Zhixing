from app.tools.document.paper_metadata_pipeline import paper_metadata_pipeline_tool

result = paper_metadata_pipeline_tool.run(pdf_path="uploads/pdfs/A Review of Fault Detecting Devices for Belt Conveyor Idlers.pdf")
print("Success:", result.success)
if result.success:
    print("Title:", result.data.get("title", ""))
    print("Authors:", result.data.get("authors", []))
    print("DOI:", result.data.get("doi", ""))
    print("Source:", result.data.get("source", ""))
    print("Tool Called:", result.data.get("tool_called", []))
else:
    print("Error:", result.error)
