# 知行工作台 Vibe Coding 工程约束（精简更新版）

> 每次开发前必须读取本文件和《知行工作台_项目设计说明.md》。  
> 目标：避免代码失控、功能没做完就 push、PDF 索引爆内存、文件膨胀。

---

## 1. 每次开发固定流程

```text
1. AI 先读取两个 md 文档。
2. AI 只输出实现计划，不写代码。
3. 用户确认计划。
4. AI 只实现当前小功能。
5. AI 自检：文件膨胀、职责混乱、测试方式、是否越界。
6. 用户验收。
7. 只有用户明确批准，或用户明确进入下一阶段，才允许 push 到 GitHub。
```

禁止跳过计划阶段直接编码。

---

## 2. Git / GitHub 规则

### 2.1 严禁自动 push

AI 不得在以下情况执行 `git push`：

```text
1. 功能还未完成；
2. 用户没有验收；
3. 用户只是让你继续修 bug；
4. 用户只是让你实现当前功能；
5. 代码只是中间状态；
6. 测试还没跑通；
7. PDF 索引等高风险功能还没稳定。
```

### 2.2 什么时候可以 push

只允许在两种情况下 push：

```text
A. 用户明确说：可以 push / 提交到 GitHub / 本阶段通过。
B. 用户没有明确说“push”，但已经明确要求进入下一阶段开发，视为上一阶段验收通过，可以先询问一句“是否先 push 当前阶段？”；得到确认后再 push。
```

### 2.3 commit 与 push 区别

```text
本地 commit：功能完成、测试通过、用户验收后可以做。
远程 push：必须有用户明确批准，不能自动做。
```

推荐提交格式：

```text
feat: add workspace crud api
feat: add paper search provider
fix: make pdf indexing memory-safe
refactor: batch paper chunk embedding
```

---

## 3. 单次任务边界

每次只做一个小功能。禁止同时做多个模块。

正确示例：

```text
只重构 PDF 索引为批处理
只实现 AgentRun 数据模型
只实现 ConversationTurn 保存
只实现 Paper QA 接口
```

错误示例：

```text
顺手做前端
顺手做任务拆解
顺手改数据库结构
顺手重写 tool registry
```

---

## 4. AI 编码前必须回答

每次编码前必须先回答：

```text
1. 本功能属于哪个阶段？
2. 本次只做什么？
3. 本次明确不做什么？
4. 要新增/修改哪些文件？
5. 每个文件职责是什么？
6. 数据流/调用链是什么？
7. 是否涉及数据库变更？
8. 如何验收？
9. 是否允许 push？默认不允许。
```

未回答清楚，不允许编码。

---

## 5. 分层规则

后端分层：

```text
api/routes      只处理 HTTP 请求/响应
services        业务编排
repositories    数据库读写
tools           外部工具、文件解析、检索
agents          LLM / ReAct / workflow 编排
schemas         Pydantic 输入输出
models          ORM 表
prompts         Prompt 模板
```

禁止：

```text
API 层直接调用 LLM
API 层写复杂业务逻辑
Agent 直接操作数据库
Tool 做业务决策
Prompt 散落在 service 里
```

---

## 6. 文件大小规则

```text
单个 Python 文件建议 < 300 行
单个 React 组件建议 < 250 行
单个函数建议 < 50 行
```

当前需要警惕的大文件方向：

```text
paper_service.py
paper_note_service.py
paper_routes.py
pdf_chunker.py
paper_metadata_pipeline.py
first_page_metadata_extractor.py
first_page_section_parser.py
validation_tool.py
arxiv_search_tool.py
openalex_search_tool.py
```

后续改这些文件时，优先小步重构，不要继续堆。

---

## 7. PDF 读取 / 切块 / Embedding 内存安全规则

这是硬性规则。违反会导致电脑内存打满甚至死机。

### 7.1 禁止行为

```text
禁止一次性读取整篇 PDF 全文
禁止一次性生成完整 markdown 再切块
禁止一次性把所有 chunks 放进列表后再 embedding
禁止一次性 embedding 全部 chunks
禁止并发处理多个 PDF
禁止对超大 PDF 无阈值处理
```

### 7.2 必须行为

```text
处理前先 estimate：文件大小、页数、预计 chunk 数
超过阈值必须中止或要求用户确认
按页或小批次提取文本
按批次生成 chunks
按批次写数据库
按批次 embedding 入 ChromaDB
每批处理后释放内存
索引过程必须记录进度
失败必须返回清晰错误，不得卡死
```

### 7.3 默认阈值

```text
MAX_PDF_SIZE_MB = 30
MAX_PAGES_PER_INDEX = 80
MAX_CHUNKS_PER_PAPER = 300
CHUNK_BATCH_SIZE = 20
EMBEDDING_BATCH_SIZE = 8
MAX_CHARS_PER_CHUNK = 3000
PDF_INDEX_CONCURRENCY = 1
```

### 7.4 推荐调用链

```text
PaperIndexService
→ PDFIndexEstimator
→ StreamingPDFTextExtractor
→ BatchChunker
→ PaperChunkRepository.create_batch
→ ChunkEmbedder.add_batch
→ gc.collect / 清理临时变量
```

### 7.5 验收标准

```text
小 PDF 可正常 index / retrieve / summarize
大 PDF 超阈值时不死机，返回明确错误
索引过程中日志显示页数、chunk 数、batch 数
内存不随页数持续线性增长
```

---

## 8. 前端规则

前端最后做。当前后端核心闭环未稳定前，不要提前做复杂前端。

前端分层：

```text
pages       页面组合
components  UI 展示
hooks       状态和交互
api         请求封装
types       类型定义
utils       工具函数
```

禁止在页面中堆：请求逻辑 + 状态逻辑 + 数据转换 + 大量 UI。

---

## 9. 当前开发顺序

按这个顺序推进，前端最后：

```text
0. 修复 PDF 索引内存问题
1. AgentRun / ToolCall 持久化
2. ConversationTurn
3. 单篇文献问答 Paper QA
4. WorkflowSession 短期记忆
5. ProjectAlignment 项目状态对齐
6. TaskPlan 任务拆解
7. CodeContext 代码目录分析
8. CodePlan + Claude Code / Cursor Prompt
9. Word 模板解析
10. 汇报文档生成
11. MemoryEvent / UserMemory
12. 简单评测集
13. 前端页面
14. README / Docker / 启动文档完善
```

不得跳过第 0 步继续堆功能。

---

## 10. 自检清单

每次实现后，AI 必须自检：

```text
1. 是否只做了当前功能？
2. 是否修改了无关文件？
3. 是否出现大文件继续膨胀？
4. 是否有函数职责过重？
5. 是否有 API 层业务逻辑？
6. 是否缺少 schema / model / repo / service 分层？
7. 是否有错误处理？
8. 是否有最小测试方式？
9. 是否更新 vibe_coding_log.md？
10. 是否未经允许 push？答案必须是没有。
```

---

## 11. 标准提示词

每次开发直接复制：

```text
请先阅读：
1. docs/知行工作台_项目设计说明.md
2. docs/知行工作台_vibe_coding_工程约束.md

现在要实现：【功能名】。

先不要写代码。请先输出：
1. 所属阶段
2. 本次实现范围
3. 明确不做什么
4. 新增/修改文件
5. 每个文件职责
6. 数据流/调用链
7. 验收标准
8. 是否允许 push：默认不允许

注意：只实现当前功能。不要扩展无关功能。不要自动 push 到 GitHub。
```
