# 知行工作台

面向知识研发流程的交互式 Agent 工作台。

## 功能特性

- 📚 **文献管理**：PDF 上传、元数据解析、文献搜索
- 📝 **论文笔记**：自动生成结构化论文笔记
- 💬 **文献问答**：基于 RAG 的单篇论文问答
- 🎯 **项目对齐**：分析项目状态，识别风险和机会
- 📋 **任务拆解**：将项目拆解为可执行任务
- 💻 **代码规划**：生成文件级修改建议和 Claude Code/Cursor 提示词
- 📄 **汇报生成**：聚合各模块数据生成汇报文档
- 🧠 **长期记忆**：从对话中提取关键事件和用户偏好

## 快速开始

### 环境要求

- Python 3.10+
- Node.js 18+ (前端开发)
- PostgreSQL（推荐）/ SQLite（本地调试）
- Redis + Celery（异步任务队列）

### 安装

```bash
# 克隆项目
git clone https://github.com/lhy269/Zhixing.git
cd Zhixing

# 安装后端依赖
cd backend
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env 文件，填入 API Key

# 初始化数据库
python scripts/dev/init_db.py

# 启动后端
python run.py

# 启动 Celery Worker（另开一个终端）
celery -A app.core.celery_app.celery_app worker --loglevel=info --pool=solo
```

### Docker 部署

```bash
# 构建镜像
docker-compose build

# 启动服务
docker-compose up -d

# 查看日志
docker-compose logs -f
```

## 技术栈

`Agentic RAG + ReAct + Memory Layer + Skill + MCP + Qdrant + Redis + LLM API + FastAPI + PostgreSQL + Celery`

## 项目结构

```
backend/
├── app/
│   ├── agents/          # Agent 调度层
│   ├── api/routes/      # API 路由
│   ├── core/            # 核心配置
│   ├── models/          # 数据模型
│   ├── prompts/         # 提示词模板
│   ├── repositories/    # 数据仓库
│   ├── schemas/         # Pydantic Schema
│   ├── services/        # 业务服务
│   └── tools/           # 工具注册表
├── eval/                # 评测集
├── scripts/             # 脚本工具
└── uploads/             # 上传文件
```

## API 文档

启动后访问：http://localhost:8000/docs

## 开发指南

### 开发流程

1. 阅读 `docs/知行工作台_项目设计说明.md`
2. 阅读 `docs/知行工作台_vibe_coding_工程约束.md`
3. 输出实现计划
4. 用户确认后编码
5. 运行测试
6. 本地 commit
7. 用户确认后 push

### 运行测试

```bash
cd backend
python -m pytest tests/ -v
```

### 运行评测

```bash
cd backend
python eval/run_eval.py
```

## 许可证

MIT License
