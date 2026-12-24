import { html, renderHtml } from "../../core/dom.js";
import { formatDate } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { openFormDialog } from "../../components/form-panel.js";
import { statusBadge } from "../../components/status-badge.js";
import { toast } from "../../components/toast.js";
import { fetchAdminOptions, renderAdminList, selectField, textField } from "./admin-kit.js";

async function showAssignments(ctx, classOptions) {
  const result = await openFormDialog({
    title: "查看班级带班关系",
    subtitle: "选择一个班级，查看它的现任与历史辅导员分配记录。",
    fields: [selectField("班级", "class_id", classOptions, { placeholder: "请选择班级", searchable: true })],
    initial: { class_id: classOptions[0]?.value ?? "" },
    submitText: "查看带班关系",
    submitIcon: "search",
    allowInMaintenance: true,
    onSubmit: async (values) => {
      const classId = Number(values.class_id);
      const assignments = await ctx.app.api.call("admin", "list_counselor_assignments", { class_id: classId });
      return { classId, assignments };
    },
  });
  if (!result) return;
  const klass = classOptions.find((option) => Number(option.value) === Number(result.classId));
  const rows = result.assignments ?? [];
  openDrawer({
    title: `班级带班关系 · ${klass?.label || `#${result.classId}`}`,
    subtitle: `共 ${rows.length} 条分配记录`,
    wide: true,
    body: html`
      ${rows.length
        ? html`
            <div class="stack" style="gap:8px">
              ${rows.map(
                (row) => html`
                  <div class="list-row">
                    <span class="list-row-icon">${icon("user-plus", 17)}</span>
                    <div class="list-row-main">
                      <div class="list-row-title">${row.counselor_name || `辅导员 #${row.counselor_id}`} ${row.is_current ? statusBadge("active", "当前负责") : statusBadge("inactive", "历史记录")}</div>
                      <div class="list-row-desc">开始 ${formatDate(row.start_date)} · 结束 ${row.end_date ? formatDate(row.end_date) : "至今"}${row.reason ? ` · 原因：${row.reason}` : ""}</div>
                    </div>
                  </div>
                `,
              )}
            </div>
          `
        : html`<div class="callout">${icon("info", 16)}<div>该班级目前没有辅导员分配记录。可以在辅导员列表中点击“分配班级”建立带班关系。</div></div>`}
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

export async function render(ctx) {
  const { app } = ctx;
  const [{ options: personOptions }, { options: classOptions }] = await Promise.all([
    fetchAdminOptions(ctx, "persons"),
    fetchAdminOptions(ctx, "classes"),
  ]);
  async function assignClass(row, { reload }) {
    if (!classOptions.length) {
      toast.info("暂无班级", "请先创建班级，再分配辅导员。");
      return;
    }
    const result = await openFormDialog({
      title: `为 ${row.full_name || row.employee_no} 分配班级`,
      subtitle: "分配后该辅导员将可以查看对应班级的学生、成绩统计与预警名单。",
      fields: [
        selectField("负责班级", "class_id", classOptions, { placeholder: "请选择班级", searchable: true }),
        { name: "reason", label: "分配原因", type: "text", required: false, placeholder: "选填，例如 2026 级新生学业导师安排" },
        { name: "effective_date", label: "生效日期", type: "date", required: false, help: "留空表示按后端默认的当前日期生效。" },
      ],
      submitText: "确认分配",
      onSubmit: async (values) =>
        app.api.call("admin", "assign_counselor", {
          counselor_id: row.counselor_id,
          class_id: Number(values.class_id),
          reason: values.reason ?? "",
          ...(values.effective_date ? { effective_date: values.effective_date } : {}),
        }),
    });
    if (result) {
      toast.operation(result, "辅导员班级分配成功");
      await reload(true);
    }
  }
  return renderAdminList(ctx, {
    eyebrow: "Organization",
    title: "辅导员管理",
    description: "维护辅导员档案和负责班级关系。带班关系不仅用于辅导员工作台展示，也是后端判定可查看班级范围的依据。",
    listMethod: "list_counselors",
    idKey: "counselor_id",
    filters: [
      { name: "keyword", label: "辅导员姓名 / 工号", type: "search", placeholder: "输入姓名或工号" },
      { name: "status", label: "状态", type: "select", placeholder: "全部状态", options: [{ value: "active", label: "正常" }, { value: "inactive", label: "停用" }] },
    ],
    headerActions: [
      { key: "assignments", label: "查看班级带班关系", icon: "users", tone: "secondary", handler: () => showAssignments(ctx, classOptions) },
    ],
    columns: [
      {
        label: "辅导员",
        render: (row) => html`
          <div class="table-primary">
            <span class="table-avatar">${Array.from(row.full_name || "导")[0]}</span>
            <div><span class="cell-main">${row.full_name || "未命名辅导员"}</span><span class="cell-sub mono">${row.employee_no} · 辅导员 #${row.counselor_id}</span></div>
          </div>
        `,
      },
      { label: "职称", render: (row) => row.title || "—" },
      { label: "入职日期", render: (row) => formatDate(row.hire_date) },
      { label: "状态", render: (row) => statusBadge(row.status) },
    ],
    rowActions: [{ key: "assign", label: "分配班级", icon: "user-plus", tone: "soft", handler: (row, api) => assignClass(row, api) }],
    create: {
      label: "新建辅导员",
      title: "新建辅导员档案",
      subtitle: "从已有人员档案中选择人员并填写辅导员工号。",
      fields: [
        selectField("关联人员", "person_id", personOptions, { valueType: "number", placeholder: "请选择人员", searchable: true }),
        textField("辅导员工号", "employee_no", { placeholder: "例如 C2012001" }),
        textField("职称", "title", { required: false, placeholder: "例如 讲师" }),
        { name: "hire_date", label: "入职日期", type: "date", required: false },
      ],
      method: "create_counselor",
      successText: "辅导员档案创建成功",
    },
    emptyTitle: "暂无辅导员数据",
    emptyDescription: "请先创建人员档案，再建立辅导员档案并分配负责班级。",
  });
}
