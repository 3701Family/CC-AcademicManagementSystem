import { html, renderHtml } from "../../core/dom.js";
import { formatDateTime } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { renderDataTable } from "../../components/data-table.js";
import { openFormDialog } from "../../components/form-panel.js";
import { statusBadge } from "../../components/status-badge.js";
import { toast } from "../../components/toast.js";

export async function render(ctx) {
  const { app } = ctx;
  const [roles, permissions] = await Promise.all([
    app.api.call("admin", "list_roles", {}),
    app.api.call("admin", "list_permissions", {}),
  ]);
  const roleRows = Array.isArray(roles) ? roles : roles.items ?? [];
  const permissionRows = Array.isArray(permissions) ? permissions : permissions.items ?? [];
  const permissionOptions = permissionRows.map((item) => ({ value: item.permission_code, label: `${item.permission_name}（${item.permission_code}）` }));

  async function managePermission(role) {
    const result = await openFormDialog({
      title: `角色权限 · ${role.role_name}`,
      subtitle: `角色 ${role.role_code} · 权限变更立即影响拥有该角色的账号`,
      size: "wide",
      fields: [
        {
          name: "operation",
          label: "操作",
          type: "select",
          required: true,
          placeholder: false,
          options: [
            { value: "grant", label: "授予权限" },
            { value: "revoke", label: "撤销权限" },
          ],
          default: "grant",
        },
        { name: "permission_code", label: "权限", type: "select", required: true, placeholder: "请选择权限", options: permissionOptions, searchable: true, span: "all" },
      ],
      intro: html`<div class="callout warning">${icon("warning", 16)}<div>授予或撤销角色权限属于敏感操作，会记录审计。请确认权限编码与业务影响；后端仍会始终执行权限校验。</div></div>`,
      submitText: "确认执行",
      submitIcon: "key",
      onSubmit: async (values) => {
        const method = values.operation === "grant" ? "grant_permission" : "revoke_permission";
        return app.api.call("admin", method, { role_code: role.role_code, permission_code: values.permission_code });
      },
    });
    if (result) {
      toast.operation(result, "角色权限已更新");
      await ctx.refresh();
    }
  }

  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Access control</span>
        <h1 class="page-title">角色权限</h1>
        <p class="page-desc">查看内置角色与权限目录，创建自定义角色并为角色授予或撤销权限。角色是权限的集合，账号通过拥有角色获得能力；具体授权以后端为准。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-roles-refresh>${icon("refresh", 15)}刷新</button>
        <button class="btn btn-primary" type="button" data-create-role>${icon("plus", 15)}新建角色</button>
      </div>
    </div>
    <section class="card">
      <div class="card-header">
        <div><div class="card-title">角色列表</div><div class="card-subtitle">共 ${roleRows.length} 个角色 · 内置角色是系统初始权限配置</div></div>
      </div>
      <div class="card-body" data-roles-table></div>
    </section>
    <section class="card">
      <div class="card-header">
        <div><div class="card-title">权限目录</div><div class="card-subtitle">共 ${permissionRows.length} 项权限 · 权限编码是后端鉴权的最终标识</div></div>
      </div>
      <div class="card-body" data-permissions-table></div>
    </section>
  `);
  const rolesHost = root.querySelector("[data-roles-table]");
  rolesHost.appendChild(
    renderDataTable({
      columns: [
        { label: "角色", render: (row) => html`<span class="cell-main">${row.role_name}</span><span class="cell-sub mono">${row.role_code}</span>` },
        { label: "说明", render: (row) => html`<span class="text-small text-2">${row.description || "—"}</span>` },
        { label: "类型", render: (row) => (row.builtin ? html`<span class="badge info no-dot">内置</span>` : html`<span class="badge neutral no-dot">自定义</span>`) },
        { label: "状态", render: (row) => statusBadge(row.status) },
        {
          label: "操作",
          className: "actions-cell",
          render: (row) => html`<button class="btn btn-soft btn-sm" type="button" data-role-permission="${row.role_code}" data-role-name="${row.role_name}" data-write>${icon("key", 14)}权限</button>`,
        },
      ],
      rows: roleRows,
      rowKey: (row) => row.role_code,
      emptyTitle: "暂无角色",
      emptyDescription: "请先初始化系统角色或创建自定义角色。",
    }),
  );
  rolesHost.addEventListener("click", (event) => {
    const button = event.target.closest("[data-role-permission]");
    if (!button) return;
    const role = roleRows.find((item) => item.role_code === button.dataset.rolePermission);
    if (role) managePermission(role);
  });
  const permissionsHost = root.querySelector("[data-permissions-table]");
  permissionsHost.appendChild(
    renderDataTable({
      columns: [
        { label: "权限", render: (row) => html`<span class="cell-main">${row.permission_name}</span><span class="cell-sub mono">${row.permission_code}</span>` },
        { label: "模块", render: (row) => html`<span class="tag">${row.module}</span>` },
        { label: "说明", render: (row) => html`<span class="text-small text-2">${row.description || "—"}</span>` },
      ],
      rows: permissionRows,
      rowKey: (row) => row.permission_code,
      emptyTitle: "暂无权限目录",
      emptyDescription: "权限目录应由后端初始化提供。",
    }),
  );

  root.querySelector("[data-create-role]").addEventListener("click", async () => {
    const result = await openFormDialog({
      title: "新建角色",
      subtitle: "角色编码用于程序鉴权与授权，创建后不建议修改；角色名称用于界面展示。",
      fields: [
        { name: "role_code", label: "角色编码", type: "text", required: true, placeholder: "例如 tutor", pattern: "^[A-Za-z0-9_.-]+$", patternMessage: "角色编码只能包含字母、数字、下划线、点和短横线" },
        { name: "role_name", label: "角色名称", type: "text", required: true, placeholder: "例如 学业导师" },
        { name: "description", label: "角色说明", type: "textarea", required: false, rows: 3, placeholder: "选填，说明该角色的职责与适用人员" },
      ],
      submitText: "创建角色",
      onSubmit: async (values) => app.api.call("admin", "create_role", { ...values, description: values.description ?? "" }),
    });
    if (result) {
      toast.operation(result, "角色创建成功");
      await ctx.refresh();
    }
  });
  root.querySelector("[data-roles-refresh]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    await ctx.refresh();
  });
  return root;
}
