from app.tools.document.pdf_text_extractor import pdf_text_extractor_tool

pdf_path = "C:/Users/25222/Desktop/论文/DAS/Zhao 等 - 2025 - Unified self-training framework for open-set semi-supervised event recognition in distributed optica.pdf"
result = pdf_text_extractor_tool.run(pdf_path=pdf_path)

if result.success:
    first_page_text = result.data.get("first_page_text", "")
    lines = first_page_text.split('\n')
    print("First Page Lines:")
    for i, line in enumerate(lines[:25]):
        print(f"Line {i}: {line}")
