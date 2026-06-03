# 知行工作台 Vibe Coding 工程约束文档

> 本文档用于约束 AI 在实现“知行工作台”项目时的开发方式。每次实现新功能前，必须先阅读本文件和《知行工作台_项目设计说明.md》。本文件的目标是避免代码失控、文件膨胀、职责混乱和不可维护的“屎山代码”。

---

## 0. 使用方式

每次让 AI 实现功能前，请先给 AI 明确指令：

```text
你现在要实现【功能名称】。
请先阅读：
1. 《知行工作台_项目设计说明.md》
2. 《知行工作台_vibe_coding_工程约束.md》

阅读后先不要写代码，先输出：
1. 本次功能边界
2. 涉及文件列表
3. 每个文件的职责
4. 不应该修改的文件
5. 数据流 / 调用链
6. 验收标准
7. 可能需要拆分的模块

我确认后，你再开始写代码。
```

严禁一上来直接生成完整功能代码。

---

## 1. 总体开发原则

### 1.1 每次只做一个小闭环

不要一次性实现多个大功能。例如不要同时实现：

```text
文献搜索 + RAG + Agent 编排 + 代码规划 + 汇报文档生成 + 前端页面
```

正确方式是按小闭环推进：

```text
Workspace CRUD
→ Paper Metadata Schema
→ arXiv Search Adapter
→ Paper Card 展示
→ AgentRun 日志
→ Paper QA
→ Task Planning
→ Code Planning
→ Report Generation
```

每次实现的功能必须能被独立验收。

---

### 1.2 先设计，再编码

每次写代码前，AI 必须先输出实现计划。计划必须包括：

```text
1. 新增哪些文件
2. 修改哪些文件
3. 每个文件负责什么
4. 哪些已有模块会被调用
5. 是否涉及数据库变更
6. 是否涉及 API 变更
7. 是否涉及前端状态变更
8. 验收标准是什么
```

未经确认，不允许直接写代码。

---

### 1.3 文件职责单一

硬性约束：

```text
单个 Python 文件建议 < 300 行
单个 React 组件建议 < 250 行
单个函数建议 < 50 行
单个文件只负责一个清晰职责
```

如果某个文件预计会超过限制，AI 必须主动拆分。

---

### 1.4 不允许为了省事破坏架构

禁止把所有逻辑写进：

```text
main.py
app.py
agent_service.py
paper_service.py
WorkspacePage.tsx
```

禁止在 API 路由层写复杂业务逻辑。
禁止在 React 页面里写大量请求逻辑、状态逻辑和业务判断。
禁止将 prompt、数据库访问、工具调用和 Agent 编排混在同一个文件。

---

## 2. 推荐目录结构

### 2.1 后端 FastAPI 结构

```text
backend/
  app/
    main.py

    api/
      routes/
        workspace_routes.py
        paper_routes.py
        agent_routes.py
        code_routes.py
        report_routes.py

    core/
      config.py
      logging.py
      exceptions.py

    db/
      session.py
      base.py

    models/
      workspace.py
      paper.py
      conversation.py
      task_plan.py
      code_context.py
      report.py
      agent_run.py

    schemas/
      workspace_schema.py
      paper_schema.py
      agent_schema.py
      code_schema.py
      report_schema.py

    repositories/
      workspace_repo.py
      paper_repo.py
      agent_run_repo.py
      report_repo.py

    services/
      workspace_service.py
      paper_service.py
      task_service.py
      code_service.py
      report_service.py

    agents/
      workflow_router.py
      literature_agent.py
      paper_qa_agent.py
      task_planning_agent.py
      code_planning_agent.py
      report_agent.py

    tools/
      paper_search/
        base.py
        arxiv_adapter.py
        semantic_scholar_adapter.py
        crossref_adapter.py
        local_library_adapter.py

      document/
        pdf_parser.py
        docx_parser.py

      code/
        repo_scanner.py
        file_summarizer.py

    prompts/
      literature_prompts.py
      task_prompts.py
      code_prompts.py
      report_prompts.py
```

### 2.2 后端分层规则

```text
api/routes      只负责 HTTP 入参、出参和状态码
services        负责业务编排
repositories    负责数据库读写
tools           负责外部工具、文件解析、检索接口
agents          负责 LLM / LangGraph 工作流
schemas         负责 Pydantic 输入输出结构
models          负责 ORM 数据表
prompts         负责 prompt 模板
```

任何模块不得越权：

- API 层不得直接调用 LLM。
- API 层不得直接写复杂业务逻辑。
- Agent 层不得直接操作数据库，应通过 service/repository 间接完成。
- Tool 层不得做业务决策，只返回工具结果。
- Prompt 不得散落在业务代码里。

---

### 2.3 前端 React 结构

```text
frontend/
  src/
    pages/
      WorkspacePage.tsx
      LiteraturePage.tsx
      PaperDetailPage.tsx
      TaskCodePage.tsx
      ReportPage.tsx

    components/
      workspace/
      literature/
      paper/
      task/
      code/
      report/
      common/

    hooks/
      useWorkspace.ts
      usePapers.ts
      useAgentRun.ts
      useReports.ts

    api/
      client.ts
      workspaceApi.ts
      paperApi.ts
      agentApi.ts
      reportApi.ts

    types/
      workspace.ts
      paper.ts
      agent.ts
      report.ts

    utils/
      formatDate.ts
      validators.ts
```

