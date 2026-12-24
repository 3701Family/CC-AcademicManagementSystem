import { html, renderHtml } from "../../core/dom.js";
import { formatScore } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { renderDataTable } from "../../components/data-table.js";
import { openFormDialog } from "../../components/form-panel.js";
import { enhanceSearchableSelects, getSearchableSelectValue, searchableSelectHtml } from "../../components/searchable-select.js";
import { statusBadge } from "../../components/status-badge.js";
import { emptyState } from "../../components/empty-state.js";
import { toast } from "../../components/toast.js";
import { fetchAdminOptions, selectField } from "./admin-kit.js";

const TEACHING_ROLES = [
  { value: "lecturer", label: "主讲（lecturer）" },
  { value: "assistant", label: "助教（assistant）" },
  { value: "coordinator", label: "协调（coordinator）" },
];

export async function render(ctx) {
  const { app } = ctx;
  const [{ items: offeringItems, options: offeringOptions }, { options: teacherOptions }] = await Promise.all([
    fetchAdminOptions(ctx, "offerings"),
    fetchAdminOptions(ctx, "teachers"),
  ]);
  let selectedId = Number(ctx.query.offering_id) || (offeringItems[0]?.offering_id ?? null);
  let teachers = [];
  let loading = false;

  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Teaching assignment</span>
        <h1 class="page-title">教学班聘任</h1>
        <p class="page-desc">为教学班聘任主讲、助教或协调教师，并维护教学工作量。主讲教师是教学班发布开放的必要条件，教师时间冲突仍由排课后端校验。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-primary" type="button" data-assign-teacher>${icon("user-plus", 15)}聘任教师</button>
      </div>
    </div>
    <section class="card">
      <div class="card-body">
        <div class="grade-toolbar">
          <div class="flex items-center wrap gap-10" style="gap:10px">
            <label for="assignment-offering" class="field-label" style="margin:0">选择教学班</label>
            ${searchableSelectHtml({
              id: "assignment-offering",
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
          <button class="btn btn-secondary btn-sm" type="button" data-assignments-refresh>${icon("refresh", 14)}刷新聘任</button>
        </div>
        <div data-offering-summary></div>
        <div data-assignment-host></div>
      </div>
    </section>
  `);
  enhanceSearchableSelects(root);
  const select = root.querySelector('[data-searchable-select][data-name="offering_id"]');
  const host = root.querySelector("[data-assignment-host]");
  const summaryHost = root.querySelector("[data-offering-summary]");
  const selectedOffering = () => offeringItems.find((item) => Number(item.offering_id) === Number(selectedId));

  function draw() {
    const offering = selectedOffering();
    if (!selectedId || !offering) {
      summaryHost.innerHTML = "";
      host.innerHTML = renderHtml(emptyState({ iconName: "layers", title: "暂无可聘任的教学班", description: "请先创建学期、课程和教学班。" }));
      return;
    }
    summaryHost.innerHTML = renderHtml(html`
      <div class="callout" style="margin-bottom:14px">
        ${icon("info", 16)}
        <div><strong>${offering.course_name} · ${offering.section_no} 班</strong> · ${offering.semester_code || "当前学期"} · 状态 ${statusBadge(offering.status)} · 主讲 ${offering.primary_teacher_name || "待指定"} · 已聘任 ${teachers.length} 名教师</div>
      </div>
    `);
    const tableHost = document.createElement("div");
    tableHost.appendChild(
      renderDataTable({
        columns: [
          { label: "教师", render: (row) => html`<div class="table-primary"><span class="table-avatar">${Array.from(row.teacher_name || "师")[0]}</span><div><span class="cell-main">${row.teacher_name || `教师 #${row.teacher_id}`}</span><span class="cell-sub mono">${row.employee_no || "工号待完善"} · 教师 #${row.teacher_id}</span></div></div>` },
          { label: "教学角色", render: (row) => statusBadge(row.teaching_role, { lecturer: "主讲", assistant: "助教", coordinator: "协调" }[row.teaching_role] || row.teaching_role) },
          { label: "工作量（学时）", className: "numeric", render: (row) => formatScore(row.workload_hours, 1) },
          { label: "是否主讲", render: (row) => (row.is_primary ? statusBadge("active", "主讲教师") : html`<span class="muted">—</span>`) },
        ],
        rows: teachers,
        rowKey: (row) => row.offering_teacher_id,
        emptyTitle: "该教学班尚未聘任教师",
        emptyDescription: "点击“聘任教师”为教学班添加主讲、助教或协调教师。",
      }),
    );
    host.replaceChildren(tableHost);
  }

  async function load() {
    if (!selectedId || loading) {
      draw();
      return;
    }
    loading = true;
    if (!teachers.length) host.innerHTML = renderHtml(html`<div class="task-loading">正在读取聘任记录...</div>`);
    try {
      teachers = (await app.api.call("admin", "list_offering_teachers", { offering_id: selectedId })) ?? [];
      draw();
    } catch (error) {
      host.innerHTML = renderHtml(html`<div class="callout warning">${icon("warning", 16)}<div>${error?.message || "聘任记录加载失败"}</div></div>`);
    } finally {
      loading = false;
    }
  }

  select.addEventListener("search-select-change", () => {
    selectedId = Number(getSearchableSelectValue(select) || 0);
    teachers = [];
    ctx.setQuery({ offering_id: String(selectedId) });
    load();
  });
  root.querySelector("[data-assignments-refresh]").addEventListener("click", (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    load().finally(() => {
      button.disabled = false;
      button.classList.remove("is-loading");
    });
  });
  root.querySelector("[data-assign-teacher]").addEventListener("click", async () => {
    if (!selectedId) {
      toast.info("请先选择教学班");
      return;
    }
    if (!teacherOptions.length) {
      toast.info("暂无教师", "请先在教师管理中创建教师档案。");
      return;
    }
    const offering = selectedOffering();
    const result = await openFormDialog({
      title: "聘任教学班教师",
      subtitle: `${offering?.course_name || ""} · ${offering?.section_no || ""} 班`,
      size: "wide",
      fields: [
        selectField("教师", "teacher_id", teacherOptions, { valueType: "number", placeholder: "请选择教师", searchable: true, span: "all" }),
        selectField("教学角色", "teaching_role", TEACHING_ROLES, { placeholder: false, default: "lecturer" }),
        { name: "workload_hours", label: "工作量（学时）", type: "decimal", required: true, min: 0, max: 1000, step: "0.5", default: 0 },
        { name: "make_primary", label: "设为该教学班的主讲教师", type: "checkbox", default: false, help: "设为教师讲后，教学班的主讲教师字段会同步更新；同一教师重复聘任会更新现有聘任信息。" },
      ],
      intro: html`<div class="callout">${icon("info", 16)}<div>聘任记录会影响教师工作量报表与教师端可管理的教学班。请按实际承担的课程任务填写工作量。</div></div>`,
      submitText: "确认聘任",
      submitIcon: "user-plus",
      onSubmit: async (values) =>
        app.api.call("admin", "assign_offering_teacher", {
          offering_id: selectedId,
          teacher_id: Number(values.teacher_id),
          teaching_role: values.teaching_role,
          workload_hours: String(values.workload_hours),
          make_primary: Boolean(values.make_primary),
        }),
    });
    if (result) {
      toast.operation(result, "教学班教师聘任成功");
      await ctx.refresh();
    }
  });
  draw();
  load();
  return root;
}
