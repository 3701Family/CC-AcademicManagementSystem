import { html, renderHtml } from "./dom.js";
import { mapError } from "./error-mapper.js";
import { events, EVENTS } from "./events.js";
import { openOverlay } from "./overlay.js";
import { formatBytes, formatDateTime, safeText } from "./formatter.js";
import { icon } from "../components/icon.js";
import { statusBadge } from "../components/status-badge.js";
import { toast } from "../components/toast.js";

function canLoad(session, section) {
  if (section === "recovery") return session.hasPermission("system.health.view");
  if (section === "exports") return session.hasPermission("system.export.manage");
  if (section === "cleanups") return session.hasPermission("system.cleanup.manage");
  if (section === "backups") return session.hasRole("admin");
  return false;
}

export function taskPermissions(session) {
  return {
    recovery: canLoad(session, "recovery"),
    exports: canLoad(session, "exports"),
    cleanups: canLoad(session, "cleanups"),
    backups: canLoad(session, "backups"),
  };
}

export async function loadTaskCenterData(app) {
  const { session, api } = app;
  const permissions = taskPermissions(session);
  const tasks = [];
  const result = { permissions, exports: null, backups: null, cleanups: null, recovery: null, errors: [] };
  if (permissions.recovery) {
    tasks.push(
      api
        .read("system", "recovery_state", {}, { force: true })
        .then((value) => {
          result.recovery = value;
        })
        .catch((error) => result.errors.push({ section: "恢复状态", error })),
    );
  }
  if (permissions.exports) {
    tasks.push(
      api
        .read("system", "list_export_tasks", { page: { page: 1, page_size: 10 } }, { force: true })
        .then((value) => {
          result.exports = value;
        })
        .catch((error) => result.errors.push({ section: "导出任务", error })),
    );
  }
  if (permissions.backups) {
    tasks.push(
      api
        .read("system", "list_backups", {}, { force: true })
        .then((value) => {
          result.backups = value;
        })
        .catch((error) => result.errors.push({ section: "备份记录", error })),
    );
  }
  if (permissions.cleanups) {
    tasks.push(
      api
        .read("system", "list_cleanup_batches", { page: { page: 1, page_size: 10 } }, { force: true })
        .then((value) => {
          result.cleanups = value;
        })
        .catch((error) => result.errors.push({ section: "清理批次", error })),
    );
  }
  await Promise.all(tasks);
  return result;
}

function metaLine(parts) {
  return parts.filter(Boolean).join(" · ");
}

function renderExportItems(page) {
  const items = page?.items ?? [];
  if (!items.length) return html`<div class="task-item"><div class="task-item-content"><div class="task-item-meta">暂无导出任务</div></div></div>`;
  return items.map(
    (task) => html`
      <div class="task-item">
        <span class="task-item-icon">${icon(task.status === "failed" ? "error-circle" : "download", 16)}</span>
        <div class="task-item-content">
          <div class="task-item-title">导出任务 #${task.task_id} ${statusBadge(task.status)} <span class="tag">${task.task_type}</span></div>
          <div class="task-item-meta">${metaLine([formatDateTime(task.created_at), task.file_path ? `文件：${task.file_path}` : "", task.error_message ? `失败原因：${task.error_message}` : ""])}</div>
        </div>
      </div>
    `,
  );
}

function renderBackupItems(backups) {
  if (!Array.isArray(backups) || !backups.length) {
    return html`<div class="task-item"><div class="task-item-content"><div class="task-item-meta">暂无冷备记录</div></div></div>`;
  }
  return backups.slice(0, 10).map(
    (backup) => html`
      <div class="task-item">
        <span class="task-item-icon">${icon("database", 16)}</span>
        <div class="task-item-content">
          <div class="task-item-title">${backup.backup_name} <span class="badge success">已生成</span></div>
          <div class="task-item-meta">${metaLine([formatDateTime(backup.created_at), `${backup.file_count} 个文件`, formatBytes(backup.total_bytes), backup.actor ? `操作人 ${backup.actor}` : "", backup.note || ""])}</div>
        </div>
      </div>
    `,
  );
}

function renderCleanupItems(page) {
  const items = page?.items ?? [];
  if (!items.length) return html`<div class="task-item"><div class="task-item-content"><div class="task-item-meta">暂无清理批次</div></div></div>`;
  return items.map(
    (batch) => html`
      <div class="task-item">
        <span class="task-item-icon">${icon("sliders", 16)}</span>
        <div class="task-item-content">
          <div class="task-item-title">批次 #${batch.batch_id} ${statusBadge(batch.status)} <span class="tag">${batch.dry_run ? "试运行" : "已执行"}</span></div>
          <div class="task-item-meta">${metaLine([batch.target_table, `扫描 ${batch.scanned_count} · 删除 ${batch.deleted_count}`, formatDateTime(batch.executed_at), batch.reason || ""])}</div>
        </div>
      </div>
    `,
  );
}

