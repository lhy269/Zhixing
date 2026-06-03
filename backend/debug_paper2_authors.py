from app.tools.document.pdf_text_extractor import pdf_text_extractor_tool
from app.tools.document.first_page_metadata_extractor import first_page_metadata_extractor_tool

pdf_path = "C:/Users/25222/Desktop/论文/DAS/Zhao 等 - 2025 - Unified self-training framework for open-set semi-supervised event recognition in distributed optica.pdf"
result = pdf_text_extractor_tool.run(pdf_path=pdf_path)

if result.success:
    first_page_text = result.data.get("first_page_text", "")
    lines = first_page_text.split('\n')
    print("First Page Lines (ASCII only):")
    for i, line in enumerate(lines[:20]):
        ascii_line = line.encode('ascii', 'replace').decode('ascii')
        print(f"Line {i}: {ascii_line}")

    print("\n---\n")
    print("Testing first_page_metadata_extractor:")
    result2 = first_page_metadata_extractor_tool.run(first_page_text=first_page_text)
    if result2.success:
        data = result2.data
        print("Title:", data.get("title"))
        print("Authors:", data.get("authors"))
        print("Published Date:", data.get("published_date"))
