"""
Qdrant 持久化 smoke test — 验证真实 Qdrant 本地模式 API 路径。
不设置 FORCE_INMEMORY_VECTOR，使用 Qdrant 文件持久化。

运行：python scripts/smoke_user_flow_qdrant.py
"""

import sys, os, time, subprocess, platform

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

os.environ["USE_MULTIMODAL"] = "false"

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8767
BASE = f"http://localhost:{PORT}"

print(f"Qdrant smoke test — Platform: {platform.system()} {platform.release()}")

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

import requests

proc = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT), "--host", "127.0.0.1"],
    cwd=BACKEND_DIR,
    stdout=open(os.path.join(BACKEND_DIR, "smoke_qdrant_stdout.log"), "w"),
    stderr=open(os.path.join(BACKEND_DIR, "smoke_qdrant_stderr.log"), "w"),
)

healthy = False
for i in range(10):
    time.sleep(2)
    try:
        r = requests.get(f"{BASE}/health", timeout=3)
        if r.status_code == 200 and r.json().get("status") == "healthy":
            healthy = True
            break
    except Exception:
        pass

if not healthy:
    print("[FAIL] Server did not become healthy within 20s")
    proc.terminate()
    sys.exit(1)

print(f"Server healthy → testing Qdrant...")

failed = False
try:
    r = requests.post(
        f"{BASE}/api/workspaces/default/knowledge/sources",
        json={"title": "6.1周报 Qdrant", "source_type": "project_doc", "text_content": TEST_TEXT, "origin": "manual"},
        timeout=30,
    )
    data = r.json()
    if data.get("index_status") == "indexed":
        print(f"[OK] Qdrant ingest: {data.get('chunks_count')} chunks indexed")
    else:
        print(f"[FAIL] Qdrant ingest: status={data.get('index_status')}, error={data.get('error','')[:200]}")
        failed = True

    if not failed:
        sid = data.get("source_id")
        r = requests.post(
            f"{BASE}/api/workspaces/default/knowledge/qa",
            json={"question": "AOM 100MHz 和 150MHz 频移方案", "source_ids": [sid], "top_k": 5},
            timeout=30,
        )
        qa = r.json()
        if qa.get("success") and qa.get("retrieved_chunks", 0) > 0:
            print(f"[OK] Qdrant QA: {qa.get('retrieved_chunks')} chunks, answer={(qa.get('answer','')[:60])}...")
            print("QDRANT_SMOKE_OK")
        else:
            print(f"[FAIL] Qdrant QA: {qa.get('answer','')[:200]}")
            failed = True
except Exception as e:
    print(f"[FAIL] {type(e).__name__}: {e}")
    failed = True
finally:
    proc.terminate()
    proc.wait(timeout=5)

sys.exit(1 if failed else 0)
