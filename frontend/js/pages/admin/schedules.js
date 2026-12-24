import { html, renderHtml } from "../../core/dom.js";
import { periodLabel, weekdayLabel } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { renderDataTable } from "../../components/data-table.js";
import { openFormDialog } from "../../components/form-panel.js";
import { enhanceSearchableSelects, getSearchableSelectValue, searchableSelectHtml } from "../../components/searchable-select.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { statusBadge } from "../../components/status-badge.js";
import { emptyState } from "../../components/empty-state.js";
import { renderTableFooter } from "../../components/pagination.js";
import { toast } from "../../components/toast.js";
import { fetchAdminOptions, numberField, selectField } from "./admin-kit.js";
import { renderTimetableView } from "../common/timetable-view.js";

const SCHEDULE_TYPES = [
  { value: "lecture", label: "讲授" },
  { value: "lab", label: "实验" },
  { value: "tutorial", label: "辅导" },
  { value: "exam", label: "考试" },
];

const WEEKDAYS = [
  { value: "1", label: "周一" },
  { value: "2", label: "周二" },
  { value: "3", label: "周三" },
  { value: "4", label: "周四" },
  { value: "5", label: "周五" },
  { value: "6", label: "周六" },
  { value: "7", label: "周日" },
];

export async function render(ctx) {
  const { app } = ctx;
  const [{ items: offeringItems, options: offeringOptions }, { items: classroomItems, options: classroomOptions }] = await Promise.all([
    fetchAdminOptions(ctx, "offerings"),
    fetchAdminOptions(ctx, "classrooms"),
  ]);
  let selectedId = Number(ctx.query.offering_id) || (offeringItems[0]?.offering_id ?? null);
  let schedules = [];
  let loading = false;

  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Scheduling</span>
        <h1 class="page-title">排课管理</h1>
        <p class="page-desc">按教学班维护上课星期、节次、周次与教室。系统会检查教室时间冲突与教师时间冲突；也可以按教室查看整周课程表。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-classroom-timetable>${icon("school", 15)}按教室查看课表</button>
        <button class="btn btn-primary" type="button" data-create-schedule>${icon("plus", 15)}新增排课</button>
      </div>
    </div>
    <section class="card">
      <div class="card-body">
        <div class="grade-toolbar">
          <div class="flex items-center wrap gap-10" style="gap:10px">
            <label for="schedule-offering" class="field-label" style="margin:0">选择教学班</label>
            ${searchableSelectHtml({
              id: "schedule-offering",
              name: "offering_id",
              options: offeringOptions,
              value: selectedId ?? "",
              placeholder: "搜索并选择教学班",
              searchPlaceholder: "搜索课程、班号、学期或教学班编号",
              allowEmptyOption: false,
              ariaLabel: "选择教学班",
              extraClass: "search-select-inline",
            })}
          </div>
          <button class="btn btn-secondary btn-sm" type="button" data-schedules-refresh>${icon("refresh", 14)}刷新排课</button>
        </div>
        <div data-offering-summary></div>
        <div data-schedules-host></div>
      </div>
    </section>
  `);
  enhanceSearchableSelects(root);
  const select = root.querySelector('[data-searchable-select][data-name="offering_id"]');
  const host = root.querySelector("[data-schedules-host]");
  const summaryHost = root.querySelector("[data-offering-summary]");
  const selectedOffering = () => offeringItems.find((item) => Number(item.offering_id) === Number(selectedId));

  function drawSummary() {
    const offering = selectedOffering();
    if (!offering) {
      summaryHost.innerHTML = "";
      return;
    }
    summaryHost.innerHTML = renderHtml(html`
      <div class="callout" style="margin-bottom:14px">
        ${icon("info", 16)}
        <div><strong>${offering.course_name} · ${offering.section_no} 班</strong> · ${offering.semester_code || "当前学期"} · 主讲 ${offering.primary_teacher_name || "待指定"} · ${statusBadge(offering.status)} · 已排 ${schedules.length} 条安排</div>
      </div>
    `);
  }

  function draw() {
    if (!selectedId) {
      host.innerHTML = renderHtml(emptyState({ iconName: "layers", title: "暂无可排课的教学班", description: "请先在开课教学班中创建教学班并设置主讲教师。" }));
      summaryHost.innerHTML = "";
      return;
    }
    drawSummary();
    const wrap = document.createElement("div");
    wrap.className = "stack";
    wrap.innerHTML = renderHtml(html`<div data-schedule-table></div>`);
    const tableHost = wrap.querySelector("[data-schedule-table]");
    tableHost.appendChild(
      renderDataTable({
        columns: [
          { label: "星期", render: (row) => weekdayLabel(row.weekday) },
          { label: "节次", render: (row) => periodLabel(row.start_period, row.end_period) },
          { label: "教室", render: (row) => html`<span class="cell-main">${row.building || "教学楼"} ${row.room_number || ""}</span><span class="cell-sub">教室 #${row.classroom_id}</span>` },
          { label: "周次", render: (row) => `第 ${row.start_week}–${row.end_week} 周` },
          { label: "类型", render: (row) => statusBadge(row.schedule_type || "lecture", SCHEDULE_TYPES.find((item) => item.value === (row.schedule_type || "lecture"))?.label || row.schedule_type || "讲授") },
          { label: "排课编号", className: "numeric", render: (row) => `#${row.schedule_id}` },
        ],
        rows: schedules,
        rowKey: (row) => row.schedule_id,
        emptyTitle: "该教学班尚未排课",
        emptyDescription: "点击“新增排课”为该教学班安排第一次课。",
      }),
    );
    host.replaceChildren(wrap);
  }

  async function load(force = false) {
    if (!selectedId) {
      draw();
      return;
    }
    if (loading) return;
    loading = true;
    if (!schedules.length) {
      host.innerHTML = renderHtml(html`<div class="task-loading">正在读取排课安排...</div>`);
    }
    try {
      const result = await app.api.call("admin", "list_schedules", { offering_id: selectedId });
      schedules = result ?? [];
      draw();
    } catch (error) {
      host.innerHTML = renderHtml(html`<div class="callout warning">${icon("warning", 16)}<div>${error?.message || "排课加载失败"}</div></div>`);
    } finally {
      loading = false;
    }
  }

  select.addEventListener("search-select-change", () => {
    selectedId = Number(getSearchableSelectValue(select) || 0);
    schedules = [];
    ctx.setQuery({ offering_id: String(selectedId) });
    load(true);
  });
  root.querySelector("[data-schedules-refresh]").addEventListener("click", (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    load(true).finally(() => {
      button.disabled = false;
      button.classList.remove("is-loading");
    });
  });
  root.querySelector("[data-create-schedule]").addEventListener("click", async () => {
    if (!selectedId) {
      toast.info("请先选择教学班");
      return;
    }
    if (!classroomOptions.length) {
      toast.info("暂无可用教室", "请先在教室管理中创建教室。");
      return;
    }
    const offering = selectedOffering();
    const result = await openFormDialog({
      title: "新增排课安排",
      subtitle: `${offering?.course_name || ""} · ${offering?.section_no || ""} 班`,
      size: "wide",
      fields: [
        selectField("上课教室", "classroom_id", classroomOptions, { valueType: "number", placeholder: "请选择教室", searchable: true, span: "all" }),
        selectField("星期", "weekday", WEEKDAYS, { valueType: "number", placeholder: false, default: "1" }),
        numberField("开始节次", "start_period", { min: 1, max: 20, default: 1 }),
        numberField("结束节次", "end_period", { min: 1, max: 20, default: 2, validate: (value, { raw }) => (Number(value) >= Number(raw.start_period) ? "" : "结束节次不能早于开始节次") }),
        numberField("开始周", "start_week", { min: 1, max: 60, default: 1 }),
        numberField("结束周", "end_week", { min: 1, max: 60, default: 16, validate: (value, { raw }) => (Number(value) >= Number(raw.start_week) ? "" : "结束周不能早于开始周") }),
        { ...selectField("排课类型", "schedule_type", SCHEDULE_TYPES, { placeholder: false, default: "lecture" }), span: "all" },
      ],
      intro: html`<div class="callout">${icon("info", 16)}<div>排课提交后，后端会校验教室与教师在该时间段的冲突；如存在冲突会保留表单并说明原因。教学任务优先：新排课与已有教室预约（待审核或已通过）冲突时，系统会自动取消这些预约。</div></div>`,
      submitText: "保存排课",
      onSubmit: async (values) =>
        app.api.call("admin", "create_schedule", {
          offering_id: selectedId,
          classroom_id: Number(values.classroom_id),
          weekday: Number(values.weekday),
          start_period: Number(values.start_period),
          end_period: Number(values.end_period),
          start_week: Number(values.start_week),
          end_week: Number(values.end_week),
          schedule_type: values.schedule_type,
        }),
    });
    if (result) {
      const cancelledReservations = Number(result?.data?.cancelled_reservations ?? 0);
      if (cancelledReservations > 0) {
        const audit = result?.audit_id ? ` · 审计编号 #${result.audit_id}` : "";
        toast.success("排课添加成功", `已自动取消 ${cancelledReservations} 条冲突的教室预约${audit}`);
      } else {
        toast.operation(result, "排课添加成功");
      }
      await load(true);
    }
  });
  root.querySelector("[data-classroom-timetable]").addEventListener("click", async () => {
    if (!classroomOptions.length) {
      toast.info("暂无可用教室");
      return;
    }
    const result = await openFormDialog({
      title: "按教室查看课表",
      subtitle: "选择教室与可选星期，查看当前学期的教室课表。",
      fields: [
        selectField("教室", "classroom_id", classroomOptions, { valueType: "number", placeholder: "请选择教室", searchable: true, span: "all" }),
        { name: "weekday", label: "星期（选填）", type: "select", required: false, valueType: "number", placeholder: "全部星期", options: WEEKDAYS, span: "all" },
      ],
      submitText: "查询教室课表",
      submitIcon: "search",
      allowInMaintenance: true,
      onSubmit: async (values) => {
        const payload = { classroom_id: Number(values.classroom_id), ...(values.weekday ? { weekday: Number(values.weekday) } : {}) };
        const entries = await app.api.call("admin", "classroom_timetable", payload);
        return { classroomLabel: classroomOptions.find((item) => Number(item.value) === Number(values.classroom_id))?.label || "教室", entries };
      },
    });
    if (!result) return;
    const body = document.createElement("div");
    body.className = "stack";
    body.innerHTML = renderHtml(html`<div class="callout">${icon("info", 16)}<div>仅展示当前学期该教室的排课。切换周视图/列表视图可以核对时间与课程。</div></div>`);
    const viewHost = document.createElement("div");
    viewHost.appendChild(
      renderTimetableView({
        entries: result.entries ?? [],
        onEntryClick: null,
        emptyTitle: "该教室暂无排课",
        emptyDescription: "当前学期没有安排在这个教室的课程。",
      }),
    );
    body.appendChild(viewHost);
    openDrawer({
      title: `教室课表 · ${result.classroomLabel}`,
      subtitle: "当前学期 · 教室占用总览",
      wide: true,
      body,
      footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
    });
  });
  draw();
  load(true);
  return root;
}
