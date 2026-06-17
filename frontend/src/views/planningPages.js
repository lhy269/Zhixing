import { createAlignment, listAlignments } from "../api/alignment.js";
import { createCodeContext, createCodePlan, listCodeContexts, listCodePlans } from "../api/code.js";
import { createTaskPlan, listTaskPlans, updateTaskItemStatus } from "../api/tasks.js";
import { escapeHtml, nl2br } from "../utils/html.js";
import {
  alignmentSections,
  codePlanSummary,
  latestItem,
  taskStatusLabel
} from "../utils/planning.js";

export async function renderAlignmentPage({ app, shell, header, workspaceId, rerender }) {
  const data = await listAlignments(workspaceId).catch(() => ({ alignments: [], total: 0 }));
  const latest = latestItem(data.alignments);

  app.innerHTML = shell(
    `
      ${header("项目对齐", "结合当前工作区目标、论文笔记和关键问答，判断哪些内容值得借鉴、哪些不适合继续投入。", `<button class="button" id="generate-alignment">生成对齐分析</button>`)}
      <section class="grid-2">
        <div class="stack">
          ${latest ? alignmentDetail(latest) : `<div class="empty">还没有项目对齐分析。请先确保已有论文笔记，再生成对齐分析。</div>`}
        </div>
        <aside class="stack">
          <div class="card">
            <h2>分析维度</h2>
            <p class="muted">可借鉴点、不适合点、扩展方向、潜在风险、下一步优先级。</p>
          </div>
          <div class="card stack">
            <h2>历史记录</h2>
            ${data.alignments.map((item) => historyCard(item.overall_summary, item.created_at, `${item.paper_count || 0} 篇论文`)).join("") || `<div class="empty">暂无历史记录。</div>`}
          </div>
        </aside>
      </section>
    `,
    { name: "alignment", workspaceId }
  );

  document.getElementById("generate-alignment").addEventListener("click", async () => {
    setButtonBusy("generate-alignment", "生成中...");
    await createAlignment(workspaceId);
    await rerender();
  });
}

export async function renderTasksPage({ app, shell, header, workspaceId, rerender }) {
  const data = await listTaskPlans(workspaceId).catch(() => ({ plans: [], total: 0 }));
  const latest = latestItem(data.plans);

  app.innerHTML = shell(
    `
      ${header("任务拆解", "把项目对齐后的判断转成可执行任务，明确输入、输出、风险和验收标准。", `<button class="button" id="generate-tasks">生成任务计划</button>`)}
      <section class="grid-2">
        <div class="stack">
          ${latest ? taskPlanDetail(latest) : `<div class="empty">还没有任务计划。建议先生成项目对齐分析，再拆解下一步任务。</div>`}
        </div>
        <aside class="stack">
          <div class="card">
            <h2>状态说明</h2>
            <p class="muted">任务状态支持待处理、进行中、已完成。状态会写回后端。</p>
          </div>
          <div class="card stack">
            <h2>历史计划</h2>
            ${data.plans.map((plan) => historyCard(plan.title, plan.created_at, `${plan.items?.length || 0} 个任务`)).join("") || `<div class="empty">暂无历史计划。</div>`}
          </div>
        </aside>
      </section>
    `,
    { name: "tasks", workspaceId }
  );

  document.getElementById("generate-tasks").addEventListener("click", async () => {
    setButtonBusy("generate-tasks", "生成中...");
    await createTaskPlan(workspaceId);
    await rerender();
  });

  document.querySelectorAll("[data-task-status]").forEach((button) => {
    button.addEventListener("click", async () => {
      const { planId, itemId, status } = button.dataset;
      await updateTaskItemStatus(workspaceId, planId, itemId, status);
      await rerender();
    });
  });
}

