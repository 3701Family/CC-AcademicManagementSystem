import { html, renderHtml } from "../../core/dom.js";
import { fetchAdminOptions, numberField, renderAdminList, selectField, textField } from "./admin-kit.js";
import { statusBadge } from "../../components/status-badge.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { icon } from "../../components/icon.js";

async function openClassDetail(row, ctx) {
  let detail;
  try {
    detail = await ctx.app.api.call("admin", "get_class", { class_id: row.class_id });
  } catch (error) {
    ctx.app.handleActionError(error);
    return;
  }
  openDrawer({
    title: detail.class_name,
    subtitle: `${detail.class_code} · ${detail.college_name || "学院待完善"} · ${detail.major_name || "专业待完善"}`,
    body: html`
      <div class="stack">
        <dl class="description-list">
          <div class="description-item"><dt>班级编号</dt><dd class="mono">#${detail.class_id}</dd></div>
          <div class="description-item"><dt>班级编码</dt><dd class="mono">${detail.class_code}</dd></div>
          <div class="description-item"><dt>班级名称</dt><dd>${detail.class_name}</dd></div>
          <div class="description-item"><dt>状态</dt><dd>${statusBadge(detail.status)}</dd></div>
          <div class="description-item"><dt>所属学院</dt><dd>${detail.college_name || `#${detail.college_id ?? "—"}`}</dd></div>
          <div class="description-item"><dt>所属专业</dt><dd>${detail.major_name || `#${detail.major_id}`}</dd></div>
          <div class="description-item"><dt>年级</dt><dd>${detail.grade_year} 级</dd></div>
          <div class="description-item"><dt>预计毕业年份</dt><dd>${detail.expected_graduation_year ?? "—"}</dd></div>
          <div class="description-item span-all"><dt>负责辅导员</dt><dd>${detail.counselor_name || "尚未分配"}</dd></div>
        </dl>
        <div class="callout">${icon("info", 16)}<div>该详情来自 get_class 接口。班级学生归属与辅导员带班关系可在学生管理、辅导员管理中进一步维护。</div></div>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

export async function render(ctx) {
  const { options: majorOptions } = await fetchAdminOptions(ctx, "majors");
  return renderAdminList(ctx, {
    eyebrow: "Organization",
    title: "班级管理",
    description: "维护行政班级及所属专业、年级与预计毕业年份。点击班级可查看详情；学生分班与辅导员分配分别在学生、辅导员模块中处理。",
    listMethod: "list_classes",
    idKey: "class_id",
    filters: [
      { name: "keyword", label: "班级名称 / 编码", type: "search", placeholder: "输入班级名称或编码" },
      { name: "major_id", label: "所属专业", type: "select", valueType: "number", placeholder: "全部专业", options: majorOptions, searchable: true },
      { name: "grade_year", label: "年级", type: "number", min: 2000, max: 2100, placeholder: "例如 2024" },
      { name: "status", label: "状态", type: "select", placeholder: "全部状态", options: [{ value: "active", label: "正常" }, { value: "inactive", label: "停用" }] },
    ],
    columns: [
      { label: "班级", render: (row) => html`<span class="cell-main">${row.class_name}</span><span class="cell-sub mono">${row.class_code}</span>` },
      { label: "专业", render: (row) => html`<span class="cell-main">${row.major_name || "—"}</span><span class="cell-sub">${row.college_name || "—"}</span>` },
      { label: "年级", className: "numeric", render: (row) => `${row.grade_year} 级` },
      { label: "预计毕业", className: "numeric", render: (row) => row.expected_graduation_year ?? "—" },
      { label: "负责辅导员", render: (row) => row.counselor_name || "—" },
      { label: "状态", render: (row) => statusBadge(row.status) },
    ],
    rowClick: (row, context) => openClassDetail(row, context),
    rowActions: [{ key: "view", label: "详情", icon: "eye", handler: (row, { ctx: context }) => openClassDetail(row, context) }],
    create: {
      label: "新建班级",
      title: "新建班级",
      subtitle: "班级需归属于一个已有专业，年级一般填写入学年份。",
      fields: [
        selectField("所属专业", "major_id", majorOptions, { valueType: "number", placeholder: "请选择专业", searchable: true }),
        textField("班级编码", "class_code", { placeholder: "例如 CS2401" }),
        textField("班级名称", "class_name", { placeholder: "例如 计科2401班" }),
        numberField("年级", "grade_year", { min: 2000, max: 2100, default: new Date().getFullYear() }),
        { name: "expected_graduation_year", label: "预计毕业年份", type: "number", min: 2000, max: 2200, placeholder: "选填，例如 2028" },
      ],
      method: "create_class",
      successText: "班级创建成功",
    },
    emptyTitle: "暂无班级数据",
    emptyDescription: "先维护专业，再创建行政班级。",
  });
}
