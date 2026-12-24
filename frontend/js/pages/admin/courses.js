import { html, renderHtml } from "../../core/dom.js";
import { formatScore } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { statusBadge } from "../../components/status-badge.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { openFormDialog } from "../../components/form-panel.js";
import { toast } from "../../components/toast.js";
import { fetchAdminOptions, numberField, renderAdminList, selectField, textField } from "./admin-kit.js";

async function openCourseDetail(row, ctx) {
  try {
    const course = await ctx.app.api.call("admin", "get_course", { course_id: row.course_id });
    openDrawer({
      title: course.course_name,
      subtitle: `${course.course_code} · ${course.college_name || "学院待完善"}`,
      body: html`
        <div class="stack">
          <div class="stat-strip">
            <div><span>学分</span><strong>${formatScore(course.credits, 1)}</strong></div>
            <div><span>总学时</span><strong>${course.total_hours}</strong></div>
            <div><span>课程类型</span><strong style="font-size:15px">${course.course_type || "—"}</strong></div>
          </div>
          <dl class="description-list">
            <div class="description-item"><dt>课程代码</dt><dd class="mono">${course.course_code}</dd></div>
            <div class="description-item"><dt>开课学院</dt><dd>${course.college_name || `#${course.college_id}`}</dd></div>
            <div class="description-item"><dt>课程编号</dt><dd class="mono">#${course.course_id}</dd></div>
            <div class="description-item"><dt>状态</dt><dd>${statusBadge(course.status)}</dd></div>
            <div class="description-item span-all"><dt>课程简介</dt><dd>${course.description || "暂无课程简介"}</dd></div>
          </dl>
          <div class="callout">${icon("info", 16)}<div>课程先修关系会影响学生选课时的资格校验，可在列表的“先修管理”中维护。</div></div>
        </div>
      `,
      footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
    });
  } catch (error) {
    toast.error(error);
  }
}

async function managePrerequisites(row, ctx, courseOptions) {
  const drawerHost = document.createElement("div");
  drawerHost.innerHTML = renderHtml(html`<div class="task-loading">正在读取先修课程...</div>`);
  const drawer = openDrawer({
    title: `先修课程 · ${row.course_name}`,
    subtitle: `${row.course_code} · 只有先修课程成绩达到最低要求，学生才能选修本课程`,
    body: drawerHost,
    wide: true,
    footer: html`
      <button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>
      <button class="btn btn-primary" type="button" data-add-prerequisite>${icon("plus", 15)}添加先修课程</button>
    `,
  });

  async function refreshPrerequisiteList() {
    drawerHost.innerHTML = renderHtml(html`<div class="task-loading">正在刷新先修课程...</div>`);
    try {
      const prerequisites = await ctx.app.api.call("admin", "list_prerequisites", { course_id: row.course_id });
      if (!drawerHost.isConnected) return;
      if (!prerequisites.length) {
        drawerHost.innerHTML = renderHtml(html`<div class="callout">${icon("info", 16)}<div>该课程目前没有设置先修课程。点击“添加先修课程”建立先修关系。</div></div>`);
        return;
      }
      drawerHost.innerHTML = renderHtml(html`
        <div class="stack" style="gap:8px">
          ${prerequisites.map(
            (item) => html`
              <div class="list-row">
                <span class="list-row-icon">${icon("book", 17)}</span>
                <div class="list-row-main">
                  <div class="list-row-title">${item.prerequisite_course_name || `课程 #${item.prerequisite_course_id}`} <span class="course-code">${item.prerequisite_course_code || "—"}</span></div>
                  <div class="list-row-desc">先修课程编号 #${item.prerequisite_course_id} · 最低成绩要求 ${formatScore(item.min_score, 2)} 分 · 关系 #${item.prerequisite_id}</div>
                </div>
                <span class="badge info">最低 ${formatScore(item.min_score, 2)}</span>
              </div>
            `,
          )}
        </div>
      `);
    } catch (error) {
      if (!drawerHost.isConnected) return;
      drawerHost.innerHTML = renderHtml(html`
        <div class="error-state compact">
          <div class="state-icon">${icon("error-circle", 22)}</div>
          <div class="state-title">先修课程加载失败</div>
          <div class="state-desc">${error?.message || "请稍后重试"}</div>
          <div class="state-actions"><button class="btn btn-secondary btn-sm" type="button" data-prereq-retry>${icon("refresh", 14)}重试</button></div>
        </div>
      `);
      drawerHost.querySelector("[data-prereq-retry]")?.addEventListener("click", refreshPrerequisiteList);
    }
  }
  refreshPrerequisiteList();

  drawer.footer.querySelector("[data-add-prerequisite]").addEventListener("click", async () => {
    const options = courseOptions.filter((option) => Number(option.value) !== Number(row.course_id));
    const result = await openFormDialog({
      title: "添加先修课程",
      subtitle: `为「${row.course_name}」设置一项先修要求。`,
      fields: [
        selectField("先修课程", "prerequisite_course_id", options, { valueType: "number", placeholder: "请选择先修课程", searchable: true, span: "all" }),
        {
          name: "min_score",
          label: "最低合格成绩",
          type: "decimal",
          required: true,
          min: 0,
          max: 100,
          step: "0.01",
          default: 60,
          span: "all",
          help: "学生先修课程总评达到该分数后，才满足本课程的先修条件。",
        },
      ],
      submitText: "添加先修课程",
      onSubmit: async (values) =>
        ctx.app.api.call("admin", "add_prerequisite", {
          course_id: row.course_id,
          prerequisite_course_id: Number(values.prerequisite_course_id),
          min_score: Number(values.min_score),
        }),
    });
    if (result) {
      toast.operation(result, "先修课程已添加");
      await refreshPrerequisiteList();
    }
  });
}

export async function render(ctx) {
  const { options: collegeOptions } = await fetchAdminOptions(ctx, "colleges");
  const { options: courseOptions } = await fetchAdminOptions(ctx, "courses");
  return renderAdminList(ctx, {
    eyebrow: "Teaching resources",
    title: "课程与先修",
    description: "维护课程库、开课学院与先修关系。课程是教学班开设的基础；先修关系会影响学生选课资格，由后端自动校验。",
    listMethod: "list_courses",
    idKey: "course_id",
    filters: [
      { name: "keyword", label: "课程名称 / 编码", type: "search", placeholder: "输入课程名称或编码" },
      { name: "college_id", label: "开课学院", type: "select", valueType: "number", placeholder: "全部学院", options: collegeOptions, searchable: true },
      { name: "status", label: "状态", type: "select", placeholder: "全部状态", options: [{ value: "active", label: "正常" }, { value: "inactive", label: "停用" }] },
    ],
    columns: [
      { label: "课程", render: (row) => html`<span class="cell-main">${row.course_name}</span><span class="cell-sub mono">${row.course_code} · 课程 #${row.course_id}</span>` },
      { label: "开课学院", render: (row) => row.college_name || `#${row.college_id}` },
      { label: "学分", className: "numeric", render: (row) => formatScore(row.credits, 1) },
      { label: "总学时", className: "numeric", render: (row) => row.total_hours },
      { label: "类型", render: (row) => row.course_type || "—" },
      { label: "状态", render: (row) => statusBadge(row.status) },
    ],
    rowActions: [
      { key: "detail", label: "详情", icon: "eye", handler: (row, { ctx: context }) => openCourseDetail(row, context) },
      { key: "prerequisites", label: "先修管理", icon: "layers", tone: "soft", handler: (row, { ctx: context }) => managePrerequisites(row, context, courseOptions) },
    ],
    create: {
      label: "新建课程",
      title: "新建课程",
      subtitle: "课程创建后可在“开课教学班”中为学期开设具体教学班。",
      size: "wide",
      fields: [
        textField("课程编码", "course_code", { placeholder: "例如 CS101" }),
        textField("课程名称", "course_name", { placeholder: "例如 程序设计基础" }),
        selectField("开课学院", "college_id", collegeOptions, { valueType: "number", placeholder: "请选择学院", searchable: true }),
        { name: "credits", label: "学分", type: "decimal", required: true, min: 0.5, max: 30, step: "0.5", default: 3, suffix: "学分" },
        numberField("总学时", "total_hours", { min: 1, max: 400, default: 32 }),
        { name: "course_type", label: "课程类型", type: "text", required: false, placeholder: "例如 专业必修 / 公共选修" },
        { name: "description", label: "课程简介", type: "textarea", required: false, rows: 3, placeholder: "选填，简要介绍课程内容与目标" },
      ],
      method: "create_course",
      successText: "课程创建成功",
    },
    emptyTitle: "暂无课程数据",
    emptyDescription: "先维护学院，再创建课程与先修关系。",
  });
}
