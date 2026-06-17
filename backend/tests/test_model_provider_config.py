from types import SimpleNamespace

from app.core.config import Settings
from app.core import llm as llm_module
from app.core.llm import EmbeddingClient, LLMClient, VisionClient


def _settings(**overrides):
    data = {
        "DEEPSEEK_API_KEY": "deepseek-key",
        "DEEPSEEK_BASE_URL": "https://api.deepseek.com",
        "DEEPSEEK_MODEL": "deepseek-v4-flash",
        "MINIMAX_API_KEY": "minimax-key",
        "MINIMAX_BASE_URL": "https://api.minimaxi.com/v1",
        "MINIMAX_MODEL": "MiniMax-M3",
        "LLM_PROVIDER": "deepseek",
        "VISION_PROVIDER": "minimax",
        "MIMO_API_KEY": "",
        "MIMO_BASE_URL": "https://token-plan-cn.xiaomimimo.com/v1",
        "MIMO_MODEL": "mimo-v2.5-pro",
        "OPENAI_API_KEY": "",
        "OPENAI_BASE_URL": "https://api.gptsapi.net/v1",
        "OPENAI_MODEL": "gpt-4o",
        "EMBEDDING_API_KEY": "embedding-key",
        "EMBEDDING_BASE_URL": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "EMBEDDING_MODEL": "qwen3-vl-embedding",
    }
    data.update(overrides)
    return Settings(**data)


def test_settings_routes_text_llm_to_deepseek_by_default():
    settings = _settings()

    config = settings.get_llm_config()

    assert config["provider"] == "deepseek"
    assert config["api_key"] == "deepseek-key"
    assert config["base_url"] == "https://api.deepseek.com"
    assert config["model"] == "deepseek-v4-flash"


def test_settings_routes_vision_to_minimax():
    settings = _settings()

    config = settings.get_llm_config(settings.VISION_PROVIDER)

    assert config["provider"] == "minimax"
    assert config["api_key"] == "minimax-key"
    assert config["base_url"] == "https://api.minimaxi.com/v1"
    assert config["model"] == "MiniMax-M3"


def test_llm_client_uses_default_provider(monkeypatch):
    captured = {}

    class FakeOpenAI:
        def __init__(self, api_key, base_url):
            captured["api_key"] = api_key
            captured["base_url"] = base_url

    monkeypatch.setattr(llm_module, "settings", _settings())
    monkeypatch.setattr(llm_module, "OpenAI", FakeOpenAI)

    client = LLMClient()

    assert client.provider == "deepseek"
    assert client.model == "deepseek-v4-flash"
    assert captured == {
        "api_key": "deepseek-key",
        "base_url": "https://api.deepseek.com",
    }


def test_vision_client_uses_minimax_provider(monkeypatch):
    captured = {}

    class FakeOpenAI:
        def __init__(self, api_key, base_url):
            captured["api_key"] = api_key
            captured["base_url"] = base_url

    monkeypatch.setattr(llm_module, "settings", _settings())
    monkeypatch.setattr(llm_module, "OpenAI", FakeOpenAI)

    client = VisionClient()

    assert client.provider == "minimax"
    assert client.model == "MiniMax-M3"
    assert captured == {
        "api_key": "minimax-key",
        "base_url": "https://api.minimaxi.com/v1",
    }


def test_qwen3_vl_embedding_uses_dashscope_native_endpoint(monkeypatch):
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "output": {
                    "embeddings": [
                        {"embedding": [0.1, 0.2, 0.3]},
                    ]
                }
            }

    def fake_post(url, headers, json, timeout):
        captured["url"] = url
        captured["headers"] = headers
        captured["json"] = json
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(llm_module, "settings", _settings())
    monkeypatch.setattr(llm_module.httpx, "post", fake_post)

    result = EmbeddingClient().embed("测试文本")

    assert result == [0.1, 0.2, 0.3]
    assert captured["url"] == (
        "https://dashscope.aliyuncs.com/api/v1/services/embeddings/"
        "multimodal-embedding/multimodal-embedding"
    )
    assert captured["headers"]["Authorization"] == "Bearer embedding-key"
    assert captured["json"] == {
        "model": "qwen3-vl-embedding",
        "input": {"contents": [{"text": "测试文本"}]},
        "parameters": {"enable_fusion": True},
    }
