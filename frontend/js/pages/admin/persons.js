import { html } from "../../core/dom.js";
import { formatDateTime, genderLabel } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { openFormDialog } from "../../components/form-panel.js";
import { statusBadge } from "../../components/status-badge.js";
import { toast } from "../../components/toast.js";
import { renderAdminList, textField } from "./admin-kit.js";

function optionalPersonFields() {
  return [
    {
      name: "gender",
      label: "性别",
      type: "select",
      required: false,
      placeholder: "未填写",
      options: [
        { value: "male", label: "男" },
        { value: "female", label: "女" },
      ],
      nullOnEmpty: true,
    },
    { name: "birth_date", label: "出生日期", type: "date", required: false, nullOnEmpty: true },
    { name: "phone", label: "联系电话", type: "text", required: false, placeholder: "选填", nullOnEmpty: true },
    { name: "email", label: "电子邮箱", type: "email", required: false, placeholder: "选填", nullOnEmpty: true },
    { name: "id_number", label: "证件号码", type: "text", required: false, placeholder: "选填", span: "all", nullOnEmpty: true },
  ];
}

function createFields() {
  return [
    textField("姓名", "full_name", { placeholder: "请输入人员真实姓名" }),
    ...optionalPersonFields(),
  ];
}

function editFields(person) {
  return [
    textField("姓名", "full_name", { placeholder: "请输入人员真实姓名" }),
    ...optionalPersonFields().map((field) => ({
      ...field,
      default: person[field.name] ?? "",
    })),
  ];
}

function personDrawer(person) {
  openDrawer({
    title: person.full_name,
    subtitle: `人员编号 #${person.person_id}`,
    body: html`
      <div class="stack">
        <dl class="description-list">
          <div class="description-item"><dt>姓名</dt><dd>${person.full_name}</dd></div>
          <div class="description-item"><dt>状态</dt><dd>${statusBadge(person.status)}</dd></div>
          <div class="description-item"><dt>性别</dt><dd>${genderLabel(person.gender)}</dd></div>
          <div class="description-item"><dt>出生日期</dt><dd>${person.birth_date || "—"}</dd></div>
          <div class="description-item"><dt>联系电话</dt><dd>${person.phone || "—"}</dd></div>
          <div class="description-item"><dt>电子邮箱</dt><dd>${person.email || "—"}</dd></div>
          <div class="description-item span-all"><dt>证件号码</dt><dd>${person.id_number || "—"}</dd></div>
          <div class="description-item"><dt>创建时间</dt><dd>${formatDateTime(person.created_at)}</dd></div>
          <div class="description-item"><dt>更新时间</dt><dd>${formatDateTime(person.updated_at)}</dd></div>
        </dl>
        <div class="callout">${icon("shield", 16)}<div>人员信息属于个人基础档案。创建教师、学生、辅导员或账号时，都需要引用已有的人员编号。</div></div>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

export async function render(ctx) {
  const { app } = ctx;
  async function viewPerson(row) {
    const person = await app.api.call("admin", "get_person", { person_id: row.person_id });
    personDrawer(person);
  }
  async function editPerson(row, { reload }) {
    const person = await app.api.call("admin", "get_person", { person_id: row.person_id });
    const result = await openFormDialog({
      title: "编辑人员信息",
      subtitle: `${person.full_name} · 人员 #${person.person_id}`,
      fields: editFields(person),
      submitText: "保存修改",
      onSubmit: async (values) => app.api.call("admin", "update_person", { ...values, person_id: person.person_id }),
    });
    if (result) {
      toast.operation(result, "人员信息已更新");
      await reload(true);
    }
  }
  return renderAdminList(ctx, {
    eyebrow: "Organization",
    title: "人员档案",
    description: "维护所有学生、教师、辅导员与管理员共同使用的人员基础档案。人员本身不等同于账号，也不直接决定角色。",
    listMethod: "list_persons",
    idKey: "person_id",
    filters: [
      { name: "keyword", label: "姓名 / 联系方式", type: "search", placeholder: "输入姓名、手机号或邮箱" },
      { name: "status", label: "状态", type: "select", placeholder: "全部状态", options: [{ value: "active", label: "正常" }, { value: "inactive", label: "停用" }] },
    ],
    columns: [
      {
        label: "人员",
        render: (row) => html`
          <div class="table-primary">
            <span class="table-avatar">${Array.from(row.full_name || "人")[0]}</span>
            <div><span class="cell-main">${row.full_name}</span><span class="cell-sub">${genderLabel(row.gender)} · 人员 #${row.person_id}</span></div>
          </div>
        `,
      },
      { label: "联系电话", render: (row) => row.phone || html`<span class="muted">—</span>` },
      { label: "电子邮箱", render: (row) => row.email || html`<span class="muted">—</span>` },
      { label: "状态", render: (row) => statusBadge(row.status) },
      { label: "创建时间", render: (row) => formatDateTime(row.created_at) },
    ],
    rowActions: [
      { key: "view", label: "查看", icon: "eye", handler: (row) => viewPerson(row) },
      { key: "edit", label: "编辑", icon: "edit", tone: "soft", handler: (row, api) => editPerson(row, api) },
    ],
    create: {
      label: "新建人员",
      title: "新建人员档案",
      subtitle: "人员档案是创建学生、教师、辅导员和登录账号的前置条件。",
      fields: createFields(),
      method: "create_person",
      successText: "人员档案创建成功",
    },
    emptyTitle: "暂无人员档案",
    emptyDescription: "新建人员后，才能进一步创建教师、学生、辅导员和账号。",
  });
}
