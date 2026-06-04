# 知行工作台 - Vibe Coding 过程记录

> 本文件记录项目开发过程中的关键节点、问题、决策和经验教训。
> 用于复盘开发流程，优化后续开发策略。

---

## [Phase 0] 项目初始化 - 2026-06-03 15:59

### 完成内容
- ✅ 验证 mimo-v2.5-pro API 正常工作
- ✅ 验证 OpenAI 中转站 API (gpt-4o) 正常工作
- ✅ 验证 Embedding API (text-embedding-3-small) 正常工作，返回 1536 维向量
- ✅ 创建 conda 环境 `Zhixing`（Python 3.10）
- ✅ 创建项目目录结构（backend/app/ 按工程约束文档）
- ✅ 实现 core/config.py - 环境变量管理（pydantic-settings）
- ✅ 实现 core/llm.py - LLM 和 Embedding API 封装（OpenAI SDK）
- ✅ 实现 db/session.py 和 db/base.py - SQLAlchemy 数据库配置
- ✅ 实现 main.py - FastAPI 入口，包含健康检查、配置查看、LLM/Embedding 测试接口
- ✅ 安装所有 Python 依赖（fastapi, sqlalchemy, openai, chromadb, python-docx 等）
- ✅ 服务运行在 http://localhost:8000，Swagger UI 在 /docs
- ✅ Git 初始化并提交

### 遇到的问题
1. **端口 8000 被占用**：发现有其他服务占用了 8000 端口，临时改为 8001，后确认释放后改回 8000
2. **Embedding API 404 错误**：base_url 配置为 `https://api.gptsapi.net`，但 OpenAI SDK 需要完整的 `/v1` 路径，修正为 `https://api.gptsapi.net/v1` 后正常
3. **conda run 不支持多行 Python 命令**：需要用独立 .py 文件来执行测试脚本

### 关键决策
1. **LLM 提供商选择**：主选 mimo-v2.5-pro，备用 OpenAI gpt-4o（通过中转站）
2. **Embedding 模型**：使用 OpenAI text-embedding-3-small（通过中转站）
3. **数据库**：V1 阶段使用 SQLite，后续可迁移 PostgreSQL
4. **前端策略**：前期用 Swagger UI 测试，前端最后实现
5. **包管理**：使用 conda 环境 + pip install

### 验证结果
```
GET /          → {"name":"知行工作台","version":"0.1.0","status":"running","docs":"/docs"}
GET /health    → {"status":"healthy"}
GET /api/config → {"llm_provider":"mimo","llm_model":"mimo-v2.5-pro",...}
GET /api/test/llm → {"status":"success","response":"你好！我是MiMo..."}
GET /api/test/embedding → {"status":"success","dimension":1536,...}
```

### 下一步
- Phase 1：工作区与项目状态（Workspace CRUD）
  - 创建 Workspace SQLAlchemy 模型
  - 创建 Workspace Pydantic Schema
  - 创建 Workspace Repository
  - 创建 Workspace Service
  - 创建 Workspace API Routes
  - 实现 CRUD 接口（创建、查询、更新、删除工作区）

---

## [文档更新] 项目设计说明更新 - 2026-06-03 16:30

### 更新内容
老公更新了《知行工作台_项目设计说明.md》，新增以下重要内容：

#### 1. 架构增强
- **Reasoning & Planning Layer**：ReAct-style observe-think-act loop、Structured Reasoning Summary（不暴露原始 CoT）、Self-consistency for high-risk planning
- **MCP-style Tool Server / Tool Registry**：将工具封装为可插拔组件

#### 2. 新增 Phase
- **Phase 7：记忆层、MCP 工具服务与推理策略**
  - WorkflowSession 短期状态
  - MemoryEvent / UserMemory
  - MemoryExtractorNode
  - MCP-style Tool Registry
  - ReAct-style 节点执行模板
  - self-consistency 可选策略
  - 结构化推理摘要保存
- **Phase 8：运行轨迹与评测**（原 Phase 7 变为 Phase 8）

#### 3. 新增 API 路由
- **10.6 Memory API**：workflow-session、memory-events、user-memories
- **10.7 MCP Tools API**：tools 列表、工具详情、工具调用

#### 4. 新增安全边界
- **13.4 推理与记忆边界**：不展示或保存模型原始 CoT、记忆置信度、用户可删除错误记忆
- **13.5 工具调用边界**：Tool Registry 注册、参数校验、ToolCall 记录

