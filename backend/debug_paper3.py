from app.tools.document.pdf_text_extractor import pdf_text_extractor_tool

pdf_path = "C:/Users/25222/Desktop/论文/DAS/Yin 等 - 2026 - Towards open-set intrusion recognition in railway environments Multi-task learning meets fiber-opti.pdf"
result = pdf_text_extractor_tool.run(pdf_path=pdf_path)

if result.success:
    first_page_text = result.data.get("first_page_text", "")
    lines = first_page_text.split('\n')
    print("First Page Lines (ASCII only):")
    for i, line in enumerate(lines[:30]):
        # 只输出ASCII字符
        ascii_line = line.encode('ascii', 'replace').decode('ascii')
        print(f"Line {i}: {ascii_line}")
