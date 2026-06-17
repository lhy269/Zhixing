"""
Report Quality Critic Service 测试
"""

import pytest
from app.services.report_quality_critic_service import ReportQualityCriticService


@pytest.fixture
def critic():
    return ReportQualityCriticService()


class TestLocalChecks:
    def test_short_content(self, critic):
        result = critic.review(content="太短")
        assert not result["pass"]
        assert any("过短" in i for i in result["issues"])

    def test_no_citation_with_evidence(self, critic):
        result = critic.review(
            content="根据材料，该方法的准确率为98.93%。实验结果表明MSAL-CNN优于SVM基准方法。",
            evidence_pack={"items": [
                {"evidence_id": "E1", "text": "accuracy 98.93"},
                {"evidence_id": "E2", "text": "SVM comparison"},
            ]},
        )
        # 有 evidence 但没有 [Ex] citation
        assert any("citation" in i.lower() for i in result["local_issues"])

    def test_exaggeration_detected(self, critic):
        result = critic.review(
            content="我们在故障诊断领域取得了重大突破，达到了全球领先水平。",
        )
        assert any("重大突破" in i for i in result["issues"])

    def test_exaggeration_not_detected(self, critic):
        result = critic.review(
            content="本周围绕检索链路稳定性进行了优化，重点验证了不同召回策略对结果质量的影响。"
                   "通过对比实验发现 hybrid retrieval 相比 dense-only 在 recall@10 上有 5 个百分点的提升。"
                   "后续计划继续优化 reranker 的权重配置，进一步提升长文档场景下的检索精度。",
        )
        assert len(result["local_issues"]) == 0

    def test_passes_clean_content(self, critic):
        result = critic.review(
            content="本周围绕检索链路稳定性进行了优化 [E1]，重点验证了不同召回策略对结果质量的影响。"
                   "通过对比实验发现 hybrid retrieval 相比 dense-only 在 recall@10 上有提升。"
                   "后续计划继续优化 reranker 的权重配置。",
            work_notes="优化了检索链路，测试了不同召回策略，对比了hybrid和dense-only的recall指标。",
            evidence_pack={"items": [{"evidence_id": "E1", "text": "检索优化实验结果"}]},
        )
        # 有 citation，有工作描述匹配，无夸大措辞
        assert len(result["local_issues"]) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
