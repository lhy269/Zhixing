from app.tools.document.pdf_text_extractor import pdf_text_extractor_tool
from app.tools.document.first_page_metadata_extractor import first_page_metadata_extractor_tool
from app.tools.document.doi_regex_extractor import doi_regex_extractor_tool

# 测试PDF文本提取
text_result = pdf_text_extractor_tool.run(pdf_path="uploads/pdfs/A Review of Fault Detecting Devices for Belt Conveyor Idlers.pdf")
print("Text Extractor Success:", text_result.success)
if text_result.success:
    first_page_text = text_result.data.get("first_page_text", "")
    print("First Page Text Length:", len(first_page_text))
    print("First Page Text (first 200 chars):", first_page_text[:200])

    # 测试首页元数据提取
    first_page_result = first_page_metadata_extractor_tool.run(first_page_text=first_page_text)
    print("\nFirst Page Extractor Success:", first_page_result.success)
    if first_page_result.success:
        print("Title:", first_page_result.data.get("title"))
        print("Authors:", first_page_result.data.get("authors"))
        print("Abstract:", first_page_result.data.get("abstract"))

    # 测试DOI提取
    doi_result = doi_regex_extractor_tool.run(text=first_page_text)
    print("\nDOI Extractor Success:", doi_result.success)
    if doi_result.success:
        print("DOI:", doi_result.data.get("doi"))
