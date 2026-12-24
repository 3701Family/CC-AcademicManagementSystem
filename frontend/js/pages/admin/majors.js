import { html } from "../../core/dom.js";
import { fetchAdminOptions, renderAdminList, numberField, selectField, textField } from "./admin-kit.js";
import { statusBadge } from "../../components/status-badge.js";

export async function render(ctx) {
  const { options: collegeOptions } = await fetchAdminOptions(ctx, "colleges");
  return renderAdminList(ctx, {
    eyebrow: "Organization",
    title: "专业管理",
    description: "维护学院下设的专业、授予学位与学制。专业用于学生学籍归属与班级归属，创建前需要先存在对应学院。",
    listMethod: "list_majors",
    idKey: "major_id",
    filters: [
      { name: "keyword", label: "专业名称 / 编码", type: "search", placeholder: "输入专业名称或编码" },
      { name: "college_id", label: "所属学院", type: "select", valueType: "number", placeholder: "全部学院", options: collegeOptions, searchable: true },
      { name: "status", label: "状态", type: "select", placeholder: "全部状态", options: [{ value: "active", label: "正常" }, { value: "inactive", label: "停用" }] },
    ],
    columns: [
      { label: "专业", render: (row) => html`<span class="cell-main">${row.major_name}</span><span class="cell-sub mono">${row.major_code}</span>` },
      { label: "所属学院", render: (row) => row.college_name || `#${row.college_id}` },
      { label: "授予学位", render: (row) => row.degree || "—" },
      { label: "学制", className: "numeric", render: (row) => `${row.duration_years} 年` },
      { label: "状态", render: (row) => statusBadge(row.status) },
    ],
    create: {
      label: "新建专业",
      title: "新建专业",
      subtitle: "专业必须归属于一个已存在且状态正常的学院。",
      fields: [
        selectField("所属学院", "college_id", collegeOptions, { valueType: "number", placeholder: "请选择学院", searchable: true }),
        textField("专业编码", "major_code", { placeholder: "例如 CS01" }),
        textField("专业名称", "major_name", { placeholder: "例如 计算机科学与技术" }),
        textField("授予学位", "degree", { required: false, placeholder: "例如 工学学士" }),
        numberField("学制（年）", "duration_years", { min: 2, max: 8, default: 4 }),
      ],
      method: "create_major",
      successText: "专业创建成功",
    },
    emptyTitle: "暂无专业数据",
    emptyDescription: "先选择或创建一个学院，然后在这里新增专业。",
  });
}
