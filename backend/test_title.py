from app.tools.document.first_page_metadata_extractor import first_page_metadata_extractor_tool

first_page_text = """IEEE INTERNET OF THINGS JOURNAL, VOL. 12, NO. 18, 15 SEPTEMBER 2025
38307
An Open-World Semi-Supervised Recognition
Method (ODAS) for phi-OTDR Disturbance Signals
Yujiao Li
, Ying Qin
, Liqin Hu, Kang Li, Zhijian Deng, and Kuanglu Yu
, Member, IEEE
Abstract--Phase sensitive Optical Time Domain Reflectometer"""

result = first_page_metadata_extractor_tool.run(first_page_text=first_page_text)
print("Success:", result.success)
if result.success:
    data = result.data
    print("Title:", data.get("title"))
    print("Authors:", data.get("authors"))
    print("Published Date:", data.get("published_date"))
