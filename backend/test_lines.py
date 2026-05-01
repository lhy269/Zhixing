from app.tools.document.pdf_text_extractor import pdf_text_extractor_tool

text_result = pdf_text_extractor_tool.run(pdf_path='uploads/pdfs/A Review of Fault Detecting Devices for Belt Conveyor Idlers.pdf')
if text_result.success:
    first_page_text = text_result.data.get('first_page_text', '')
    lines = first_page_text.split('\n')
    print('Total lines:', len(lines))
    for i, line in enumerate(lines[:20]):
        print(f'Line {i}: [{line}]')
