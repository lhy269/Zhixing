"""
Skill Registry 测试
"""

import pytest
from app.skills.registry import skill_registry
from app.skills.base import SkillResult


class TestSkillRegistry:
    def test_registry_has_qa_skill(self):
        skill = skill_registry.get("paper_qa")
        assert skill is not None
        assert skill.name == "paper_qa"

    def test_registry_has_report_skill(self):
        skill = skill_registry.get("report_writing")
        assert skill is not None
        assert skill.name == "report_writing"

    def test_registry_has_alignment_skill(self):
        skill = skill_registry.get("project_alignment")
        assert skill is not None

    def test_list_skills(self):
        skills = skill_registry.list_skills()
        assert len(skills) >= 3
        names = [s["name"] for s in skills]
        assert "paper_qa" in names
        assert "report_writing" in names

    def test_unknown_skill(self):
        result = skill_registry.execute("unknown", "default")
        assert result.success is False
        assert result.error is not None

    def test_skill_schema_format(self):
        schema = skill_registry.get("report_writing").to_schema()
        assert "name" in schema
        assert "required_tools" in schema
        assert "uses_memory" in schema
        assert "report_basic" in schema["eval_cases"]

    def test_paper_qa_missing_question(self):
        result = skill_registry.execute("paper_qa", "default")
        assert result.success is False

    def test_report_writing_missing_title(self):
        result = skill_registry.execute("report_writing", "default")
        assert result.success is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
