import fitz

pdf_path = "C:/Users/25222/Desktop/论文/DAS/Li 等 - 2025 - An open-world semi-supervised recognition method (ODAS) for ϕ -OTDR disturbance signals.pdf"
doc = fitz.open(pdf_path)

# 提取首页原始文本
page = doc[0]
raw_text = page.get_text()

print("Raw Text (first 300 chars, ASCII only):")
# 只输出ASCII字符
ascii_text = raw_text[:300].encode('ascii', 'replace').decode('ascii')
print(ascii_text)
print("\n---\n")

# 查找非ASCII字符
print("Non-ASCII characters in first 300 chars:")
for i, char in enumerate(raw_text[:300]):
    if ord(char) > 127:
        print(f"Position {i}: unicode=U+{ord(char):04X}")
