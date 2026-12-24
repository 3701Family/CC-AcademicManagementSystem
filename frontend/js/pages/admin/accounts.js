import { html } from "../../core/dom.js";
import { formatDateTime } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { confirmAction } from "../../components/confirm-dialog.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { openFormDialog } from "../../components/form-panel.js";
import { statusBadge } from "../../components/status-badge.js";
import { toast } from "../../components/toast.js";
import { fetchAdminOptions, renderAdminList, selectField, textField } from "./admin-kit.js";

function passwordFields() {
  return [
    { name: "new_password", label: "新密码", type: "password", required: true, autocomplete: "new-password", placeholder: "请输入符合密码策略的新密码" },
    {
      name: "confirm_password",
      label: "确认新密码",
      type: "password",
      required: true,
      autocomplete: "new-password",
      placeholder: "再次输入新密码",
      validate: (value, { raw }) => (value !== raw.new_password ? "两次输入的密码不一致" : ""),
    },
  ];
}

export async function render(ctx) {
  const { app } = ctx;
  const [{ options: roleOptions }, { options: personOptions }] = await Promise.all([
    fetchAdminOptions(ctx, "roles"),
    fetchAdminOptions(ctx, "persons"),
  ]);

  async function showAccess(account) {
    try {
      const access = await app.api.call("admin", "get_account_access", { account_id: account.account_id });
      openDrawer({
        title: `账号权限 · ${account.username}`,
        subtitle: `账号 #${account.account_id} · 人员 #${account.person_id}`,
        body: html`
          <div class="stack">
            <section>
              <div class="section-title"><h3>已有角色</h3><span>${access.roles.length} 个</span></div>
              <div class="flex wrap gap-8">${access.roles.length ? access.roles.map((role) => html`<span class="role-pill">${icon("shield", 12)}${role}</span>`) : html`<span class="muted">该账号尚未授予角色</span>`}</div>
            </section>
            <section>
              <div class="section-title"><h3>有效权限</h3><span>${access.permissions.length} 项</span></div>
              <div class="flex wrap gap-8" style="max-height:330px;overflow:auto;padding-right:3px">
                ${access.permissions.length ? access.permissions.map((code) => html`<span class="tag mono">${code}</span>`) : html`<span class="muted">该账号暂无有效权限</span>`}
              </div>
            </section>
            <div class="callout">${icon("info", 16)}<div>账号权限由账号角色及其权限集合推导。修改角色或权限后，最终授权仍由后端每次请求重新判定。</div></div>
          </div>
        `,
        footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
      });
    } catch (error) {
      toast.error(error);
    }
  }

  async function manageRole(account, { reload }) {
    if (!roleOptions.length) {
      toast.info("暂无角色", "请先创建角色，再为账号分配。");
      return;
    }
    const result = await openFormDialog({
      title: `管理账号角色 · ${account.username}`,
      subtitle: `账号 #${account.account_id} · 当前状态 ${account.status === "active" ? "正常" : "禁用"}`,
      fields: [
        { name: "operation", label: "操作", type: "select", required: true, placeholder: false, options: [{ value: "grant", label: "授予角色" }, { value: "revoke", label: "撤销角色" }], default: "grant" },
        selectField("角色", "role_code", roleOptions, { placeholder: "请选择角色" }),
      ],
      intro: html`<div class="callout warning">${icon("warning", 16)}<div>授予或撤销角色会立即改变账号的有效权限范围。请确认操作无误；不能移除最后一个有效管理员。</div></div>`,
      submitText: "确认执行",
      onSubmit: async (values) => {
        const method = values.operation === "grant" ? "grant_role" : "revoke_role";
        return app.api.call("admin", method, { account_id: account.account_id, role_code: values.role_code });
      },
    });
    if (result) {
      toast.operation(result, "账号角色已更新");
      await reload(true);
    }
  }

  async function resetPassword(account, { reload }) {
    const result = await openFormDialog({
      title: `重置登录密码 · ${account.username}`,
      subtitle: `账号 #${account.account_id} · 重置后该账号的现有会话将按后端策略失效`,
      fields: passwordFields(),
      intro: html`<div class="callout warning">${icon("warning", 16)}<div>密码重置属于敏感操作，请通过安全渠道将新密码告知账号所有人，并提醒其登录后及时修改。</div></div>`,
      submitText: "确认重置密码",
      submitIcon: "key",
      onSubmit: async (values) => app.api.call("admin", "reset_password", { account_id: account.account_id, new_password: values.new_password }),
    });
    if (result) {
      toast.operation(result, "账号密码已重置");
      await reload(true);
    }
  }

  async function toggleStatus(account, { reload }) {
    const enabling = account.status !== "active";
    const accepted = await confirmAction({
      title: enabling ? `启用账号 ${account.username}？` : `停用账号 ${account.username}？`,
      message: enabling
        ? "启用后账号可以正常登录并按照角色权限访问系统。"
        : "停用后该账号不能继续登录，现有会话将在后端鉴权时失效。人员档案与角色授权不会删除。",
      confirmText: enabling ? "确认启用" : "确认停用",
      danger: !enabling,
    });
    if (!accepted) return;
    try {
      const result = await app.api.call("admin", "set_account_status", { account_id: account.account_id, enabled: enabling });
      toast.operation(result, enabling ? "账号已启用" : "账号已停用");
      await reload(true);
    } catch (error) {
      toast.error(error);
    }
  }

  return renderAdminList(ctx, {
    eyebrow: "Identity governance",
    title: "账号管理",
    description: "维护登录账号、启停状态与密码重置，并查看账号的有效角色和权限。账号与人员档案分离，一个人员最多关联一个账号。",
    listMethod: "list_accounts",
    idKey: "account_id",
    filters: [
      { name: "keyword", label: "用户名", type: "search", placeholder: "输入用户名或关键字" },
      { name: "status", label: "账号状态", type: "select", placeholder: "全部状态", options: [{ value: "active", label: "正常" }, { value: "disabled", label: "禁用" }] },
    ],
    columns: [
      {
        label: "账号",
        render: (row) => html`
          <div class="table-primary">
            <span class="table-avatar">${Array.from(row.username || "账")[0].toUpperCase()}</span>
            <div><span class="cell-main">${row.username}</span><span class="cell-sub mono">账号 #${row.account_id} · 人员 #${row.person_id}</span></div>
          </div>
        `,
      },
      { label: "状态", render: (row) => statusBadge(row.status) },
      { label: "最近登录", render: (row) => formatDateTime(row.last_login_at) },
      { label: "创建时间", render: (row) => formatDateTime(row.created_at) },
    ],
    rowActions: [
      { key: "access", label: "权限", icon: "shield", handler: (row) => showAccess(row) },
      { key: "role", label: "角色", icon: "key", tone: "soft", handler: (row, api) => manageRole(row, api) },
      { key: "reset", label: "重置密码", icon: "lock", handler: (row, api) => resetPassword(row, api) },
      { key: "disable", label: "停用", icon: "x", tone: "danger-soft", visible: (row) => row.status === "active", handler: (row, api) => toggleStatus(row, api) },
      { key: "enable", label: "启用", icon: "check", tone: "soft", visible: (row) => row.status !== "active", handler: (row, api) => toggleStatus(row, api) },
    ],
    create: {
      label: "新建账号",
      title: "新建登录账号",
      subtitle: "账号关联到已有人员档案；用户名创建后作为登录标识。",
      size: "wide",
      fields: [
        selectField("关联人员", "person_id", personOptions, { valueType: "number", placeholder: "请选择人员", searchable: true, span: "all" }),
        textField("用户名", "username", { placeholder: "字母、数字或下划线", autocomplete: "off" }),
        { name: "password", label: "初始密码", type: "password", required: true, autocomplete: "new-password", placeholder: "请设置符合策略的初始密码" },
        {
          name: "confirm_password",
          label: "确认初始密码",
          type: "password",
          required: true,
          autocomplete: "new-password",
          placeholder: "再次输入初始密码",
          validate: (value, { raw }) => (value !== raw.password ? "两次输入的密码不一致" : ""),
        },
        {
          name: "role_codes",
          label: "初始角色",
          type: "checkboxes",
          options: roleOptions,
          default: [],
          help: "可暂不分配角色，创建后在账号列表中通过“角色”操作授予。",
        },
      ],
      buildPayload: (values) => {
        const { confirm_password, ...payload } = values;
        return { ...payload, role_codes: payload.role_codes ?? [] };
      },
      method: "create_account",
      successText: "账号创建成功",
    },
    emptyTitle: "暂无账号数据",
    emptyDescription: "创建账号前需要先有人员档案。",
  });
}
