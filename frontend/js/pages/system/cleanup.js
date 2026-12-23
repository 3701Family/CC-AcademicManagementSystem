import { html, renderHtml } from "../../core/dom.js";
import { formatDateTime } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { renderDataTable } from "../../components/data-table.js";
import { openFormDialog } from "../../components/form-panel.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { confirmAction } from "../../components/confirm-dialog.js";
import { statusBadge } from "../../components/status-badge.js";
import { tableSkeleton } from "../../components/skeleton.js";
import { toast } from "../../components/toast.js";

const TARGETS = [
  { value: "idempotency_record", label: "幂等提交记录（idempotency_record）" },
  { value: "export_task", label: "已结束导出任务（export_task）" },
  { value: "registration_request", label: "待处理或被驳回的注册申请（registration_request）" },
  { value: "role_request", label: "待处理或被驳回的角色申请（role_request）" },
];

function targetLabel(target) {
  return TARGETS.find((item) => item.value === target)?.label.split("（")[0] || target;
}

function openCleanupResult(result) {
  openDrawer({
    title: `清理结果 · 批次 #${result.batch_id}`,
    subtitle: `${result.dry_run ? "清理预演（未删除数据）" : "真实清理"} · ${targetLabel(result.target_table)}`,
    body: html`
      <div class="stack">
        <div class="stat-strip">
          <div><span>扫描记录</span><strong>${result.scanned_count}</strong></div>
          <div><span>${result.dry_run ? "预计删除" : "实际删除"}</span><strong>${result.deleted_count}</strong></div>
          <div><span>批次状态</span><strong style="font-size:15px">${statusBadge(result.status)}</strong></div>
        </div>
        <dl class="description-list">
          <div class="description-item"><dt>批次编号</dt><dd class="mono">#${result.batch_id}</dd></div>
          <div class="description-item"><dt>目标表 / 白名单键</dt><dd class="mono">${result.target_table}</dd></div>
          <div class="description-item"><dt>执行模式</dt><dd>${result.dry_run ? "试运行（dry_run）" : "真实执行"}</dd></div>
          <div class="description-item"><dt>审计编号</dt><dd class="mono">${result.audit_id ? `#${result.audit_id}` : "—"}</dd></div>
          <div class="description-item span-all"><dt>清理原因</dt><dd>${result.reason || "—"}</dd></div>
        </dl>
        <div class="callout ${result.dry_run ? "" : "warning"}">
          ${icon(result.dry_run ? "info" : "warning", 16)}
          <div>${result.dry_run ? "预演只统计符合白名单与留存期限的记录，不会删除任何数据。确认真实清理范围后，可关闭试运行重新提交。" : "真实清理已按后端白名单与留存期选择性删除过程数据，核心学业、历史与审计数据不会被清理。"}</div>
        </div>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

export async function render(ctx) {
  const { app } = ctx;
  let recent = null;
  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">System operations</span>
        <h1 class="page-title">数据清理</h1>
        <p class="page-desc">仅允许清理后端白名单内的过程/临时数据。清理支持试运行（dry_run）与真实执行，留存天数、原因、扫描/删除数量和审计编号都会被记录。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-open-batches>${icon("list", 15)}全部清理批次</button>
        <button class="btn btn-secondary" type="button" data-cleanup-refresh>${icon("refresh", 15)}刷新</button>
        <button class="btn btn-danger" type="button" data-new-cleanup data-write>${icon("sliders", 15)}新建清理任务</button>
      </div>
    </div>
    <div class="callout warning">
      ${icon("warning", 16)}
      <div><strong>清理边界：</strong>核心学业、历史与审计数据不在前端或清理接口的清理决策范围内。清理只走后端白名单和批次记录；正式执行前会再次要求确认并填写原因。</div>
    </div>
    <div class="grid-2">
      <section class="card">
        <div class="card-header"><div><div class="card-title">可清理白名单</div><div class="card-subtitle">目标表由后端 config.dictionaries.CLEANUP_WHITELIST 固定</div></div></div>
        <div class="card-body">
          <div class="stack" style="gap:8px">
            ${TARGETS.map(
              (target) => html`
                <div class="list-row">
                  <span class="list-row-icon">${icon("sliders", 17)}</span>
                  <div class="list-row-main"><div class="list-row-title">${target.label.split("（")[0]}</div><div class="list-row-desc mono">${target.value}</div></div>
                </div>
              `,
            )}
          </div>
        </div>
      </section>
      <section class="card">
        <div class="card-header"><div><div class="card-title">清理规则提示</div><div class="card-subtitle">先预演，再确认正式执行</div></div></div>
        <div class="card-body">
          <ul class="list-plain">
            <li class="list-row"><span class="list-row-icon">${icon("check-circle", 17)}</span><div class="list-row-main"><div class="list-row-title">试运行不删除数据</div><div class="list-row-desc">扫描符合留存期的记录数量，便于评估影响范围。</div></div></li>
            <li class="list-row"><span class="list-row-icon">${icon("check-circle", 17)}</span><div class="list-row-main"><div class="list-row-title">按留存期过滤</div><div class="list-row-desc">只有早于留存天数的过程数据才会被纳入清理范围。</div></div></li>
            <li class="list-row"><span class="list-row-icon">${icon("check-circle", 17)}</span><div class="list-row-main"><div class="list-row-title">过程与批次可追溯</div><div class="list-row-desc">清理结果带有批次编号与审计编号，清理批次页面可查看历史。</div></div></li>
          </ul>
        </div>
      </section>
    </div>
    <section class="card">
      <div class="card-header">
        <div><div class="card-title">最近清理批次</div><div class="card-subtitle">仅展示最近 5 条，全部记录请在“全部清理批次”查看</div></div>
        <button class="btn btn-ghost btn-sm" type="button" data-open-batches>查看全部 ${icon("arrow-right", 14)}</button>
      </div>
      <div class="card-body" data-recent-cleanups></div>
    </section>
  `);
  const recentHost = root.querySelector("[data-recent-cleanups]");
  async function loadRecent() {
    try {
      recent = await app.api.call("system", "list_cleanup_batches", { page: { page: 1, page_size: 5 } });
      const host = document.createElement("div");
      host.appendChild(
        renderDataTable({
          columns: [
            { label: "批次", render: (row) => html`<span class="cell-main">#${row.batch_id}</span><span class="cell-sub mono">${row.target_table}</span>` },
            { label: "模式", render: (row) => (row.dry_run ? html`<span class="badge info">试运行</span>` : html`<span class="badge warning">正式执行</span>`) },
            { label: "扫描 / 删除", className: "numeric", render: (row) => `${row.scanned_count} / ${row.deleted_count}` },
            { label: "状态", render: (row) => statusBadge(row.status) },
            { label: "执行时间", render: (row) => formatDateTime(row.executed_at) },
            { label: "原因", render: (row) => html`<span class="text-small text-2">${row.reason || "—"}</span>` },
          ],
          rows: recent.items ?? [],
          rowKey: (row) => row.batch_id,
          emptyTitle: "暂无清理批次",
          emptyDescription: "创建并执行一次清理预演后，批次记录会显示在这里。",
        }),
      );
      recentHost.replaceChildren(host);
    } catch (error) {
      recentHost.innerHTML = renderHtml(html`<div class="callout warning">${icon("warning", 16)}<div>清理批次加载失败：${error?.message || "请稍后重试"}</div></div>`);
    }
  }

  root.querySelectorAll("[data-open-batches]").forEach((button) => button.addEventListener("click", () => ctx.navigate("system.cleanup-batches")));
  root.querySelector("[data-cleanup-refresh]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    await loadRecent();
    if (button.isConnected) {
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  });
  root.querySelector("[data-new-cleanup]").addEventListener("click", async () => {
    const values = await openFormDialog({
      title: "新建清理任务",
      subtitle: "第一步填写清理条件与原因。建议先使用“试运行”评估影响。",
      size: "wide",
      fields: [
        { name: "target", label: "清理目标（白名单）", type: "select", required: true, placeholder: false, options: TARGETS, default: "idempotency_record", span: "all" },
        { name: "retention_days", label: "留存天数", type: "number", required: true, min: 0, max: 36500, default: 30, suffix: "天", help: "只清理早于该留存天数的记录。" },
        { name: "reason", label: "清理原因", type: "textarea", required: true, rows: 3, placeholder: "请填写清理原因，例如 清理过期的幂等记录以控制过程数据规模" },
        { name: "dry_run", label: "先试运行（只统计，不删除数据）", type: "checkbox", default: true, span: "all", help: "取消勾选后将进入真实清理流程，并在执行前要求再次确认。" },
      ],
      submitText: "查看清理确认",
      submitIcon: "arrow-right",
      onSubmit: async (formValues) => formValues,
    });
    if (!values) return;
    let confirmed = true;
    if (!values.dry_run) {
      confirmed = await confirmAction({
        title: "确认执行真实数据清理？",
        message: `目标：${TARGETS.find((item) => item.value === values.target)?.label || values.target}。将清理留存超过 ${values.retention_days} 天的记录，操作不可撤销。`,
        details: html`清理原因：${values.reason}<br />仅清理后端白名单内的过程/临时数据，核心学业、历史与审计数据不会被清理。<br />批次执行结果与审计编号会显示在清理批次中。`,
        confirmText: "确认真实清理",
        danger: true,
        requireReason: false,
      }).then(Boolean);
    }
    if (!confirmed) return;
    try {
      const result = await app.api.call("system", "run_cleanup", {
        target: values.target,
        retention_days: Number(values.retention_days),
        dry_run: Boolean(values.dry_run),
        reason: values.reason,
      });
      toast.success(result.dry_run ? "清理预演完成" : "清理任务已完成", `批次 #${result.batch_id} · 扫描 ${result.scanned_count} 条${result.dry_run ? "，未删除数据" : `，实际删除 ${result.deleted_count} 条`}${result.audit_id ? ` · 审计编号 #${result.audit_id}` : ""}`);
      openCleanupResult(result);
      await loadRecent();
    } catch (error) {
      toast.error(error);
    }
  });
  const loadingCard = document.createElement("div");
  loadingCard.className = "loading-table";
  loadingCard.appendChild(tableSkeleton(6, 4));
  recentHost.replaceChildren(loadingCard);
  await loadRecent();
  return root;
}
