import { html } from "../../core/dom.js";
import { formatDate } from "../../core/formatter.js";
import { statusBadge } from "../../components/status-badge.js";
import { fetchAdminOptions, renderAdminList, selectField, textField } from "./admin-kit.js";

export async function render(ctx) {
  const [{ options: personOptions }, { options: collegeOptions }] = await Promise.all([
    fetchAdminOptions(ctx, "persons"),
    fetchAdminOptions(ctx, "colleges"),
  ]);
  return renderAdminList(ctx, {
    eyebrow: "Organization",
    title: "教师管理",
    description: "维护教师档案。教师档案与人员档案关联，所属院系通过学院数据外键关联；创建后可以由管理员聘任到开课教学班并承担主讲、助教或协调工作。",
    listMethod: "list_teachers",
    idKey: "teacher_id",
    filters: [
      { name: "keyword", label: "教师姓名 / 工号", type: "search", placeholder: "输入姓名、工号或院系" },
      { name: "college_id", label: "所属学院", type: "select", valueType: "number", placeholder: "全部学院", options: collegeOptions, searchable: true },
      { name: "status", label: "状态", type: "select", placeholder: "全部状态", options: [{ value: "active", label: "正常" }, { value: "inactive", label: "停用" }] },
    ],
    columns: [
      {
        label: "教师",
        render: (row) => html`
          <div class="table-primary">
            <span class="table-avatar">${Array.from(row.full_name || "师")[0]}</span>
            <div><span class="cell-main">${row.full_name || "未命名教师"}</span><span class="cell-sub mono">${row.employee_no} · 教师 #${row.teacher_id}</span></div>
          </div>
        `,
      },
      { label: "职称", render: (row) => row.title || "—" },
      { label: "所属学院", render: (row) => row.college_name || row.department || "—" },
      { label: "入职日期", render: (row) => formatDate(row.hire_date) },
      { label: "状态", render: (row) => statusBadge(row.status) },
    ],
    create: {
      label: "新建教师",
      title: "新建教师档案",
      subtitle: "从已有人员档案中选择对应人员，填写教师工号与岗位信息。",
      fields: [
        selectField("关联人员", "person_id", personOptions, { valueType: "number", placeholder: "请选择人员", searchable: true }),
        textField("教师工号", "employee_no", { placeholder: "例如 T2008001" }),
        textField("职称", "title", { required: false, placeholder: "例如 副教授" }),
        selectField("所属学院", "college_id", collegeOptions, { required: false, valueType: "number", placeholder: "请选择学院（可留空）", searchable: true, help: "所属学院来自学院基础数据，保存的是学院外键；留空表示尚未归属学院。" }),
        { name: "hire_date", label: "入职日期", type: "date", required: false },
      ],
      method: "create_teacher",
      successText: "教师档案创建成功",
    },
    emptyTitle: "暂无教师数据",
    emptyDescription: "请先在人员档案中创建人员，再建立教师档案。",
  });
}