export function renderTaskSections(data) {
  const { permissions, errors = [] } = data;
  if (!Object.values(permissions).some(Boolean)) {
    return html`<div class="callout">${icon("info", 16)}<div>当前账号没有可查看的导出、备份或清理任务。</div></div>`;
  }
  return html`
    ${errors.length
      ? html`
          <div class="callout warning" style="margin-bottom:14px">
            ${icon("warning", 16)}
            <div>${errors.map((item) => `${item.section}：${mapError(item.error).message}`).join("；")}</div>
          </div>
        `
      : ""}
    ${permissions.recovery && data.recovery
      ? html`
          <section class="task-section">
            <div class="task-section-title"><span>数据库恢复状态</span>${statusBadge(data.recovery.recovery_status)}</div>
            <div class="task-item">
              <span class="task-item-icon">${icon("activity", 16)}</span>
              <div class="task-item-content">
                <div class="task-item-title">${data.recovery.database_status === "ok" ? "数据库连接正常" : safeText(data.recovery.database_status)} ${statusBadge(data.recovery.schema_ready ? "ok" : "degraded", data.recovery.schema_ready ? "结构就绪" : "结构未就绪")}</div>
                <div class="task-item-meta">${metaLine([`恢复状态：${data.recovery.recovery_status}`, data.recovery.schema_version ? `结构版本：${data.recovery.schema_version}` : ""])}</div>
              </div>
            </div>
          </section>
        `
      : ""}
    ${permissions.exports
      ? html`
          <section class="task-section">
            <div class="task-section-title"><span>导出任务</span><span class="muted">最近 ${data.exports?.items?.length ?? 0} 条</span></div>
            ${renderExportItems(data.exports)}
          </section>
        `
      : ""}
    ${permissions.backups
      ? html`
          <section class="task-section">
            <div class="task-section-title"><span>冷备记录</span><span class="muted">最近 ${Math.min(10, data.backups?.length ?? 0)} 条</span></div>
            ${renderBackupItems(data.backups)}
          </section>
        `
      : ""}
    ${permissions.cleanups
      ? html`
          <section class="task-section">
            <div class="task-section-title"><span>清理批次</span><span class="muted">最近 ${data.cleanups?.items?.length ?? 0} 条</span></div>
            ${renderCleanupItems(data.cleanups)}
          </section>
        `
      : ""}
  `;
}

export class TaskCenter {
  constructor(app) {
    this.app = app;
    this.overlay = null;
    this.timer = null;
    this.loading = false;
    this.unsubscribe = null;
  }

  get isOpen() {
    return Boolean(this.overlay);
  }

  async toggle() {
    if (this.overlay) this.close();
    else await this.open();
  }

  async open() {
    if (this.overlay) return;
    const content = html`
      <aside class="task-center-panel" role="dialog" aria-modal="true" aria-labelledby="task-center-title" tabindex="-1">
        <header class="task-center-head">
          <div>
            <div class="drawer-title" id="task-center-title">任务中心</div>
            <div class="drawer-subtitle">导出、冷备、清理与恢复状态 · 每 15 秒刷新</div>
          </div>
          <button class="drawer-close" type="button" data-task-close aria-label="关闭任务中心">${icon("x", 18)}</button>
        </header>
        <div class="task-center-body" data-task-body>
          <div class="task-loading">正在读取任务...</div>
        </div>
        <footer class="drawer-foot" style="justify-content:space-between">
          <button class="btn btn-ghost btn-sm" type="button" data-task-refresh>${icon("refresh", 14)}刷新</button>
          <button class="btn btn-secondary btn-sm" type="button" data-task-all>查看全部 ${icon("arrow-right", 14)}</button>
        </footer>
      </aside>
    `;
    this.overlay = openOverlay({
      layerClass: "drawer-layer",
      backdropClass: "drawer-backdrop",
      content,
      onClose: () => this.close(),
    });
    const layer = this.overlay.layer;
    layer.querySelector("[data-task-close]").addEventListener("click", () => this.close());
    layer.querySelector("[data-task-refresh]").addEventListener("click", () => this.refresh(false));
    layer.querySelector("[data-task-all]").addEventListener("click", () => {
      this.close();
      this.app.navigate("tasks");
    });
    this.unsubscribe = events.on(EVENTS.TASK_UPDATED, () => {
      if (this.overlay) this.refresh(true);
    });
    this.timer = setInterval(() => this.refresh(true), 15000);
    await this.refresh(false);
  }

  async refresh(silent = false) {
    const panel = this.overlay?.layer?.querySelector(".task-center-panel");
    if (!panel || this.loading) return;
    const body = panel.querySelector("[data-task-body]");
    this.loading = true;
    if (!silent && !body.querySelector(".task-item")) {
      body.innerHTML = renderHtml(html`<div class="task-loading">正在刷新任务...</div>`);
    }
    try {
      const data = await loadTaskCenterData(this.app);
      if (!body.isConnected) return;
      body.innerHTML = renderHtml(renderTaskSections(data));
      events.emit(EVENTS.TASK_UPDATED, { source: "task-center", data });
    } catch (error) {
      if (!body.isConnected) return;
      body.innerHTML = renderHtml(html`
        <div class="callout warning">${icon("warning", 16)}<div>${mapError(error).message}</div></div>
      `);
      if (!silent) toast.error(error);
    } finally {
      this.loading = false;
    }
  }

  close() {
    if (!this.overlay) return;
    clearInterval(this.timer);
    this.timer = null;
    this.unsubscribe?.();
    this.unsubscribe = null;
    const overlay = this.overlay;
    this.overlay = null;
    overlay.close("close");
  }
}
