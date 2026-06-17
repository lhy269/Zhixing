from app.services.golden_set_service import match_golden_set


def test_relevant_condition_requires_min_keyword_hits():
    chunks = [
        {
            "chunk_id": "broad",
            "section_title": "Introduction",
            "text": "This paper mentions MSAL in passing.",
        },
        {
            "chunk_id": "specific",
            "section_title": "Method",
            "text": "The MSAL-CNN model uses attention and convolution network layers.",
        },
    ]
    cases = [
        {
            "case_id": "method",
            "question_en": "What method does this paper propose?",
            "expect_no_answer": False,
            "relevant_conditions": [
                {
                    "content_keywords": ["MSAL", "CNN", "attention", "convolution", "network"],
                    "min_keyword_hits": 3,
                    "min_chunks": 1,
                }
            ],
        }
    ]

    resolved = match_golden_set(cases, chunks)

    assert resolved[0]["relevant_chunk_ids"] == ["specific"]