export async function renderCodePage({ app, shell, header, workspaceId, rerender }) {
  const [contexts, plans, taskPlans] = await Promise.all([
    listCodeContexts(workspaceId).catch(() => ({ contexts: [], total: 0 })),
    listCodePlans(workspaceId).catch(() => ({ plans: [], total: 0 })),
    listTaskPlans(workspaceId).catch(() => ({ plans: [], total: 0 }))
  ]);
  const latestContext = latestItem(contexts.contexts);
  const latestPlan = latestItem(plans.plans);

  app.innerHTML = shell(
    `
      ${header("代码规划", "粘贴代码目录树和关键文件，让系统生成代码上下文摘要，再转成 Claude Code / Cursor 可用提示词。")}
      <section class="code-layout">
        <div class="stack">
          <form class="card stack" id="code-context-form">
            <div class="card-heading"><h2>代码上下文分析</h2><span class="badge">${contexts.total || 0} 条上下文</span></div>
            <label class="field"><span>标题</span><input name="title" value="当前项目代码上下文" /></label>
            <label class="field"><span>目录树</span><textarea name="directory_tree" placeholder="src/&#10;  app.py&#10;  services/"></textarea></label>
            <label class="field"><span>关键文件路径</span><input name="file_path" placeholder="src/main.py" /></label>
            <label class="field"><span>关键文件内容</span><textarea name="file_content" placeholder="粘贴一个关键文件内容，可留空。"></textarea></label>
            <label class="field"><span>补充说明</span><textarea name="description" placeholder="说明当前项目结构、目标或你关心的模块。"></textarea></label>
            <button class="button" type="submit">分析代码上下文</button>
            <div id="code-context-status"></div>
          </form>
          ${latestContext ? codeContextDetail(latestContext) : ""}
        </div>
        <div class="stack">
          <form class="card stack" id="code-plan-form">
            <div class="card-heading"><h2>生成实现提示词</h2><span class="badge">${plans.total || 0} 条规划</span></div>
            <label class="field">
              <span>关联任务计划</span>
              <select name="task_plan_id">
                <option value="">不关联任务计划</option>
                ${taskPlans.plans.map((plan) => `<option value="${plan.id}">${escapeHtml(plan.title)}</option>`).join("")}
              </select>
            </label>
            <label class="field">
              <span>关联代码上下文</span>
              <select name="code_context_id">
                <option value="">不关联代码上下文</option>
                ${contexts.contexts.map((context) => `<option value="${context.id}">${escapeHtml(context.title)}</option>`).join("")}
              </select>
            </label>
            <label class="field"><span>实现要求</span><textarea name="requirements" placeholder="例如：只实现 baseline 评估脚本，不修改训练流程。"></textarea></label>
            <button class="button" type="submit">生成代码规划</button>
            <div id="code-plan-status"></div>
          </form>
          ${latestPlan ? codePlanDetail(latestPlan) : `<div class="empty">还没有代码规划。建议先录入代码上下文，再生成实现提示词。</div>`}
        </div>
      </section>
    `,
    { name: "code", workspaceId }
  );

  document.getElementById("code-context-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const keyFilePath = form.get("file_path").toString().trim();
    const keyFileContent = form.get("file_content").toString();
    setInlineStatus("code-context-status", "分析中...");
    await createCodeContext(workspaceId, {
      title: form.get("title").toString(),
      directory_tree: form.get("directory_tree").toString(),
      key_files: keyFilePath ? [{ path: keyFilePath, content: keyFileContent }] : [],
      description: form.get("description").toString()
    });
    await rerender();
  });

  document.getElementById("code-plan-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setInlineStatus("code-plan-status", "生成中...");
    await createCodePlan(workspaceId, {
      task_plan_id: form.get("task_plan_id").toString() || null,
      code_context_id: form.get("code_context_id").toString() || null,
      requirements: form.get("requirements").toString()
    });
    await rerender();
  });
}

function alignmentDetail(alignment) {
  return `
    <article class="card stack">
      <div class="card-heading">
        <div><h2>最新对齐分析</h2><p class="muted">${escapeHtml(alignment.overall_summary || "")}</p></div>
        <span class="badge">${alignment.paper_count || 0} 篇论文</span>
      </div>
      <div class="planning-grid">
        ${alignmentSections(alignment).map((section) => planningSection(section.label, section.items)).join("")}
      </div>
    </article>`;
}

function planningSection(label, items) {
  return `
    <section class="planning-section">
      <h3>${escapeHtml(label)}</h3>
      ${items?.length ? items.map((item) => `<article class="mini-card"><b>${escapeHtml(item.title)}</b><p class="muted">${nl2br(item.description)}</p></article>`).join("") : `<p class="muted">暂无内容。</p>`}
    </section>`;
}

