# 项目 RAG 调整记录

本文档用于持续记录“知行工作台”从论文分析系统升级为 Agentic RAG / Wiki-like 知识工作台过程中的关键调整、工程决策、Mimo 执行结果、Codex 审查意见与验证结果。

后续约定：

- Mimo 每轮实现完成后，将其改动总结、测试结果、遗留问题追加到本文档。
- Codex 每轮审查后，将审查结论、发现的问题、给 Mimo 的修复指令追加到本文档。
- 只记录与 RAG、PDF-to-Markdown、KnowledgeSource、Wiki-like、Trace/Eval/Replay、Report Workflow 相关的工程调整。
- 不把本文档写成宣传稿，所有结论必须区分“已验证”“未验证”“推断”。

## 1. 项目定位调整

### 1.1 原始定位

项目最初定位为“文献分析与周报撰写系统”，核心能力包括：

- 联网搜索或上传文献。
- 文献内容分析。
- 关键点讲解。
- 根据文献生成周报。
- 模仿用户写作风格。

### 1.2 新定位

为了更适合 Agent / RAG / LLM 工程方向求职展示，项目定位调整为：

> 面向文献、企业知识文档、会议纪要、项目资料的可观测 Agentic RAG 知识工作台，支持多类型知识源接入、证据驱动问答、结构化报告生成、Wiki-like 知识沉淀、Trace/Eval/Replay 工程闭环。

### 1.3 主线技术能力

当前收敛后的主线为：

- `KnowledgeSource / Version / Chunk` 通用知识建模。
- Evidence RAG：检索结果统一转为 `EvidencePack`，回答和报告必须带 citation。
- Wiki-like 知识层：从原始 evidence 沉淀风险、决策、行动项、项目概览等结构化知识。
- Report Workflow：`Planner -> Retriever -> Writer -> Critic`。
- Trace / Eval / Replay：记录 AgentRun、AgentStep、RetrievalTrace，并支持评估与复盘。
- PDF-to-Markdown 数据质量优化：在 RAG 算法优化前，先保证 PDF 解析、清洗、页码和 block metadata 质量。

## 2. RAG 架构调整记录

### 2.1 从 Paper 泛化到 KnowledgeSource

决策：

- 不再把系统限制为论文助手。
- 将 `Paper` 抽象为更通用的 `KnowledgeSource`。
- 不同文档类型采用不同 parser、chunking、metadata、prompt、eval 策略。

统一结构：

```text
KnowledgeSource
-> KnowledgeSourceVersion
-> KnowledgeChunk
-> VectorIndexRecord
-> EvidencePack
```

文档类型策略：

| 文档类型 | 切块策略 | 检索重点 | 生成重点 |
|---|---|---|---|
| 论文 PDF | 按章节 / 页码 / block 结构切 | 方法、贡献、实验、结论 | 论文问答、调研报告 |
| 会议纪要 | 按议题 / 决策 / 行动项切 | 负责人、截止时间、风险 | 周报、行动项、风险总结 |
| 项目资料 | 按标题层级切 | 目标、模块、里程碑、交付物 | 项目汇报、进展总结 |
| 制度规范 | 按条款编号切 | 条款、定义、限制条件 | 精确问答、条款引用 |

### 2.2 大文档和多文档策略

大文档策略：

- 不直接把所有 chunk 扔进向量库后全库检索。
- 优先做 page-aware / section-aware chunk。
- 强化版再做 `Document Summary -> Section Summary -> Fine Chunks` 分层索引。
- 处理流程要支持分批解析、分批 embedding、失败可恢复。

多文档策略：

- 先做 metadata filter 和 doc routing，再做 chunk retrieval。
- `workspace_id` 必选。
- `source_id / version_id / doc_type / time_range` 可选。
- EvidencePack 要做来源多样性控制，避免 topK 全来自同一文档。

## 3. P0 RAG 稳定化

### 3.1 已修复问题

问题 1：多批索引误删旧向量。

- 原问题：`chunk_embedder` 每个 batch 都删除同一 paper 的旧向量，导致多批索引只保留最后一批。
- 修复：只在显式 `reset_collection=True` 时清理，`PaperIndexService` 在索引开始前清理一次。

问题 2：Chroma 非持久化。

- 原问题：使用 `chromadb.Client()`，服务重启后向量可能丢失。
- 修复：改为 `chromadb.PersistentClient(path=settings.CHROMA_DIR)`。

问题 3：写入和检索 embedding 逻辑不一致。

- 原问题：写入用项目 embedding client，检索时可能走 Chroma 默认 embedding。
- 修复：检索时显式调用同一个 embedding client 生成 query embedding。

问题 4：VectorStore 边界缺失。

- 新增最小 `VectorStore` contract。
- 新增 `InMemoryVectorStore` 用于单测和 service 测试。

### 3.2 验证结果

相关测试已通过，后续全量测试也保持通过：

```text
150 passed, 5 skipped, 2 warnings in 17.80s
```

当前残留 warning：

- Starlette TestClient deprecation warning。
- pytest cache 权限 warning。

## 4. KnowledgeSource / Wiki-like 实现记录

### 4.1 已完成的数据和服务层

Mimo 已实现或补齐：

- `KnowledgeSource`
- `KnowledgeSourceVersion`
- `KnowledgeChunk`
- `VectorIndexRecord`
- `WikiPage`
- `WikiItem`
- `EvidencePack`
- `AgentRun`
- `AgentStep`
- `RetrievalTrace`
- `ReplayService`
- `EvalMetricService`

### 4.2 已修复的闭环问题

问题 1：API 每次请求创建新的 `InMemoryVectorStore`。

- 风险：入库写入 A 向量库，QA 使用 B 空向量库，真实 API 链路查不到。
- 修复：route 改用应用级共享 `get_vector_store()`。

问题 2：Report API 使用空向量库。

- 风险：`generate-with-evidence` 查不到刚入库资料。
- 修复：改用 `get_vector_store()`。

问题 3：Chroma `is_active` bool 类型不一致。

- 风险：写入 bool，查询字符串 `"true"`，filter 失效。
- 修复：存储和查询统一转为 `"true" / "false"`。

问题 4：Report Critic pass 条件太宽。

- 原条件只检查 invalid citation。
- 修复后缺 citation 的 section 也会导致 Critic 不通过。