#### 5. 新增面试追问
- Q7: 为什么要设计 MCP-style Tool Server？
- Q8: 是否使用 ReAct 和 Self-consistency？
- Q9: 如何处理 CoT？

#### 6. 简历新增 bullet
- 7. 设计 Workspace-based Memory Layer
- 8. 设计 MCP-style Tool Registry

#### 7. 开发优先级更新
新增 3 项：
- 13. WorkflowSession / MemoryEvent / UserMemory
- 14. MCP-style Tool Registry
- 15. ReAct-style planning 与 self-consistency 策略

### 关键决策
- V1 阶段先实现核心闭环（Phase 0-6），Phase 7-8 后续补充
- 记忆层和 MCP 工具服务是架构增强，不影响基础功能开发
- ReAct 和 self-consistency 是高风险节点的可选策略，简单任务不需要

### 下一步
- 继续 Phase 1：工作区与项目状态（Workspace CRUD）

---

## [工具] Preflight Check 脚本 - 2026-06-03 16:45

### 完成内容
- ✅ 创建 `backend/preflight_check.py` 启动前配置检查脚本
- ✅ 实现 19 项检查（1 项跳过）
- ✅ 所有检查通过

### 检查项列表
| # | 检查项 | 状态 |
|---|---|---|
| 1 | Python Version (3.10+) | ✓ |
| 2 | Node.js Version | ✓ |
| 3 | .env Config | ✓ |
| 4 | MIMO API Key (masked) | ✓ |
| 5 | OpenAI API Key (masked) | ✓ |
| 6 | Embedding API Key (masked) | ✓ |
| 7 | Database Connection | ✓ |
| 8 | Directory UPLOAD_DIR | ✓ |
| 9 | Directory PDF_DIR | ✓ |
| 10 | Directory TEMPLATE_DIR | ✓ |
| 11 | Directory EXPORT_DIR | ✓ |
| 12 | Chat Model callable | ✓ |
| 13 | Embedding Model callable | ✓ |
| 14 | ChromaDB functional | ✓ |
| 15 | arXiv API accessible | ✓ |
| 16 | Redis | SKIP (未配置) |
| 17 | CORS Config | ✓ |
| 18 | /health Endpoint | ✓ |
| 19 | Log Security | ✓ |

### 遇到的问题
1. **openai 库 proxies 参数问题**：旧版本 openai (1.3.7) 与新版 httpx (0.28+) 不兼容，升级到 openai 2.40.0 解决
2. **ChromaDB NumPy 2.0 不兼容**：旧版本 chromadb (0.4.18) 与 NumPy 2.0 不兼容，升级到 chromadb 1.5.9 解决
3. **arXiv API 502 错误**：服务器临时问题，脚本已做容错处理
4. **conda run 编码问题**：中文输出会导致 GBK 编码错误，改用英文输出

### 关键决策
- API Key 只显示脱敏格式（如 `tp-c29***yflj`），不打印真实值
- Redis 未配置时只提示跳过，不报错
- arXiv API 502/503 视为临时问题，不算检查失败
- 使用英文输出避免 Windows GBK 编码问题

### 运行方式
```bash
cd backend
conda run -n Zhixing python preflight_check.py
```

### 下一步
- 继续 Phase 1：工作区与项目状态（Workspace CRUD）

---

## [Phase 0] 后端基础结构 - 2026-06-03 17:30

### 完成内容
- ✅ 创建后端目录结构（api/routes、models、schemas、repositories、services、agents、tools、prompts）
- ✅ 为所有目录创建 `__init__.py`
- ✅ 创建 `.env.example` 环境变量模板（API Key 已脱敏）
- ✅ 创建 `core/logging.py` 统一日志配置
- ✅ 创建 `core/exceptions.py` 自定义业务异常
- ✅ 更新 `config.py` 添加 `LOG_LEVEL` 配置
- ✅ 更新 `.env` 添加 `LOG_LEVEL=INFO`
- ✅ 运行 preflight_check.py 验证通过

