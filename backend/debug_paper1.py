from app.tools.document.pdf_text_extractor import pdf_text_extractor_tool

pdf_path = "C:/Users/25222/Desktop/论文/DAS/Li 等 - 2025 - An open-world semi-supervised recognition method (ODAS) for ϕ -OTDR disturbance signals.pdf"
result = pdf_text_extractor_tool.run(pdf_path=pdf_path)

if result.success:
    first_page_text = result.data.get("first_page_text", "")
    lines = first_page_text.split('\n')
    print("First Page Lines:")
    for i, line in enumerate(lines[:20]):
        print(f"Line {i}: {line}")
