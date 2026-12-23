import { html, renderHtml } from "../../core/dom.js";
import { formatBytes, formatDateTime } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { renderDataTable } from "../../components/data-table.js";
import { openFormDialog } from "../../components/form-panel.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { confirmAction } from "../../components/confirm-dialog.js";
import { statusBadge } from "../../components/status-badge.js";
import { tableSkeleton } from "../../components/skeleton.js";
import { toast } from "../../components/toast.js";

function desktopApi() {
  const api = window.pywebview?.api;
  return api && (api.stop_database || api.start_database || api.get_desktop_state) ? api : null;
}

function openBackupDetail(backup) {
  openDrawer({
    title: `备份详情 · ${backup.backup_name}`,
    subtitle: `创建于 ${formatDateTime(backup.created_at)}${backup.actor ? ` · 操作人 ${backup.actor}` : ""}`,
    wide: true,
    body: html`
      <div class="stack">
        <div class="stat-strip">
          <div><span>文件数量</span><strong>${backup.file_count}</strong></div>
          <div><span>备份大小</span><strong style="font-size:17px">${formatBytes(backup.total_bytes)}</strong></div>
          <div><span>创建时间</span><strong style="font-size:14px">${formatDateTime(backup.created_at)}</strong></div>
        </div>
        <dl class="description-list">
          <div class="description-item"><dt>备份名称</dt><dd>${backup.backup_name}</dd></div>
          <div class="description-item"><dt>操作人</dt><dd>${backup.actor || "—"}</dd></div>
          <div class="description-item span-all"><dt>备份路径</dt><dd class="mono">${backup.backup_path}</dd></div>
          <div class="description-item span-all"><dt>源数据目录</dt><dd class="mono">${backup.source_data_dir || "—"}</dd></div>
          <div class="description-item span-all"><dt>清单校验和（SHA-256）</dt><dd class="mono" style="word-break:break-all">${backup.checksum}</dd></div>
          <div class="description-item span-all"><dt>备注</dt><dd>${backup.note || "—"}</dd></div>
        </dl>
        <div class="callout">${icon("info", 16)}<div>备份为 WKGDB 数据目录的冷备副本，包含 manifest.json 与 data/。恢复前必须确认数据库已停止。</div></div>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

function openVerificationResult(verification) {
  openDrawer({
    title: `备份校验 · ${verification.backup_name}`,
    subtitle: verification.verified ? "全部文件通过完整性校验" : "校验发现问题，请查看错误列表",
    wide: true,
    body: html`
      <div class="stack">
        <div class="callout ${verification.verified ? "success" : "danger"}">
          ${icon(verification.verified ? "check-circle" : "error-circle", 16)}
          <div><strong>${verification.verified ? "校验通过" : "校验未通过"}</strong>：共 ${verification.file_count} 个文件，${formatBytes(verification.total_bytes)}。</div>
        </div>
        <dl class="description-list">
          <div class="description-item"><dt>备份名称</dt><dd>${verification.backup_name}</dd></div>
          <div class="description-item"><dt>校验结果</dt><dd>${statusBadge(verification.verified ? "verified" : "failed")}</dd></div>
          <div class="description-item span-all"><dt>备份路径</dt><dd class="mono">${verification.backup_path}</dd></div>
        </dl>
        <section>
          <div class="section-title"><h3>校验错误</h3><span>${(verification.errors ?? []).length} 条</span></div>
          ${(verification.errors ?? []).length
            ? html`<div class="stack" style="gap:7px">${verification.errors.map((error) => html`<div class="callout danger">${icon("error-circle", 15)}<div>${error}</div></div>`)}</div>`
            : html`<div class="callout success">${icon("check-circle", 16)}<div>没有记录到校验错误。</div></div>`}
        </section>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

function openRestoreResult(result) {
  openDrawer({
    title: "数据库已从备份恢复",
    subtitle: "恢复完成后请重新启动本地数据库以继续使用业务功能",
    wide: true,
    body: html`
      <div class="stack">
        <div class="callout success">${icon("check-circle", 16)}<div>恢复操作完成，原数据目录已按后端规则保留为回退目录。</div></div>
        <dl class="description-list">
          <div class="description-item span-all"><dt>使用的备份路径</dt><dd class="mono">${result.backup_path}</dd></div>
          <div class="description-item span-all"><dt>恢复到的数据目录</dt><dd class="mono">${result.restored_to}</dd></div>
          <div class="description-item span-all"><dt>原数据目录（回退副本）</dt><dd class="mono">${result.previous_data_dir || "—"}</dd></div>
          <div class="description-item"><dt>文件数量</dt><dd>${result.file_count}</dd></div>
          <div class="description-item"><dt>总字节数</dt><dd>${formatBytes(result.total_bytes)}</dd></div>
        </dl>
        <div class="callout warning">${icon("warning", 16)}<div>如果这是内嵌 WKGDB 的桌面应用，请在维护面板点击“启动本地数据库”；如果操作失败，请联系运维人员处理。</div></div>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

export async function render(ctx) {
  const { app } = ctx;
  const api = desktopApi();
  // Only the unified build owns an embedded WKGDB process that can be
  // stopped/restarted from the maintenance panel. The frontend-only bridge
  // intentionally has get_desktop_state but no stop/start database methods.
  let desktopAvailable = app.config.mode === "combined" && Boolean(api?.stop_database && api?.start_database && api?.get_desktop_state);
  let desktopState = { maintenance: false, database_running: null };
  let backups = [];
  let loading = false;
  let busy = false;

  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">System operations</span>
        <h1 class="page-title">备份管理</h1>
        <p class="page-desc">管理 WKGDB 数据目录冷备：创建、校验与恢复。冷备与恢复必须在数据库停止时进行；桌面版提供 pywebview 原生桥接，可在当前页面安全停止并重新启动本地数据库。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-backups-refresh>${icon("refresh", 15)}刷新备份</button>
        <button class="btn btn-primary" type="button" data-new-backup>${icon("database", 15)}创建冷备</button>
      </div>
    </div>
    <div data-maintenance-panel></div>
    <section class="card">
      <div class="card-header">
        <div><div class="card-title">冷备清单</div><div class="card-subtitle">由后端在备份目录中发现的 WKGDB 数据目录副本，按 manifest.json 校验</div></div>
        <span class="tag" data-backup-count>共 0 个备份额</span>
      </div>
      <div class="card-body" data-backups-table></div>
    </section>
    <div class="callout warning">
      ${icon("warning", 16)}
      <div><strong>冷备/恢复边界：</strong>创建冷备和恢复前都需要 WKGDB 已停止。恢复会覆盖当前数据目录并保留原目录作为回退副本；仅在有明确恢复依据时操作。浏览器模式无法停止数据库时，相关操作会被后端拒绝并显示原因。</div>
    </div>
  `);
  const maintenanceHost = root.querySelector("[data-maintenance-panel]");
  const tableHost = root.querySelector("[data-backups-table]");
  const countHost = root.querySelector("[data-backup-count]");
  const newBackupButton = root.querySelector("[data-new-backup]");

  function updateBackupButton() {
    if (!newBackupButton) return;
    if (desktopAvailable && desktopState.database_running) {
      newBackupButton.disabled = true;
      newBackupButton.title = "冷备要求数据库已停止，请先在维护面板停止本地数据库";
    } else {
      newBackupButton.disabled = false;
      newBackupButton.title = "";
    }
  }

  function drawMaintenancePanel() {
    if (desktopAvailable) {
      const stopped = desktopState.maintenance || desktopState.database_running === false;
      maintenanceHost.innerHTML = renderHtml(html`
        <div class="maintenance-box">
          <div class="flex items-center gap-12">
            <span class="list-row-icon" style="${stopped ? "background:var(--warning-bg);color:var(--warning)" : "background:var(--success-bg);color:var(--success)"}">${icon("database", 19)}</span>
            <div>
              <div class="list-row-title">桌面维护控制 · ${stopped ? statusBadge("degraded", "维护模式 · 数据库已停止") : statusBadge("ok", "数据库运行中")}</div>
              <div class="list-row-desc">${stopped ? "普通查询与写操作当前不可用；登录会话保留，可执行冷备、校验与恢复。完成后请重新启动数据库。" : "创建冷备前需要先停止本地 WKGDB；停止后普通业务写操作不可用，直到重新启动。"}</div>
            </div>
          </div>
          <div class="btn-group">
            ${stopped
              ? html`<button class="btn btn-primary btn-sm" type="button" data-backup-start>${icon("refresh", 14)}启动本地数据库</button>`
              : html`<button class="btn btn-danger-soft btn-sm" type="button" data-backup-stop>${icon("database", 14)}停止数据库进入维护模式</button>`}
          </div>
        </div>
      `);
    } else {
      maintenanceHost.innerHTML = renderHtml(html`
        <div class="callout warning">
          ${icon("warning", 16)}
          <div><strong>未检测到 pywebview 桌面维护桥接。</strong>浏览器模式不能从这里停止或启动内嵌 WKGDB。请使用打包后的桌面应用；或由运维先停止数据库，再回到本页面创建冷备或恢复。数据库仍在运行时，后端会拒绝冷备与恢复并返回原因。</div>
        </div>
      `);
    }
    updateBackupButton();
  }

  function drawBackups() {
    countHost.textContent = `共 ${backups.length} 个备份额`;
    const tableWrap = document.createElement("div");
    tableWrap.appendChild(
      renderDataTable({
        columns: [
          {
            label: "备份",
            render: (row) => html`
              <span class="cell-main">${row.backup_name}</span>
              <span class="cell-sub mono" style="word-break:break-all">${row.backup_path}</span>
            `,
          },
          { label: "创建时间", render: (row) => formatDateTime(row.created_at) },
          { label: "操作人", render: (row) => row.actor || "—" },
          { label: "文件数", className: "numeric", render: (row) => row.file_count },
          { label: "大小", className: "numeric", render: (row) => formatBytes(row.total_bytes) },
          { label: "备注", render: (row) => html`<span class="text-small text-2">${row.note || "—"}</span>` },
          {
            label: "操作",
            className: "actions-cell",
            render: (row, index) => html`
              <div class="row-actions">
                <button class="btn btn-ghost btn-sm" type="button" data-backup-action="detail" data-backup-index="${index}">${icon("eye", 14)}详情</button>
                <button class="btn btn-secondary btn-sm" type="button" data-backup-action="verify" data-backup-index="${index}">${icon("check-circle", 14)}校验</button>
                <button class="btn btn-danger-soft btn-sm" type="button" data-backup-action="restore" data-backup-index="${index}">${icon("rotate-ccw", 14)}恢复</button>
              </div>
            `,
          },
        ],
        rows: backups,
        rowKey: (row) => row.backup_name,
        onRowClick: (row) => openBackupDetail(row),
        emptyTitle: "暂无冷备记录",
        emptyDescription: "停止数据库后点击“创建冷备”，成功后备份会出现在这里。",
      }),
    );
    tableHost.replaceChildren(tableWrap);
  }

  async function loadBackups() {
    if (loading) return;
    loading = true;
    try {
      const result = await app.api.call("system", "list_backups", {});
      backups = Array.isArray(result) ? result : result?.items ?? [];
      drawBackups();
    } catch (error) {
      tableHost.innerHTML = renderHtml(html`<div class="callout warning">${icon("warning", 16)}<div>备份记录加载失败：${error?.message || "请稍后重试"}</div></div>`);
    } finally {
      loading = false;
    }
  }

  async function refreshDesktopState() {
    if (!desktopAvailable) return;
    try {
      const state = await api.get_desktop_state();
      desktopState = { maintenance: Boolean(state?.maintenance), database_running: state?.database_running ?? null };
      if (desktopState.maintenance && !app.state.desktopMaintenance) {
        await app.setDesktopMaintenance(true, { skipRefresh: true });
      } else if (!desktopState.maintenance && app.state.desktopMaintenance) {
        await app.setDesktopMaintenance(false);
      }
    } catch {
      desktopAvailable = false;
    }
    drawMaintenancePanel();
  }

  maintenanceHost.addEventListener("click", async (event) => {
    const stopButton = event.target.closest("[data-backup-stop]");
    const startButton = event.target.closest("[data-backup-start]");
    if (!stopButton && !startButton) return;
    if (busy) return;
    if (stopButton) {
      const accepted = await confirmAction({
        title: "停止本地数据库并进入维护模式？",
        message: "停止 WKGDB 后，选课、成绩、审批等普通业务查询与写入将不可用；网关仍保留当前登录会话，可用于执行冷备或恢复。完成后必须在备份管理重新启动数据库。",
        confirmText: "停止数据库",
        danger: true,
        iconName: "database",
      });
      if (!accepted) return;
      busy = true;
      stopButton.disabled = true;
      try {
        const result = await api.stop_database();
        if (result && result.ok === false) throw new Error(result.message || "停止本地数据库失败");
        desktopState = { maintenance: true, database_running: false };
        await app.setDesktopMaintenance(true, { skipRefresh: true });
        toast.success("数据库已停止", "当前处于维护模式，可以创建冷备、校验备份或执行恢复。");
        drawMaintenancePanel();
        await loadBackups();
      } catch (error) {
        toast.error(error);
      } finally {
        busy = false;
      }
      return;
    }
    if (startButton) {
      busy = true;
      startButton.disabled = true;
      startButton.classList.add("is-loading");
      try {
        const result = await api.start_database();
        if (result && result.ok === false) throw new Error(result.message || "启动本地数据库失败");
        desktopState = { maintenance: false, database_running: true };
        await app.setDesktopMaintenance(false);
        toast.success("数据库已启动", "普通业务功能已恢复，正在刷新备份记录。");
        drawMaintenancePanel();
        await loadBackups();
      } catch (error) {
        toast.error(error);
      } finally {
        busy = false;
        if (startButton.isConnected) {
          startButton.disabled = false;
          startButton.classList.remove("is-loading");
        }
      }
    }
  });

  async function verifyBackup(backup) {
    try {
      const verification = await app.api.call("system", "verify_backup", { backup_path: backup.backup_path });
      if (verification.verified) toast.success("备份校验通过", `${backup.backup_name} · ${verification.file_count} 个文件 · ${formatBytes(verification.total_bytes)}`);
      else toast.error("备份校验未通过", (verification.errors ?? []).slice(0, 2).join("；") || "请查看校验详情");
      openVerificationResult(verification);
    } catch (error) {
      toast.error(error);
    }
  }

  async function restoreBackup(backup) {
    if (desktopAvailable && desktopState.database_running) {
      toast.warning("请先停止数据库", "恢复冷备要求 WKGDB 已停止。请先在维护面板停止本地数据库。");
      return;
    }
    const accepted = await confirmAction({
      title: `从备份「${backup.backup_name}」恢复数据库？`,
      message: "恢复会用该备份的数据目录覆盖当前数据目录，并把原数据目录保留为回退副本。该操作不可撤销，请确认已选择正确备份、数据库已停止且已完成必要的数据保护。",
      details: html`备份创建时间：${formatDateTime(backup.created_at)}<br />备份路径：<span class="mono">${backup.backup_path}</span><br />文件数量：${backup.file_count} · ${formatBytes(backup.total_bytes)}`,
      confirmText: "确认恢复数据库",
      danger: true,
      requireReason: true,
      reasonLabel: "恢复确认说明",
      reasonRequired: true,
      reasonPlaceholder: "请填写恢复原因或变更单编号",
      allowInMaintenance: true,
      iconName: "rotate-ccw",
    });
    if (!accepted) return;
    try {
      const result = await app.api.call("system", "restore_backup", { backup_path: backup.backup_path, confirm: true });
      toast.success("数据库已从备份恢复", `恢复文件 ${result.file_count} 个 · 请重新启动本地数据库继续使用`);
      openRestoreResult(result);
      await loadBackups();
    } catch (error) {
      toast.error(error);
    }
  }

  tableHost.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-backup-action]");
    if (!button) return;
    const backup = backups[Number(button.dataset.backupIndex)];
    if (!backup || busy) return;
    if (button.dataset.backupAction === "detail") {
      openBackupDetail(backup);
      return;
    }
    button.disabled = true;
    try {
      if (button.dataset.backupAction === "verify") await verifyBackup(backup);
      else if (button.dataset.backupAction === "restore") await restoreBackup(backup);
    } finally {
      if (button.isConnected) button.disabled = false;
    }
  });

  root.querySelector("[data-backups-refresh]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    await refreshDesktopState();
    await loadBackups();
    if (button.isConnected) {
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  });
  newBackupButton.addEventListener("click", async () => {
    if (desktopAvailable && desktopState.database_running) {
      toast.warning("请先停止数据库", "冷备要求 WKGDB 已停止。请先在维护面板停止本地数据库。");
      return;
    }
    const result = await openFormDialog({
      title: "创建 WKGDB 数据目录冷备",
      subtitle: "冷备只复制已停止的 WKGDB 数据目录，并生成 manifest.json 与校验和。",
      fields: [
        { name: "note", label: "备份备注", type: "textarea", required: false, rows: 3, placeholder: "选填，例如 发布前冷备 / 学期结束归档" },
      ],
      intro: desktopAvailable
        ? html`<div class="callout">${icon("info", 16)}<div>当前已进入维护模式，数据库已停止，可以创建冷备。创建完成后请记得重新启动数据库。</div></div>`
        : html`<div class="callout warning">${icon("warning", 16)}<div>当前不是 pywebview 桌面维护环境。请确认 WKGDB 已由运维停止；如果数据库仍在运行，后端会拒绝本次冷备并返回原因，不会假装成功。</div></div>`,
      submitText: "创建冷备",
      submitIcon: "database",
      allowInMaintenance: true,
      onSubmit: async (values) => app.api.call("system", "trigger_backup", { note: values.note || "" }),
    });
    if (result) {
      toast.success("冷备创建成功", `${result.backup_name} · ${result.file_count} 个文件 · ${formatBytes(result.total_bytes)}${result.backup_path ? ` · ${result.backup_path}` : ""}`);
      await loadBackups();
    }
  });

  await refreshDesktopState();
  drawMaintenancePanel();
  const loadingCard = document.createElement("div");
  loadingCard.className = "loading-table";
  loadingCard.appendChild(tableSkeleton(6, 4));
  tableHost.replaceChildren(loadingCard);
  await loadBackups();
  return root;
}
