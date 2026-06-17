# RAG + Wiki Demo

## 概述

本 Demo 演示知行工作台的 RAG + Wiki 功能，包括：

1. 知识源上传和索引
2. 基于证据的知识问答
3. Wiki 结构化知识提取
4. 报告生成
5. 运行轨迹追踪

## 前置条件

1. 后端服务已启动
2. 环境变量已配置（LLM API Key 等）

## 启动服务

```bash
cd backend
python run.py
```

服务启动后，访问 http://localhost:8000/docs 查看 API 文档。

## Demo 流程

### 1. 上传知识源

```bash
curl -X POST "http://localhost:8000/api/workspaces/default/knowledge/sources" \
  -H "Content-Type: application/json" \
  -d '{
    "source_type": "meeting_note",
    "title": "项目进展会议纪要",
    "text_content": "会议主题：项目进展讨论\n\n参会人员：张三、李四\n\n主要议题：\n1. 数据标注进度\n目前数据标注工作已经完成了80%的进度...",
    "origin": "upload"
  }'
```

响应示例：
```json
{
  "success": true,
  "source_id": "xxx",
  "version_id": "xxx",
  "chunks_count": 3,
  "index_status": "indexed"
}
```

### 2. 知识问答

```bash
curl -X POST "http://localhost:8000/api/workspaces/default/knowledge/qa" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "当前主要风险是什么？",
    "top_k": 5
  }'
```

响应示例：
```json
{
  "success": true,
  "question": "当前主要风险是什么？",
  "answer": "根据会议纪要，当前主要风险是数据标注进度滞后。[E1]",
  "evidence_pack": {...},
  "citation_map": {"answer": ["E1"]},
  "retrieved_chunks": 3
}
```

### 3. Wiki 提取

```bash
curl -X POST "http://localhost:8000/api/workspaces/default/wiki/extract?page_type=risk_register&page_title=风险台账"
```

响应示例：
```json
{
  "success": true,
  "page_id": "xxx",
  "page_type": "risk_register",
  "items_count": 1
}
```

### 4. 查看 Wiki 页面

```bash
curl "http://localhost:8000/api/workspaces/default/wiki/pages"
```

### 5. 生成报告

```bash
curl -X POST "http://localhost:8000/api/workspaces/default/reports/generate-with-evidence?title=项目进展报告&requirements=请生成一份项目进展报告&use_wiki=true"
```

### 6. 查看运行轨迹

```bash
curl "http://localhost:8000/api/workspaces/default/replay/runs?page_size=5"
```

## PowerShell Demo 脚本

运行完整的 Demo 流程：

```powershell
cd backend
.\demo\demo_rag_wiki.ps1
```

## 评测指标

系统支持以下评测指标：

1. **keyword_recall** - 关键词召回率
2. **citation_validity** - 引用有效性
3. **evidence_coverage** - 证据覆盖率
4. **forbidden_claim_hits** - 违规声明命中数
5. **overall_score** - 综合分数

## API 清单

### Knowledge

- `POST /api/workspaces/{workspace_id}/knowledge/sources` - 创建知识源
- `GET /api/workspaces/{workspace_id}/knowledge/sources` - 列出知识源
- `GET /api/workspaces/{workspace_id}/knowledge/sources/{source_id}` - 知识源详情
- `POST /api/workspaces/{workspace_id}/knowledge/sources/{source_id}/reindex` - 重新索引
- `POST /api/workspaces/{workspace_id}/knowledge/qa` - 知识问答

### Wiki

- `POST /api/workspaces/{workspace_id}/wiki/extract` - Wiki 提取
- `GET /api/workspaces/{workspace_id}/wiki/pages` - 列出 Wiki 页面
- `GET /api/workspaces/{workspace_id}/wiki/pages/{page_id}` - 页面详情
- `GET /api/workspaces/{workspace_id}/wiki/search` - 搜索 Wiki

### Report

- `POST /api/workspaces/{workspace_id}/reports/generate-with-evidence` - 生成报告

### Replay

- `GET /api/workspaces/{workspace_id}/replay/runs` - 列出运行记录
- `GET /api/workspaces/{workspace_id}/replay/runs/{run_id}/trace` - 运行轨迹
- `POST /api/workspaces/{workspace_id}/replay/runs/{run_id_1}/compare/{run_id_2}` - 对比运行

## 常见问题

### Q: 服务启动失败

A: 检查环境变量是否配置正确，特别是 LLM API Key。

### Q: 知识问答返回"证据不足"

A: 确保已上传知识源并完成索引。

### Q: Wiki 提取失败

A: 确保知识源中有足够的内容，并且 LLM 服务可用。

### Q: 报告生成失败

A: 确保有可用的知识源，并且 LLM 服务可用。
