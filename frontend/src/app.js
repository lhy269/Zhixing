import { listAgentRuns } from "./api/agentRuns.js";
import { generatePaperNote, listPaperNotes } from "./api/paperNotes.js";
import { askPaperQuestion, listPaperConversation } from "./api/paperQa.js";
import {
  createWorkspacePaper,
  getPaper,
  indexPaper,
  listPaperChunks,
  listWorkspacePapers,
  searchPapers,
  uploadPdf
} from "./api/papers.js";
import { chatCopilot } from "./api/copilot.js";
import { createReport, listReports, listTemplates, uploadTemplate } from "./api/reports.js";
import { getWritingStyle, uploadWritingSample } from "./api/writingStyle.js";
import { createWorkspace, getWorkspace, listWorkspaces } from "./api/workspaces.js";
import { resolveEvidenceChunks } from "./utils/evidence.js";
import { escapeHtml, nl2br } from "./utils/html.js";
import { derivePaperStatus, formatStatusLabel } from "./utils/paperStatus.js";
import { getReportSections, reportSourceLabels } from "./utils/report.js";
import { styleProfileSummary } from "./utils/writingStyle.js";
import {
  renderAlignmentPage,
  renderCodePage,
  renderTasksPage
} from "./views/planningPages.js";

const app = document.getElementById("app");
const state = {
  workspaceId: "default",
  searchResults: null,
  activeTab: "overview"
};

window.addEventListener("hashchange", render);
render();

async function render() {
  const route = parseRoute();
  state.workspaceId = route.workspaceId || state.workspaceId;
  app.innerHTML = shell(`<div class="loading">加载中...</div>`, route);

  try {
    if (route.name === "workspace") await renderWorkspace(route.workspaceId);
    else if (route.name === "papers") await renderPapers(route.workspaceId);
    else if (route.name === "paper") await renderPaper(route.workspaceId, route.paperId);
    else if (route.name === "alignment") {
      await renderAlignmentPage({ app, shell, header, workspaceId: route.workspaceId, rerender: render });
    } else if (route.name === "tasks") {
      await renderTasksPage({ app, shell, header, workspaceId: route.workspaceId, rerender: render });
    } else if (route.name === "code") {
      await renderCodePage({ app, shell, header, workspaceId: route.workspaceId, rerender: render });
    }
    else if (route.name === "copilot") await renderCopilot(route.workspaceId);
    else if (route.name === "reports") await renderReports(route.workspaceId);
    else if (route.name === "runs") await renderRuns(route.workspaceId);
    else await renderWorkspaces();
  } catch (error) {
    app.innerHTML = shell(`<div class="error">${escapeHtml(error.message)}</div>`, route);
  }
}

function parseRoute() {
  const parts = location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  if (parts[0] === "workspaces" && parts[1] && parts[2] === "papers" && parts[3]) {
    return { name: "paper", workspaceId: parts[1], paperId: parts[3] };
  }
  if (parts[0] === "workspaces" && parts[1] && parts[2] === "reports") {
    return { name: "reports", workspaceId: parts[1] };
  }
  if (parts[0] === "workspaces" && parts[1] && parts[2] === "alignment") {
    return { name: "alignment", workspaceId: parts[1] };
  }
  if (parts[0] === "workspaces" && parts[1] && parts[2] === "tasks") {
    return { name: "tasks", workspaceId: parts[1] };
  }
  if (parts[0] === "workspaces" && parts[1] && parts[2] === "code") {
    return { name: "code", workspaceId: parts[1] };
  }
  if (parts[0] === "workspaces" && parts[1] && parts[2] === "copilot") {
    return { name: "copilot", workspaceId: parts[1] };
  }
  if (parts[0] === "workspaces" && parts[1] && parts[2] === "runs") {
    return { name: "runs", workspaceId: parts[1] };
  }
  if (parts[0] === "workspaces" && parts[1] && parts[2] === "papers") {
    return { name: "papers", workspaceId: parts[1] };
  }
  if (parts[0] === "workspaces" && parts[1]) {
    return { name: "workspace", workspaceId: parts[1] };
  }
  return { name: "workspaces" };
}

