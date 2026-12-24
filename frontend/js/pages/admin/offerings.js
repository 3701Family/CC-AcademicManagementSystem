import { html } from "../../core/dom.js";
import { formatScore } from "../../core/formatter.js";
import { statusBadge } from "../../components/status-badge.js";
import { fetchAdminOptions, numberField, renderAdminList, selectField, textField } from "./admin-kit.js";

export async function render(ctx) {
  const [{ options: semesterOptions }, { options: courseOptions }, { options: teacherOptions }] = await Promise.all([
    fetchAdminOptions(ctx, "semesters"),
    fetchAdminOptions(ctx, "courses"),
    fetchAdminOptions(ctx, "teachers"),
  ]);
  return renderAdminList(ctx, {
    eyebrow: "Teaching resources",
    title: "开课教学班",
    description: "维护学期课程的实际开课教学班、容量、主讲教师与成绩权重。新建后为草稿状态，需设置主讲教师并变更为开放后才可被学生选修。",
    listMethod: "list_offerings",
    idKey: "offering_id",
    filters: [
      { name: "keyword", label: "课程 / 教学班", type: "search", placeholder: "输入课程名称、代码或说明关键字" },
      { name: "semester_id", label: "学期", type: "select", valueType: "number", placeholder: "全部学期", options: semesterOptions, searchable: true },
      {
        name: "status",
        label: "开课状态",
        type: "select",
        placeholder: "全部状态",
        options: [
          { value: "draft", label: "草稿" },
          { value: "open", label: "开放中" },
          { value: "closed", label: "已关闭" },
          { value: "finished", label: "已结束" },
          { value: "cancelled", label: "已取消" },
        ],
      },
    ],
    columns: [
      { label: "教学班", render: (row) => html`<span class="cell-main">${row.course_name}</span><span class="cell-sub mono">${row.course_code} · ${row.section_no} 班 · #${row.offering_id}</span>` },
      { label: "学期", render: (row) => row.semester_code || `#${row.semester_id}` },
      { label: "主讲教师", render: (row) => row.primary_teacher_name || html`<span class="text-warning">待指定</span>` },
      { label: "状态", render: (row) => statusBadge(row.status) },
      {
        label: "人数",
        render: (row) => {
          const capacity = Number(row.capacity) || 0;
          const enrolled = Number(row.enrolled_count) || 0;
          const ratio = capacity > 0 ? Math.min(1, enrolled / capacity) : 0;
          return html`
            <div class="progress-row" style="min-width:132px">
              <div class="progress ${ratio >= 1 ? "danger" : ratio >= 0.85 ? "warning" : ""}"><span style="width:${(ratio * 100).toFixed(0)}%"></span></div>
              <span class="progress-value">${enrolled} / ${capacity}</span>
            </div>
          `;
        },
      },
      { label: "学分", className: "numeric", render: (row) => formatScore(row.credits, 1) },
    ],
    rowClick: (row, context) => context.navigate("admin.offering-detail", { offeringId: row.offering_id }),
    rowActions: [
      {
        key: "detail",
        label: "详情",
        icon: "eye",
        tone: "soft",
        handler: (row, { ctx: context }) => context.navigate("admin.offering-detail", { offeringId: row.offering_id }),
      },
    ],
    create: {
      label: "新建教学班",
      title: "新建开课教学班",
      subtitle: "新教学班默认为草稿，创建后可在详情页变更状态。",
      size: "wide",
      fields: [
        selectField("开课学期", "semester_id", semesterOptions, { valueType: "number", placeholder: "请选择学期", searchable: true }),
        selectField("课程", "course_id", courseOptions, { valueType: "number", placeholder: "请选择课程", searchable: true }),
        textField("教学班号", "section_no", { placeholder: "例如 01" }),
        numberField("容量", "capacity", { min: 1, max: 5000, default: 40 }),
        selectField("主讲教师", "primary_teacher_id", [{ value: "", label: "暂不指定" }, ...teacherOptions], { required: false, valueType: "number", placeholder: false, searchable: true }),
        numberField("平时成绩权重（%）", "usual_weight_percent", { min: 0, max: 100, default: 40 }),
        {
          name: "exam_weight_percent",
          label: "期末成绩权重（%）",
          type: "number",
          required: true,
          min: 0,
          max: 100,
          default: 60,
          validate: (value, { raw }) => (Number(raw.usual_weight_percent) + Number(value) === 100 ? "" : "平时成绩权重与期末成绩权重之和必须为 100"),
        },
        numberField("最低开班人数", "min_students", { min: 0, max: 5000, default: 0 }),
        { name: "exam_type", label: "考核方式", type: "text", required: false, placeholder: "例如 闭卷考试 / 课程论文" },
        { name: "remark", label: "备注", type: "textarea", required: false, rows: 2, placeholder: "选填" },
      ],
      method: "create_offering",
      successText: "开课教学班创建成功",
    },
    emptyTitle: "暂无教学班数据",
    emptyDescription: "先创建学期、课程和教师档案，再新建开课教学班。",
  });
}
