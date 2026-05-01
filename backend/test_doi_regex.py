import re

text = "DOI: 10.17977/um016v8i12024p039"

# 测试正则表达式
patterns = [
    r'(?i)doi[:\s]*([10]\.\d{4,}/[^\s]+)',
    r'https?://doi\.org/([10]\.\d{4,}/[^\s]+)',
    r'\(([10]\.\d{4,}/[^\s]+)\)',
    r'([10]\.\d{4,}/[^\s]+)',
]

for i, pattern in enumerate(patterns):
    matches = re.findall(pattern, text)
    print(f'Pattern {i}: {pattern}')
    print(f'Matches: {matches}')
    print()
