"""
Real API smoke test — 覆盖 Qdrant 持久化用户路径。

启动真实 uvicorn 服务器 → HTTP 请求 → health → ingest → chunks → QA → compose
默认使用 Qdrant 本地文件持久化；如需纯内存演示，可设置 FORCE_INMEMORY_VECTOR=1。
"""

import sys, os, json, time, signal, subprocess

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

os.environ["USE_MULTIMODAL"] = "false"
# 使用 Qdrant 本地模式（无需 Docker，文件持久化）
# 如需纯 InMemory：设置 FORCE_INMEMORY_VECTOR=1

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8765
BASE = f"http://localhost:{PORT}"
WORKSPACE_ID = "default"

TEST_TEXT = """周会报告（6月1日）

本周计划
理解前向传感论文，调研多点定位方法，整理 PDEA 相位微分和互相关定位的基本流程。

执行情况
完成 PDEA 相位微分方法调研，分析 AOM 100MHz 和 150MHz 频移方案，比较双振动定位中频率分离的可行性。

问题与风险
双振动定位中存在频率混叠问题，短时间窗下互相关峰值不稳定，需要进一步验证。

下周计划
继续验证频率分离和互相关定位方法，补充仿真实验并整理成周报。
"""

passed = 0
failed = 0

def ok(msg):
    global passed
    passed += 1
    print(f"  [OK] {msg}")

def fail(msg, detail=""):
    global failed
    failed += 1
    print(f"  [FAIL] {msg} {detail}")

# 启动服务器
print("Starting server (waiting for health)...")
proc = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT), "--host", "127.0.0.1"],
    cwd=BACKEND_DIR,
    stdout=open(os.path.join(BACKEND_DIR, "smoke_server_stdout.log"), "w"),
    stderr=open(os.path.join(BACKEND_DIR, "smoke_server_stderr.log"), "w"),
)

import requests
# 轮询等待服务器就绪
for i in range(20):
    time.sleep(2)
    try:
        r = requests.get(f"{BASE}/health", timeout=2)
        if r.status_code == 200:
            print(f"  Server ready after {(i+1)*2}s")
            break
    except Exception:
        pass
else:
    fail("Server startup", "server did not become healthy within 40s")
    proc.terminate()
    sys.exit(1)

try:
    # ── 1. Health ──
    print("[1/5] Health check")
    r = requests.get(f"{BASE}/health", timeout=10)
    if r.status_code == 200 and r.json().get("status") == "healthy":
        ok("GET /health → healthy")
    else:
        fail("GET /health", f"status={r.status_code}")

    # ── 2. Ingest ──
    print("[2/5] Create knowledge source")
    r = requests.post(
        f"{BASE}/api/workspaces/{WORKSPACE_ID}/knowledge/sources",
        json={
            "title": "6.1周报传感",
            "source_type": "project_doc",
            "text_content": TEST_TEXT,
            "origin": "manual",
        },
        timeout=30,
    )
    data = r.json()
    source_id = data.get("source_id")
    version_id = data.get("version_id")

    if data.get("index_status") == "indexed":
        ok(f"Ingest: indexed, {data.get('chunks_count')} chunks, source={source_id[:8] if source_id else '?'}...")
    else:
        fail("Ingest", f"status={data.get('index_status')}, error={str(data.get('error',''))[:200]}")

    # ── 3. Chunks ──
    print("[3/5] Get chunks")
    if source_id and version_id:
        r = requests.get(
            f"{BASE}/api/workspaces/{WORKSPACE_ID}/knowledge/sources/{source_id}/versions/{version_id}/chunks",
            timeout=10,
        )
        chunks_data = r.json()
        total = chunks_data.get("total", 0)
        chunks = chunks_data.get("chunks", [])
        texts_ok = all(c.get("text", "").strip() for c in chunks)
        titles = [c.get("section_title") for c in chunks if c.get("section_title")]

        if total >= 2 and texts_ok:
            if len(titles) > 0:
                ok(f"Chunks: total={total}, section_titles={titles}")
            else:
                ok(f"Chunks: total={total}, texts non-empty (section_titles all empty)")
        else:
            fail("Chunks", f"total={total}, texts_ok={texts_ok}")
    else:
        fail("Chunks", "no source_id/version_id")

    # ── 4. QA ──
    print("[4/5] Knowledge QA")
    if source_id:
        r = requests.post(
            f"{BASE}/api/workspaces/{WORKSPACE_ID}/knowledge/qa",
            json={
                "question": "AOM 100MHz 和 150MHz 频移方案在周报里对应什么工作？",
                "source_ids": [source_id],
                "top_k": 5,
            },
            timeout=60,
        )
        qa_data = r.json()
        answer = qa_data.get("answer", "")
        evidence = qa_data.get("evidence_pack", {}).get("items", [])
        chunks_retrieved = qa_data.get("retrieved_chunks", 0)

        if qa_data.get("success") and chunks_retrieved > 0 and len(evidence) > 0:
            ok(f"QA: success, {chunks_retrieved} chunks, answer={answer[:60]}...")
        elif chunks_retrieved > 0:
            ok(f"QA: {chunks_retrieved} chunks (success={qa_data.get('success')})")
        elif "检索失败" in answer or "Collection expecting" in str(answer):
            fail("QA", f"vector store error: {answer[:200]}")
        else:
            fail("QA", f"chunks={chunks_retrieved}, answer={str(answer)[:200]}")
    else:
        fail("QA", "no source_id")

    # ── 5. Report ──
    print("[5/5] Report compose")
    r = requests.post(
        f"{BASE}/api/workspaces/{WORKSPACE_ID}/report-composer/compose",
        json={
            "title": "传感方向周报",
            "report_type": "work_notes",
            "work_notes": "这周读了前向传感定位论文，调研了PDEA相位微分、AOM 100和150MHz频移，以及双振动定位频率混叠问题，下周准备做频率分离验证。",
            "requirements": "生成正式周报，包含本周工作、问题、下周计划。",
        },
        timeout=120,
    )
    rep_data = r.json()
    if rep_data.get("success") and rep_data.get("content"):
        ok(f"Report: success, content={len(rep_data.get('content',''))}chars")
    else:
        fail("Report", f"success={rep_data.get('success')}, error={rep_data.get('error','')[:200]}")

finally:
    proc.terminate()
    proc.wait(timeout=5)

print()
print(f"{'='*40}")
if failed == 0:
    print("SMOKE_USER_FLOW_OK")
else:
    print(f"SMOKE_USER_FLOW_FAIL ({passed} passed, {failed} failed)")
print(f"{'='*40}")
sys.exit(0 if failed == 0 else 1)