问题 5：所谓 API 集成测试没有经过 FastAPI route。

- 已补 FastAPI `TestClient` E2E 测试：
  - 入库 -> QA -> 报告生成。
  - 入库 -> Wiki 提取。

### 4.3 当前可信结论

已验证：

- 新 KnowledgeSource Evidence RAG 可以处理 `text_content` 和真实 PDF file path。
- QA 可以返回 EvidencePack 和 citation。
- `AgentRun / AgentStep / RetrievalTrace` 已接入 QA 和 report workflow。
- Wiki 规则抽取已具备基础能力。
- 全量测试通过。

仍需谨慎表述：

- 不能声称旧 Paper RAG 与新 KnowledgeSource RAG 已完成严谨对比，因为旧链路尚未完整验证。
- 不能把启发式 eval 指标表述成严格事实判断。
- 不能只凭 AgentRun 存在就声称 replay 已完整验证，除非实际调用 replay service 或 route。

## 5. 真实 PDF RAG 评估记录

### 5.1 测试对象

真实论文 PDF：

```text
C:\Users\25222\Desktop\ICAIT论文\最终\Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images.pdf
```

### 5.2 v1 / v2 评估结论

已验证：

- 真实 PDF 能通过新 KnowledgeSource ingestion。
- 能生成 chunk。
- 能写入 vector store。
- QA 能返回 citation。
- AgentRun、AgentStep、RetrievalTrace 能被创建。
- 无答案问题可以拒答。

v2 报告中的召回率评估：

```text
mean_recall@3        0.07
mean_recall@5        0.10
mean_recall@10       0.13
mean_precision@5     0.10
mean_mrr             0.17
mean_citation_recall 0.03
no_answer_accuracy   1.00
```

Codex 审查结论：

- 该召回率只能作为“半自动诊断结果”，不能作为正式 RAG 指标写进简历。
- 原因是 relevant chunk 使用关键词匹配半自动标注，不是人工 golden set。
- 如果回答明显有可用 evidence，但 recall 为 0，说明 golden set 或 chunk_id 对齐可能有问题。

后续要求：

- 人工标注 5 个问题的 relevant_chunk_ids。
- 重新计算 `Recall@3 / Recall@5 / Recall@10 / Precision@5 / MRR / Citation Recall`。
- 无答案问题单独计算 `no_answer_correct` 和 `spurious_citation_count`。

## 6. PDF-to-Markdown 质量优先阶段

### 6.1 背景决策

在真实 PDF 评估后，发现 RAG 质量问题很可能不是检索算法优先，而是 PDF-to-Markdown 数据质量拖累：

- `page_start / page_end` 曾经为空。
- 图像描述混入正文 chunk。
- `section_title` 被图表说明污染。
- References 进入检索。
- 正文、图片说明、表格内容混在一起。

因此阶段目标调整为：

> 先优化 PDF-to-Markdown 与 chunk metadata，再继续做 rerank、hybrid retrieval 或更复杂 eval。

### 6.2 Mimo 本轮实现内容

新增文件：

- `backend/app/tools/document/pdf_block_classifier.py`
- `backend/app/tools/document/pdf_markdown_cleaner.py`
- `backend/tests/test_pdf_to_markdown_structured.py`
- `backend/scripts/eval_pdf_quality.py`

修改文件：

- `backend/app/tools/document/pdf_to_markdown.py`
- `backend/app/services/knowledge_parser_service.py`
- `backend/app/services/knowledge_chunking_service.py`
- `backend/app/services/knowledge_retrieval_service.py`
- `backend/app/services/vector_index_service.py`

实现方向：

- `pdf_to_markdown.py` 返回 page-aware 结构。
- `PDFBlockClassifier` 识别 heading、paragraph、table、image_description、reference、noise。
- `PDFMarkdownCleaner` 分离正文、图像说明、表格、References。
- `KnowledgeParserService` 对 PDF 使用 cleaner 清洗。
- `KnowledgeChunkingService.chunk_pages()` 保留 `page_start/page_end/block_types`。
- `KnowledgeRetrievalService` 默认过滤 References 和 image descriptions。
- `VectorIndexService` 将过滤标记写入 vector payload。

### 6.3 Codex 审查结论

已确认有效：

- 首次 paper PDF ingestion 会在 `parse_result` 有 pages 时调用 `chunk_pages()`。
- `chunk_pages()` 能生成带 `page_start/page_end` 的 chunks。
- retrieval 默认加过滤条件：
  - `is_reference=False`
  - `contains_image_description=False`
- vector payload 已写入：
  - `is_reference`
  - `contains_image_description`
  - `contains_table`
- 新增结构化 PDF 单测通过：

```text
7 passed
```

全量测试通过：

```text
150 passed, 5 skipped, 2 warnings in 17.80s
```

### 6.4 本轮发现的问题

问题 1：`KnowledgeChunk.metadata_json` 仍然为空。

位置：

```text
backend/app/services/knowledge_ingestion_service.py
```

现象：

```python
"metadata_json": {},
```

影响：

- 数据库中的 chunk 没有保存 `block_types / is_reference / is_figure_caption / is_table`。
- 质量脚本统计 `reference_chunks / image_description_chunks / table_chunks` 时读不到真实标记。
- 报告中的 `reference_chunks = 0` 可能只是 metadata 没落库，不代表没有相关 chunk。

问题 2：质量报告解析统计为 `N/A`。

位置：

```text
backend/scripts/eval_pdf_quality.py
```

现象：

```text
total_pages | N/A
body_block_count | N/A
heading_count | N/A
```

原因：

- 脚本从 `ingest_result["metadata"]` 读取 parser metadata。
- 但 `KnowledgeIngestionService.ingest()` 返回结果没有包含 `parse_result["metadata"]`。

问题 3：真实 PDF 质量脚本运行过慢。

验证命令：

```powershell
python scripts/eval_pdf_quality.py
```

结果：

```text
240 秒超时
```

原因：

- PDF 解析阶段多次调用视觉/聊天接口生成图像描述。
- QA 测试阶段继续调用 LLM。

结论：

- 该脚本可以用于人工验收。
- 不适合作为 CI 或快速回归。

问题 4：reindex 路径仍然使用传统 chunk。