function shell(content, route = {}) {
  const workspaceId = route.workspaceId || state.workspaceId;
  return `
    <div class="shell">
      <aside class="sidebar">
        <a class="brand" href="#/"><span class="brand-mark">知</span><span>知行工作台</span></a>
        <nav class="nav">
          <a class="${route.name === "workspaces" ? "active" : ""}" href="#/">工作区</a>
          <a class="${route.name === "workspace" ? "active" : ""}" href="#/workspaces/${workspaceId}">工作台首页</a>
          <a class="${route.name === "papers" || route.name === "paper" ? "active" : ""}" href="#/workspaces/${workspaceId}/papers">文献库与阅读</a>
          <a class="${route.name === "alignment" ? "active" : ""}" href="#/workspaces/${workspaceId}/alignment">项目对齐</a>
          <a class="${route.name === "tasks" ? "active" : ""}" href="#/workspaces/${workspaceId}/tasks">任务拆解</a>
          <a class="${route.name === "code" ? "active" : ""}" href="#/workspaces/${workspaceId}/code">代码规划</a>
          <a class="${route.name === "copilot" ? "active" : ""}" href="#/workspaces/${workspaceId}/copilot">智能问答</a>
          <a class="${route.name === "reports" ? "active" : ""}" href="#/workspaces/${workspaceId}/reports">汇报文档</a>
          <a class="${route.name === "runs" ? "active" : ""}" href="#/workspaces/${workspaceId}/runs">运行轨迹</a>
        </nav>
        <div class="sidebar-note">围绕工作区沉淀文献、证据、任务和阶段性产出。</div>
      </aside>
      <section class="content-shell">
        <header class="topbar">
          <div>
            <div class="crumb">当前工作区</div>
            <strong>${escapeHtml(workspaceId)}</strong>
          </div>
          <a class="button-secondary" href="#/workspaces/${workspaceId}/reports">生成汇报草稿</a>
        </header>
        <main class="page">${content}</main>
      </section>
    </div>
  `;
}

async function renderWorkspaces() {
  const data = await listWorkspaces();
  const cards = data.items
    .map(
      (workspace) => `
        <a class="card stack" href="#/workspaces/${workspace.id}">
          <h2>${escapeHtml(workspace.name)}</h2>
          <p class="muted">${escapeHtml(workspace.goal || workspace.description || "尚未填写项目目标。")}</p>
          <span class="muted">更新于 ${new Date(workspace.updated_at).toLocaleString()}</span>
        </a>`
    )
    .join("");

  app.innerHTML = shell(`
    <section class="section-header">
      <div>
        <h1>工作区</h1>
        <p class="muted">工作区是文献、问答、任务和汇报的起点。</p>
      </div>
    </section>
    <div class="grid-2">
      <div class="stack">${cards || `<div class="empty">还没有工作区，请先创建一个。</div>`}</div>
      <form class="card stack" id="workspace-form">
        <h2>创建工作区</h2>
        <label class="field"><span>工作区名称</span><input name="name" required placeholder="分布式光纤入侵识别研究" /></label>
        <label class="field"><span>项目目标</span><textarea name="goal" placeholder="调研开放集识别方法，并分析是否可用于 DAS 信号故障识别"></textarea></label>
        <button class="button" type="submit">创建并进入</button>
      </form>
    </div>`);

  document.getElementById("workspace-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const workspace = await createWorkspace({
      name: form.get("name").toString(),
      goal: form.get("goal").toString(),
      description: "从前端创建的研究工作区"
    });
    location.hash = `#/workspaces/${workspace.id}`;
  });
}

async function renderWorkspace(workspaceId) {
  const [workspace, papers] = await Promise.all([
    getWorkspace(workspaceId),
    listWorkspacePapers(workspaceId)
  ]);
  const recent = papers.items.slice(0, 3).map((paper) => paperCard(paper, workspaceId)).join("");

  app.innerHTML = shell(`
    ${header(workspace.name, workspace.goal || "当前工作区尚未填写项目目标。", `<a class="button" href="#/workspaces/${workspaceId}/papers">进入文献库</a>`)}
    <section class="grid-4">
      ${metric("当前阶段", "文献入库与阅读")}
      ${metric("文献数量", papers.total)}
      ${metric("下一步", workspace.next_plan?.[0] || "搜索或上传论文")}
      ${metric("关键能力", "证据可追溯")}
    </section>
    <section class="grid-2" style="margin-top:18px">
      <div class="card stack"><h2>最近文献</h2>${recent || `<div class="empty">还没有文献。请先搜索论文或上传 PDF。</div>`}</div>
      <aside class="card stack">
        <h2>工作流状态</h2>
        <p class="muted">创建工作区 → 搜索 / 上传论文 → 索引论文 → 生成结构化笔记 → 论文问答 → 项目对齐 → 任务拆解 → 代码规划 → 汇报文档</p>
        <div class="toolbar">
          <a class="button-secondary" href="#/workspaces/${workspaceId}/alignment">项目对齐</a>
          <a class="button-secondary" href="#/workspaces/${workspaceId}/tasks">任务拆解</a>
          <a class="button-secondary" href="#/workspaces/${workspaceId}/code">代码规划</a>
        </div>
        <a class="button" href="#/workspaces/${workspaceId}/reports">进入汇报文档</a>
      </aside>
    </section>`, { name: "workspace", workspaceId });
}

