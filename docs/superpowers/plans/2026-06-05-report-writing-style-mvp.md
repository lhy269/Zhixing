# Report Writing Style MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add report writing style learning so uploaded user writing samples are converted to Markdown, analyzed into a reusable style profile, and used with a user-provided work summary when generating report drafts.

**Architecture:** Keep template structure and writing style as separate concepts: templates control headings, writing samples control language. Add a document-to-Markdown utility, a writing style service backed by existing `UserMemory`, and extend report generation prompt inputs with `work_summary` and `use_writing_style`.

**Tech Stack:** FastAPI, SQLAlchemy, Pydantic, python-docx, existing LLM client, existing zero-dependency frontend.

---

### Task 1: Document To Markdown Tool

**Files:**
- Create: `backend/app/tools/document/document_to_markdown.py`
- Modify: `backend/app/tools/registry.py`
- Test: `backend/tests/test_document_to_markdown.py`

- [ ] **Step 1: Write failing tests**

Create tests that prove `.md`, `.txt`, and `.docx` inputs become Markdown text.

```python
from pathlib import Path
from docx import Document
from backend.app.tools.document.document_to_markdown import document_to_markdown_tool


def test_docx_to_markdown_preserves_headings_and_paragraphs(tmp_path: Path):
    path = tmp_path / "sample.docx"
    doc = Document()
    doc.add_heading("阶段进展", level=1)
    doc.add_paragraph("本阶段完成了文献调研。")
    doc.save(path)

    result = document_to_markdown_tool.execute(str(path))

    assert result.success is True
    assert "# 阶段进展" in result.data["markdown"]
    assert "本阶段完成了文献调研。" in result.data["markdown"]
```

Run: `cd backend; python -m pytest tests/test_document_to_markdown.py -v`
Expected: FAIL because `document_to_markdown.py` does not exist.

- [ ] **Step 2: Implement minimal tool**

Implement:

```python
class DocumentToMarkdownTool(BaseTool):
    name = "document_to_markdown"

    def execute(self, file_path: str) -> ToolResult:
        suffix = Path(file_path).suffix.lower()
        if suffix == ".docx":
            markdown = self._docx_to_markdown(file_path)
        elif suffix in {".md", ".txt"}:
            markdown = Path(file_path).read_text(encoding="utf-8")
        elif suffix == ".pdf":
            result = pdf_to_markdown_tool.execute(file_path)
            if not result.success:
                return result
            markdown = result.data["markdown"]
        else:
            return ToolResult(success=False, error="Unsupported file type", tool_name=self.name)
        return ToolResult(success=True, data={"markdown": markdown}, tool_name=self.name)
```

- [ ] **Step 3: Register tool**

Add to `backend/app/tools/registry.py`:

```python
from .document.document_to_markdown import document_to_markdown_tool
tool_registry.register(document_to_markdown_tool)
```

- [ ] **Step 4: Verify**

Run: `cd backend; python -m pytest tests/test_document_to_markdown.py -v`
Expected: PASS.

---

### Task 2: Writing Style Analysis Service

**Files:**
- Create: `backend/app/prompts/writing_style_prompt.py`
- Create: `backend/app/services/writing_style_service.py`
- Modify: `backend/app/schemas/memory_schema.py`
- Create: `backend/app/api/routes/writing_style_routes.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_writing_style_service.py`

- [ ] **Step 1: Write service test**

```python
from backend.app.services.writing_style_service import parse_style_response


def test_parse_style_response_returns_profile_fields():
    response = '{"tone":"正式技术汇报","structure":"结论先行","phrases":["本阶段","下一步"],"rules":["使用中文","条目化"]}'
    profile = parse_style_response(response)

    assert profile["tone"] == "正式技术汇报"
    assert "本阶段" in profile["phrases"]
    assert "条目化" in profile["rules"]
```

Run: `cd backend; python -m pytest tests/test_writing_style_service.py -v`
Expected: FAIL because service does not exist.

- [ ] **Step 2: Add prompt builder**

`writing_style_prompt.py` exposes:

```python
def build_writing_style_prompt(markdown: str) -> str:
    return f"""请分析以下用户写作样例的汇报写作风格...
返回 JSON，字段包括 tone, structure, sentence_style, phrases, rules, avoid.

## 写作样例 Markdown
{markdown[:12000]}
"""
```

- [ ] **Step 3: Add service**

`WritingStyleService.analyze(workspace_id, markdown, source_name)` calls LLM, parses JSON, and stores one `UserMemory` with:

```text
memory_type = "writing_style"
content = JSON string of profile
evidence_source = "writing_sample"
evidence_id = source_name
confidence = 0.8
```

- [ ] **Step 4: Add routes**

Routes:

```text
POST /api/workspaces/{workspace_id}/writing-style/samples
GET  /api/workspaces/{workspace_id}/writing-style
```

Upload route accepts `.docx`, `.pdf`, `.md`, `.txt`, converts to Markdown via `document_to_markdown_tool`, analyzes style, and returns profile.

- [ ] **Step 5: Verify**

Run:

```bash
cd backend
python -m pytest tests/test_writing_style_service.py tests/test_document_to_markdown.py -v
```

Expected: PASS.

---

### Task 3: Report Generation With Work Summary And Style

**Files:**
- Modify: `backend/app/schemas/report_document_schema.py`
- Modify: `backend/app/services/report_document_service.py`
- Modify: `backend/app/prompts/report_document_prompt.py`
- Test: `backend/tests/test_report_document_prompt.py`

