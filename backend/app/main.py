"""
知行工作台 FastAPI 主应用入口

配置 FastAPI 应用、路由、中间件等。
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .core.config import settings
from .db.session import engine
from .db.base import Base
from .api.routes import workspace_routes, paper_routes, agent_routes, chunk_routes, paper_note_routes, conversation_routes, paper_qa_routes, workflow_routes, alignment_routes, task_routes, code_context_routes, code_plan_routes, template_routes, report_routes, memory_routes, writing_style_routes, knowledge_routes, wiki_routes, replay_routes, report_composer_routes, skill_routes, copilot_routes


# 创建 FastAPI 应用
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="面向知识研发流程的交互式 Agent 工作台",
    docs_url="/docs",  # Swagger UI 地址
    redoc_url="/redoc",  # ReDoc 地址
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 开发阶段允许所有来源
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(workspace_routes.router)
app.include_router(paper_routes.router)
app.include_router(agent_routes.router)
app.include_router(chunk_routes.router)
app.include_router(paper_note_routes.router)
app.include_router(conversation_routes.router)
app.include_router(paper_qa_routes.router)
app.include_router(workflow_routes.router)
app.include_router(alignment_routes.router)
app.include_router(task_routes.router)
app.include_router(code_context_routes.router)
app.include_router(code_plan_routes.router)
app.include_router(template_routes.router)
app.include_router(report_routes.router)
app.include_router(memory_routes.router)
app.include_router(writing_style_routes.router)
app.include_router(knowledge_routes.router)
app.include_router(wiki_routes.router)
app.include_router(replay_routes.router)
app.include_router(report_composer_routes.router)
app.include_router(skill_routes.router)
app.include_router(copilot_routes.router)


@app.on_event("startup")
async def startup_event():
    """应用启动时执行"""
    # 创建数据库表
    Base.metadata.create_all(bind=engine)

    # 创建默认工作区（如果不存在）
    from .db.session import SessionLocal
    from .repositories.workspace_repo import WorkspaceRepository
    from .schemas.workspace_schema import WorkspaceCreate

    db = SessionLocal()
    try:
        repo = WorkspaceRepository(db)
        default_workspace = repo.get_by_id("default")
        if not default_workspace:
            data = WorkspaceCreate(
                name="默认工作区",
                description="系统默认工作区，用于存放上传的文献",
            )
            repo.create(data, "default")
            print("[OK] 默认工作区已创建")
    finally:
        db.close()

    print(f"[OK] {settings.APP_NAME} v{settings.APP_VERSION} 启动成功")


@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭时执行"""
    print(f"👋 {settings.APP_NAME} 已关闭")


@app.get("/")
async def root():
    """根路径"""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}


@app.get("/api/config")
async def get_config():
    """获取当前配置（调试用）"""
    return {
        "llm_provider": settings.LLM_PROVIDER,
        "llm_model": settings.get_llm_config()["model"],
        "vision_provider": settings.VISION_PROVIDER,
        "vision_model": settings.get_llm_config(settings.VISION_PROVIDER)["model"],
        "embedding_model": settings.EMBEDDING_MODEL,
        "database": settings.DATABASE_URL,
    }


@app.get("/api/test/llm")
async def test_llm():
    """测试 LLM API 调用"""
    from .core.llm import llm_client

    try:
        response = llm_client.chat(
            messages=[{"role": "user", "content": "你好，请用一句话介绍自己"}],
            max_tokens=100,
        )
        return {
            "status": "success",
            "provider": llm_client.provider,
            "model": llm_client.model,
            "response": response,
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
        }


@app.get("/api/test/embedding")
async def test_embedding():
    """测试 Embedding API 调用"""
    from .core.llm import embedding_client

    try:
        embedding = embedding_client.embed("Hello world")
        return {
            "status": "success",
            "model": embedding_client.model,
            "dimension": len(embedding),
            "first_5_values": embedding[:5],
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
        }