### 2.4 前端分层规则

```text
pages       负责页面布局和路由级组合
components  负责 UI 展示
hooks       负责状态、请求、交互逻辑
api         负责请求封装
types       负责类型定义
utils       负责纯工具函数
```

禁止在一个页面组件中同时写：

```text
接口请求 + 状态管理 + 数据转换 + 大量 UI + 业务判断
```

---

## 3. 功能开发顺序

### Phase 1：项目骨架

目标：先把系统地基搭好。

```text
1. FastAPI 项目结构
2. React 项目结构
3. 数据库连接
4. 基础配置
5. Workspace CRUD
```

验收标准：

```text
可以创建工作区
可以查看工作区
可以更新项目目标和当前进展
```

---

### Phase 2：文献模块

目标：完成文献数据的基本接入和展示。

```text
1. Paper 数据模型
2. PDF 上传接口
3. arXiv Search Adapter
4. PaperMetadata 统一 schema
5. 文献卡片前端展示
```

验收标准：

```text
输入关键词可返回文献卡片
上传 PDF 可保存文献信息
文献元数据字段统一
```

---

### Phase 3：Agent 工作流

目标：让系统从普通工具变成可追踪的 Agent 工作流。

```text
1. Workflow Router
2. Literature Agent
3. Paper QA Agent
4. AgentRun / ToolCall 日志
```

验收标准：

```text
用户输入目标后，系统能判断是否需要文献调研
文献问答可以记录 AgentRun 和 ToolCall
```

---

### Phase 4：项目状态对齐与任务拆解

目标：体现 project-aware 能力。

```text
1. 当前项目状态 schema
2. 新文献与项目状态对齐
3. 扩展建议生成
4. TaskPlan 生成与保存
```

验收标准：

```text
系统能根据“已有项目状态 + 新文献”输出：
- 可借鉴内容
- 不适配内容
- 增量扩展方向
- 后续任务计划
```

---

### Phase 5：代码规划模块

目标：不自动改代码，只做文件级规划和 IDE Agent Prompt 生成。

```text
1. 代码目录上传 / 输入
2. repo_scanner
3. 关键文件摘要
4. 文件级修改建议
5. Claude Code / Cursor Prompt 生成
```

验收标准：

```text
系统能输出：
- 相关文件
- 修改建议
- 文件级任务拆解
- Claude Code / Cursor 可执行提示词
```

---

### Phase 6：汇报文档生成

目标：完成最终闭环出口。

```text
1. Word 模板上传
2. docx 结构解析
3. 素材聚合
4. 汇报文档草稿生成
5. docx 导出
```

验收标准：

```text
系统能根据工作区过程记录和 Word 模板生成汇报文档草稿
支持 docx 导出
```

---

## 4. 每次实现功能前的必答问题

AI 在实现任何功能前，必须先回答：

```text
1. 当前功能属于哪个 Phase？
2. 当前功能的输入是什么？
3. 当前功能的输出是什么？
4. 当前功能会修改哪些数据对象？
5. 当前功能需要哪些 API？
6. 当前功能需要哪些 service？
7. 当前功能需要哪些 tool 或 agent？
8. 当前功能是否需要前端页面？
9. 当前功能的验收标准是什么？
10. 哪些事情本次明确不做？
```

如果 AI 没有回答这些问题，不能进入编码。

---

## 5. 禁止行为

AI 在开发中严禁：

```text
1. 未经确认重写整个项目结构
2. 把多个功能塞进一个文件
3. 在 API router 中写复杂业务逻辑
4. 在 React 页面中直接写大量请求和状态逻辑
5. 为了省事跳过 schema / type 定义
6. 直接自动修改用户代码文件
7. 把 prompt 硬编码在 service 函数中
8. 引入大量无关依赖
9. 实现超出当前任务范围的功能
10. 删除已有模块或重命名核心目录而不说明原因
11. 编造不存在的数据源、接口或线上能力
12. 使用“以后再拆分”的理由制造大文件
```

---

## 6. 推荐实现提示词模板

### 6.1 规划阶段提示词

```text
你现在要基于项目设计文档实现【功能名称】。

请先不要写代码，只输出实现计划。
要求：
1. 说明该功能属于哪个 Phase。
2. 明确本次功能边界。
3. 列出需要新增/修改的文件。
4. 说明每个文件的职责。
5. 说明数据流和调用链。
6. 说明哪些文件不应该被修改。
7. 说明验收标准。
8. 如果任何文件可能超过 300 行，必须提前拆分。
9. 不要实现超出当前功能边界的内容。
```

### 6.2 编码阶段提示词

```text
按照刚才确认的实现计划开始写代码。

约束：
1. 只实现当前功能，不扩展其他功能。
2. 不重写已有架构。
3. 每个文件职责单一。
4. API 层只处理请求和响应，不写复杂业务逻辑。
5. 后端遵循 router → service → repository/tool/agent 的分层。
6. 前端遵循 page → component → hook → api client 的分层。
7. prompt 放在 prompts/ 目录，不要散落在业务代码里。
8. 如果发现需要新增模块，先说明原因再新增。
```