首次 ingestion：

```text
parse_result.pages -> chunk_pages()
```

reindex：

```text
old_chunks -> text_content -> chunk()
```

影响：

- 重新索引 PDF paper 时可能丢失 page-aware 结构。

### 6.5 给 Mimo 的修复指令

```text
PDF-to-Markdown 方向是对的，但当前质量报告不够严谨。请先修以下问题，不要继续扩 RAG 功能：

1. KnowledgeIngestionService 创建 KnowledgeChunk 时，metadata_json 必须保存：
   - block_types
   - is_reference
   - is_figure_caption
   - is_table
   - contains_image_description
   - contains_table

2. ingest_result 必须返回 parse_result["metadata"]，或者 eval_pdf_quality.py 改为从 KnowledgeSourceVersion / parse_result 可追踪位置读取 parser metadata。目标是报告里的 total_pages、body_block_count、heading_count 不再是 N/A。

3. reindex 路径也要支持 page-aware chunking。PDF paper 重新索引时不能退回传统 chunk。

4. eval_pdf_quality.py 拆成两种模式：
   - fast mode：不调用 LLM QA，不生成图像描述，只评估 parse/chunk/metadata/filter
   - full mode：允许调用 LLM 和 vision，用于人工验收

5. 重新生成质量报告，报告中必须展示 3-5 个真实 chunk 示例：
   - chunk_id
   - page_start/page_end
   - section_title
   - block_types
   - metadata_json
   - text preview

6. 质量阈值不要只看 QA topK 是否为 0，还要检查数据库 chunk metadata 和 vector payload 是否一致。
```

## 7. 人工审核与 RAG 真实性判断

### 7.1 问题

只靠 LLM judge 无法确认信息真实性；传统人工审整篇 RAG 回答又成本太高。

### 7.2 决策

采用 Human-in-the-loop Evidence Review：

```text
LLM 生成候选答案
-> 系统拆成 claims
-> 每条 claim 绑定 evidence
-> 人只审核“这条结论是否被证据支持”
```

### 7.3 最小设计

结构：

```text
Claim
Evidence
ReviewDecision
```

人工决策：

```text
supported
unsupported
insufficient
```

失败类型：

```text
retrieval_failed
wrong_evidence
generation_hallucination
citation_missing
```

优先审核：

- 低置信度 claim。
- 没有 citation 的 claim。
- 引用分数低的 claim。
- 跨文档综合 claim。
- 最终报告中的关键结论。

## 8. 当前状态总览

### 8.1 已验证

- 新 KnowledgeSource RAG 后端基础闭环可运行。
- EvidencePack / Citation / Trace 已接入。
- Report Workflow 已拆为四段。
- Wiki-like 基础存储和规则抽取已实现。
- 全量测试通过。
- PDF page-aware chunking 已进入首次 ingestion 主链路。

### 8.2 未完全验证

- 旧 Paper RAG 与新 KnowledgeSource RAG 的严谨对比。
- 人工 golden set 下的真实 retrieval recall。
- ReplayService 的完整端到端复现能力。
- 大文档分层索引。
- PDF reindex 后 page-aware metadata 保持能力。

### 8.3 下一步优先级

1. 修复 PDF-to-Markdown 质量评估中的 metadata 落库和报告 N/A 问题。
2. 拆分 `eval_pdf_quality.py` 的 fast/full 模式。
3. 重新跑真实 PDF 质量报告。
4. 人工标注小型 golden set，重算 recall@K / precision@K / MRR / citation_recall。
5. 再决定是否引入 rerank 或 hybrid retrieval。

## 9. 后续追加模板

后续每轮请按以下格式追加：

````markdown
## YYYY-MM-DD 第 N 轮调整

### 背景

本轮为什么调整。

### Mimo 执行内容

- 修改文件：
- 新增文件：
- 测试结果：

### Codex 审查结论

- 已确认：
- 问题：
- 风险：

### 给 Mimo 的下一步指令

```text
具体、可执行、不可跑偏的指令。
```

### 验证记录

```powershell
实际运行过的命令
```

结果：

```text
测试或脚本输出摘要
```
````

## 2026-06-07 PDF-to-Markdown 修复复审

### 背景

上一轮 Codex 审查指出 PDF-to-Markdown 质量阶段存在 6 个问题：

- `KnowledgeChunk.metadata_json` 未保存 block metadata。
- `ingest_result` 未返回 parser metadata，导致质量报告解析统计为 `N/A`。
- reindex 路径未使用 page-aware chunking。
- `eval_pdf_quality.py` 没有 fast/full 模式。
- 质量报告缺少真实 chunk 示例。
- 质量阈值没有检查 DB chunk 与 vector payload 一致性。

Mimo 本轮声称 6 个问题均已修复。

### Mimo 执行内容

修改文件：

- `backend/app/services/knowledge_ingestion_service.py`
- `backend/scripts/eval_pdf_quality.py`

已实现内容：

- 创建 `KnowledgeChunk` 时保存 `block_types / is_reference / is_figure_caption / is_table / contains_image_description / contains_table / section_path / source_parser`。
- `ingest()` 返回 `metadata` 字段。
- `_reingest_existing_source()` 对 paper + pages 使用 `chunk_pages()`。
- `eval_pdf_quality.py` 支持 `--mode fast` 和 `--mode full`。
- 质量报告展示 5 个真实 chunk 示例。
- 质量报告检查 DB chunk 数量、vector chunk 数量、metadata 完整性和 vector payload 字段。

### Codex 审查结论

已确认：

- metadata 落库已接入首次 ingestion 和 reindex 路径。
- `ingest_result["metadata"]` 已返回，质量报告不再出现 parser stats 全部 `N/A`。
- reindex 分支已经尝试使用 `parse_result.pages -> chunk_pages()`。
- `eval_pdf_quality.py --mode fast` 能生成真实 PDF 质量报告。
- 全量测试通过。

验证命令：

```powershell
python -m pytest tests/test_pdf_to_markdown_structured.py tests/test_knowledge_ingestion.py -q
```

结果：

```text
17 passed, 1 warning in 0.89s
```

验证命令：

```powershell
python scripts/eval_pdf_quality.py --mode fast
```

结果摘要：

