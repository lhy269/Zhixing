"""Test PaperNote with proper setup"""
import httpx

base_url = 'http://localhost:8000'

print("=" * 60)
print("PaperNote Test - Fix")
print("=" * 60)

# Step 1: 创建工作区
print("\n[Step 1] Create workspace")
response = httpx.post(f'{base_url}/api/workspaces', json={
    'name': 'Test Workspace',
    'description': 'For testing PaperNote'
}, timeout=10)
print(f"Status: {response.status_code}")
workspace_id = response.json()['id']
print(f"Workspace ID: {workspace_id}")

# Step 2: 上传论文
print("\n[Step 2] Upload paper")
import os
pdf_path = "C:/Users/25222/Desktop/论文/DAS/Li 等 - 2025 - An open-world semi-supervised recognition method (ODAS) for ϕ -OTDR disturbance signals.pdf"
if os.path.exists(pdf_path):
    with open(pdf_path, 'rb') as f:
        response = httpx.post(
            f'{base_url}/api/papers/upload',
            files={'file': ('test.pdf', f, 'application/pdf')},
            timeout=30
        )
    print(f"Status: {response.status_code}")
    paper_id = response.json()['id']
    print(f"Paper ID: {paper_id}")
else:
    print("PDF not found")
    exit(1)

# Step 3: 测试生成笔记（未 index）
print("\n[Step 3] Generate note (not indexed)")
response = httpx.post(f'{base_url}/api/papers/{paper_id}/structure', json={
    'regenerate': False,
    'workspace_goal': 'DAS research'
}, timeout=30)
print(f"Status: {response.status_code}")
print(f"Response: {response.json()}")

# Step 4: Index 论文
print("\n[Step 4] Index paper")
response = httpx.post(f'{base_url}/api/papers/{paper_id}/index', timeout=60)
print(f"Status: {response.status_code}")
data = response.json()
print(f"Success: {data.get('success')}")
print(f"Chunks: {data.get('chunks_indexed')}")

# Step 5: 测试生成笔记（已 index）
print("\n[Step 5] Generate note (indexed)")
response = httpx.post(f'{base_url}/api/papers/{paper_id}/structure', json={
    'regenerate': False,
    'workspace_goal': 'DAS research'
}, timeout=120)
print(f"Status: {response.status_code}")
data = response.json()
print(f"Success: {data.get('success')}")
if data.get('note'):
    note = data['note']
    print(f"Note ID: {note.get('id')}")
    print(f"Status: {note.get('status')}")
    print(f"Tool Called: {data.get('tool_called')}")

# Step 6: 获取笔记
print("\n[Step 6] Get notes")
response = httpx.get(f'{base_url}/api/papers/{paper_id}/notes', timeout=10)
print(f"Status: {response.status_code}")
data = response.json()
print(f"Total notes: {len(data)}")

print("\n" + "=" * 60)
print("Test completed!")
print("=" * 60)