### 6.3 自检阶段提示词

```text
请检查本次实现是否存在以下问题：
1. 是否有单文件过大？
2. 是否有函数职责过重？
3. 是否有重复代码？
4. 是否有 API 层写业务逻辑？
5. 是否有 Agent 和 Tool 混在一起？
6. 是否有 prompt 硬编码？
7. 是否缺少 schema / type 定义？
8. 是否缺少错误处理？
9. 是否影响了无关模块？
10. 是否需要拆分文件？

请列出最应该重构的 3 个点，并给出拆分方案。
```

---

## 7. 容易膨胀的高风险文件

以下文件最容易变成大杂烩，必须重点控制。

### 7.1 agent_service.py

不要让一个 agent_service.py 负责所有 Agent。

应该拆分为：

```text
workflow_router.py
literature_agent.py
paper_qa_agent.py
task_planning_agent.py
code_planning_agent.py
report_agent.py
```

---

### 7.2 paper_service.py

不要让 paper_service.py 同时负责搜索、解析、存储、问答。

可以拆成：

```text
paper_service.py
paper_ingestion_service.py
paper_search_service.py
paper_note_service.py
```

---

### 7.3 report_service.py

不要让 report_service.py 同时负责模板解析、素材聚合、生成和导出。

可以拆成：

```text
template_parser.py
report_material_collector.py
report_generator.py
docx_exporter.py
```

---

### 7.4 React 页面组件

页面只做布局，复杂逻辑放到 hook 和子组件。

例如 TaskCodePage.tsx 不应直接包含：

```text
代码目录解析
任务拆解请求
Prompt 生成
文件树展示
状态管理
错误处理
```

应该拆分为：

```text
TaskCodePage.tsx
components/code/RepoTreeViewer.tsx
components/code/FileChangePlan.tsx
components/code/GeneratedPromptPanel.tsx
hooks/useCodePlanning.ts
api/codeApi.ts
```

---

## 8. Git 提交规则

必须完成一个功能模块时询问用户，经用户审批，或者用户无审批，但是用户进入到下一个模块设计时，再git，每个 commit 只对应一个小功能或一次明确重构。

推荐 commit 格式：

```text
feat: add workspace crud api
feat: add paper metadata schema
feat: add arxiv paper search adapter
feat: add agent run logging
feat: add code planning prompt generator
feat: add docx report exporter
refactor: split paper search adapters
refactor: extract report material collector
fix: handle empty paper search result
```

禁止一次 commit 包含多个无关功能。

---

## 9. 功能验收标准

每个功能完成后，至少满足：

```text
1. 功能可以跑通最小示例
2. 输入输出结构清晰
3. 错误情况有基本处理
4. 相关文件没有明显膨胀
5. 没有破坏已有功能
6. 有手动测试步骤
7. 必要时有简单单元测试
8. 有清晰 commit
```

如果一个功能无法独立验收，说明拆得太大。

---

## 10. 本项目的架构底线

本项目的核心是：

```text
project-aware + human-in-the-loop + workflow-driven Agent 工作台
```

不是：

```text
普通 RAG 问答系统
一键周报生成器
自动写代码平台
万能 AI 助手
```

因此实现时必须始终围绕：

```text
工作区状态
文献理解
项目状态对齐
任务拆解
代码规划
汇报文档沉淀
Agent 运行轨迹
```

任何与这个主线无关的功能，先不要做。

---

## 11. 最重要的一条规则

> 每次只让 AI 实现一个可以验收的小功能；每个功能完成后立刻自检、重构、提交。

把 AI 当成执行很快但容易失控的初级程序员。架构、边界、验收和取舍必须由你控制。

---

## 12. Vibe Coding 过程记录

为了方便复盘项目开发流程，必须维护一个独立的 Vibe Coding 过程记录文件。

### 12.1 文件位置

```text
docs/vibe_coding_log.md
```

### 12.2 记录格式

每次完成一个 Phase 或重要功能后，必须在 `vibe_coding_log.md` 中追加一条记录：

```markdown
## [Phase X] 功能名称 - YYYY-MM-DD HH:MM

### 完成内容
- 具体完成的功能点 1
- 具体完成的功能点 2

### 遇到的问题
- 问题描述及解决方案

### 关键决策
- 做了什么选择，为什么

### 验证结果
- 如何验证功能正常工作

### 下一步
- 接下来要做什么
```

### 12.3 记录原则

```text
1. 每个 Phase 完成后必须记录
2. 遇到重大问题或决策时必须记录
3. 记录要具体，不要空泛
4. 包含时间戳，方便追溯
5. 记录失败经验，和成功经验一样重要
```

### 12.4 使用方式

```text
实现功能前：让 AI 阅读 vibe_coding_log.md 了解上下文
实现功能后：让 AI 更新 vibe_coding_log.md 记录过程
复盘时：阅读 vibe_coding_log.md 回顾整个开发历程
```