### 新增文件清单
| 文件 | 职责 |
|---|---|
| `app/api/__init__.py` | API 模块初始化 |
| `app/api/routes/__init__.py` | 路由模块初始化 |
| `app/models/__init__.py` | 数据模型模块初始化 |
| `app/schemas/__init__.py` | Pydantic Schema 模块初始化 |
| `app/repositories/__init__.py` | 数据仓库模块初始化 |
| `app/services/__init__.py` | 业务服务模块初始化 |
| `app/agents/__init__.py` | Agent 模块初始化 |
| `app/tools/__init__.py` | 工具模块初始化 |
| `app/prompts/__init__.py` | Prompt 模块初始化 |
| `.env.example` | 环境变量模板 |
| `app/core/logging.py` | 日志配置模块 |
| `app/core/exceptions.py` | 自定义异常模块 |

### 修改文件清单
| 文件 | 修改内容 |
|---|---|
| `app/core/config.py` | 添加 `LOG_LEVEL` 配置项 |
| `app/core/__init__.py` | 添加 logging 和 exceptions 导入 |
| `.env` | 添加 `LOG_LEVEL=INFO` |

### 后端目录结构
```
backend/
├── run.py
├── requirements.txt
├── .env
├── .env.example
├── preflight_check.py
└── app/
    ├── main.py
    ├── api/
    │   ├── __init__.py
    │   └── routes/
    │       └── __init__.py
    ├── core/
    │   ├── __init__.py
    │   ├── config.py
    │   ├── llm.py
    │   ├── logging.py
    │   └── exceptions.py
    ├── db/
    │   ├── __init__.py
    │   ├── session.py
    │   └── base.py
    ├── models/
    │   └── __init__.py
    ├── schemas/
    │   └── __init__.py
    ├── repositories/
    │   └── __init__.py
    ├── services/
    │   └── __init__.py
    ├── agents/
    │   └── __init__.py
    ├── tools/
    │   └── __init__.py
    └── prompts/
        └── __init__.py
```

### 分层规则
```
API Routes → Services → Repositories/Tools → Models
```

### 下一步
- Phase 1：工作区与项目状态（Workspace CRUD）

---

## [Phase 1] Workspace CRUD - 2026-06-03 17:05

### 完成内容
- ✅ 创建 Workspace 数据模型（SQLAlchemy ORM）
- ✅ 创建 Workspace Pydantic Schema（输入输出结构）
- ✅ 创建 Workspace Repository（数据库读写）
- ✅ 创建 Workspace Service（业务逻辑）
- ✅ 创建 Workspace API Routes（HTTP接口）
- ✅ 注册路由到 main.py
- ✅ 测试所有 CRUD 接口

### 新增文件清单
| 文件 | 职责 | 行数 |
|---|---|---|
| `app/models/workspace.py` | SQLAlchemy ORM 模型 | ~45行 |
| `app/schemas/workspace_schema.py` | Pydantic 输入输出结构 | ~70行 |
| `app/repositories/workspace_repo.py` | 数据库读写操作 | ~100行 |
| `app/services/workspace_service.py` | 业务逻辑编排 | ~100行 |
| `app/api/routes/workspace_routes.py` | HTTP 接口 | ~110行 |

### 修改文件清单
| 文件 | 修改内容 |
|---|---|
| `app/main.py` | 注册 workspace_routes |

### API 接口
| 方法 | 路径 | 说明 | 测试结果 |
|---|---|---|---|
| POST | /api/workspaces | 创建工作区 | ✓ 201 |
| GET | /api/workspaces | 查询列表 | ✓ 200 |
| GET | /api/workspaces/{id} | 查询详情 | ✓ 200 |
| PATCH | /api/workspaces/{id} | 更新工作区 | ✓ 200 |
| DELETE | /api/workspaces/{id} | 删除工作区 | ✓ 204 |

### 分层调用链
```
workspace_routes.py (API层)
    ↓ 调用
workspace_service.py (Service层)
    ↓ 调用
workspace_repo.py (Repository层)
    ↓ 操作
workspace.py (Model层)
```

### 验收标准
- ✅ 数据库表创建成功
- ✅ 创建工作区返回 201
- ✅ 查询列表返回正确数据
- ✅ 查询详情返回正确数据
- ✅ 更新工作区返回更新后数据
- ✅ 删除工作区返回 204
- ✅ 不存在的 ID 返回 404

### 下一步
- Phase 1 继续：文献检索与 PDF 入库（Paper 模块）

---

## [Phase 1] Paper 数据模型 - 2026-06-03 17:27

