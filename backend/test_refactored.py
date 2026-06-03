from app.tools.document.paper_metadata_pipeline import paper_metadata_pipeline_tool

papers = [
    {
        "name": "Paper 1: Li et al. 2025",
        "path": "C:/Users/25222/Desktop/论文/DAS/Li 等 - 2025 - An open-world semi-supervised recognition method (ODAS) for ϕ -OTDR disturbance signals.pdf"
    },
    {
        "name": "Paper 2: Zhao et al. 2025",
        "path": "C:/Users/25222/Desktop/论文/DAS/Zhao 等 - 2025 - Unified self-training framework for open-set semi-supervised event recognition in distributed optica.pdf"
    },
    {
        "name": "Paper 3: Yin et al. 2026",
        "path": "C:/Users/25222/Desktop/论文/DAS/Yin 等 - 2026 - Towards open-set intrusion recognition in railway environments Multi-task learning meets fiber-opti.pdf"
    }
]

for paper in papers:
    print("=" * 60)
    print(paper["name"])
    print("=" * 60)

    result = paper_metadata_pipeline_tool.run(pdf_path=paper["path"])

    print("Success:", result.success)
    if result.success:
        data = result.data
        print("Title:", data.get("title"))
        print("Authors:", data.get("authors"))
        print("DOI:", data.get("doi"))
        print("Published Date:", data.get("published_date"))
        print("Published Date Type:", data.get("published_date_type"))
        print("Source:", data.get("source"))
        print("Source Type:", data.get("source_type"))
        print("Abstract:", data.get("abstract", "")[:100] if data.get("abstract") else None)
        print("Citation Count:", data.get("citation_count"))
        print("Citation Provider:", data.get("citation_provider"))
        print("Is Valid:", data.get("is_valid"))
        print("Validation Errors:", data.get("validation_errors"))
        print("Validation Warnings:", data.get("validation_warnings"))
    else:
        print("Error:", result.error)

    print()