// ── Copilot state ──
const copilotState = {
  messages: [],
  sessionId: null,
  sending: false,
  settings: {
    mode: "auto",
    topK: 5,
    sourceIdsText: "",
    requirements: "",
    useWritingStyle: true
  }
};

async function renderCopilot(workspaceId) {
  app.innerHTML = shell(`
    ${header("智能问答", "统一 Agent 对话入口：知识问答 / 生成汇报 / 风格设置，自动判断意图并提供可追溯的 Actions 和 Evidence。")}
    <section class="copilot-layout" id="copilot-layout">
      <aside class="copilot-panel">
        <form class="card stack" id="copilot-form">
          <label class="field"><span>模式</span>
            <select name="mode">
              <option value="auto" ${copilotState.settings.mode === "auto" ? "selected" : ""}>auto（自动）</option>
              <option value="qa" ${copilotState.settings.mode === "qa" ? "selected" : ""}>qa（知识库问答）</option>
              <option value="report" ${copilotState.settings.mode === "report" ? "selected" : ""}>report（生成汇报）</option>
              <option value="style" ${copilotState.settings.mode === "style" ? "selected" : ""}>style（设置风格）</option>
            </select>
          </label>
          <label class="field"><span>top_k</span><input name="top_k" type="number" value="${copilotState.settings.topK}" min="1" max="30" /></label>
          <label class="field"><span>source_ids</span><input name="source_ids" value="${escapeHtml(copilotState.settings.sourceIdsText)}" placeholder="逗号分隔，如 s1,s2" /></label>
          <label class="field"><span>额外要求</span><textarea name="requirements" placeholder="例如：用科研汇报风格、突出下阶段计划">${escapeHtml(copilotState.settings.requirements)}</textarea></label>
          <label class="checkline"><input name="use_writing_style" type="checkbox" ${copilotState.settings.useWritingStyle ? "checked" : ""} /> 使用写作风格</label>
          <button class="button" type="submit" id="copilot-send" ${copilotState.sending ? "disabled" : ""}>${copilotState.sending ? "发送中..." : "发送"}</button>
        </form>
        <div class="card stack" id="copilot-session" style="display:${copilotState.sessionId ? "" : "none"}">
          <h3>Session</h3><code class="muted">${escapeHtml(copilotState.sessionId || "无")}</code>
          <p class="muted">消息数：${copilotState.messages.length}</p>
        </div>
      </aside>
      <main class="copilot-chat" id="copilot-chat">
        ${copilotState.messages.length === 0 ? `<div class="empty">向 Agent 提问、请求生成汇报或设置风格偏好。</div>` : copilotState.messages.map(renderMessage).join("")}
        <form class="copilot-input" id="copilot-input-form">
          <textarea name="message" required placeholder="输入问题、汇报需求或风格要求。例如：这篇论文的方法是什么？"></textarea>
          <button class="button" type="submit" ${copilotState.sending ? "disabled" : ""}>${copilotState.sending ? "发送中..." : "发送"}</button>
        </form>
      </main>
    </section>`, { name: "copilot", workspaceId });

  const settingsForm = document.getElementById("copilot-form");
  const inputForm = document.getElementById("copilot-input-form");

  settingsForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    inputForm.requestSubmit();
  });

  inputForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const settings = new FormData(settingsForm);
    const input = new FormData(event.currentTarget);
    const msg = input.get("message").toString().trim();
    if (!msg) return;

    const sourceIdsRaw = settings.get("source_ids").toString().trim();
    const sourceIds = sourceIdsRaw ? sourceIdsRaw.split(",").map(s => s.trim()).filter(Boolean) : [];
    copilotState.settings = {
      mode: settings.get("mode").toString(),
      topK: Number(settings.get("top_k") || 5),
      sourceIdsText: sourceIdsRaw,
      requirements: settings.get("requirements").toString(),
      useWritingStyle: Boolean(settings.get("use_writing_style"))
    };

    copilotState.messages.push({ role: "user", content: msg });
    copilotState.sending = true;
    await renderCopilot(workspaceId);

    try {
      const resp = await chatCopilot(workspaceId, {
        message: msg,
        session_id: copilotState.sessionId || undefined,
        source_ids: sourceIds.length > 0 ? sourceIds : undefined,
        mode: copilotState.settings.mode,
        top_k: copilotState.settings.topK,
        use_writing_style: copilotState.settings.useWritingStyle,
        requirements: copilotState.settings.requirements,
      });
      copilotState.sessionId = resp.session_id;
      copilotState.messages.push({ role: "assistant", ...resp });
    } catch (error) {
      copilotState.messages.push({ role: "assistant", answer: `请求失败：${error.message}`, intent: "error", actions: [], evidence_pack: {}, report: {} });
    }
    copilotState.sending = false;
    await renderCopilot(workspaceId);
  });

  document.querySelectorAll(".copy-report-btn").forEach((button) => {
    button.addEventListener("click", async () => {
      const index = Number(button.dataset.messageIndex);
      const content = copilotState.messages[index]?.report?.content || "";
      if (!content) return;
      await navigator.clipboard.writeText(content);
      button.textContent = "已复制";
    });
  });
}