- [ ] **Step 1: Write prompt test**

```python
from backend.app.prompts.report_document_prompt import build_report_document_prompt


def test_report_prompt_includes_work_summary_and_style_rules():
    prompt = build_report_document_prompt(
        workspace_summary="目标：DAS 开集识别",
        paper_notes_summary="论文笔记",
        task_plan_summary="任务计划",
        code_plan_summary="代码规划",
        title="阶段性汇报",
        requirements="突出风险",
        work_summary="本阶段看了三篇论文。",
        writing_style='{"tone":"正式技术汇报","rules":["结论先行"]}',
    )

    assert "本阶段看了三篇论文。" in prompt
    assert "正式技术汇报" in prompt
    assert "结论先行" in prompt
```

Run: `cd backend; python -m pytest tests/test_report_document_prompt.py -v`
Expected: FAIL because prompt does not accept these arguments.

- [ ] **Step 2: Extend request schema**

Add fields:

```python
work_summary: str = Field(default="", description="用户补充的本阶段工作说明")
use_writing_style: bool = Field(default=True, description="是否使用写作风格画像")
```

- [ ] **Step 3: Inject style memory**

In `ReportDocumentService.generate`, load latest `UserMemory` where `memory_type == "writing_style"` when `use_writing_style` is true, then pass it to prompt builder.

- [ ] **Step 4: Update prompt**

Prompt gets two new sections:

```text
## 用户补充的本阶段工作
{work_summary}

## 用户写作风格
{writing_style}
请将用户补充内容专业润色、适度扩写，并保持事实边界。
```

- [ ] **Step 5: Verify**

Run:

```bash
cd backend
python -m pytest tests/test_report_document_prompt.py -v
```

Expected: PASS.

---

### Task 4: Frontend Writing Style And Work Summary UI

**Files:**
- Modify: `frontend/src/api/reports.js`
- Create: `frontend/src/api/writingStyle.js`
- Create: `frontend/src/utils/writingStyle.js`
- Create: `frontend/src/utils/writingStyle.test.js`
- Modify: `frontend/src/app.js`
- Modify: `frontend/src/styles.css`

- [ ] **Step 1: Write frontend tests**

```javascript
import assert from "node:assert/strict";
import test from "node:test";
import { styleProfileSummary } from "./writingStyle.js";

test("styleProfileSummary renders tone and rules", () => {
  const summary = styleProfileSummary({
    tone: "正式技术汇报",
    rules: ["结论先行", "条目化"]
  });
  assert.equal(summary.tone, "正式技术汇报");
  assert.equal(summary.rulesText, "结论先行、条目化");
});
```

Run: `cd frontend; node --test src/utils/writingStyle.test.js`
Expected: FAIL because utility does not exist.

- [ ] **Step 2: Add API functions**

`writingStyle.js` API:

```javascript
export const getWritingStyle = (workspaceId) =>
  request(`/api/workspaces/${workspaceId}/writing-style`);

export function uploadWritingSample(workspaceId, file) {
  const formData = new FormData();
  formData.append("file", file);
  return request(`/api/workspaces/${workspaceId}/writing-style/samples`, {
    method: "POST",
    body: formData
  });
}
```

- [ ] **Step 3: Add report page controls**

In report page add:

```text
写作风格学习
[上传写作样例]
[已学习风格画像]

本阶段工作补充
textarea name="work_summary"

[x] 使用我的写作风格生成
```

- [ ] **Step 4: Pass fields to create report**

`createReport` body includes:

```javascript
{
  title,
  template_id,
  requirements,
  work_summary,
  use_writing_style
}
```

- [ ] **Step 5: Verify**

Run:

```bash
cd frontend
npm test
npm run build
```

Expected: both PASS.

---

### Task 5: End-To-End Manual Verification

**Files:** no code changes.

- [ ] **Step 1: Start backend**

Run:

```powershell
cd C:\Users\25222\Desktop\llm\Agent_project\Zhixing_project\backend
python run.py
```

Expected: FastAPI starts on `http://localhost:8000`.

- [ ] **Step 2: Start frontend**

Run:

```powershell
cd C:\Users\25222\Desktop\llm\Agent_project\Zhixing_project\frontend
node scripts/dev-server.js
```

Expected: frontend starts on `http://localhost:5173`.

- [ ] **Step 3: Manual flow**

Verify:

```text
1. Open 汇报文档 page.
2. Upload a writing sample document.
3. Confirm style profile appears.
4. Enter 本阶段工作补充.
5. Generate report with 使用我的写作风格 enabled.
6. Confirm generated report includes polished/expanded work summary and follows style profile.
```

---

## Scope Exclusions

- Do not infer personality labels such as introversion/extroversion.
- Do not train a model or fine-tune anything.
- Do not export final `.docx` in this MVP unless existing report export code already supports it.
- Do not change PDF indexing behavior.
- Do not modify unrelated paper QA, task planning, or code planning services.

## Backend Feature Coverage After This Plan

Covered in frontend: workspace, paper search/upload, paper indexing/chunks, structured notes/evidence, paper QA, project alignment, task planning, code context, code planning, report documents, writing style learning, agent run list.

Still optional or debug-focused: global conversation list, memory management page, tool registry page, Agent chat page, AgentRun ToolCall detail drawer, paper/note edit-delete screens.