function taskPlanDetail(plan) {
  return `
    <article class="card stack">
      <div class="card-heading">
        <div><h2>${escapeHtml(plan.title)}</h2><p class="muted">${escapeHtml(plan.description || "暂无说明。")}</p></div>
        <span class="badge">${plan.items?.length || 0} 个任务</span>
      </div>
      <div class="task-list">
        ${(plan.items || []).map((item) => taskItem(plan.id, item)).join("") || `<div class="empty">该计划暂无任务项。</div>`}
      </div>
    </article>`;
}

function taskItem(planId, item) {
  return `
    <article class="task-item">
      <div class="task-head">
        <div><b>${escapeHtml(item.title)}</b><p class="muted">${nl2br(item.description || "")}</p></div>
        <span class="badge status-${escapeHtml(item.status)}">${taskStatusLabel(item.status)}</span>
      </div>
      <div class="task-meta">
        <span>输入：${escapeHtml(item.input_info || "未说明")}</span>
        <span>输出：${escapeHtml(item.output_info || "未说明")}</span>
        <span>风险：${escapeHtml(item.risks || "未说明")}</span>
        <span>验收：${escapeHtml(item.acceptance_criteria || "未说明")}</span>
      </div>
      <div class="toolbar">
        ${["pending", "in_progress", "completed"].map((status) => `<button class="button-secondary" data-task-status="${status}" data-plan-id="${planId}" data-item-id="${item.id}">${taskStatusLabel(status)}</button>`).join("")}
      </div>
    </article>`;
}

function codeContextDetail(context) {
  const analysis = context.analysis_result || {};
  return `
    <article class="card stack">
      <div class="card-heading"><h2>最新代码上下文</h2><span class="badge">${escapeHtml(context.title)}</span></div>
      <p class="muted">${nl2br(analysis.architecture || context.description || "暂无架构摘要。")}</p>
      ${(analysis.modules || []).map((module) => `<div class="mini-card"><b>${escapeHtml(module.name || module.module || "模块")}</b><p class="muted">${escapeHtml(module.description || module.responsibility || "")}</p></div>`).join("")}
      ${(analysis.suggestions || []).length ? `<h3>建议</h3>${analysis.suggestions.map((item) => `<p class="muted">${escapeHtml(item)}</p>`).join("")}` : ""}
    </article>`;
}

function codePlanDetail(plan) {
  const summary = codePlanSummary(plan);
  return `
    <article class="card stack">
      <div class="card-heading">
        <div><h2>${escapeHtml(plan.title)}</h2><p class="muted">${escapeHtml(plan.description || "暂无说明。")}</p></div>
        <span class="badge">${summary.files} 文件 · ${summary.steps} 步</span>
      </div>
      <h3>文件级建议</h3>
      ${(plan.file_suggestions || []).map((file) => `<div class="mini-card"><b>${escapeHtml(file.action)} ${escapeHtml(file.file_path)}</b><p class="muted">${nl2br(file.description)}</p>${(file.key_changes || []).map((item) => `<p class="muted">- ${escapeHtml(item)}</p>`).join("")}</div>`).join("") || `<p class="muted">暂无文件建议。</p>`}
      <h3>实现步骤</h3>
      ${(plan.implementation_steps || []).map((step) => `<div class="mini-card"><b>${step.step_number}. ${escapeHtml(step.title)}</b><p class="muted">${nl2br(step.description)}</p></div>`).join("") || `<p class="muted">暂无实现步骤。</p>`}
      ${promptBlock("Claude Code Prompt", plan.claude_code_prompt)}
      ${promptBlock("Cursor Prompt", plan.cursor_prompt)}
    </article>`;
}

function promptBlock(title, prompt) {
  if (!prompt) return "";
  return `<details class="prompt-block"><summary>${escapeHtml(title)}</summary><pre>${escapeHtml(prompt)}</pre></details>`;
}

function historyCard(title, createdAt, meta) {
  return `<article class="history-item"><b>${escapeHtml(title || "未命名记录")}</b><span class="muted">${createdAt ? new Date(createdAt).toLocaleString() : ""} · ${escapeHtml(meta || "")}</span></article>`;
}

function setInlineStatus(id, message) {
  const target = document.getElementById(id);
  if (target) target.innerHTML = `<div class="loading">${escapeHtml(message)}</div>`;
}

function setButtonBusy(id, label) {
  const button = document.getElementById(id);
  if (!button) return;
  button.disabled = true;
  button.textContent = label;
}
