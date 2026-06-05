"""Test PaperNote functionality"""
import httpx
import json

base_url = 'http://localhost:8000'

print("=" * 60)
print("PaperNote Test Cases")
print("=" * 60)

# Case 1: 生成笔记（论文未 index）
print("\n[Case 1] Generate note for non-indexed paper")
print("Expected: Return paper_not_indexed error")

# 先创建一个工作区和论文
response = httpx.post(f'{base_url}/api/workspaces', json={
    'name': 'Test Workspace',
    'description': 'For testing PaperNote'
}, timeout=10)
workspace_id = response.json()['id']
print(f"Workspace ID: {workspace_id}")

# 上传一篇论文
import os
pdf_path = "C:/Users/25222/Desktop/论文/DAS/Li 等 - 2025 - An open-world semi-supervised recognition method (ODAS) for ϕ -OTDR disturbance signals.pdf"
if os.path.exists(pdf_path):
    with open(pdf_path, 'rb') as f:
        response = httpx.post(
            f'{base_url}/api/papers/upload',
            files={'file': ('test.pdf', f, 'application/pdf')},
            timeout=30
        )
    paper_id = response.json()['id']
    print(f"Paper ID: {paper_id}")
else:
    print("PDF not found")
    exit(1)

# 尝试生成笔记（未 index）
response = httpx.post(f'{base_url}/api/papers/{paper_id}/structure', json={
    'regenerate': False,
    'workspace_goal': 'DAS research'
}, timeout=30)
print(f"Status: {response.status_code}")
print(f"Response: {response.json()}")

# Case 2: 先 index 论文
print("\n[Case 2] Index paper first")
response = httpx.post(f'{base_url}/api/papers/{paper_id}/index', timeout=60)
print(f"Status: {response.status_code}")
data = response.json()
print(f"Success: {data.get('success')}")
print(f"Chunks: {data.get('chunks_indexed')}")

# Case 3: 生成笔记（已 index）
print("\n[Case 3] Generate note for indexed paper")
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
    print(f"Problem: {str(note.get('problem', {}).get('summary', ''))[:80]}...")
    print(f"Method: {str(note.get('method', {}).get('summary', ''))[:80]}...")
    print(f"Tool Called: {data.get('tool_called')}")

# Case 4: 获取笔记
print("\n[Case 4] Get notes for paper")
response = httpx.get(f'{base_url}/api/papers/{paper_id}/notes', timeout=10)
print(f"Status: {response.status_code}")
data = response.json()
print(f"Total notes: {len(data)}")

# Case 5: 重复生成（regenerate=false）
print("\n[Case 5] Duplicate generation (regenerate=false)")
response = httpx.post(f'{base_url}/api/papers/{paper_id}/structure', json={
    'regenerate': False,
    'workspace_goal': 'DAS research'
}, timeout=30)
print(f"Status: {response.status_code}")
data = response.json()
print(f"Message: {data.get('message')}")

# Case 6: 重新生成（regenerate=true）
print("\n[Case 6] Regenerate note (regenerate=true)")
response = httpx.post(f'{base_url}/api/papers/{paper_id}/structure', json={
    'regenerate': True,
    'workspace_goal': 'DAS research'
}, timeout=120)
print(f"Status: {response.status_code}")
data = response.json()
print(f"Success: {data.get('success')}")

# Case 7: 更新笔记
print("\n[Case 7] Update note")
if data.get('note'):
    note_id = data['note']['id']
    response = httpx.patch(f'{base_url}/api/notes/{note_id}', json={
        'overall_summary': 'Updated summary for testing',
        'read_priority': 'high'
    }, timeout=10)
    print(f"Status: {response.status_code}")
    print(f"Updated read_priority: {response.json().get('read_priority')}")

# Case 8: 删除笔记
print("\n[Case 8] Delete note")
if data.get('note'):
    note_id = data['note']['id']
    response = httpx.delete(f'{base_url}/api/notes/{note_id}', timeout=10)
    print(f"Status: {response.status_code}")

print("\n" + "=" * 60)
print("All test cases completed!")
print("=" * 60)
