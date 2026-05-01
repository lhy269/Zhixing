from app.tools.document.pdf_text_extractor import pdf_text_extractor_tool

pdf_path = "C:/Users/25222/Desktop/论文/DAS/Li 等 - 2025 - An open-world semi-supervised recognition method (ODAS) for ϕ -OTDR disturbance signals.pdf"
result = pdf_text_extractor_tool.run(pdf_path=pdf_path)

if result.success:
    first_page_text = result.data.get("first_page_text", "")
    print("First Page Text (first 300 chars):")
    print(first_page_text[:300])
    print("\n---\n")

    # 检查是否包含ϕ字符
    if 'ϕ' in first_page_text:
        print("Found ϕ character in text")
    if 'phi' in first_page_text:
        print("Found phi in text")