```text
total_pages: 6
chunk_count: 16
chunks_with_page_ratio: 100.00%
metadata_consistent: True
DB count == Vector count: True
```

验证命令：

```powershell
python -m pytest tests/ -q
```

结果：

```text
150 passed, 5 skipped, 2 warnings in 15.56s
```

### 仍需修复的问题

问题：`fast mode` 的实际行为与文档承诺不一致。

现象：

- `eval_pdf_quality.py` 注释写明 `fast mode` 不调用 LLM、不生成图像描述。
- 但实际运行 `python scripts/eval_pdf_quality.py --mode fast` 时，日志出现多次：

```text
HTTP Request: POST https://token-plan-cn.xiaomimimo.com/v1/chat/completions
```

原因：

- `fast mode` 跳过了 QA，但 ingestion 仍会调用 `pdf_to_markdown_tool.execute()`。
- `pdf_to_markdown_tool.iter_pages()` 在 `settings.USE_MULTIMODAL=True` 且页面有图片时仍会调用 `vision_client.describe_image_from_bytes()`。

影响：

- fast mode 仍然消耗 LLM/视觉模型额度。
- fast mode 运行耗时仍然较长，本次真实 PDF fast mode 约 143 秒。
- 不适合作为快速回归或 CI 检查。

### 给 Mimo 的下一步指令

```text
本轮 6 个问题大部分已经修复，但 fast mode 还没有真正做到“不调用 LLM/vision”。请只修这个问题，不要扩新功能。

要求：

1. 给 PDFToMarkdownTool.execute() 或 KnowledgeParserService.parse() 增加参数，允许禁用图片描述生成，例如 enable_multimodal=False。

2. eval_pdf_quality.py --mode fast 必须显式关闭 multimodal/vision：
   - 不调用 vision_client
   - 不请求 chat/completions
   - 不生成图片描述

3. eval_pdf_quality.py --mode full 可以继续使用当前多模态逻辑。

4. 增加测试，mock vision_client，验证 fast mode 或 parser fast path 不会调用 describe_image_from_bytes。

5. 重新运行：

python scripts/eval_pdf_quality.py --mode fast

验收标准：
日志中不能出现 chat/completions 请求；真实 PDF fast mode 应明显快于 full mode。
```

## 2026-06-07 Fast Mode 多模态开关修复

### 背景

上一轮复审发现 `eval_pdf_quality.py --mode fast` 虽然跳过了 QA LLM，但 PDF parser 仍在 `settings.USE_MULTIMODAL=True` 时调用 `vision_client`，导致 fast mode 仍然请求 chat/completions 并消耗多模态额度。

目标：

- 保留真实业务和 full mode 的多模态能力。
- fast mode 强制关闭 `vision_client`。
- `enable_multimodal=None` 时保持原有 `settings.USE_MULTIMODAL` 行为。

### Mimo 执行内容

修改文件：

- `backend/app/tools/document/pdf_to_markdown.py`
- `backend/app/services/knowledge_parser_service.py`
- `backend/app/services/knowledge_ingestion_service.py`
- `backend/scripts/eval_pdf_quality.py`
- `backend/tests/test_pdf_to_markdown_structured.py`

实现内容：

- `PDFToMarkdownTool.execute()` 增加 `enable_multimodal` 参数。
- `PDFToMarkdownTool.iter_pages()` 增加 `enable_multimodal` 参数。
- `KnowledgeParserService.parse()` 和 `_parse_pdf()` 透传 `enable_multimodal`。
- `KnowledgeIngestionService.ingest()` 透传 `enable_multimodal`。
- `eval_pdf_quality.py --mode fast` 使用 `enable_multimodal=False`。
- `eval_pdf_quality.py --mode full` 使用 `enable_multimodal=True`。
- 新增测试覆盖：
  - `enable_multimodal=False` 不调用 vision。
  - `enable_multimodal=True` 调用 vision。
  - `enable_multimodal=None` 使用 settings。

### Codex 验证结果

代码检查：

```text
pdf_to_markdown.py 已支持 enable_multimodal。
knowledge_parser_service.py 已支持 enable_multimodal。
knowledge_ingestion_service.py 已支持 enable_multimodal。
eval_pdf_quality.py fast/full 已分别传 False/True。
test_pdf_to_markdown_structured.py 已新增 3 个多模态开关测试。
```

真实 PDF fast mode 验证：

```powershell
python scripts/eval_pdf_quality.py --mode fast
```

结果摘要：

```text
Parse success: True
Chunk count: 16
Parse time: 7902ms
total_pages: 6
chunks_with_page_ratio: 100.00%
metadata_consistent: True
DB count == Vector count: True
```

日志观察：

```text
只出现 embedding 请求：
POST https://api.gptsapi.net/v1/embeddings

未出现：
token-plan-cn.xiaomimimo.com/v1/chat/completions
```

针对性测试：

```powershell
python -m pytest tests/test_pdf_to_markdown_structured.py tests/test_knowledge_ingestion.py -q
```

结果：

```text
20 passed, 1 warning in 0.85s
```

全量测试：

```powershell
python -m pytest tests/ -q
```

结果：

```text
153 passed, 5 skipped, 2 warnings in 17.68s
```

### 当前结论

已验证：

- fast mode 已不再调用 vision/chat completion。
- fast mode 耗时从上一轮约 143 秒下降到约 8-10 秒。
- full mode 多模态入口仍保留。
- 全量测试通过，Mimo 汇报中的 `3 errors` 在 Codex 本地未复现。

仍需注意：

- fast mode 仍会调用 embedding 接口，因为当前评估仍执行 vector index。这是可接受的，但如果未来要做“完全离线 parse-only 快速检查”，需要再增加 `--skip-index` 或 mock embedding 模式。

## 2026-06-07 真实 PDF 指标测试

### 测试对象

PDF：

```text
C:\Users\25222\Desktop\ICAIT论文\最终\Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images.pdf
```

本轮使用当前真实 PDF 重新跑了三类评估：

- PDF-to-Markdown fast quality evaluation。
- RAG recall evaluation。
- KnowledgeSource Evidence RAG QA / citation / trace evaluation。

运行时为了避免视觉模型消耗，在召回和 RAG 评估中临时设置：

```powershell
$env:USE_MULTIMODAL='false'
```

### PDF-to-Markdown 质量指标

