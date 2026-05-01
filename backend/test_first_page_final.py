from app.tools.document.pdf_text_extractor import pdf_text_extractor_tool
from app.tools.document.first_page_metadata_extractor import first_page_metadata_extractor_tool

text_result = pdf_text_extractor_tool.run(pdf_path='uploads/pdfs/A Review of Fault Detecting Devices for Belt Conveyor Idlers.pdf')
if text_result.success:
    first_page_text = text_result.data.get('first_page_text', '')
    print('First Page Text Length:', len(first_page_text))

    first_page_result = first_page_metadata_extractor_tool.run(first_page_text=first_page_text)
    print('First Page Result Success:', first_page_result.success)
    if first_page_result.success:
        data = first_page_result.data
        print('Title:', data.get('title'))
        print('Authors:', data.get('authors'))
        print('Abstract:', data.get('abstract'))
