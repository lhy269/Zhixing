from app.tools.document.first_page_metadata_extractor import first_page_metadata_extractor_tool

# 模拟Paper 3的首页文本
first_page_text = """Contents lists available at ScienceDirect
Optical Fiber Technology
journal homepage: www.elsevier.com/locate/yofte

Regular Articles
Towards open-set intrusion recognition in railway environments: Multi-task
learning meets fiber-optic distributed acoustic sensing
Yuewen Yin a
, Xiangqian Liu b
,?, Zhenshan Zhang a, Hongze Xu a
a School of Automation and Intelligence, Beijing Jiaotong University, Beijing, 100044, China
b School of Computer Science and Technology, Beijing Jiaotong University, Beijing, 100044, China
A R T I C L E I N F O
Keywords:
Distributed acoustic sensing (DAS)
Railway intrusion recognition
Open-set recognition
Multi-task learning

A B S T R A C T
The vast extent of railway networks and their complex environmental dynamics pose significant challenges
for traditional intrusion recognition methods. Fiber-optic distributed acoustic sensing (DAS) technology offers
a promising solution due to its capabilities in distributed, long-distance, and continuous vibration monitoring."""

result = first_page_metadata_extractor_tool.run(first_page_text=first_page_text)
print("Success:", result.success)
if result.success:
    data = result.data
    print("Title:", data.get("title"))
    print("Authors:", data.get("authors"))
    print("Abstract:", data.get("abstract"))