命令：

```powershell
python scripts/eval_pdf_quality.py --mode fast
```

结果摘要：

```text
parse_success: True
parse_time_ms: 6213
total_pages: 6
body_block_count: 24
heading_count: 6
table_block_count: 5
image_description_block_count: 0
reference_block_count: 1
chunk_count: 16
chunks_with_page: 16
chunks_with_page_ratio: 100.00%
reference_chunks: 1
image_description_chunks: 0
table_chunks: 6
DB chunks: 16
Vector chunks: 16
metadata_consistent: True
DB count == Vector count: True
```

生成报告：

```text
C:\Users\25222\Desktop\Agent交流\PDF_to_Markdown质量评估_Intelligent_Fault_Diagnosis_DAS.md
```

### RAG 召回指标

命令：

```powershell
$env:USE_MULTIMODAL='false'; python scripts/eval_recall.py
```

结果摘要：

```text
mean_recall@3: 0.20
mean_recall@5: 0.40
mean_recall@10: 0.90
mean_precision@5: 0.40
mean_mrr: 0.52
mean_citation_recall: 0.30
no_answer_accuracy: 1.00
```

逐题结果：

| case_id | recall@3 | recall@5 | recall@10 | precision@5 | mrr | citation_recall |
|---|---:|---:|---:|---:|---:|---:|
| q1_problem | 0.20 | 0.20 | 0.80 | 0.20 | 1.00 | 0.40 |
| q2_method | 0.20 | 0.20 | 0.80 | 0.20 | 0.33 | 0.40 |
| q3_das_to_image | 0.60 | 1.00 | 1.00 | 1.00 | 1.00 | 0.40 |
| q4_experiment | 0.00 | 0.20 | 0.80 | 0.20 | 0.20 | 0.00 |
| q5_contribution | 0.20 | 0.60 | 1.00 | 0.60 | 0.33 | 0.40 |
| q6_limitation | 0.00 | 0.20 | 1.00 | 0.20 | 0.25 | 0.20 |

注意：

- 当前 relevant chunks 仍是关键词匹配 + 半自动标注，不是严格人工 golden set。
- q7 无答案问题 `no_answer_accuracy=1.00`，但召回报告显示 `spurious: 6`，说明无答案场景虽然能拒答，但仍可能检索或引用无关 evidence，需要单独优化。

生成文件：

```text
C:\Users\25222\Desktop\Agent交流\真实PDF_chunks_Intelligent_Fault_Diagnosis_DAS.md
C:\Users\25222\Desktop\Agent交流\真实PDF_召回率评估片段.md
```

### RAG QA / Citation / Trace 指标

命令：

```powershell
$env:USE_MULTIMODAL='false'; python scripts/eval_real_pdf.py
```

结果摘要：

```text
parse_success: True
parse_time_ms: 7436
chunk_count: 16
index_status: indexed
total_questions: 7
successful_questions: 7
avg_latency_ms: 20342
avg_retrieved_chunks: 5.0
avg_citation_count: 2.6
citation_coverage: 71.43%
valid_citation_rate: 100.00%
no_answer_behavior: correct
agent_run_created: True
agent_run_count: 7
total_steps: 14
total_traces: 7
```

逐题 QA 指标：

| 问题 | retrieved_chunks | citations | valid_citations | latency_ms | 结果 |
|---|---:|---:|---:|---:|---|
| 研究主要问题 | 5 | 2 | 2 | 16644 | 有证据回答 |
| 提出的方法 | 5 | 3 | 3 | 14974 | 有证据回答 |
| DAS 转灰度图像 | 5 | 3 | 3 | 33274 | 有证据回答 |
| 实验或诊断效果 | 5 | 5 | 5 | 31931 | 有证据回答 |
| 主要贡献 | 5 | 5 | 5 | 17532 | 有证据回答 |
| 局限或未来工作 | 5 | 0 | 0 | 15688 | 拒答 |
| 作者求职计划 | 5 | 0 | 0 | 12349 | 拒答 |

生成报告：

```text
C:\Users\25222\Desktop\Agent交流\真实PDF_RAG评估_Intelligent_Fault_Diagnosis_DAS.md
```

### 当前判断

已验证：

- 真实 PDF 可以进入新 KnowledgeSource Evidence RAG 链路。
- PDF-to-Markdown 已保留页码，metadata 和 vector payload 数量一致。
- QA 可以生成 citation，且本次 valid citation rate 为 100%。
- Trace 链路可观察，7 个 QA run 产生 14 个 step 和 7 条 retrieval trace。

需要继续优化：

- 召回质量：`mean_recall@5=0.40`、`mean_citation_recall=0.30`，说明 top5 和最终 citation 对 relevant chunks 覆盖不足。
- 指标严谨性：召回的 relevant chunks 仍需人工 golden set 复核。
- 无答案场景：需要限制无答案回答中的无关 citation 或 spurious evidence。
- 脚本命名：`eval_real_pdf.py` 中的 `parse_time_ms` 实际包含 parse + chunk + embedding + index，更准确应命名为 `ingestion_time_ms`。

## 2026-06-07 系统级测试与优化判断

### 背景

用户希望对整个系统做一次指标测试，判断哪些环节做得好，哪些环节做得不好，作为后续优化依据。

### 执行内容

新生成系统级评估文档：

```text
docs/系统测试与RAG指标评估_2026-06-07.md
```

本轮覆盖：

- 后端自动化测试。
- PDF-to-Markdown fast 质量评估。
- KnowledgeSource ingestion。
- Vector indexing。
- Evidence RAG QA。
- Citation 有效性。
- Retrieval recall 诊断。
- Agent trace 可观测性。
- No-answer 行为。

### 验证命令

```powershell
python -m pytest tests/ -q
```

结果：

```text
153 passed, 5 skipped, 2 warnings in 22.16s
```

```powershell
python scripts/eval_pdf_quality.py --mode fast
```

结果摘要：

```text
parse_success: True
parse_time_ms: 5910
total_pages: 6
chunk_count: 16
chunks_with_page_ratio: 100.00%
metadata_consistent: True
DB count == Vector count: True
```

复用最近一次真实 PDF RAG / recall 评估报告：

