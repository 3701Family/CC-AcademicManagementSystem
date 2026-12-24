import { html } from "../../core/dom.js";
import { statusBadge } from "../../components/status-badge.js";
import { fetchAdminOptions, numberField, renderAdminList, selectField, textField } from "./admin-kit.js";

const STUDY_STATUSES = ["active", "suspended", "leave", "graduated", "withdrawn"];

export async function render(ctx) {
  const [{ options: personOptions }, { options: majorOptions }, { options: classOptions }] = await Promise.all([
    fetchAdminOptions(ctx, "persons"),
    fetchAdminOptions(ctx, "majors"),
    fetchAdminOptions(ctx, "classes"),
  ]);
  return renderAdminList(ctx, {
    eyebrow: "Organization",
    title: "学生管理",
    description: "维护学生学籍、所属专业与行政班级。点击学生可进入详情页查看综合档案、班级归属与变更历史，并执行学籍状态变更或调班。",
    listMethod: "list_students",
    idKey: "student_id",
    filters: [
      { name: "keyword", label: "姓名 / 学号", type: "search", placeholder: "输入姓名或学号" },
      { name: "class_id", label: "当前班级", type: "select", valueType: "number", placeholder: "全部班级", options: classOptions, searchable: true },
      { name: "major_id", label: "所属专业", type: "select", valueType: "number", placeholder: "全部专业", options: majorOptions, searchable: true },
      {
        name: "study_status",
        label: "学籍状态",
        type: "select",
        placeholder: "全部学籍状态",
        options: STUDY_STATUSES.map((value) => ({ value, label: { active: "在读", suspended: "休学", leave: "请假", graduated: "已毕业", withdrawn: "已退学" }[value] })),
      },
    ],
    columns: [
      {
        label: "学生",
        render: (row) => html`
          <div class="table-primary">
            <span class="table-avatar">${Array.from(row.full_name || "学")[0]}</span>
            <div><span class="cell-main">${row.full_name}</span><span class="cell-sub mono">${row.student_no} · 学生 #${row.student_id}</span></div>
          </div>
        `,
      },
      { label: "专业 / 学院", render: (row) => html`<span class="cell-main">${row.major_name || "—"}</span><span class="cell-sub">${row.college_name || "—"}</span>` },
      { label: "当前班级", render: (row) => row.class_name || html`<span class="muted">未分班</span>` },
      { label: "年级 / 入学", render: (row) => `${row.grade_year ?? "—"} 级 · ${row.admission_year} 年入学` },
      { label: "学籍状态", render: (row) => statusBadge(row.study_status) },
      { label: "档案状态", render: (row) => statusBadge(row.status) },
    ],
    rowClick: (row, context) => context.navigate("admin.student-detail", { studentId: row.student_id }),
    rowActions: [
      {
        key: "detail",
        label: "详情",
        icon: "eye",
        handler: (row, { ctx: context }) => context.navigate("admin.student-detail", { studentId: row.student_id }),
      },
    ],
    create: {
      label: "新建学生",
      title: "新建学生学籍",
      subtitle: "学生必须关联一个已有人员档案。初始班级可以暂不分配，后续在详情页或班级归属中调整。",
      size: "wide",
      fields: [
        selectField("关联人员", "person_id", personOptions, { valueType: "number", placeholder: "请选择人员", searchable: true, span: "all" }),
        textField("学号", "student_no", { placeholder: "例如 2024010101", pattern: "^[A-Za-z0-9_-]+$", patternMessage: "学号只能包含字母、数字、下划线和连字符" }),
        selectField("所属专业", "major_id", majorOptions, { valueType: "number", placeholder: "请选择专业", searchable: true }),
        numberField("入学年份", "admission_year", { min: 2000, max: 2100, default: new Date().getFullYear() }),
        selectField("初始班级", "initial_class_id", [{ value: "", label: "暂不分班" }, ...classOptions], { required: false, valueType: "number", placeholder: false, searchable: true }),
        selectField("学籍状态", "study_status", STUDY_STATUSES.map((value) => ({ value, label: { active: "在读", suspended: "休学", leave: "请假", graduated: "已毕业", withdrawn: "已退学" }[value] })), { placeholder: false, default: "active" }),
      ],
      method: "create_student",
      successText: "学生学籍创建成功",
    },
    emptyTitle: "暂无学生数据",
    emptyDescription: "先建立人员档案，再创建学生学籍。",
  });
}
