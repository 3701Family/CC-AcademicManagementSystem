import { html, renderHtml } from "../../core/dom.js";
import { cache } from "../../core/cache.js";
import { formatDate } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { renderDataTable } from "../../components/data-table.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { openFormDialog } from "../../components/form-panel.js";
import { confirmAction } from "../../components/confirm-dialog.js";
import { statusBadge } from "../../components/status-badge.js";
import { tableSkeleton } from "../../components/skeleton.js";
import { toast } from "../../components/toast.js";
import { fetchAllAdmin, numberField, textField } from "./admin-kit.js";

const STATUS_LABELS = { planned: "计划中", active: "进行中", closed: "已关闭", archived: "已归档" };
const STATUS_TRANSITIONS = {
  planned: ["active"],
  active: ["closed"],
  closed: ["archived"],
  archived: [],
};

const TERM_OPTIONS = [
  { value: "1", label: "第一学期" },
  { value: "2", label: "第二学期" },
];

function semesterFields() {
  return [
    textField("学期编码", "semester_code", { placeholder: "例如 2026-2027-1" }),
    textField("学年", "academic_year", { placeholder: "例如 2026-2027" }),
    { name: "term", label: "学期", type: "select", required: true, placeholder: false, options: TERM_OPTIONS, default: "1" },
    { name: "start_date", label: "开始日期", type: "date", required: true },
    { name: "end_date", label: "结束日期", type: "date", required: true },
    { name: "selection_start", label: "选课开始日期", type: "date", required: false, help: "与选课结束日期同时填写或同时留空" },
    { name: "selection_end", label: "选课结束日期", type: "date", required: false },
    { name: "grade_entry_start", label: "成绩录入开始日期", type: "date", required: false },
    { name: "grade_entry_end", label: "成绩录入结束日期", type: "date", required: false },
    { name: "is_current", label: "创建后设为当前学期", type: "checkbox", default: false, span: "all", help: "一个学期设为当前后，其他学期会自动取消当前标记。" },
  ];
}

function openSemesterDetail(row, ctx) {
  return ctx.app.api.call("admin", "get_semester", { semester_id: row.semester_id }).then((semester) => {
    openDrawer({
      title: `${semester.academic_year} 第${semester.term}学期`,
      subtitle: `${semester.semester_code} · 学期 #${semester.semester_id}`,
      body: html`
        <div class="stack">
          <div class="stat-strip">
            <div><span>学期状态</span><strong style="font-size:15px">${statusBadge(semester.status)}</strong></div>
            <div><span>当前学期</span><strong style="font-size:15px">${semester.is_current ? "是" : "否"}</strong></div>
            <div><span>学期编号</span><strong>#${semester.semester_id}</strong></div>
          </div>
          <dl class="description-list">
            <div class="description-item"><dt>学期编码</dt><dd class="mono">${semester.semester_code}</dd></div>
            <div class="description-item"><dt>学年 / 学期</dt><dd>${semester.academic_year} 第${semester.term}学期</dd></div>
            <div class="description-item"><dt>开始日期</dt><dd>${formatDate(semester.start_date)}</dd></div>
            <div class="description-item"><dt>结束日期</dt><dd>${formatDate(semester.end_date)}</dd></div>
            <div class="description-item"><dt>选课开始</dt><dd>${formatDate(semester.selection_start)}</dd></div>
            <div class="description-item"><dt>选课结束</dt><dd>${formatDate(semester.selection_end)}</dd></div>
            <div class="description-item"><dt>成绩录入开始</dt><dd>${formatDate(semester.grade_entry_start)}</dd></div>
            <div class="description-item"><dt>成绩录入结束</dt><dd>${formatDate(semester.grade_entry_end)}</dd></div>
          </dl>
          <div class="callout">${icon("info", 16)}<div>当前学期用于顶栏、课表、选课、开课与报表等全局上下文；修改它会影响依赖学期的数据范围。</div></div>
        </div>
      `,
      footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
    });
  }).catch((error) => toast.error(error));
}

