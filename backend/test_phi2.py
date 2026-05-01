import fitz

pdf_path = "C:/Users/25222/Desktop/论文/DAS/Li 等 - 2025 - An open-world semi-supervised recognition method (ODAS) for ϕ -OTDR disturbance signals.pdf"
doc = fitz.open(pdf_path)

# 提取首页原始文本
page = doc[0]
raw_text = page.get_text()

print("Raw Text (first 500 chars):")
print(raw_text[:500])
print("\n---\n")

# 查找ϕ字符
for i, char in enumerate(raw_text[:500]):
    if ord(char) > 127:
        print(f"Position {i}: char='{char}' unicode=U+{ord(char):04X}")
