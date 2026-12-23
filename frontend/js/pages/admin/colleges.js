import { html } from "../../core/dom.js";
import { fetchAdminOptions, renderAdminList, textField } from "./admin-kit.js";
import { statusBadge } from "../../components/status-badge.js";

export async function render(ctx) {
  return renderAdminList(ctx, {
    eyebrow: "Organization",
    title: "学院管理",
    description: "维护学校学院基础信息。学院是专业、课程和教师归属的顶层组织，学院编码与名称均会参与后续业务校验。",
    listMethod: "list_colleges",
    idKey: "college_id",
    filters: [
      { name: "keyword", label: "学院名称 / 编码", type: "search", placeholder: "输入学院名称或编码" },
      {
        name: "status",
        label: "状态",
        type: "select",
        placeholder: "全部状态",
        options: [
          { value: "active", label: "正常" },
          { value: "inactive", label: "停用" },
        ],
      },
    ],
    columns: [
      { label: "学院", render: (row) => html`<span class="cell-main">${row.college_name}</span><span class="cell-sub mono">${row.college_code}</span>` },
      { label: "学院编码", render: (row) => html`<span class="mono">${row.college_code}</span>` },
      { label: "状态", render: (row) => statusBadge(row.status) },
      { label: "学院编号", className: "numeric", render: (row) => `#${row.college_id}` },
    ],
    create: {
      label: "新建学院",
      title: "新建学院",
      subtitle: "学院编码建议使用大写字母与数字，创建后可继续维护其专业。",
      fields: [
        textField("学院编码", "college_code", { placeholder: "例如 CS", pattern: "^[A-Za-z0-9_-]+$", patternMessage: "学院编码只能包含字母、数字、下划线和连字符" }),
        textField("学院名称", "college_name", { placeholder: "例如 计算机科学与技术学院" }),
      ],
      method: "create_college",
      successText: "学院创建成功",
    },
    emptyTitle: "暂无学院数据",
    emptyDescription: "可以创建第一个学院，再继续维护专业和班级。",
  });
}
