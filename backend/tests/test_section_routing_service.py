"""
Section Routing Service 测试

规则型章节路由：query → intent → section 过滤。
"""

import pytest
from app.services.section_routing_service import SectionRoutingService


@pytest.fixture
def router():
    return SectionRoutingService()


class TestSectionRouting:
    def test_method_query(self, router):
        result = router.route("what method architecture model does the paper propose")
        assert result["intent"] == "method"
        assert result["prefer_sections"] is not None

    def test_experiment_query(self, router):
        result = router.route("what accuracy performance experiment results")
        assert result["intent"] == "experiment"
        assert result["prefer_sections"] is not None

    def test_concept_query(self, router):
        result = router.route("what is the main problem limitation contribution")
        assert result["intent"] == "concept"

    def test_general_query(self, router):
        result = router.route("hello world")
        assert result["intent"] == "general"
        assert result["prefer_sections"] is None

    def test_chinese_method(self, router):
        result = router.route("提出的模型架构和算法是什么")
        assert result["intent"] == "method"

    def test_chinese_experiment(self, router):
        result = router.route("实验结果和准确率如何")
        assert result["intent"] == "experiment"


class TestChunkFiltering:
    def test_filter_prefer_sections(self, router):
        chunks = [
            {"chunk_id": "c1", "text": "...", "section_title": "Introduction", "score": 0.8},
            {"chunk_id": "c2", "text": "...", "section_title": "Method", "score": 0.7},
            {"chunk_id": "c3", "text": "...", "section_title": "Experiment", "score": 0.6},
        ]
        result = router.filter_chunks(
            chunks,
            prefer_sections=["method", "experiment"],
            exclude_sections=None,
        )
        # Method 和 Experiment 应保留，Introduction 被剔除（不在 prefer 中）
        ids = [c["chunk_id"] for c in result]
        assert "c2" in ids
        assert "c3" in ids
        # Method/Experiment score 略有提升
        for c in result:
            if c["chunk_id"] == "c2":
                assert c["score"] > 0.7  # boosted

    def test_filter_exclude_sections(self, router):
        chunks = [
            {"chunk_id": "c1", "text": "...", "section_title": "Introduction", "score": 0.8},
            {"chunk_id": "c2", "text": "...", "section_title": "Method", "score": 0.7},
        ]
        result = router.filter_chunks(
            chunks,
            prefer_sections=None,
            exclude_sections=["introduction"],
        )
        ids = [c["chunk_id"] for c in result]
        assert "c1" not in ids  # excluded
        assert "c2" in ids

    def test_empty_filters(self, router):
        chunks = [{"chunk_id": "c1", "text": "...", "section_title": "Method", "score": 0.8}]
        result = router.filter_chunks(chunks)
        assert len(result) == 1  # 不过滤


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
