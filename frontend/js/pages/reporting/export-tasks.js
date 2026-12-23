import { html, renderHtml } from "../../core/dom.js";
import { formatDateTime } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { createFilterBar } from "../../components/filter-bar.js";
import { renderDataTable } from "../../components/data-table.js";
import { renderTableFooter } from "../../components/pagination.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { statusBadge } from "../../components/status-badge.js";
import { tableSkeleton } from "../../components/skeleton.js";

const STATUS_OPTIONS = ["pending", "running", "completed", "failed", "cancelled"].map((value) => ({
  value,
  label: { pending: "待处理", running: "执行中", completed: "已完成", failed: "失败", cancelled: "已取消" }[value],
}));

function openTaskDetail(task) {
  openDrawer({
    title: `导出任务 #${task.task_id}`,
    subtitle: `${task.task_type} · ${formatDateTime(task.created_at)}`,
    wide: true,
    body: html`
      <div class="stack">
        <div class="stat-strip">
          <div><span>任务状态</span><strong style="font-size:15px">${statusBadge(task.status)}</strong></div>
          <div><span>任务编号</span><strong>#${task.task_id}</strong></div>
          <div><span>报表类型</span><strong style="font-size:15px">${task.task_type}</strong></div>
        </div>
        <dl class="description-list">
          <div class="description-item"><dt>请求账号</dt><dd>${task.requested_by ? `账号 #${task.requested_by}` : "—"}</dd></div>
          <div class="description-item"><dt>创建时间</dt><dd>${formatDateTime(task.created_at)}</dd></div>
          <div class="description-item"><dt>完成时间</dt><dd>${formatDateTime(task.completed_at)}</dd></div>
          <div class="description-item"><dt>错误信息</dt><dd>${task.error_message || "—"}</dd></div>
          <div class="description-item span-all"><dt>导出文件路径</dt><dd class="mono">${task.file_path || "—"}</dd></div>
        </dl>
        <section>
          <div class="section-title"><h3>任务参数</h3><span>params_json</span></div>
          <pre class="detail-code">${task.params_json || "（无参数）"}</pre>
        </section>
        <div class="callout">${icon("info", 16)}<div>导出任务由后端报表导出接口创建并完成。本页面只读展示任务记录，不直接操作服务器文件。</div></div>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

export async function render(ctx) {
  const { app } = ctx;
  const { session } = app;
  const root = document.createElement("div");
  root.className = "stack";
  if (!session.hasPermission("system.export.manage")) {
    root.innerHTML = renderHtml(html`
      <div class="page-head">
        <div class="page-head-main">
          <span class="eyebrow">Reporting center</span>
          <h1 class="page-title">导出任务</h1>
          <p class="page-desc">查看报表导出任务的状态、文件路径与任务参数。</p>
        </div>
      </div>
      <div class="callout warning">${icon("warning", 16)}<div>当前账号没有导出任务管理权限（<span class="mono">system.export.manage</span>），因此无法查看后台导出任务列表。如需查看，请联系管理员授权；你仍然可以在有导出权限的报表页面发起导出。</div></div>
    `);
    return root;
  }
  let query = { ...ctx.query };
  let data = null;
  let loading = false;
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Reporting center</span>
        <h1 class="page-title">导出任务</h1>
        <p class="page-desc">查看报表 CSV 导出任务的状态、文件路径与参数。导出由后端异步化记录，任务中心会统一展示导出、备份、清理与恢复状态。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-open-task-center>${icon("inbox", 15)}打开任务中心</button>
        <button class="btn btn-primary" type="button" data-export-tasks-refresh>${icon("refresh", 15)}刷新任务</button>
      </div>
    </div>
    <div data-export-filter></div>
    <div data-export-tasks-body></div>
  `);
  const filterHost = root.querySelector("[data-export-filter]");
  const body = root.querySelector("[data-export-tasks-body]");
  const filter = createFilterBar({
    fields: [{ name: "status", label: "任务状态", type: "select", placeholder: "全部状态", options: STATUS_OPTIONS }],
    values: query,
    onSubmit: (values) => {
      query = { ...values, page: "1" };
      ctx.setQuery(query);
      load(false);
    },
    onReset: () => {
      query = { page: "1" };
      ctx.setQuery(query);
      load(false);
    },
  });
  filterHost.replaceWith(filter.element);
  root.querySelector("[data-open-task-center]").addEventListener("click", () => app.taskCenter.open());

  function draw() {
    const card = document.createElement("section");
    card.className = "card";
    card.innerHTML = renderHtml(html`
      <div class="card-header">
        <div><div class="card-title">导出任务列表</div><div class="card-subtitle">当前条件共 ${data.total} 条任务记录</div></div>
      </div>
      <div class="card-body" data-export-table></div>
    `);
    const host = card.querySelector("[data-export-table]");
    host.appendChild(
      renderDataTable({
        columns: [
          { label: "任务", render: (row) => html`<span class="cell-main">导出任务 #${row.task_id}</span><span class="cell-sub mono">${row.task_type}</span>` },
          { label: "状态", render: (row) => statusBadge(row.status) },
          { label: "请求账号", render: (row) => (row.requested_by ? `#${row.requested_by}` : "—") },
          { label: "创建时间", render: (row) => formatDateTime(row.created_at) },
          { label: "完成时间", render: (row) => formatDateTime(row.completed_at) },
          { label: "文件 / 错误", render: (row) => (row.file_path ? html`<span class="cell-sub mono" style="word-break:break-all">${row.file_path}</span>` : row.error_message ? html`<span class="text-danger text-small">${row.error_message}</span>` : html`<span class="muted">—</span>`) },
        ],
        rows: data.items ?? [],
        rowKey: (row) => row.task_id,
        onRowClick: openTaskDetail,
        emptyTitle: "暂无导出任务",
        emptyDescription: "在报表页面点击“导出当前报表”后，后端会生成任务记录并显示在这里。",
      }),
    );
    host.appendChild(
      renderTableFooter({
        page: data.page,
        pageSize: data.page_size,
        total: data.total,
        onChange: (next) => {
          query = { ...query, page: String(next) };
          ctx.setQuery(query);
          load(false);
        },
      }),
    );
    body.replaceChildren(card);
  }

  async function load(force = false) {
    if (loading) return;
    loading = true;
    let reload = false;
    if (!data) {
      const card = document.createElement("section");
      card.className = "card";
      const inner = document.createElement("div");
      inner.className = "card-body";
      inner.appendChild(tableSkeleton(6, 6));
      card.appendChild(inner);
      body.replaceChildren(card);
    }
    try {
      const page = Math.max(1, Number(query.page) || 1);
      const payload = { page: { page, page_size: 12 }, ...(query.status ? { status: query.status } : {}) };
      const result = await app.api.call("system", "list_export_tasks", payload);
      const totalPages = Math.max(1, Math.ceil((result.total ?? 0) / (result.page_size ?? 12)));
      if (page > totalPages) {
        query = { ...query, page: String(totalPages) };
        ctx.setQuery(query);
        reload = true;
        return;
      }
      data = result;
      draw();
    } catch (error) {
      body.innerHTML = renderHtml(html`<div class="callout warning">${icon("warning", 16)}<div>导出任务加载失败：${error?.message || "请稍后重试"}</div></div>`);
    } finally {
      loading = false;
      if (reload) load(force);
    }
  }

  root.querySelector("[data-export-tasks-refresh]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    await load(true);
    if (button.isConnected) {
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  });
  load(true);
  return root;
}
