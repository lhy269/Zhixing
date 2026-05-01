"""测试配置"""
from app.core.config import settings

print("Embedding config:", settings.get_embedding_config())
print("LLM config (mimo):", settings.get_llm_config("mimo"))