function renderMessage(msg, index) {
  if (msg.role === "user") {
    return `<div class="copilot-msg user-msg"><div class="msg-bubble user-bubble">${escapeHtml(msg.content)}</div></div>`;
  }
  // Assistant
  const intent = msg.intent || "";
  const intentLabel = { knowledge_qa: "知识问答", report_generation: "汇报生成", style_update: "风格更新", project_alignment: "项目对齐", chat: "对话", error: "错误" }[intent] || intent;
  const badgeColor = { knowledge_qa: "badge", report_generation: "badge", style_update: "badge", project_alignment: "badge", chat: "badge", error: "error" }[intent] || "badge";

  let extra = "";
  // Actions trace
  if (msg.actions && msg.actions.length > 0) {
    extra += `<div class="msg-actions"><span class="muted">Actions:</span> ${msg.actions.map(a => `<span class="badge">${escapeHtml(a.type)} ${escapeHtml(a.status)} ${a.latency_ms ? a.latency_ms + "ms" : ""}</span>`).join(" ")}</div>`;
  }
  // Evidence
  const items = (msg.evidence_pack || {}).items || [];
  if (items.length > 0) {
    extra += `<details class="msg-evidence"><summary>证据 (${items.length} 条)</summary>${items.slice(0, 5).map(e => `<div class="evidence-item"><span class="badge">${escapeHtml(e.evidence_id)}</span><span class="muted">${escapeHtml(e.source_title || "")} · ${escapeHtml(e.section_title || "")}</span><p class="muted">${escapeHtml((e.text || "").substring(0, 200))}</p></div>`).join("")}</details>`;
  }
  // Report
  if (msg.report && msg.report.content) {
    extra += `<details class="msg-report" open><summary>报告正文</summary><div class="report-body">${nl2br(escapeHtml(msg.report.content.substring(0, 3000)))}</div><button class="button-secondary copy-report-btn" data-message-index="${index}" type="button">复制报告</button></details>`;
  }
  // Citation
  const cMap = msg.citation_map || {};
  const hasCitations = Object.keys(cMap).length > 0;
  if (hasCitations) {
    extra += `<div class="msg-citations"><span class="muted">引用:</span> ${Object.values(cMap).flat().map(id => `<span class="badge">${escapeHtml(id)}</span>`).join(" ")}</div>`;
  }

  return `
    <div class="copilot-msg assistant-msg">
      <div class="msg-head"><span class="${badgeColor}">${escapeHtml(intentLabel)}</span>${msg.plan ? `<span class="muted"> · ${escapeHtml(msg.plan.reason || "")}</span>` : ""}</div>
      <div class="msg-bubble assistant-bubble">${nl2br(escapeHtml(msg.answer || ""))}</div>
      ${extra}
    </div>`;
}

// ── End Copilot ──

