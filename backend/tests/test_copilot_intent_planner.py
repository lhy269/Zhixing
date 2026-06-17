"""IntentPlanner 测试 — 规则优先，不调 LLM。"""
import pytest
from app.copilot.intent_planner import IntentPlanner


@pytest.fixture
def planner():
    return IntentPlanner()


class TestIntentQA:
    def test_method_question(self, planner):
        r = planner.plan("这篇论文的方法是什么")
        assert r["intent"] == "knowledge_qa"
        assert r["needs_retrieval"] is True

    def test_what_is(self, planner):
        r = planner.plan("这篇论文讲什么")
        assert r["intent"] == "knowledge_qa"

    def test_question_mark(self, planner):
        r = planner.plan("DAS 数据怎么转成灰度图像？")
        assert r["intent"] == "knowledge_qa"


class TestIntentReport:
    def test_generate_weekly(self, planner):
        r = planner.plan("根据刚才内容生成一份正式周报")
        assert r["intent"] == "report_generation"
        assert r["needs_report"] is True

    def test_write_report(self, planner):
        r = planner.plan("帮我写一个汇报文档")
        assert r["intent"] == "report_generation"

    def test_mode_override(self, planner):
        r = planner.plan("你好", mode="report")
        assert r["intent"] == "report_generation"
        assert r["confidence"] == 1.0


class TestIntentStyle:
    def test_style_update(self, planner):
        r = planner.plan("以后用更正式的科研汇报风格")
        assert r["intent"] == "style_update"

    def test_writing_habit(self, planner):
        r = planner.plan("像我之前的写作风格那样")
        assert r["intent"] == "style_update"


class TestIntentAlignment:
    def test_alignment(self, planner):
        r = planner.plan("分析当前项目有什么风险和下一步计划")
        assert r["intent"] == "project_alignment"

    def test_alignment_short(self, planner):
        r = planner.plan("项目对齐")
        assert r["intent"] == "project_alignment"


class TestChatFallback:
    def test_chat_no_sources(self, planner):
        r = planner.plan("你好", mode="auto", has_sources=False)
        assert r["intent"] == "chat"
        assert "hint" in r

    def test_default_qa_with_sources(self, planner):
        r = planner.plan("你好", mode="auto", has_sources=True)
        assert r["intent"] == "knowledge_qa"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