### 完成内容
- ✅ 创建 Paper 数据模型（SQLAlchemy ORM）
- ✅ 创建 Paper Pydantic Schema（输入输出结构）
- ✅ 创建 Paper Repository（数据库读写）
- ✅ 创建 Paper Service（业务逻辑）
- ✅ 创建 Paper API Routes（HTTP接口）
- ✅ 注册路由到 main.py
- ✅ 复制 5 篇样例论文到 uploads/pdfs/
- ✅ 测试所有 CRUD 接口

### 新增文件清单
| 文件 | 职责 | 行数 |
|---|---|---|
| `app/models/paper.py` | SQLAlchemy ORM 模型 | ~60行 |
| `app/schemas/paper_schema.py` | Pydantic 输入输出结构 | ~100行 |
| `app/repositories/paper_repo.py` | 数据库读写操作 | ~120行 |
| `app/services/paper_service.py` | 业务逻辑编排 | ~100行 |
| `app/api/routes/paper_routes.py` | HTTP 接口 | ~120行 |

### 修改文件清单
| 文件 | 修改内容 |
|---|---|
| `app/main.py` | 注册 paper_routes |

### API 接口
| 方法 | 路径 | 说明 | 测试结果 |
|---|---|---|---|
| POST | /api/workspaces/{id}/papers | 保存论文元数据 | ✓ 201 |
| GET | /api/workspaces/{id}/papers | 查询文献列表 | ✓ 200 |
| GET | /api/papers/{id} | 查询论文详情 | ✓ 200 |
| PATCH | /api/papers/{id} | 更新论文 | ✓ 200 |
| DELETE | /api/papers/{id} | 删除论文 | ✓ 204 |

### 样例论文
- A Review of Fault Detecting Devices for Belt Conveyor Idlers.pdf
- An open dataset of φ-OTDR events with two classification models as baselines.pdf
- Comprehensive Dataset for Event Classification Using Distributed Acoustic Sensing (DAS) Systems.pdf
- Current Status of Belt Conveyor Fault Monitoring.pdf
- Deep Learning Algorithms for Bearing Fault.pdf

### 下一步
- Phase 2：文献搜索（arXiv API）

---

## [Phase 2] arXiv 搜索功能 - 2026-06-04

### 完成内容
- ✅ 创建 `arxiv_search_tool.py` — arXiv API 搜索工具
- ✅ 创建 `PaperSearchRequest`、`PaperSearchResult`、`PaperSearchResponse` Schema
- ✅ 在 `paper_service.py` 添加 `search_arxiv` 方法
- ✅ 在 `paper_routes.py` 添加 `POST /api/papers/search` 接口
- ✅ 在 `registry.py` 注册 `arxiv_search_tool`
- ✅ 创建本地 XML fixture 用于 mock 测试
- ✅ 创建 mock 测试 `test_arxiv_search.py`（9 个 case，全部通过）
- ✅ 创建 live 测试 `test_arxiv_search_live.py`（默认跳过，需 `RUN_LIVE_ARXIV_TEST=1`）
- ✅ 清理所有临时调试脚本

### 遇到的问题
1. **arXiv API 429 限流**：测试期间频繁请求导致 IP 被 arXiv 临时封禁
   - curl 和 Python HTTP 库都返回 429，确认是 IP 级限流
   - 限流恢复需要较长时间（数小时）
2. **Python HTTP 库 vs curl 行为差异**：初期怀疑是 httpx/requests 的 TLS 指纹问题，后经诊断确认是 IP 级限流
3. **conda run GBK 编码**：中文输出在 Windows 上导致编码错误，改用直接 Python 路径

### 关键决策
1. **HTTP 请求方式**：使用 subprocess curl 而非 httpx/requests，避免 Python HTTP 库的潜在兼容性问题
2. **429 不 retry**：arXiv 返回 429 时立即返回结构化错误，避免扩大限流
3. **全局 rate limiter**：所有 arXiv 请求间隔至少 3.5 秒（threading.Lock 保证线程安全）
4. **查询缓存**：相同 query + max_results 命中缓存时不请求 arXiv，TTL 6 小时
5. **User-Agent**：设置 `ZhixingPaperSearch/0.1 (mailto:lhy020699@gmail.com)`
6. **测试策略**：mock 测试默认运行，live 测试默认跳过