async function renderReports(workspaceId) {
  const [reports, templates, writingStyle] = await Promise.all([
    listReports(workspaceId).catch(() => ({ documents: [], total: 0 })),
    listTemplates(workspaceId).catch(() => ({ templates: [], total: 0 })),
    getWritingStyle(workspaceId).catch(() => ({ profile: null }))
  ]);
  const latestReport = reports.documents?.[0] || null;
  const styleProfile = writingStyle.profile?.profile || null;
  const styleSummary = styleProfileSummary(styleProfile);

  app.innerHTML = shell(`
    ${header("汇报文档", "把项目目标、论文笔记、问答结论、任务计划和代码规划聚合成可复制的阶段性汇报。", `<button class="button" id="generate-report-top">生成汇报草稿</button>`)}
    <section class="report-layout">
      <div class="stack">
        <form class="card stack report-form" id="report-form">
          <div class="card-heading">
            <div>
              <h2>生成汇报草稿</h2>
              <p class="muted">内容来自当前工作区过程记录，优先展示依据和章节结构。</p>
            </div>
          </div>
          <div class="grid-2 compact">
            <label class="field"><span>文档标题</span><input name="title" value="阶段性项目汇报" /></label>
            <label class="field">
              <span>选择模板</span>
              <select name="template_id">
                <option value="">不使用模板</option>
                ${(templates.templates || []).map((template) => `<option value="${template.id}">${escapeHtml(template.name)}</option>`).join("")}
              </select>
            </label>
          </div>
          <label class="field"><span>本阶段工作补充</span><textarea name="work_summary" placeholder="例如：本阶段主要阅读了三篇开放集识别论文，整理了 DAS 场景下 unknown class 评价指标，并初步设计了实验划分。"></textarea></label>
          <label class="field"><span>生成要求</span><textarea name="requirements" placeholder="例如：中文、偏科研汇报风格、突出方法可迁移性和下阶段计划。"></textarea></label>
          <label class="checkline"><input name="use_writing_style" type="checkbox" checked /> 使用我的写作风格生成</label>
          <button class="button" type="submit">生成汇报草稿</button>
          <div id="report-status"></div>
        </form>

        <section class="card stack">
          <div class="card-heading">
            <h2>草稿预览</h2>
            ${latestReport ? `<span class="badge">${latestReport.paper_count || 0} 篇论文</span>` : ""}
          </div>
          ${reportPreview(latestReport)}
        </section>
      </div>

      <aside class="stack">
        <form class="card stack" id="template-form">
          <h2>Word 模板</h2>
          <label class="field"><span>模板名称</span><input name="name" placeholder="项目汇报模板" /></label>
          <label class="file-upload">上传 .docx 模板<input name="file" type="file" accept=".docx" hidden /></label>
          <button class="button-secondary" type="submit">上传并解析模板</button>
          <div id="template-status"></div>
        </form>
        <form class="card stack" id="writing-style-form">
          <h2>写作风格学习</h2>
          <p class="muted">上传历史汇报、项目总结或说明文档。系统会先转成 Markdown，再分析你的表达习惯。</p>
          <label class="file-upload">上传写作样例<input name="file" type="file" accept=".docx,.pdf,.md,.txt" hidden /></label>
          <button class="button-secondary" type="submit">分析写作风格</button>
          <div id="writing-style-status"></div>
        </form>
        <section class="card stack">
          <h2>已学习风格</h2>
          <div class="source-chip">语气：${escapeHtml(styleSummary.tone)}</div>
          ${styleSummary.structure ? `<div class="source-chip">结构：${escapeHtml(styleSummary.structure)}</div>` : ""}
          ${styleSummary.sentenceStyle ? `<div class="source-chip">句式：${escapeHtml(styleSummary.sentenceStyle)}</div>` : ""}
          <p class="muted">规则：${escapeHtml(styleSummary.rulesText)}</p>
          ${styleSummary.phrasesText ? `<p class="muted">常用表达：${escapeHtml(styleSummary.phrasesText)}</p>` : ""}
          ${styleSummary.avoidText ? `<p class="muted">避免：${escapeHtml(styleSummary.avoidText)}</p>` : ""}
        </section>
        <section class="card stack">
          <h2>内容来源</h2>
          ${reportSourceLabels().map((label) => `<div class="source-chip">${escapeHtml(label)}</div>`).join("")}
        </section>
        <section class="card stack">
          <h2>历史汇报</h2>
          ${reports.documents?.map((report) => reportHistoryItem(report)).join("") || `<div class="empty">还没有生成过汇报文档。</div>`}
        </section>
      </aside>
    </section>`, { name: "reports", workspaceId });

  document.getElementById("generate-report-top").addEventListener("click", () => {
    document.getElementById("report-form").requestSubmit();
  });
  document.getElementById("report-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setInlineStatus("report-status", "生成中...");
    try {
      await createReport(workspaceId, {
        title: form.get("title").toString(),
        template_id: form.get("template_id").toString() || null,
        requirements: form.get("requirements").toString(),
        work_summary: form.get("work_summary").toString(),
        use_writing_style: Boolean(form.get("use_writing_style"))
      });
      await renderReports(workspaceId);
    } catch (error) {
      setInlineStatus("report-status", error.message, true);
    }
  });
  document.getElementById("template-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const file = form.get("file");
    if (!file?.name) {
      setInlineStatus("template-status", "请选择 .docx 模板文件。", true);
      return;
    }
    setInlineStatus("template-status", "上传解析中...");
    try {
      await uploadTemplate(workspaceId, form.get("name").toString() || file.name, file);
      await renderReports(workspaceId);
    } catch (error) {
      setInlineStatus("template-status", error.message, true);
    }
  });
  document.getElementById("writing-style-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const file = form.get("file");
    if (!file?.name) {
      setInlineStatus("writing-style-status", "请选择 .docx、.pdf、.md 或 .txt 写作样例。", true);
      return;
    }
    setInlineStatus("writing-style-status", "正在转换 Markdown 并分析写作风格...");
    try {
      await uploadWritingSample(workspaceId, file);
      await renderReports(workspaceId);
    } catch (error) {
      setInlineStatus("writing-style-status", error.message, true);
    }
  });
}