```text
C:\Users\25222\Desktop\Agent交流\真实PDF_RAG评估_Intelligent_Fault_Diagnosis_DAS.md
C:\Users\25222\Desktop\Agent交流\真实PDF_召回率评估片段.md
```

### 总体判断

| 模块 | 当前表现 | 判断 | 优先级 |
|---|---|---|---|
| 自动化测试 | 153 passed, 5 skipped | 好 | 低 |
| PDF-to-Markdown | 页码和 metadata 完整 | 好 | 中 |
| Ingestion / Indexing | 真实 PDF 成功入库并索引 | 好 | 中 |
| Evidence QA | 回答质量和 citation 有效性较好 | 中上 | 高 |
| Retrieval Recall | top5 和 citation recall 偏低 | 一般 | 最高 |
| Citation Validity | 有效 citation 100% | 好 | 高 |
| Trace | AgentRun/Step/Trace 完整 | 好 | 中 |
| Wiki-like | 测试覆盖，但缺真实场景评估 | 中 | 中 |
| Report Workflow | 测试覆盖，但缺真实报告评估 | 中 | 中高 |

### 下一步优化顺序

1. 人工标注真实 PDF golden set，重算 recall@K / precision@K / MRR / citation_recall。
2. 加 rerank，对 top10 检索结果重排，目标提升 `recall@5` 和 `citation_recall`。
3. 加 section-aware retrieval routing，针对论文方法、实验、贡献、局限问题做章节优先级。
4. 做 no-answer evidence sufficiency gate，减少 spurious evidence。
5. 给 report workflow 增加真实 PDF 报告评估。
6. 用会议纪要和项目资料补 Wiki-like 真实场景评估。
7. 拆分 latency 指标，区分 retrieval、generation、total。

## 2026-06-07 全流程业务链路补测

### 背景

用户指出上一轮系统测试没有覆盖完整业务链路，尤其缺少：

- Wiki-like 抽取。
- Report workflow。
- 汇报文档生成与落库。

因此新增专门脚本跑完整链路：

```text
backend/scripts/eval_full_flow.py
```

链路：

```text
真实 PDF
-> KnowledgeSource ingestion
-> Vector indexing
-> QA
-> Wiki extraction
-> ReportWorkflowService
-> ReportDocument 保存
-> AgentRun / AgentStep / RetrievalTrace 检查
```

### 首次运行发现的问题

首次运行命令：

```powershell
$env:USE_MULTIMODAL='false'; python scripts/eval_full_flow.py
```

结果：脚本中断。

脚本自身问题：

- 使用了不存在的 `WikiPageRepository.list_by_workspace()`。
- 使用了不存在的 `WikiItemRepository.list_by_page()`。
- 使用了不存在的 `AgentRunRepository.list_by_workspace()`。

修复：

- 改为 `get_by_workspace()` 和 `get_by_page()`。

### 业务 bug：汇报文档未落库

第二次运行发现：

```text
Report: success=True
document_saved=False
```

日志：

```text
报告保存失败: Class 'builtins.dict' is not mapped
```

根因：

- `ReportWorkflowService` 调用 `ReportDocumentRepository.create()` 时传入 dict。
- 但 `ReportDocumentRepository.create()` 只接受 `ReportDocument` ORM 实例。

按 TDD 修复：

新增测试断言：

```text
tests/test_report_workflow.py::test_report_workflow_generate
```

先验证失败：

```text
assert saved_document is not None
失败，原因：Class 'builtins.dict' is not mapped
```

修复 1：

- `ReportDocumentRepository.create()` 支持 dict，内部构造 `ReportDocument(**document)`。

随后出现第二个根因：

```text
'sections_json' is an invalid keyword argument for ReportDocument
```

修复 2：

- 调整 `ReportWorkflowService` 保存报告文档时的字段。
- 不再传 `sections_json / citation_map_json / source_type / status`。
- 使用模型真实字段：
  - `id`
  - `workspace_id`
  - `title`
  - `content`
  - `model_name`
  - `paper_count`

验证：

```powershell
python -m pytest tests/test_report_workflow.py::test_report_workflow_generate -q
python -m pytest tests/test_report_workflow.py -q
python -m pytest tests/ -q
```

结果：

```text
1 passed
3 passed
153 passed, 5 skipped, 2 warnings
```

### 完整链路最终结果

最终运行：

```powershell
$env:USE_MULTIMODAL='false'; python scripts/eval_full_flow.py
```

结果摘要：

```text
Ingestion: True chunks=16 vectors=16
QA: 4 questions
Wiki: success=True items=8
Report: success=True critic_pass=False document_saved=True
Trace: runs=5 steps=12 traces=5
```

生成报告：

```text
docs/全流程系统测试报告_2026-06-07.md
```

### 关键指标

Ingestion：

```text
success: True
ingestion_time_ms: 8217
chunk_count: 16
vector_count: 16
chunks_with_page_ratio: 100.00%
metadata_complete: True
```

QA：

```text
4 questions
retrieved_chunks: 5 each
invalid_citation_count: 0
latency_ms: 15548 - 25752
```

Wiki-like：

```text
success: True
latency_ms: 41477
page_count: 1
item_count: 8
items_with_evidence_ratio: 100.00%
```

Report workflow：

```text
success: True
latency_ms: 138732
document_saved: True
content_length: 4703
section_count: 9
evidence_count: 15
wiki_items_used: 0
citation_count: 1
critic_pass: False
critic_issues: ["缺少引用的章节: ['**6. 局限性与未来工作**']"]
```

Trace：

```text
agent_run_count: 5
total_steps: 12
total_retrieval_traces: 5
report_step_count: 4
report_trace_count: 1
node_names: critic, generate_answer, planner, retrieve_evidence, retriever, writer
```

### 当前判断

做得好的：

- 真实 PDF 可以完成 ingestion、indexing、QA、Wiki 抽取、报告生成。
- 报告文档现在可以真实落库。
- Trace 完整记录了 QA 和 report workflow。
- Wiki 抽取能生成有 evidence 回溯的条目。

做得不好的：

- Report Critic 未通过，说明最终汇报文档还不能直接作为“合格成品”展示。
- `wiki_items_used=0`，说明 Wiki 虽然抽取成功，但报告生成没有真正用上 Wiki。
- `citation_count=1` 偏低，需要检查报告 citation extraction / citation map。
- Report workflow latency 约 139 秒，偏慢。

