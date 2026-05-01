from app.tools.document.metadata_merge_tool import metadata_merge_tool

# 模拟数据
first_page_metadata = {
    "title": {"value": "Test Title", "evidence": "first page", "confidence": 0.8},
    "authors": {"value": ["Author 1"], "evidence": "first page", "confidence": 0.7},
}

doi_metadata = {
    "doi": {"value": "10.1234/test", "evidence": "regex", "confidence": 0.95},
}

external_metadata = {
    "title": {"value": "External Title", "evidence": "API", "confidence": 0.95},
    "source": {"value": "Journal", "evidence": "API", "confidence": 0.9},
}

result = metadata_merge_tool.run(metadata_sources=[first_page_metadata, doi_metadata, external_metadata])
print("Success:", result.success)
print("Data:", result.data)
