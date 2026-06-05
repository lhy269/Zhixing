"""Test chunker with debug"""
import os
import sys
sys.stdout.reconfigure(encoding='utf-8')

from app.tools.document.pdf_chunker import pdf_chunker_tool

pdf_path = r"C:\Users\25222\Desktop\论文\DAS\Li 等 - 2025 - An open-world semi-supervised recognition method (ODAS) for ϕ -OTDR disturbance signals.pdf"

print(f"PDF exists: {os.path.exists(pdf_path)}")

# 测试提取页面
import fitz
doc = fitz.open(pdf_path)
print(f"Total pages: {len(doc)}")

# 提取前3页文本
for i in range(min(3, len(doc))):
    page = doc[i]
    text = page.get_text()
    print(f"\nPage {i+1} text length: {len(text)}")
    print(f"Page {i+1} preview: {text[:200]}...")

doc.close()

# 测试chunker
print("\n\nTesting chunker...")
result = pdf_chunker_tool.run(
    paper_id="test",
    pdf_path=pdf_path,
    chunk_size=1500,
    overlap=200,
)

print(f"Success: {result.success}")
if result.success:
    data = result.data
    print(f"Total chunks: {data.get('total_chunks')}")
    chunks = data.get('chunks', [])
    for chunk in chunks[:5]:
        print(f"\nChunk {chunk.get('chunk_index')}:")
        print(f"  Section: {chunk.get('section_title')}")
        print(f"  Page: {chunk.get('page_start')}-{chunk.get('page_end')}")
        print(f"  Token count: {chunk.get('token_count')}")
        print(f"  Text length: {len(chunk.get('text', ''))}")
else:
    print(f"Error: {result.error}")