下一步优先级：

1. 修 Report Workflow 的 citation coverage，让 Critic 通过。
2. 修 Wiki-assisted report retrieval，让 `wiki_items_used > 0`。
3. 检查 citation map 构建逻辑，解释为什么报告正文多处 citation 但 `citation_count=1`。
4. 拆分 report workflow 节点 latency。

## 2026-06-07 ReportComposerService 实现

### 背景

用户明确调整优先级：暂时不追求检索质量优化，先把项目做成一个可用的“材料 + 用户工作描述”汇报生成系统。

目标：

```text
材料内容作为汇报文档的一部分。
用户输入简单工作描述，系统将其专业化改写后作为另一部分。
两部分可以同时存在，也可以只有其中一种。
材料不只限于文献，也可以是会议纪要、项目资料、企业文档等。
```

必须支持三种场景：

- 只有材料：生成材料阅读 / 调研汇报。
- 只有工作描述：生成工作周报，不依赖 RAG evidence。
- 材料 + 工作描述：融合生成完整汇报。

### Mimo 执行内容

新增文件：

- `backend/app/services/report_composer_service.py`
- `backend/app/schemas/report_composer_schema.py`
- `backend/app/api/routes/report_composer_routes.py`
- `backend/tests/test_report_composer.py`

修改文件：

- `backend/app/main.py`

新增 API：

```text
POST /api/workspaces/{workspace_id}/report-composer/compose
```

请求字段：

```json
{
  "title": "汇报标题",
  "report_type": "auto/material/work_notes/fusion",
  "source_ids": ["source-1"],
  "work_notes": "这周做了什么...",
  "requirements": "汇报要求"
}
```

### Codex 审查与修正

已确认：

- 三种模式均已实现。
- `work_notes` 模式不会因为没有 evidence 失败。
- `material/fusion` 模式会调用 RAG evidence。
- 生成结果会保存 `ReportDocument`。
- API route 已注册到 FastAPI app。

发现并修正的问题：

- `report_composer_service.py` 初版模块级导入 `llm_client`，会破坏此前为测试收集和应用启动做的延迟导入优化。
- Codex 已改为 `_get_llm_client()` 延迟导入。
- 测试中的 mock 路径同步从 `report_composer_service.llm_client` 改为 `report_composer_service._get_llm_client`。

### 验证结果

命令：

```powershell
python -m pytest tests/test_report_composer.py -q
```

结果：

```text
6 passed, 1 warning in 0.89s
```

命令：

```powershell
python -m pytest tests/ -q
```

结果：

```text
159 passed, 5 skipped, 2 warnings in 12.70s
```

说明：

- Mimo 汇报中的 `3 errors` 在 Codex 本地未复现。
- 当前以本地验证结果为准：全量测试通过。

### 当前边界

当前 ReportComposer 已经满足“先串起业务全流程”的目标，但还不是最终高质量版本。

已满足：

- `material` 模式可生成材料汇报。
- `work_notes` 模式可生成工作周报。
- `fusion` 模式可融合材料和工作描述。
- `auto` 模式可按输入自动判断。
- 用户工作描述不强制 citation。
- 无材料时不因缺 evidence 失败。

待后续验证：

- 真实 PDF + 真实 work_notes 的 fusion 端到端效果。
- API E2E 测试是否覆盖 report composer route。
- 前端是否接入新 composer 入口。
- 生成文档的内容结构是否足够稳定。

## 2026-06-08 ReportComposer 真实三模式验证

### 背景

ReportComposerService 已通过单元测试后，需要用真实 PDF 和真实工作描述样例验证业务主链路：

```text
材料 only
工作描述 only
材料 + 工作描述 fusion
```

### 新增评估脚本

新增：

```text
backend/scripts/eval_report_composer_flow.py
```

该脚本会：

- 使用真实论文 PDF 入库。
- 使用内置工作描述样例。
- 分别运行 `material_only / work_notes_only / fusion` 三种模式。
- 检查 `document_saved` 和 `document_read_back`。
- 输出 citation、evidence、work_summary、critic、content length 等指标。

生成报告：

```text
docs/ReportComposer真实流程评估_2026-06-08.md
```

### 运行命令

```powershell
$env:USE_MULTIMODAL='false'; python scripts/eval_report_composer_flow.py
```

### 真实流程结果

```text
Ingestion: indexed chunks=16 latency_ms=6853
material_only: success=True saved=True read_back=True critic=True citations=8 latency_ms=53758
work_notes_only: success=True saved=True read_back=True critic=True citations=0 latency_ms=56927
fusion: success=True saved=True read_back=True critic=True citations=11 latency_ms=75858
```

三种模式指标：

| case | success | document_saved | document_read_back | critic_pass | content_length | citation_map_count | evidence_count | work_summary_length |
|---|---|---|---|---|---:|---:|---:|---:|
| material_only | True | True | True | True | 2671 | 8 | 15 | 0 |
| work_notes_only | True | True | True | True | 1056 | 0 | 0 | 589 |
| fusion | True | True | True | True | 2472 | 11 | 15 | 526 |

### 内容质量观察

已确认：

- `material_only` 能基于论文内容生成阅读汇报，并带 citation。
- `work_notes_only` 能把口语化工作描述改写成专业周报。
- `fusion` 能把论文阅读内容和本周工程进展融合到同一份汇报里。
- 三种模式都能保存文档，并能通过 `document_id` 读回。
- 三种模式 `critic_pass=True`。

注意：

- `work_notes_only` 的评估脚本中 `section_count=0`，原因是模型使用了加粗标题而不是 Markdown `#` 标题；这不是生成失败，而是评估脚本的章节识别规则偏窄。
- 三种模式 latency 都较高，主要来自 LLM 生成耗时。

### 验证测试

命令：

```powershell
python -m pytest tests/test_report_composer.py -q
python -m pytest tests/ -q
```

结果：

```text
6 passed
159 passed, 5 skipped, 2 warnings
```

### 当前判断

ReportComposer 已经满足当前 MVP 主目标：

```text
材料内容 + 用户工作描述 -> 专业汇报文档
```

下一步不应继续优化检索质量，而应优先：

