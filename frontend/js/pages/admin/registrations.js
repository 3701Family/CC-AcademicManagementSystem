import { html } from "../../core/dom.js";
import { formatDateTime } from "../../core/formatter.js";
import { confirmAction } from "../../components/confirm-dialog.js";
import { openFormDialog } from "../../components/form-panel.js";
import { statusBadge } from "../../components/status-badge.js";
import { toast } from "../../components/toast.js";
import { fetchAdminOptions, renderAdminList } from "./admin-kit.js";

export async function render(ctx) {
  const { app } = ctx;
  const { options: roleOptions } = await fetchAdminOptions(ctx, "roles");

  async function approveRegistration(row, { reload }) {
    const result = await openFormDialog({
      title: "通过注册申请",
      subtitle: `${row.applicant_name} · 申请用户名 ${row.desired_username}`,
      size: "wide",
      fields: [
        {
          name: "role_codes",
          label: "创建账号时授予的角色",
          type: "checkboxes",
          required: true,
          options: roleOptions,
          default: ["student"],
          help: "审核通过会按申请人填写的姓名、联系方式和密码创建账号，并分配所选角色。",
        },
        { name: "remark", label: "审核备注", type: "textarea", required: false, rows: 3, placeholder: "选填，例如 新生身份已核验" },
      ],
      submitText: "确认通过",
      submitIcon: "check",
      onSubmit: async (values) => {
        const payload = { request_id: row.request_id, approved: true, role_codes: values.role_codes ?? [], remark: values.remark || "" };
        const scope = JSON.stringify(payload);
        const idempotencyKey = app.idempotency.keyFor("admin", "review_registration", scope);
        const operation = await app.api.call("admin", "review_registration", payload, { idempotencyKey });
        app.idempotency.clear("admin", "review_registration", scope);
        return operation;
      },
    });
    if (result) {
      toast.operation(result, "注册申请已通过");
      await reload(true);
    }
  }

  async function rejectRegistration(row, { reload }) {
    const accepted = await confirmAction({
      title: `驳回 ${row.applicant_name} 的注册申请？`,
      message: `申请人期望的用户名为 ${row.desired_username}。驳回后该申请不能再被审核通过。`,
      confirmText: "确认驳回",
      danger: true,
      requireReason: true,
      reasonLabel: "驳回原因",
      reasonRequired: true,
      reasonPlaceholder: "请填写驳回原因，例如 身份信息无法核验",
    });
    if (!accepted) return;
    const payload = { request_id: row.request_id, approved: false, role_codes: [], remark: accepted.reason };
    const scope = JSON.stringify(payload);
    const idempotencyKey = app.idempotency.keyFor("admin", "review_registration", scope);
    try {
      const operation = await app.api.call("admin", "review_registration", payload, { idempotencyKey });
      app.idempotency.clear("admin", "review_registration", scope);
      toast.operation(operation, "注册申请已驳回");
      await reload(true);
    } catch (error) {
      toast.error(error);
    }
  }

  return renderAdminList(ctx, {
    eyebrow: "Identity governance",
    title: "注册申请审核",
    description: "审核新用户提交的注册申请。通过时系统会创建账号并分配角色；驳回时保留申请记录与审核备注，所有审核操作均有审计日志。",
    listMethod: "list_registration_requests",
    idKey: "request_id",
    filters: [
      {
        name: "status",
        label: "审核状态",
        type: "select",
        placeholder: "全部状态",
        options: [
          { value: "pending", label: "待审核" },
          { value: "approved", label: "已通过" },
          { value: "rejected", label: "已驳回" },
        ],
      },
    ],
    columns: [
      { label: "申请人", render: (row) => html`<span class="cell-main">${row.applicant_name}</span><span class="cell-sub mono">期望用户名：${row.desired_username} · 申请 #${row.request_id}</span>` },
      { label: "联系方式", render: (row) => html`<span class="cell-main">${row.contact || "—"}</span><span class="cell-sub">${row.email || "未填写邮箱"}</span>` },
      { label: "申请理由", render: (row) => html`<span class="text-small text-2">${row.reason || "—"}</span>` },
      { label: "状态", render: (row) => statusBadge(row.status) },
      { label: "提交时间", render: (row) => formatDateTime(row.submitted_at) },
      { label: "审核备注", render: (row) => (row.review_remark ? html`<span class="text-small text-2">${row.review_remark}</span>` : html`<span class="muted">—</span>`) },
    ],
    rowActions: [
      { key: "approve", label: "通过", icon: "check", tone: "soft", visible: (row) => row.status === "pending", handler: (row, api) => approveRegistration(row, api) },
      { key: "reject", label: "驳回", icon: "x", tone: "danger-soft", visible: (row) => row.status === "pending", handler: (row, api) => rejectRegistration(row, api) },
    ],
    emptyTitle: "暂无注册申请",
    emptyDescription: "当前筛选条件下没有注册申请。",
  });
}
