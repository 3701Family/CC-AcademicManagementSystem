import { html, renderHtml } from "../../core/dom.js";
import { formatDateTime, formatPercent, formatScore } from "../../core/formatter.js";
import { events, EVENTS } from "../../core/events.js";
import { icon } from "../../components/icon.js";
import { createFilterBar } from "../../components/filter-bar.js";
import { renderDataTable } from "../../components/data-table.js";
import { renderTableFooter } from "../../components/pagination.js";
import { renderErrorPanel } from "../../components/error-state.js";
import { createChartCard } from "../../components/chart-card.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { confirmAction } from "../../components/confirm-dialog.js";
import { tableSkeleton } from "../../components/skeleton.js";
import { toast } from "../../components/toast.js";
import { setSearchableSelectValues } from "../../components/searchable-select.js";
import { fetchAllAdmin, filterPayload } from "../admin/admin-kit.js";
import { revealLocalFile } from "../../core/desktop.js";

export async function getReportContext(ctx) {
  const { app } = ctx;
  const { session } = app;
  let semester = session.semester;
  if (!semester) {
    try {
      semester = await app.api.call("admin", "get_current_semester", {});
      session.setSemester(semester);
    } catch {
      semester = null;
    }
  }
  let semesterItems = [];
  if (session.hasPermission("teaching.semester.manage")) {
    try {
      semesterItems = await fetchAllAdmin(ctx, "list_semesters");
    } catch {
      semesterItems = [];
    }
  }
  if (!semesterItems.length && semester) semesterItems = [semester];
  const semesterOptions = semesterItems.map((item) => ({
    value: String(item.semester_id),
    label: `${item.academic_year} 第${item.term}学期（${item.semester_code}）${item.is_current ? " · 当前" : ""}`,
  }));
  let colleges = [];
  if (session.hasPermission("org.college.manage")) {
    try {
      colleges = (await fetchAllAdmin(ctx, "list_colleges")).map((item) => ({ value: String(item.college_id), label: item.college_name }));
    } catch {
      colleges = [];
    }
  }
  let teachers = [];
  if (session.hasPermission("org.teacher.manage")) {
    try {
      teachers = (await fetchAllAdmin(ctx, "list_teachers")).map((item) => ({ value: String(item.teacher_id), label: `${item.full_name || "未命名教师"}（${item.employee_no}）` }));
    } catch {
      teachers = [];
    }
  }
  return {
    semester,
    semesterOptions,
    colleges,
    teachers,
    canExport: session.hasPermission("reporting.export"),
  };
}

export function semesterFilter(reportCtx) {
  return {
    name: "semester_id",
    label: "学期",
    type: "select",
    valueType: "number",
    placeholder: reportCtx.semesterOptions.length ? "请选择学期" : "暂无可用学期",
    options: reportCtx.semesterOptions,
    required: true,
    searchable: true,
  };
}

export function collegeFilter(reportCtx, extra = {}) {
  if (!reportCtx.colleges.length) return null;
  return { name: "college_id", label: "学院", type: "select", valueType: "number", placeholder: "全部学院", options: reportCtx.colleges, searchable: true, ...extra };
}

export function teacherFilter(reportCtx) {
  if (!reportCtx.teachers.length) return null;
  return { name: "teacher_id", label: "教师", type: "select", valueType: "number", placeholder: "全部教师", options: reportCtx.teachers, searchable: true };
}