async function renderRuns(workspaceId) {
  const data = await listAgentRuns(workspaceId).catch(() => ({ runs: [], total: 0 }));
  app.innerHTML = shell(`
    ${header("运行轨迹", "查看当前工作区内 AI 操作、工具调用摘要、执行状态和错误信息。")}
    <section class="grid-2">
      <div class="stack">
        ${data.runs.map((run) => runCard(run)).join("") || `<div class="empty">暂无运行记录。执行论文问答、项目对齐、任务拆解、代码规划或汇报生成后会出现记录。</div>`}
      </div>
      <aside class="card stack">
        <h2>可观测性</h2>
        <p class="muted">后端还支持查看单次 AgentRun 详情和 ToolCall。当前页面先展示列表摘要，下一步可扩展为详情抽屉。</p>
        <span class="badge">${data.total || 0} 条记录</span>
      </aside>
    </section>`, { name: "runs", workspaceId });
}

function runCard(run) {
  return `
    <article class="card stack">
      <div class="card-heading">
        <div>
          <h2>${escapeHtml(run.stage || "unknown")}</h2>
          <p class="muted">${escapeHtml(run.id)}</p>
        </div>
        <span class="badge">${escapeHtml(run.status || "unknown")}</span>
      </div>
      <p class="muted">${escapeHtml(run.input_message || "无输入摘要")}</p>
      ${run.reasoning_summary ? `<p class="muted">${escapeHtml(run.reasoning_summary)}</p>` : ""}
      ${run.error_message ? `<div class="error">${escapeHtml(run.error_message)}</div>` : ""}
    </article>`;
}

async function renderPapers(workspaceId) {
  const papers = await listWorkspacePapers(workspaceId);
  app.innerHTML = shell(`
    ${header("文献库", "搜索论文、上传 PDF，并把重点文献加入当前工作区。")}
    <section class="card stack">
      <form class="toolbar" id="search-form">
        <input name="query" required placeholder="distributed acoustic sensing open-set recognition" />
        <select name="provider"><option value="openalex">OpenAlex</option><option value="arxiv">arXiv</option></select>
        <button class="button" type="submit">搜索论文</button>
      </form>
      <label class="button-secondary">上传 PDF <input id="pdf-upload" type="file" accept="application/pdf" hidden /></label>
      ${workspaceId !== "default" ? `<p class="muted">当前后端 PDF 上传接口会绑定默认工作区；搜索结果加入论文会绑定当前工作区。</p>` : ""}
    </section>
    <section class="stack" id="search-results" style="margin-top:18px"></section>
    <section class="stack" style="margin-top:18px">
      <h2>当前工作区文献</h2>
      ${papers.items.map((paper) => paperCard(paper, workspaceId)).join("") || `<div class="empty">当前工作区还没有文献。</div>`}
    </section>`, { name: "papers", workspaceId });

  document.getElementById("search-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setSearchMessage("搜索中...");
    const result = await searchPapers(form.get("query").toString(), form.get("provider").toString());
    setSearchResults(result, workspaceId);
  });
  document.getElementById("pdf-upload").addEventListener("change", async (event) => {
    if (!event.target.files[0]) return;
    await uploadPdf(event.target.files[0]);
    await renderPapers(workspaceId);
  });
}

async function renderPaper(workspaceId, paperId) {
  const [paper, chunks, notes, conversation] = await Promise.all([
    getPaper(paperId),
    listPaperChunks(paperId).catch(() => ({ items: [] })),
    listPaperNotes(paperId).catch(() => []),
    listPaperConversation(paperId).catch(() => [])
  ]);
  const status = derivePaperStatus(paper, chunks.items, notes, conversation.length > 0);

  app.innerHTML = shell(`
    ${header(paper.title, `${(paper.authors || []).join("，") || "作者未知"}${paper.published_date ? ` · ${paper.published_date}` : ""}`, badge(status.indexStatus))}
    <div class="tabs">
      ${tabButton("overview", "概览")}
      ${tabButton("notes", "结构化笔记")}
      ${tabButton("chunks", "原文片段")}
      ${tabButton("qa", "论文问答")}
      ${tabButton("runs", "运行记录")}
    </div>
    <section id="paper-tab">${await paperTab(state.activeTab, { paper, chunks: chunks.items, notes, conversation, workspaceId })}</section>`, {
      name: "paper",
      workspaceId
    });

  document.querySelectorAll("[data-tab]").forEach((button) => {
    button.addEventListener("click", async () => {
      state.activeTab = button.dataset.tab;
      await renderPaper(workspaceId, paperId);
    });
  });
  bindPaperActions(workspaceId, paperId, paper, chunks.items);
}

async function paperTab(tab, data) {
  if (tab === "notes") return notesView(data.notes[0], data.chunks);
  if (tab === "chunks") return chunksView(data.chunks);
  if (tab === "qa") return qaView(data.conversation);
  if (tab === "runs") return runsView(await listAgentRuns(data.workspaceId).catch(() => ({ runs: [] })));
  return overviewView(data.paper);
}

