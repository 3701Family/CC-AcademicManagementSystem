import { html } from "../../core/dom.js";
import { formatDateTime } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { statusBadge } from "../../components/status-badge.js";
import { renderAdminList } from "./admin-kit.js";

function openAuditDetail(row) {
  openDrawer({
    title: `审计日志 #${row.audit_id}`,
    subtitle: `${row.actor_username} · ${formatDateTime(row.created_at)}`,
    wide: true,
    body: html`
      <div class="stack">
        <dl class="description-list">
          <div class="description-item"><dt>操作人</dt><dd>${row.actor_username}${row.actor_account_id ? `（账号 #${row.actor_account_id}）` : ""}</dd></div>
          <div class="description-item"><dt>结果</dt><dd>${statusBadge(row.result)}</dd></div>
          <div class="description-item"><dt>动作</dt><dd class="mono">${row.action}</dd></div>
          <div class="description-item"><dt>目标</dt><dd>${row.target_type ? `${row.target_type}${row.target_id ? ` #${row.target_id}` : ""}` : "—"}</dd></div>
          <div class="description-item"><dt>IP 地址</dt><dd class="mono">${row.ip_address || "—"}</dd></div>
          <div class="description-item"><dt>客户端</dt><dd>${row.client_name || "—"}</dd></div>
          <div class="description-item"><dt>发生时间</dt><dd>${formatDateTime(row.created_at)}</dd></div>
          <div class="description-item"><dt>日志编号</dt><dd class="mono">#${row.audit_id}</dd></div>
        </dl>
        <section>
          <div class="section-title"><h3>审计详情</h3><span>detail</span></div>
          <pre class="detail-code">${row.detail || "（无附加详情）"}</pre>
        </section>
        <div class="callout">${icon("shield", 16)}<div>审计日志只读保存，用于追溯管理操作。详细信息中的字段内容取决于对应用例记录的审计上下文。</div></div>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

export async function render(ctx) {
  return renderAdminList(ctx, {
    eyebrow: "Academic governance",
    title: "操作审计",
    description: "查询管理操作审计日志，支持按操作人、动作、目标和结果筛选。审计记录只读保存，不提供修改或删除入口。",
    listMethod: "list_audit",
    idKey: "audit_id",
    filters: [
      { name: "actor_username", label: "操作人用户名", type: "text", placeholder: "例如 admin" },
      { name: "action", label: "动作", type: "text", placeholder: "例如 identity.registration.approve" },
      { name: "target_type", label: "目标类型", type: "text", placeholder: "例如 account / student" },
      {
        name: "result",
        label: "结果",
        type: "select",
        placeholder: "全部结果",
        options: [
          { value: "success", label: "成功" },
          { value: "failed", label: "失败" },
        ],
      },
      { name: "date_from", label: "开始日期", type: "date" },
      { name: "date_to", label: "结束日期", type: "date" },
    ],
    columns: [
      { label: "时间", render: (row) => formatDateTime(row.created_at) },
      { label: "操作人", render: (row) => html`<span class="cell-main">${row.actor_username}</span><span class="cell-sub">${row.actor_account_id ? `账号 #${row.actor_account_id}` : "匿名 / 系统"}</span>` },
      { label: "动作", render: (row) => html`<span class="mono" style="font-size:12px">${row.action}</span>` },
      { label: "目标", render: (row) => (row.target_type ? html`<span class="tag">${row.target_type}</span> <span class="mono">${row.target_id ?? "—"}</span>` : html`<span class="muted">—</span>`) },
      { label: "结果", render: (row) => statusBadge(row.result) },
      { label: "客户端", render: (row) => html`<span class="text-small text-2">${row.client_name || "—"}</span><span class="cell-sub mono">${row.ip_address || ""}</span>` },
    ],
    rowClick: (row) => openAuditDetail(row),
    rowActions: [{ key: "view", label: "详情", icon: "eye", handler: (row) => openAuditDetail(row) }],
    emptyTitle: "暂无审计日志",
    emptyDescription: "调整筛选条件后重试；系统产生管理操作后会自动记录审计。",
  });
}