export async function render(ctx) {
  const { app } = ctx;
  let semesters = [];
  let current = null;
  let loading = false;

  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Academic calendar</span>
        <h1 class="page-title">学期管理</h1>
        <p class="page-desc">维护学年学期、选课与成绩录入时间窗口，并设置全局当前学期。设置当前学期将刷新顶栏并清理依赖学期的缓存与页面状态。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-semesters-refresh>${icon("refresh", 15)}刷新学期</button>
        <button class="btn btn-primary" type="button" data-create-semester>${icon("plus", 15)}新建学期</button>
      </div>
    </div>
    <section class="card">
      <div class="card-body">
        <div class="stat-strip" data-current-semester></div>
        <div data-semesters-host style="margin-top:16px"></div>
      </div>
    </section>
  `);
  const host = root.querySelector("[data-semesters-host]");
  const currentHost = root.querySelector("[data-current-semester]");

  function draw() {
    currentHost.innerHTML = renderHtml(
      current
        ? html`
            <div><span>当前学期</span><strong style="font-size:17px">${current.academic_year} 第${current.term}学期</strong></div>
            <div><span>学期编码</span><strong style="font-size:15px" class="mono">${current.semester_code}</strong></div>
            <div><span>状态</span><strong style="font-size:16px">${STATUS_LABELS[current.status] || current.status}</strong></div>
            <div><span>日期范围</span><strong style="font-size:14px">${formatDate(current.start_date)} – ${formatDate(current.end_date)}</strong></div>
          `
        : html`<div style="flex-basis:100%"><span>当前学期</span><strong style="font-size:15px;color:var(--warning)">尚未设置当前学期</strong></div>`,
    );
    const tableWrap = document.createElement("div");
    tableWrap.appendChild(
      renderDataTable({
        columns: [
          { label: "学期", render: (row) => html`<span class="cell-main">${row.academic_year} 第${row.term}学期</span><span class="cell-sub mono">${row.semester_code} · #${row.semester_id}</span>` },
          { label: "起止日期", render: (row) => html`<span>${formatDate(row.start_date)}</span><span class="cell-sub">至 ${formatDate(row.end_date)}</span>` },
          { label: "选课窗口", render: (row) => row.selection_start || row.selection_end ? html`<span>${formatDate(row.selection_start)}</span><span class="cell-sub">至 ${formatDate(row.selection_end)}</span>` : html`<span class="muted">未设置</span>` },
          { label: "成绩录入窗口", render: (row) => row.grade_entry_start || row.grade_entry_end ? html`<span>${formatDate(row.grade_entry_start)}</span><span class="cell-sub">至 ${formatDate(row.grade_entry_end)}</span>` : html`<span class="muted">未设置</span>` },
          { label: "状态", render: (row) => statusBadge(row.status) },
          { label: "当前", render: (row) => (row.is_current ? statusBadge("active", "当前学期") : html`<span class="muted">—</span>`) },
        ],
        rows: semesters,
        rowKey: (row) => row.semester_id,
        emptyTitle: "暂无学期数据",
        emptyDescription: "点击“新建学期”创建第一个学年学期。",
      }),
    );
    // Add actions via a dedicated adjacent table is not needed; row action
    // buttons are injected using a custom column.
    const dataTable = tableWrap.querySelector("table");
    const headRow = dataTable.querySelector("thead tr");
    const actionHead = document.createElement("th");
    actionHead.textContent = "操作";
    headRow.appendChild(actionHead);
    dataTable.querySelectorAll("tbody tr").forEach((tr, index) => {
      const row = semesters[index];
      if (!row) return;
      const cell = document.createElement("td");
      cell.className = "actions-cell";
      cell.innerHTML = renderHtml(html`
        <div class="row-actions">
          <button class="btn btn-ghost btn-sm" type="button" data-semester-action="view" data-semester-index="${index}">${icon("eye", 14)}查看</button>
          <button class="btn btn-ghost btn-sm" type="button" data-semester-action="status" data-semester-index="${index}" ${(STATUS_TRANSITIONS[row.status] ?? []).length ? "" : "disabled"}>${icon("edit", 14)}变更状态</button>
          <button class="btn btn-soft btn-sm" type="button" data-semester-action="current" data-semester-index="${index}" ${row.is_current ? "disabled" : ""} data-write>${icon("calendar", 14)}${row.is_current ? "当前学期" : "设为当前"}</button>
        </div>
      `);
      tr.appendChild(cell);
    });
    host.replaceChildren(tableWrap);
  }

  async function load(force = false) {
    if (loading) return;
    loading = true;
    if (!semesters.length) host.innerHTML = renderHtml(html`<div class="loading-table">${tableSkeleton(6, 5)}</div>`);
    try {
      const [rows, currentSemester] = await Promise.all([
        force || !semesters.length ? app.api.call("admin", "list_semesters", { page: { page: 1, page_size: 200 } }) : Promise.resolve({ items: semesters, total: semesters.length }),
        app.api.call("admin", "get_current_semester", {}),
      ]);
      semesters = rows.items ?? rows;
      current = currentSemester ?? null;
      app.session.setSemester(current);
      draw();
    } catch (error) {
      host.replaceChildren();
      const wrap = document.createElement("div");
      wrap.className = "error-state compact";
      wrap.innerHTML = renderHtml(html`<div class="state-icon">${icon("error-circle", 22)}</div><div class="state-title">学期数据加载失败</div><div class="state-desc">${error?.message || "请稍后重试"}</div>`);
      host.appendChild(wrap);
    } finally {
      loading = false;
    }
  }

  host.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-semester-action]");
    if (!button) return;
    const row = semesters[Number(button.dataset.semesterIndex)];
    if (!row) return;
    const action = button.dataset.semesterAction;
    if (action === "view") {
      await openSemesterDetail(row, ctx);
      return;
    }
    if (action === "status") {
      const targets = (STATUS_TRANSITIONS[row.status] ?? []).filter((status) => status !== row.status);
      const result = await openFormDialog({
        title: "变更学期状态",
        subtitle: `${row.academic_year} 第${row.term}学期 · 当前状态：${STATUS_LABELS[row.status] || row.status}`,
        fields: [
          {
            name: "status",
            label: "目标状态",
            type: "select",
            required: true,
            placeholder: false,
            options: targets.map((value) => ({ value, label: STATUS_LABELS[value] || value })),
            span: "all",
          },
        ],
        intro: html`<div class="callout warning">${icon("warning", 16)}<div>学期状态只能按规定流转：计划中 → 进行中 → 已关闭 → 已归档。状态会影响选课、评价、开课与统计是否可用。</div></div>`,
        submitText: "确认变更",
        onSubmit: async (values) => app.api.call("admin", "update_semester_status", { semester_id: row.semester_id, status: values.status }),
      });
      if (!result) return;
      if (result.status === "unchanged") {
        toast.info("学期状态未变化");
        return;
      }
      toast.operation(result, "学期状态已变更");
      semesters = [];
      await load(true);
      return;
    }
    if (action === "current") {
      if (row.is_current) return;
      const accepted = await confirmAction({
        title: "设为当前学期？",
        message: `将把 ${row.academic_year} 第${row.term}学期（${row.semester_code}）设为全局当前学期。`,
        details: html`<div>切换后，顶栏学期、课表、选课、开课及报表等依赖当前学期的页面会重新以该学期为默认上下文。</div>`,
        confirmText: "设为当前学期",
        iconName: "calendar",
      });
      if (!accepted) return;
      try {
        const result = await app.api.call("admin", "set_current_semester", { semester_id: row.semester_id });
        const nextCurrent = await app.api.call("admin", "get_current_semester", {});
        app.session.setSemester(nextCurrent);
        cache.clear();
        app.idempotency.clearAll();
        for (const node of app.stack.items) node.state = {};
        toast.operation(result, "当前学期已更新");
        semesters = [];
        await load(true);
      } catch (error) {
        toast.error(error);
      }
    }
  });

  root.querySelector("[data-semesters-refresh]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    semesters = [];
    await load(true);
    button.disabled = false;
    button.classList.remove("is-loading");
  });
  root.querySelector("[data-create-semester]").addEventListener("click", async () => {
    const result = await openFormDialog({
      title: "新建学期",
      subtitle: "新学期的初始状态为“计划中”。日期需要满足后端的学期日期规则。",
      size: "wide",
      fields: semesterFields(),
      submitText: "创建学期",
      onSubmit: (values) =>
        app.api.call("admin", "create_semester", {
          ...values,
          term: Number(values.term),
        }),
    });
    if (result) {
      toast.operation(result, "学期创建成功");
      semesters = [];
      await ctx.refresh();
    }
  });
  draw();
  load(true);
  return root;
}
