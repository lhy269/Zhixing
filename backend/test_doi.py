from app.tools.document.pdf_text_extractor import pdf_text_extractor_tool
from app.tools.document.doi_regex_extractor import doi_regex_extractor_tool

text_result = pdf_text_extractor_tool.run(pdf_path='uploads/pdfs/A Review of Fault Detecting Devices for Belt Conveyor Idlers.pdf')
if text_result.success:
    first_page_text = text_result.data.get('first_page_text', '')
    print('First Page Text (first 500 chars):')
    print(first_page_text[:500])
    print('\n---\n')

    doi_result = doi_regex_extractor_tool.run(text=first_page_text)
    print('DOI Result Success:', doi_result.success)
    if doi_result.success:
        print('DOI Data:', doi_result.data)