export function openReportRecord({ title, subtitle = "", fields = [], note = "" }) {
  openDrawer({
    title,
    subtitle,
    body: html`
      <div class="stack">
        <dl class="description-list">
          ${fields.map(
            ([label, value, spanAll = false]) => html`<div class="description-item ${spanAll ? "span-all" : ""}"><dt>${label}</dt><dd>${value === null || value === undefined || value === "" ? "—" : value}</dd></div>`,
          )}
        </dl>
        ${note ? html`<div class="callout">${icon("info", 16)}<div>${note}</div></div>` : ""}
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

function reportStatus(row) {
  return row.status || row.offering_status || "—";
}

/**
 * Shared report shell: filters + export + KPI summary + chart/table + pagination.
 * The same result collection feeds the cards, chart modes and table.
 */
export async function renderReportPage(ctx, config) {
  const { app } = ctx;
  const reportCtx = await getReportContext(ctx);
  const filters = config.buildFilters(reportCtx).filter(Boolean);
  const defaults = {
    ...(reportCtx.semester ? { semester_id: String(reportCtx.semester.semester_id) } : {}),
    ...(config.defaults || {}),
  };
  let query = { ...defaults, ...ctx.query };
  if (!query.semester_id && reportCtx.semester) query.semester_id = String(reportCtx.semester.semester_id);
  ctx.setQuery(query);
  const pageSize = config.pageSize || 12;
  const paginated = config.paginated !== false;
  let data = null;
  let rows = [];
  let loading = false;
  let activeChart = null;
  let lastExport = null;
  let columns = typeof config.columns === "function" ? await config.columns(reportCtx) : config.columns;
  const pageTitle = config.title;

  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">${config.eyebrow || "Reporting"}</span>
        <h1 class="page-title">${pageTitle}</h1>
        <p class="page-desc">${config.description || ""}</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-report-task-center>${icon("inbox", 15)}任务中心</button>
        ${config.canExport(reportCtx) ? html`<button class="btn btn-secondary" type="button" data-report-export>${icon("download", 15)}导出当前报表</button>` : ""}
        <button class="btn btn-primary" type="button" data-report-refresh>${icon("refresh", 15)}刷新报表</button>
      </div>
    </div>
    ${!reportCtx.semester?.semester_id
      ? html`<div class="callout warning">${icon("warning", 16)}<div>系统中尚未设置当前学期。请联系教务管理员在学期管理中设置当前学期后再查看报表。</div></div>`
      : html`
          <div data-report-filter></div>
          <div data-export-result></div>
          <div data-report-content></div>
        `}
  `);
  const filterHost = root.querySelector("[data-report-filter]");
  const contentHost = root.querySelector("[data-report-content]");
  const exportHost = root.querySelector("[data-export-result]");

  root.querySelector("[data-report-task-center]").addEventListener("click", () => app.taskCenter.open());
  root.querySelector("[data-report-refresh]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    await load(true);
    if (button.isConnected) {
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  });

  if (!reportCtx.semester?.semester_id) return root;

  const filterControl = createFilterBar({
    fields: filters,
    values: query,
    onSubmit: (values) => {
      query = { ...values, page: "1" };
      if (!paginated) delete query.page;
      ctx.setQuery(query);
      load(false);
    },
    onReset: () => {
      query = { ...defaults };
      ctx.setQuery(query);
      filterControl.form.querySelectorAll("select").forEach((select) => {
        const name = select.name;
        if (query[name] !== undefined) select.value = String(query[name]);
      });
      setSearchableSelectValues(filterControl.form, query);
      filterControl.form.querySelectorAll('input[type="search"], input[name="building"]').forEach((input) => {
        input.value = query[input.name] ?? "";
      });
      load(false);
    },
  });
  filterHost.replaceWith(filterControl.element);

  function openDetail(row, title = config.rowTitle?.(row) || pageTitle) {
    if (!config.rowDetail) return;
    const detail = config.rowDetail(row, reportCtx);
    openReportRecord({ title: detail.title || title, subtitle: detail.subtitle || "", fields: detail.fields || [], note: detail.note || "" });
  }

  const tableColumns = () => {
    const cols = [...columns];
    if (config.rowDetail) {
      cols.push({
        label: "操作",
        className: "actions-cell",
        render: (row) => html`<button class="btn btn-ghost btn-sm" type="button" data-report-row-detail>${icon("eye", 14)}详情</button>`,
      });
    }
    return cols;
  };

  function draw() {
    if (!contentHost) return;
    activeChart?.destroy();
    activeChart = null;
    const summary = config.summary ? config.summary(rows, data, reportCtx) : [];
    const chartSpec = config.chart ? config.chart(rows, data, reportCtx) : null;
    contentHost.innerHTML = renderHtml(html`
      <div class="stack">
        ${summary.length ? html`<div class="kpi-grid">${summary}</div>` : ""}
        ${chartSpec ? html`<div data-report-chart></div>` : ""}
        <section class="card">
          <div class="card-header">
            <div><div class="card-title">${config.listTitle || "报表明细"}</div><div class="card-subtitle">${config.listSubtitle?.(data, reportCtx) || `当前条件共 ${data?.total ?? rows.length} 条记录`}</div></div>
          </div>
          <div class="card-body" data-report-table></div>
        </section>
      </div>
    `);
    const tableHost = contentHost.querySelector("[data-report-table]");
    tableHost.appendChild(
      renderDataTable({
        columns: tableColumns(),
        rows,
        rowKey: config.rowKey,
        onRowClick: config.rowDetail ? (row) => openDetail(row) : null,
        emptyTitle: config.emptyTitle || "暂无报表数据",
        emptyDescription: config.emptyDescription || "当前筛选条件下没有可展示的报表记录。",
      }),
    );
    if (config.rowDetail) {
      tableHost.addEventListener("click", (event) => {
        const button = event.target.closest("[data-report-row-detail]");
        if (!button) return;
        const tr = button.closest("tr[data-row-index]");
        const row = rows[Number(tr?.dataset.rowIndex)];
        if (row) openDetail(row);
      });
    }
    if (paginated) {
      tableHost.appendChild(
        renderTableFooter({
          page: data.page,
          pageSize: data.page_size,
          total: data.total,
          onChange: (next) => {
            query = { ...query, page: String(next) };
            ctx.setQuery(query);
            app.shell?.pageScroll.scrollTo({ top: 0, behavior: "smooth" });
            load(false);
          },
        }),
      );
    } else {
      const footer = document.createElement("div");
      footer.className = "table-footer";
      footer.innerHTML = renderHtml(html`<span class="table-count">共 ${rows.length} 条记录</span><span class="text-small muted">${config.footNote || "按当前筛选条件返回"}</span>`);
      tableHost.appendChild(footer);
    }

    if (chartSpec) {
      const chartHost = contentHost.querySelector("[data-report-chart]");
      const chart = createChartCard({
        title: chartSpec.title,
        subtitle: chartSpec.subtitle,
        modes: chartSpec.modes || ["bar", "table"],
        defaultMode: chartSpec.defaultMode || (chartSpec.modes || ["bar"])[0],
        labels: chartSpec.labels || {},
        height: chartSpec.height || "short",
        empty: Boolean(chartSpec.empty),
        emptyTitle: chartSpec.emptyTitle || "暂无可视化数据",
        emptyDescription: chartSpec.emptyDescription || "当前筛选条件下没有可绘制的数据。",
        buildOption: chartSpec.buildOption,
        table: {
          columns,
          rows,
          rowKey: config.rowKey,
          onRowClick: config.rowDetail ? (row) => openDetail(row) : null,
        },
        onItemClick: (params) => {
          const targetRow = chartSpec.clickRows ? chartSpec.clickRows[params.dataIndex] : rows[params.dataIndex];
          if (targetRow) openDetail(targetRow, chartSpec.clickTitle || chartSpec.title);
        },
      });
      chartHost.replaceWith(chart.element);
      activeChart = chart;
    }
  }

  async function load(force = false) {
    if (!contentHost || loading) return;
    loading = true;
    let reloadRequested = false;
    if (!data) {
      const wrap = document.createElement("div");
      wrap.className = "loading-panel";
      const card = document.createElement("div");
      card.className = "loading-table";
      card.appendChild(tableSkeleton(Math.max(columns.length, 6), 6));
      wrap.appendChild(card);
      contentHost.replaceChildren(wrap);
    }
    try {
      const payload = filterPayload(filters, query);
      if (paginated) {
        const page = Math.max(1, Number(query.page) || 1);
        payload.page = { page, page_size: pageSize };
        const result = await app.api.read(config.facade, config.method, payload, { force });
        const totalPages = Math.max(1, Math.ceil((result.total ?? 0) / (result.page_size ?? pageSize)));
        if (page > totalPages) {
          query = { ...query, page: String(totalPages) };
          ctx.setQuery(query);
          reloadRequested = true;
          return;
        }
        data = result;
        rows = result.items ?? [];
        if (config.onLoaded) config.onLoaded(result, reportCtx);
      } else {
        const result = await app.api.read(config.facade, config.method, payload, { force });
        rows = Array.isArray(result) ? result : result?.items ?? [];
        data = { items: rows, total: rows.length, page: 1, page_size: rows.length };
      }
      draw();
    } catch (error) {
      contentHost.replaceChildren(renderErrorPanel(error, { onRetry: () => load(true), compact: false }));
    } finally {
      loading = false;
      if (reloadRequested) load(force);
    }
  }

  const exportButton = root.querySelector("[data-report-export]");
  exportButton?.addEventListener("click", async () => {
    const payload = config.exportPayload(query, reportCtx);
    const semesterLabel = reportCtx.semesterOptions.find((item) => Number(item.value) === Number(payload.semester_id))?.label || "当前学期";
    const accepted = await confirmAction({
      title: "导出当前报表？",
      message: "后端会按当前筛选条件生成 CSV 文件并创建导出任务，导出完成后可在任务中心查看任务编号与文件路径。",
      details: html`报表：<strong>${pageTitle}</strong><br />学期：${semesterLabel}<br />报表类型：<span class="mono">${payload.report_type}</span>${payload.college_id ? html`<br />学院筛选：#${payload.college_id}` : ""}${payload.teacher_id ? html`<br />教师筛选：#${payload.teacher_id}` : ""}${payload.building ? html`<br />教学楼：${payload.building}` : ""}${payload.limit ? html`<br />返回条数：${payload.limit}` : ""}`,
      confirmText: "创建导出任务",
      iconName: "download",
    });
    if (!accepted) return;
    exportButton.disabled = true;
    exportButton.classList.add("is-loading");
    try {
      const result = await app.api.call(config.facade, config.exportMethod, payload);
      lastExport = result;
      events.emit(EVENTS.TASK_UPDATED, { source: config.reportType || config.method });
      const localCombinedFile = app.config.mode !== "frontend" && result.file_path && window.pywebview?.api?.reveal_file;
      exportHost.innerHTML = renderHtml(html`
        <div class="callout success">
          ${icon("check-circle", 16)}
          <div>
            <strong>导出任务 #${result.task_id} 已完成</strong>：生成 ${result.row_count} 行数据，文件路径 <span class="mono">${result.file_path || "—"}</span>。
            <button class="btn btn-link" type="button" data-open-task-center>在任务中心查看</button>
            ${localCombinedFile ? html`<button class="btn btn-link" type="button" data-reveal-export>打开所在文件夹</button>` : ""}
            ${app.config.mode === "frontend" ? html`<span class="text-small muted">独立前端模式下文件生成在后端主机。</span>` : ""}
          </div>
        </div>
      `);
      exportHost.querySelector("[data-open-task-center]")?.addEventListener("click", () => app.taskCenter.open());
      exportHost.querySelector("[data-reveal-export]")?.addEventListener("click", async () => {
        const response = await revealLocalFile(result.file_path);
        if (!response?.ok) toast.error("无法打开文件位置", response?.message || "文件可能已被移动。");
      });
      toast.success("报表已导出", `任务 #${result.task_id} · ${result.row_count} 行${result.file_path ? ` · ${result.file_path}` : ""}`);
    } catch (error) {
      toast.error(error);
    } finally {
      exportButton.disabled = false;
      exportButton.classList.remove("is-loading");
    }
  });

  ctx.onCleanup(() => {
    activeChart?.destroy();
    activeChart = null;
  });
  await load(true);
  return root;
}

export { formatDateTime, formatPercent, formatScore, reportStatus };
