import { html } from "../../core/dom.js";
import { formatDateTime } from "../../core/formatter.js";
import { confirmAction } from "../../components/confirm-dialog.js";
import { openFormDialog } from "../../components/form-panel.js";
import { statusBadge } from "../../components/status-badge.js";
import { toast } from "../../components/toast.js";
import { icon } from "../../components/icon.js";
import { renderAdminList } from "./admin-kit.js";

export async function render(ctx) {
  const { app } = ctx;

  async function approveRequest(row, { reload }) {
    const result = await openFormDialog({
      title: "通过角色申请",
      subtitle: `申请 #${row.request_id} · 账号 #${row.account_id} · 申请角色 ${row.role_code || `#${row.role_id}`}`,
      fields: [{ name: "remark", label: "审核备注", type: "textarea", required: false, rows: 3, placeholder: "选填，例如 已核对助教培训记录" }],
      intro: html`<div class="callout">${icon("info", 16)}<div>通过后将立即为申请账号授予对应角色。角色权限在用户下次发起请求时生效，最终以后端鉴权为准。</div></div>`,
      submitText: "确认通过",
      submitIcon: "check",
      onSubmit: async (values) => {
        const payload = { request_id: row.request_id, approved: true, remark: values.remark || "" };
        const scope = JSON.stringify(payload);
        const idempotencyKey = app.idempotency.keyFor("admin", "review_role_request", scope);
        const operation = await app.api.call("admin", "review_role_request", payload, { idempotencyKey });
        app.idempotency.clear("admin", "review_role_request", scope);
        return operation;
      },
    });
    if (result) {
      toast.operation(result, "角色申请已通过");
      await reload(true);
    }
  }

  async function rejectRequest(row, { reload }) {
    const accepted = await confirmAction({
      title: `驳回角色申请 #${row.request_id}？`,
      message: `账号 #${row.account_id} 申请角色 ${row.role_code || `#${row.role_id}`}。驳回后该申请不能再次审核通过。`,
      confirmText: "确认驳回",
      danger: true,
      requireReason: true,
      reasonLabel: "驳回原因",
      reasonRequired: true,
      reasonPlaceholder: "请填写驳回原因",
    });
    if (!accepted) return;
    const payload = { request_id: row.request_id, approved: false, remark: accepted.reason };
    const scope = JSON.stringify(payload);
    const idempotencyKey = app.idempotency.keyFor("admin", "review_role_request", scope);
    try {
      const operation = await app.api.call("admin", "review_role_request", payload, { idempotencyKey });
      app.idempotency.clear("admin", "review_role_request", scope);
      toast.operation(operation, "角色申请已驳回");
      await reload(true);
    } catch (error) {
      toast.error(error);
    }
  }

  return renderAdminList(ctx, {
    eyebrow: "Identity governance",
    title: "角色申请审核",
    description: "审核已有账号提交的新角色申请。通过后将授予对应角色，驳回需填写原因；审核结果与备注会被记录并可供审计追溯。",
    listMethod: "list_role_requests",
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
      { label: "申请", render: (row) => html`<span class="cell-main">#${row.request_id} · 申请角色 ${row.role_code || `#${row.role_id}`}</span><span class="cell-sub">账号 #${row.account_id} · 角色编号 #${row.role_id}</span>` },
      { label: "申请理由", render: (row) => html`<span class="text-small text-2">${row.reason || "—"}</span>` },
      { label: "状态", render: (row) => statusBadge(row.status) },
      { label: "提交时间", render: (row) => formatDateTime(row.submitted_at) },
      { label: "审核备注", render: (row) => (row.review_remark ? html`<span class="text-small text-2">${row.review_remark}</span>` : html`<span class="muted">—</span>`) },
    ],
    rowActions: [
      { key: "approve", label: "通过", icon: "check", tone: "soft", visible: (row) => row.status === "pending", handler: (row, api) => approveRequest(row, api) },
      { key: "reject", label: "驳回", icon: "x", tone: "danger-soft", visible: (row) => row.status === "pending", handler: (row, api) => rejectRequest(row, api) },
    ],
    emptyTitle: "暂无角色申请",
    emptyDescription: "当前筛选条件下没有角色申请。",
  });
}