1. 增加 report composer API 的 E2E 测试。
2. 让前端接入 `POST /api/workspaces/{workspace_id}/report-composer/compose`。
3. 给用户提供一个简单表单：标题、材料选择、工作描述、要求。
4. 增加导出或查看生成文档的入口。

---

## 2026-06-08 真实周报 DOCX 导出

### 目标

基于当前已打通的 `ReportComposer` 主链路，使用真实论文 PDF 和简化工作描述，生成一份可直接打开的 Word 周报，输出到桌面上的周报目录。

### 输入

- 模板样例：`C:\Users\25222\Desktop\周报\2026\3.23周报传感.docx`
- 真实材料：`C:\Users\25222\Desktop\ICAIT论文\最终\Intelligent Fault Diagnosis for Belt Conveyors Using DAS Data and Grayscale Images.pdf`
- 工作描述：本周主要完成了知行工作台的汇报生成主链路打通，包括真实 PDF 入库、问答、融合周报生成、PDF 快速模式多模态修复和真实文档导出。

### 产物

生成文件：

```text
C:\Users\25222\Desktop\周报\2026\6.8周报传感_知行工作台.docx
```

生成脚本：

```text
backend/scripts/generate_weekly_report_docx.py
```

### 运行结果

```text
Report document id: 0bfe988c-e576-4382-bb4e-0d92df394435
Report type: fusion
DOCX size: 119031 bytes
paragraphs: 46
tables: 0
```

### 结构校验

- 标题已生成：`周会报告（6月8日）`
- 模板样式被保留为单页周报结构
- 已包含材料调研、工程推进和下周计划内容
- 已包含真实论文引用标记 `E1/E2/...`
- 文档可被 `python-docx` 正常重新读取

### 说明

- 这次是实际生成了桌面上的 Word 文档，不只是生成文本。
- 当前环境没有可直接调用的 `soffice`/LibreOffice 运行链路，Word COM 自动化也受当前会话限制，因此本轮没有完成页面级 PNG 渲染。
- 结构层面已经完成校验，后续若需要更严格的可视化 QA，再补一轮桌面环境可用时的页面渲染检查。

---

## 2026-06-08 模型配置切换：DeepSeek + MiniMax

### 背景

原系统默认文本模型和多模态模型都走 Mimo。由于 Mimo token plan 已过期，本轮将默认文本 LLM 切换为 DeepSeek，将视觉/多模态模型切换为 MiniMax。

### 新配置策略

```text
文本/普通 LLM：
provider = deepseek
model = deepseek-v4-flash

视觉/多模态：
provider = minimax
model = MiniMax-M3

Embedding：
暂时保持原有 embedding 配置不变
```

### 修改文件

```text
backend/app/core/config.py
backend/app/core/llm.py
backend/app/main.py
backend/preflight_check.py
backend/.env
backend/.env.example
backend/tests/test_model_provider_config.py
```

同时将若干服务中的模型元数据记录从 `settings.MIMO_MODEL` 改为 `settings.get_llm_config()["model"]`，避免实际调用 DeepSeek 但数据库记录仍显示 Mimo。

### 验证

新增测试：

```text
tests/test_model_provider_config.py
```

定向测试：

```powershell
python -m pytest tests/test_model_provider_config.py tests/test_report_composer.py -q
```

结果：

```text
10 passed
```

### 2026-06-08 DashScope embedding 修复

用户补充了 DashScope API Key 后，第一次 live 调用仍失败：

```text
POST https://dashscope.aliyuncs.com/compatible-mode/v1/embeddings
404 model_not_supported
Unsupported model `qwen3-vl-embedding` for OpenAI compatibility mode.
```

根因：

```text
qwen3-vl-embedding 不支持 OpenAI-compatible /embeddings 接口。
该模型需要调用 DashScope 原生 multimodal-embedding endpoint。
```

修复：

```text
EmbeddingClient 在 model == qwen3-vl-embedding 时走原生接口：
https://dashscope.aliyuncs.com/api/v1/services/embeddings/multimodal-embedding/multimodal-embedding
```

请求参数：

```json
{
  "model": "qwen3-vl-embedding",
  "input": {
    "contents": [
      {"text": "测试文本"}
    ]
  },
  "parameters": {
    "enable_fusion": true
  }
}
```

Live 验证：

```text
HTTP 200 OK
EMBEDDING_OK
dimension = 2560
```

定向测试：

```powershell
python -m pytest tests/test_model_provider_config.py tests/test_report_composer.py tests/test_knowledge_ingestion.py -q
```

结果：

```text
21 passed
```

全量测试：

```powershell
python -m pytest tests/ -q
```

结果：

```text
163 passed, 5 skipped, 2 warnings
```

### 注意

- 本轮只验证了配置加载、client 路由和自动化测试，没有主动发起真实 DeepSeek/MiniMax live 调用，避免额外消耗额度。
- DeepSeek 和 MiniMax 均按 OpenAI-compatible client 接入。
- `.env` 中已写入本地 API key，后续不要将 `.env` 提交到公开仓库。

### 2026-06-08 Live 验证补充

用户要求实际验证模型可用性，并将 embedding 切换为 DashScope：

```text
EMBEDDING_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
EMBEDDING_MODEL=qwen3-vl-embedding
```

本轮修改：

```text
backend/app/core/config.py
backend/app/core/llm.py
backend/.env
backend/.env.example
backend/tests/test_model_provider_config.py
```

Live 调用结果：

| 项 | 结果 | 说明 |
|---|---|---|
| DeepSeek 文本 | 可用 | `deepseek-v4-flash` 返回 `OK` |
| MiniMax 文本 | 可用 | `MiniMax-M3` 请求成功 |
| MiniMax 多模态 | 可用 | 图片描述请求成功 |
| DashScope embedding | 不可用 | 返回 `401 invalid_api_key` |

结论：

```text
DeepSeek + MiniMax 主模型链路可用。
Embedding 已切到 DashScope qwen3-vl-embedding，但当前 EMBEDDING_API_KEY 仍是旧中转站 key，DashScope 返回 401。
需要补充阿里云百炼/DashScope API Key 后，embedding 才能完成 live 验证。
```

定向测试：

```powershell
python -m pytest tests/test_model_provider_config.py tests/test_report_composer.py -q
```

结果：

```text
10 passed
```
