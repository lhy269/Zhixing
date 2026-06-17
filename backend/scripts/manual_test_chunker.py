"""Test pdf_chunker directly"""
import os
from app.tools.document.pdf_chunker import pdf_chunker_tool

pdf_path = r"C:\Users\25222\Desktop\论文\DAS\Li 等 - 2025 - An open-world semi-supervised recognition method (ODAS) for ϕ -OTDR disturbance signals.pdf"

print(f"PDF path: {pdf_path}")
print(f"PDF exists: {os.path.exists(pdf_path)}")

print("\nTesting pdf_chunker...")
result = pdf_chunker_tool.run(
    paper_id="test",
    pdf_path=pdf_path,
)

print(f"Success: {result.success}")
if result.success:
    data = result.data
    print(f"Total chunks: {data.get('total_chunks')}")
    chunks = data.get('chunks', [])
    for chunk in chunks[:3]:
        print(f"\nChunk {chunk.get('chunk_index')}:")
        print(f"  Section: {chunk.get('section_title')}")
        print(f"  Page: {chunk.get('page_start')}-{chunk.get('page_end')}")
        print(f"  Token count: {chunk.get('token_count')}")
        print(f"  Text preview: {chunk.get('text', '')[:100]}...")
else:
    print(f"Error: {result.error}")