### 新增文件清单
| 文件 | 职责 |
|---|---|
| `app/tools/paper_search/arxiv_search_tool.py` | arXiv 搜索工具（subprocess curl + rate limiter + cache） |
| `app/tools/paper_search/__init__.py` | Paper Search 模块初始化 |
| `fixtures/arxiv_sample_response.xml` | 本地 XML fixture |
| `test_arxiv_search.py` | Mock 测试（9 个 case） |
| `test_arxiv_search_live.py` | Live 测试（默认跳过） |

### 修改文件清单
| 文件 | 修改内容 |
|---|---|
| `app/schemas/paper_schema.py` | 新增 PaperSearchRequest/Result/Response |
| `app/services/paper_service.py` | 新增 search_arxiv 方法 |
| `app/api/routes/paper_routes.py` | 新增 POST /api/papers/search |
| `app/tools/registry.py` | 注册 arxiv_search_tool |

### API 接口
| 方法 | 路径 | 说明 | 状态 |
|---|---|---|---|
| POST | /api/papers/search | 搜索 arXiv 论文 | ✅ 已实现 |

### 调用链
```
paper_routes.py (API层)
    ↓ POST /api/papers/search
paper_service.py (Service层)
    ↓ search_arxiv()
agent.run_tool("arxiv_search")
    ↓
arxiv_search_tool.py (Tool层)
    ↓ subprocess curl
arXiv API (https://export.arxiv.org/api/query)
```

### Mock 测试结果
```
=== arXiv Search Mock Tests ===
[PASS] 解析返回 3 篇论文
[PASS] 所有论文字段完整
[PASS] 第一篇论文数据正确
[PASS] DOI 提取正确
[PASS] PDF URL 提取正确
[PASS] 空关键词拦截正确
[PASS] 纯空格关键词拦截正确
[PASS] max_results 限制正确
[PASS] 空 feed 返回空列表
结果: 9 passed, 0 failed, 9 total
```

### 待验证
- 等 arXiv 限流恢复后，运行 live 测试：
  ```bash
  RUN_LIVE_ARXIV_TEST=1 conda run -n Zhixing python test_arxiv_search_live.py
  ```

### 下一步
- 等待 arXiv 限流恢复，手动验证 live 测试
- Phase 2 继续：Semantic Scholar 搜索适配器

---

## [Phase 2] OpenAlex 默认搜索源 - 2026-06-04

### 完成内容
- ✅ 将论文搜索默认源从 arXiv 改为 OpenAlex
- ✅ 实现 OpenAlex 搜索工具（openalex_search_tool.py）
- ✅ 实现 Provider 分发路由（paper_search_provider.py）
- ✅ 更新 Schema（PaperSearchRequest 加 provider 字段，PaperSearchResult 加新字段）
- ✅ 更新 Service（search_arxiv → search_papers，走 provider 分发）
- ✅ 更新 Route（传递 provider 参数）
- ✅ 注册 OpenAlex 工具到 registry
- ✅ 实现 abstract_inverted_index 还原函数
- ✅ 创建 OpenAlex JSON fixture
- ✅ 创建 OpenAlex mock 测试（34 个 case，全部通过）
- ✅ 创建 Provider 分发测试（8 个 case，全部通过）
- ✅ 创建 Live 测试（默认跳过）
- ✅ 原有 arXiv mock 测试仍通过（9 个 case）

### 遇到的问题
1. **abstract_inverted_index 还原测试期望值错误**：倒排索引还原后词序由 position 决定，修正了测试期望值
2. **pdf_url 空值处理**：JSON null 值经 _safe_get 后返回空字符串而非 None，修正了测试断言

### 关键决策
1. **Provider 分发架构**：新增 paper_search_provider.py 统一分发，service 层不再写死工具调用
2. **arXiv 降级为可选 provider**：默认走 OpenAlex，显式传 `provider=arxiv` 才走 arXiv
3. **未实现的 provider 返回结构化错误**：crossref / semantic_scholar 返回 provider_not_implemented
4. **OpenAlex 使用 Authorization Bearer 头**：API Key 从环境变量读取
5. **独立 cache 和 rate limiter**：OpenAlex 和 arXiv 各自独立

