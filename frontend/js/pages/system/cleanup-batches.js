import { html } from "../../core/dom.js";
import { formatDateTime } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { statusBadge } from "../../components/status-badge.js";
import { renderAdminList } from "../admin/admin-kit.js";

function openBatchDetail(row) {
  openDrawer({
    title: `清理批次 #${row.batch_id}`,
    subtitle: `${row.target_table} · ${row.dry_run ? "试运行" : "真实执行"} · ${formatDateTime(row.executed_at)}`,
    wide: true,
    body: html`
      <div class="stack">
        <div class="stat-strip">
          <div><span>扫描记录</span><strong>${row.scanned_count}</strong></div>
          <div><span>${row.dry_run ? "预计删除" : "实际删除"}</span><strong>${row.deleted_count}</strong></div>
          <div><span>批次状态</span><strong style="font-size:15px">${statusBadge(row.status)}</strong></div>
        </div>
        <dl class="description-list">
          <div class="description-item"><dt>目标表 / 白名单键</dt><dd class="mono">${row.target_table}</dd></div>
          <div class="description-item"><dt>执行模式</dt><dd>${row.dry_run ? "试运行（dry_run）" : "真实执行"}</dd></div>
          <div class="description-item"><dt>执行账号</dt><dd>${row.executed_by ? `账号 #${row.executed_by}` : "—"}</dd></div>
          <div class="description-item"><dt>执行时间</dt><dd>${formatDateTime(row.executed_at)}</dd></div>
          <div class="description-item span-all"><dt>清理原因</dt><dd>${row.reason || "—"}</dd></div>
        </dl>
        <section>
          <div class="section-title"><h3>条件快照</h3><span>criteria_json</span></div>
          <pre class="detail-code">${row.criteria_json || "（无附加条件）"}</pre>
        </section>
        <div class="callout">${icon("info", 16)}<div>清理批次由后端留存服务记录，用于追溯清理范围与结果。批次记录页面只读展示。</div></div>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

export async function render(ctx) {
  return renderAdminList(ctx, {
    facade: "system",
    eyebrow: "System operations",
    title: "清理批次",
    description: "查看后端记录的清理批次，包括目标表白名单键、试运行或真实执行、扫描与删除数量、清理原因和执行时间。点击批次可查看条件快照。",
    listMethod: "list_cleanup_batches",
    idKey: "batch_id",
    pageSize: 12,
    columns: [
      { label: "批次", render: (row) => html`<span class="cell-main">批次 #${row.batch_id}</span><span class="cell-sub mono">${row.target_table}</span>` },
      { label: "模式", render: (row) => (row.dry_run ? html`<span class="badge info">试运行</span>` : html`<span class="badge warning">正式执行</span>`) },
      { label: "扫描 / 删除", className: "numeric", render: (row) => `${row.scanned_count} / ${row.deleted_count}` },
      { label: "状态", render: (row) => statusBadge(row.status) },
      { label: "清理原因", render: (row) => html`<span class="text-small text-2">${row.reason || "—"}</span>` },
      { label: "执行账号", render: (row) => (row.executed_by ? `#${row.executed_by}` : "—") },
      { label: "执行时间", render: (row) => formatDateTime(row.executed_at) },
    ],
    rowKey: (row) => row.batch_id,
    rowClick: (row) => openBatchDetail(row),
    rowActions: [{ key: "view", label: "详情", icon: "eye", handler: (row) => openBatchDetail(row) }],
    emptyTitle: "暂无清理批次",
    emptyDescription: "在数据清理页面创建并执行清理后，批次记录会显示在这里。",
  });
}
