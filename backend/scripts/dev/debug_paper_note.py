"""PaperNote Debug Report"""
import httpx
import json

base_url = 'http://localhost:8000'

print("=" * 80)
print("PaperNote Debug Report")
print("=" * 80)

# Step 1: 上传并索引两篇论文
papers = [
    {
        "name": "Yin 2026",
        "path": "C:/Users/25222/Desktop/论文/DAS/Yin 等 - 2026 - Towards open-set intrusion recognition in railway environments Multi-task learning meets fiber-opti.pdf"
    },
    {
        "name": "Li 2025",
        "path": "C:/Users/25222/Desktop/论文/DAS/Li 等 - 2025 - An open-world semi-supervised recognition method (ODAS) for ϕ -OTDR disturbance signals.pdf"
    }
]

paper_ids = {}

for paper in papers:
    print(f"\n{'='*60}")
    print(f"[{paper['name']}] Upload and Index")
    print(f"{'='*60}")

    # 上传
    import os
    with open(paper['path'], 'rb') as f:
        response = httpx.post(
            f'{base_url}/api/papers/upload',
            files={'file': ('test.pdf', f, 'application/pdf')},
            timeout=30
        )
    paper_id = response.json()['id']
    paper_ids[paper['name']] = paper_id
    print(f"Paper ID: {paper_id}")

    # 索引
    response = httpx.post(f'{base_url}/api/papers/{paper_id}/index', timeout=60)
    data = response.json()
    print(f"Chunks indexed: {data.get('chunks_indexed')}")

    # 获取 chunks
    response = httpx.get(f'{base_url}/api/papers/{paper_id}/chunks', timeout=10)
    chunks = response.json().get('items', [])
    print(f"Total chunks: {len(chunks)}")

    # 显示 chunk 详情
    for chunk in chunks[:3]:  # 只显示前3个
        print(f"\n  Chunk {chunk.get('chunk_index')}:")
        print(f"    ID: {chunk.get('id')}")
        print(f"    Section: {chunk.get('section_title')}")
        print(f"    Page: {chunk.get('page_start')}-{chunk.get('page_end')}")
        print(f"    Token count: {chunk.get('token_count')}")
        print(f"    Text preview: {chunk.get('text', '')[:100]}...")

# Step 2: 生成笔记并检查
print(f"\n{'='*80}")
print("Generate and Debug Notes")
print(f"{'='*80}")

for paper_name, paper_id in paper_ids.items():
    print(f"\n{'='*60}")
    print(f"[{paper_name}] Generate Note")
    print(f"{'='*60}")

    # 生成笔记
    response = httpx.post(f'{base_url}/api/papers/{paper_id}/structure', json={
        'regenerate': True,
        'workspace_goal': 'DAS research'
    }, timeout=120)

    if response.status_code != 200:
        print(f"ERROR: {response.status_code}")
        print(f"Response: {response.json()}")
        continue

    data = response.json()
    note = data.get('note', {})
    print(f"Status: {note.get('status')}")
    print(f"Read Priority: {note.get('read_priority')}")
    print(f"Tool Called: {data.get('tool_called')}")

    # 检查每个字段
    fields = ['problem', 'method', 'contribution', 'experiment', 'results', 'limitations', 'relevance']
    print(f"\nField Details:")
    for field in fields:
        field_data = note.get(field, {})
        if field_data:
            summary = field_data.get('summary', '')
            confidence = field_data.get('confidence', 0)
            chunk_ids = field_data.get('evidence_chunk_ids', [])
            print(f"\n  {field}:")
            print(f"    Summary: {summary[:100]}...")
            print(f"    Confidence: {confidence}")
            print(f"    Evidence chunks: {len(chunk_ids)}")

            # 检查是否信息不足
            if "not available" in summary.lower() or "信息不足" in summary:
                print(f"    WARNING: Field marked as 'information not available'")

            # 检查置信度是否合理
            if not chunk_ids and confidence > 0.4:
                print(f"    WARNING: No evidence but confidence={confidence}")
            if chunk_ids and confidence < 0.5:
                print(f"    WARNING: Has evidence but confidence={confidence}")

print(f"\n{'='*80}")
print("Debug Report Complete")
print(f"{'='*80}")