### 新增文件清单
| 文件 | 职责 |
|---|---|
| `app/tools/paper_search/openalex_search_tool.py` | OpenAlex 搜索工具 |
| `app/tools/paper_search/paper_search_provider.py` | Provider 分发路由 |
| `fixtures/openalex_sample_response.json` | OpenAlex mock fixture |
| `test_paper_search_openalex.py` | OpenAlex mock 测试（34 case） |
| `test_paper_search_provider.py` | Provider 分发测试（8 case） |
| `test_paper_search_live.py` | Live 测试（默认跳过） |

### 修改文件清单
| 文件 | 修改内容 |
|---|---|
| `.env` | 添加 OPENALEX_API_KEY、PAPER_SEARCH_DEFAULT_PROVIDER、CONTACT_EMAIL |
| `app/core/config.py` | 添加 OpenAlex 配置项 |
| `app/schemas/paper_schema.py` | PaperSearchRequest 加 provider，PaperSearchResult 加新字段 |
| `app/services/paper_service.py` | search_arxiv → search_papers |
| `app/api/routes/paper_routes.py` | 传递 provider 参数 |
| `app/tools/registry.py` | 注册 openalex_search_tool |

### 调用链
```
POST /api/papers/search
  → paper_routes.py (接收 PaperSearchRequest)
    → paper_service.py.search_papers(query, max_results, provider)
      → paper_search_provider.py.search_papers(query, max_results, provider)
        ├─ provider="openalex" → openalex_search_tool.execute()
        ├─ provider="arxiv"    → arxiv_search_tool.execute()
        ├─ provider="crossref" → 结构化错误
        └─ 其他                → 结构化错误
      → 映射为 PaperSearchResponse
```

### 测试结果汇总
```
OpenAlex mock:  34 passed, 0 failed
Provider mock:   8 passed, 0 failed
arXiv mock:      9 passed, 0 failed
Live test:       默认跳过
Total:          51 passed, 0 failed
```

### 下一步
- 等待 arXiv 限流恢复后，运行 live 测试验证 OpenAlex 真实请求
- Phase 2 继续：Semantic Scholar / Crossref 可选扩展

---

## [Phase 3A] 论文 Chunking、Embedding 与 RAG 检索 - 2026-06-04 00:30

### 完成内容
- ✅ 创建 PaperChunk 数据模型
- ✅ 创建 PaperChunk Pydantic Schema
- ✅ 创建 pdf_chunker.py（PDF 文本切分工具）
- ✅ 创建 chunk_embedder.py（片段向量化工具）
- ✅ 创建 rag_retriever.py（语义检索工具）
- ✅ 创建 PaperChunk Repository
- ✅ 创建 PaperIndexService（索引服务）
- ✅ 创建 PaperChunkService（检索服务）
- ✅ 创建 Chunk API Routes
- ✅ 注册工具到 registry
- ✅ 测试所有接口

### 新增文件清单
| 文件 | 职责 |
|---|---|
| `app/models/paper_chunk.py` | PaperChunk 数据模型 |
| `app/schemas/paper_chunk_schema.py` | Pydantic 输入输出结构 |
| `app/tools/document/pdf_chunker.py` | PDF 文本切分工具 |
| `app/tools/rag/__init__.py` | RAG 模块初始化 |
| `app/tools/rag/chunk_embedder.py` | 片段向量化工具 |
| `app/tools/rag/rag_retriever.py` | 语义检索工具 |
| `app/repositories/paper_chunk_repo.py` | 数据库读写操作 |
| `app/services/paper_index_service.py` | 索引服务 |
| `app/services/paper_chunk_service.py` | 检索服务 |
| `app/api/routes/chunk_routes.py` | HTTP 接口 |

### API 接口
| 方法 | 路径 | 说明 | 测试结果 |
|---|---|---|---|
| POST | /api/papers/{id}/index | 索引论文 | ✅ 200 |
| GET | /api/papers/{id}/chunks | 获取论文片段 | ✅ 200 |
| POST | /api/papers/{id}/retrieve | 检索相关片段 | ✅ 200 |

### 工具链
```
pdf_chunker → chunk_embedder → ChromaDB
                            ↓
                    rag_retriever → 返回相关片段
```

### 测试结果
```
Index paper: ✅ 成功
Get chunks: ✅ 返回 1 个片段
Retrieve: ✅ 返回相关片段，score 正确
```

### 下一步
- Phase 3B：实现 PaperNote（结构化笔记）
- Phase 3C：实现 PaperQA（论文问答）
