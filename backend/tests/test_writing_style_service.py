from backend.app.services.writing_style_service import parse_style_response


def test_parse_style_response_returns_profile_fields():
    response = '{"tone":"正式技术汇报","structure":"结论先行","phrases":["本阶段","下一步"],"rules":["使用中文","条目化"]}'

    profile = parse_style_response(response)

    assert profile["tone"] == "正式技术汇报"
    assert profile["structure"] == "结论先行"
    assert "本阶段" in profile["phrases"]
    assert "条目化" in profile["rules"]


def test_parse_style_response_extracts_json_from_markdown_fence():
    response = """
```json
{
  "tone": "科研汇报",
  "sentence_style": "短句为主",
  "avoid": ["口语化"]
}
```
"""

    profile = parse_style_response(response)

    assert profile["tone"] == "科研汇报"
    assert profile["sentence_style"] == "短句为主"
    assert "口语化" in profile["avoid"]