function overviewView(paper) {
  return `
    <div class="grid-2">
      <article class="card stack">
        <h2>摘要</h2>
        <p class="muted">${nl2br(paper.abstract || "暂无摘要。")}</p>
        <div class="grid-3">
          ${metric("来源", paper.source || "未知")}
          ${metric("引用数", paper.citation_count || 0)}
          ${metric("DOI", paper.doi || "未提供")}
        </div>
      </article>
      <aside class="card stack">
        <h2>下一步操作</h2>
        <button class="button button-dark" id="index-paper">索引论文</button>
        <button class="button" id="generate-note">生成结构化笔记</button>
        <p class="muted">未索引论文不能生成可靠笔记或问答。</p>
      </aside>
    </div>`;
}

function notesView(note, chunks) {
  if (!note) return `<div class="empty">尚未生成结构化笔记。请先在概览中生成。</div>`;
  const fields = [
    ["解决问题", note.problem],
    ["核心方法", note.method],
    ["主要贡献", note.contribution],
    ["实验设置", note.experiment],
    ["主要结果", note.results],
    ["局限性", note.limitations],
    ["与工作区相关性", note.relevance]
  ];
  return `
    <article class="card stack">
      <h2>整体总结</h2>
      <p class="muted">${nl2br(note.overall_summary || "暂无整体总结。")}</p>
      <span class="badge">阅读优先级 ${escapeHtml(note.read_priority)}</span>
    </article>
    <div class="note-grid" style="margin-top:14px">
      ${fields.map(([title, field]) => noteField(title, field, chunks)).join("")}
    </div>`;
}

function noteField(title, field, chunks) {
  if (!field) return `<article class="card muted">${escapeHtml(title)} 暂无内容。</article>`;
  const evidence = resolveEvidenceChunks(field, chunks)
    .map(
      (item) => `
        <div class="evidence">
          <div class="muted">${escapeHtml(item.id)} · ${escapeHtml(item.pageLabel)} · ${escapeHtml(item.sectionTitle)}</div>
          <p class="muted">${nl2br(item.text)}</p>
        </div>`
    )
    .join("");
  return `
    <article class="card stack">
      <h3>${escapeHtml(title)}</h3>
      <p class="muted">${nl2br(field.summary)}</p>
      <span class="badge">置信度 ${Math.round((field.confidence || 0) * 100)}%</span>
      ${evidence}
    </article>`;
}

function chunksView(chunks) {
  if (!chunks.length) return `<div class="empty">暂无原文片段。请先索引论文。</div>`;
  return `<div class="stack">${chunks
    .map(
      (chunk) => `
      <article class="card">
        <div class="muted">${escapeHtml(chunk.id)} · ${escapeHtml(chunk.section_title || "未标注章节")} · ${chunk.page_start ? `第 ${chunk.page_start}${chunk.page_end ? `-${chunk.page_end}` : ""} 页` : "页码未知"}</div>
        <p class="muted">${nl2br(chunk.text)}</p>
      </article>`
    )
    .join("")}</div>`;
}

function qaView(conversation) {
  return `
    <div class="grid-2">
      <form class="card stack" id="qa-form">
        <h2>论文问答</h2>
        <textarea name="question" required placeholder="例如：这篇论文如何处理 unknown class？"></textarea>
        <button class="button" type="submit">提问</button>
        <div id="qa-answer"></div>
      </form>
      <aside class="card stack">
        <h2>问答历史</h2>
        ${conversation.map((item) => `<article class="evidence"><b>${item.role === "user" ? "你" : "AI"}</b><p class="muted">${nl2br(item.content)}</p></article>`).join("") || `<div class="empty">还没有围绕这篇论文提问。</div>`}
      </aside>
    </div>`;
}

function runsView(data) {
  return `<div class="stack">${data.runs
    .map(
      (run) => `
      <article class="card">
        <h3>${escapeHtml(run.stage)} ${escapeHtml(run.status)}</h3>
        <p class="muted">${escapeHtml(run.input_message || run.id)}</p>
        <p class="muted">${escapeHtml(run.reasoning_summary || "")}</p>
      </article>`
    )
    .join("") || `<div class="empty">暂无 Agent 运行记录。</div>`}</div>`;
}

