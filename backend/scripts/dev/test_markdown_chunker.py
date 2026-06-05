"""
Test PDF to Markdown and Chunking

测试 PDF → Markdown → 切分 的完整流程
"""

import os
import sys
sys.stdout.reconfigure(encoding='utf-8')

from app.tools.document.pdf_to_markdown import pdf_to_markdown_tool
from app.tools.document.pdf_chunker import pdf_chunker_tool

# 测试 PDF 路径
pdf_path = r"C:\Users\25222\Desktop\论文\DAS\A Review of Fault Detecting Devices for Belt Conveyor Idlers.pdf"

print("=" * 60)
print("PDF → Markdown → Chunking 测试")
print("=" * 60)

# 检查文件是否存在
if not os.path.exists(pdf_path):
    print(f"❌ PDF 文件不存在: {pdf_path}")
    exit(1)

print(f"\n📄 PDF 文件: {pdf_path}")
print(f"   文件大小: {os.path.getsize(pdf_path) / 1024:.1f} KB")

# Step 1: PDF → Markdown
print("\n" + "=" * 60)
print("Step 1: PDF → Markdown 转换")
print("=" * 60)

markdown_result = pdf_to_markdown_tool.run(pdf_path=pdf_path)

if not markdown_result.success:
    print(f"❌ 转换失败: {markdown_result.error}")
    exit(1)

markdown_text = markdown_result.data.get("markdown", "")
stats = markdown_result.data.get("stats", {})

print(f"✅ 转换成功!")
print(f"   Markdown 长度: {stats.get('total_chars', 0)} 字符")
print(f"   总行数: {stats.get('total_lines', 0)}")
print(f"   一级标题: {stats.get('h1_count', 0)} 个")
print(f"   二级标题: {stats.get('h2_count', 0)} 个")
print(f"   三级标题: {stats.get('h3_count', 0)} 个")
print(f"   表格: {stats.get('table_count', 0)} 个")
print(f"   图片: {stats.get('image_count', 0)} 个")
print(f"   公式: {stats.get('formula_count', 0)} 个")

# 保存 Markdown 到文件
output_path = "test_output.md"
with open(output_path, 'w', encoding='utf-8') as f:
    f.write(markdown_text)
print(f"\n💾 Markdown 已保存到: {output_path}")

# 显示 Markdown 前 500 字符
print("\n📝 Markdown 预览:")
print("-" * 60)
print(markdown_text[:500])
print("-" * 60)

# Step 2: Markdown → Chunks
print("\n" + "=" * 60)
print("Step 2: Markdown → Chunks 切分")
print("=" * 60)

chunk_result = pdf_chunker_tool.run(
    paper_id="test",
    markdown=markdown_text,
)

if not chunk_result.success:
    print(f"❌ 切分失败: {chunk_result.error}")
    exit(1)

chunks = chunk_result.data.get("chunks", [])
total_chunks = chunk_result.data.get("total_chunks", 0)

print(f"✅ 切分成功!")
print(f"   总 chunks 数: {total_chunks}")

# 显示前 5 个 chunks
print("\n📦 Chunks 预览:")
print("-" * 60)
for i, chunk in enumerate(chunks[:5]):
    print(f"\nChunk {i}:")
    print(f"  标题: {chunk.get('section_title', 'N/A')}")
    print(f"  页码: {chunk.get('page_start', 'N/A')}-{chunk.get('page_end', 'N/A')}")
    print(f"  Token数: {chunk.get('token_count', 0)}")
    print(f"  文本长度: {len(chunk.get('text', ''))} 字符")
    print(f"  预览: {chunk.get('text', '')[:100]}...")

print("\n" + "=" * 60)
print("测试完成!")
print("=" * 60)
