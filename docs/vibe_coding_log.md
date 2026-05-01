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