function reportPreview(report) {
  if (!report) {
    return `
      <div class="empty">还没有汇报草稿。点击“生成汇报草稿”后，这里会按章节展示内容。</div>
      <div class="report-placeholder">
        <div><b>一、阶段进展</b><p class="muted">从工作区进展、已读论文和任务状态自动聚合。</p></div>
        <div><b>二、关键结论</b><p class="muted">从结构化笔记和论文问答中提取有依据的结论。</p></div>
        <div><b>三、下一步计划</b><p class="muted">从项目对齐、任务拆解和代码规划中生成行动项。</p></div>
      </div>`;
  }

  return `
    <article class="report-preview">
      <h3>${escapeHtml(report.title)}</h3>
      ${getReportSections(report)
        .map(
          (section) => `
            <section class="report-section">
              <h4>${escapeHtml(section.heading)}</h4>
              <p class="muted">${nl2br(section.content)}</p>
            </section>`
        )
        .join("")}
    </article>`;
}

function reportHistoryItem(report) {
  return `
    <article class="history-item">
      <b>${escapeHtml(report.title)}</b>
      <span class="muted">${new Date(report.created_at).toLocaleString()} · ${report.paper_count || 0} 篇论文</span>
    </article>`;
}

function setInlineStatus(id, message, isError = false) {
  document.getElementById(id).innerHTML = `<div class="${isError ? "error" : "loading"}">${escapeHtml(message)}</div>`;
}

function bindPaperActions(workspaceId, paperId, paper, chunks) {
  document.getElementById("index-paper")?.addEventListener("click", async () => {
    await indexPaper(paperId);
    await renderPaper(workspaceId, paperId);
  });
  document.getElementById("generate-note")?.addEventListener("click", async () => {
    await generatePaperNote(paperId, paper.workspace_goal);
    state.activeTab = "notes";
    await renderPaper(workspaceId, paperId);
  });
  document.getElementById("qa-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const question = new FormData(event.currentTarget).get("question").toString();
    const answer = await askPaperQuestion(paperId, workspaceId, question);
    document.getElementById("qa-answer").innerHTML = `<article class="evidence"><p class="muted">${nl2br(answer.answer)}</p><span class="badge">检索 ${answer.retrieved_chunks} 个片段</span></article>`;
  });
}

function setSearchMessage(message) {
  document.getElementById("search-results").innerHTML = `<div class="loading">${escapeHtml(message)}</div>`;
}

function setSearchResults(result, workspaceId) {
  document.getElementById("search-results").innerHTML = `
    <h2>搜索结果 · ${result.total}</h2>
    <div class="stack">${result.papers
      .map(
        (paper, index) => `
          <article class="card stack">
            <h3>${escapeHtml(paper.title)}</h3>
            <p class="muted">${escapeHtml((paper.authors || []).slice(0, 4).join("，") || "作者未知")} ${paper.published_date ? `· ${escapeHtml(paper.published_date)}` : ""}</p>
            <p class="muted">${nl2br(paper.abstract || "暂无摘要。")}</p>
            <button class="button" data-add-result="${index}">加入工作区</button>
          </article>`
      )
      .join("")}</div>`;
  document.querySelectorAll("[data-add-result]").forEach((button) => {
    button.addEventListener("click", async () => {
      const paper = result.papers[Number(button.dataset.addResult)];
      await createWorkspacePaper(workspaceId, {
        title: paper.title,
        authors: paper.authors || [],
        published_date: paper.published_date,
        source: paper.provider || paper.source,
        abstract: paper.abstract,
        url: paper.url || paper.pdf_url,
        doi: paper.doi,
        citation_count: paper.citation_count || 0,
        tags: paper.tags || [],
        is_selected: true
      });
      await renderPapers(workspaceId);
    });
  });
}

function paperCard(paper, workspaceId) {
  const status = derivePaperStatus(paper, [], []);
  return `
    <article class="card stack">
      <a class="paper-title" href="#/workspaces/${workspaceId}/papers/${paper.id}">${escapeHtml(paper.title)}</a>
      <p class="muted">${escapeHtml((paper.authors || []).slice(0, 4).join("，") || "作者未知")} ${paper.published_date ? `· ${escapeHtml(paper.published_date)}` : ""}</p>
      <p class="muted">${nl2br(paper.abstract || "暂无摘要。")}</p>
      <div class="toolbar">${badge(status.indexStatus)}<span class="badge">${escapeHtml(paper.source || "来源未知")}</span><span class="badge">引用 ${paper.citation_count || 0}</span></div>
    </article>`;
}

function tabButton(id, label) {
  return `<button class="tab ${state.activeTab === id ? "active" : ""}" data-tab="${id}">${label}</button>`;
}

function badge(status) {
  return `<span class="badge ${status}">${formatStatusLabel(status)}</span>`;
}

function metric(label, value) {
  return `<div class="card"><div class="muted">${escapeHtml(label)}</div><h3>${escapeHtml(value)}</h3></div>`;
}

function header(title, description, action = "") {
  return `
    <section class="section-header">
      <div>
        <h1>${escapeHtml(title)}</h1>
        <p class="muted">${escapeHtml(description)}</p>
      </div>
      ${action}
    </section>`;
}
