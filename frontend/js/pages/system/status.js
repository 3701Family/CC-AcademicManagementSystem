import { html, renderHtml } from "../../core/dom.js";
import { formatDateTime, formatNumber, statusLabel } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { statusBadge } from "../../components/status-badge.js";

export async function render(ctx) {
  const { app } = ctx;
  const [health, recovery] = await Promise.all([
    app.api.call("system", "health", {}),
    app.api.call("system", "recovery_state", {}),
  ]);
  const capabilities = Object.entries(health.capabilities ?? {});
  const limits = Object.entries(health.limits ?? {});
  const limitLabels = {
    max_request_bytes: "最大请求字节数",
    max_rows: "最大返回行数",
    default_max_rows: "默认返回行数",
  };
  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">System operations</span>
        <h1 class="page-title">系统状态</h1>
        <p class="page-desc">查看后端应用服务、WKGDB 数据库健康状态、恢复状态、协议版本、结构版本与能力目录。数据来自 system.health 与 system.recovery_state。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-status-refresh>${icon("refresh", 15)}刷新状态</button>
        <button class="btn btn-primary" type="button" data-status-tasks>${icon("inbox", 15)}打开任务中心</button>
      </div>
    </div>
    <section class="status-cards">
      <article class="status-card">
        <div class="status-card-head"><span>系统整体状态</span>${icon("activity", 18)}</div>
        <div class="status-card-value">${statusBadge(health.status === "ok" ? "ok" : health.status === "degraded" ? "degraded" : "failed", health.status === "ok" ? "正常运行" : statusLabel(health.status))}</div>
        <div class="status-card-note">数据库：${health.database_status === "ok" ? "连接正常" : statusLabel(health.database_status)} · 协议 v${health.protocol_version}</div>
      </article>
      <article class="status-card">
        <div class="status-card-head"><span>数据库恢复状态</span>${icon("database", 18)}</div>
        <div class="status-card-value">${statusBadge(recovery.recovery_status)}</div>
        <div class="status-card-note">数据库状态：${recovery.database_status || "—"}</div>
      </article>
      <article class="status-card">
        <div class="status-card-head"><span>数据结构</span>${icon("layers", 18)}</div>
        <div class="status-card-value">${recovery.schema_ready ? "已初始化" : "未就绪"}</div>
        <div class="status-card-note">结构版本：${recovery.schema_version ?? "—"}</div>
      </article>
      <article class="status-card">
        <div class="status-card-head"><span>数据库协议</span>${icon("shield", 18)}</div>
        <div class="status-card-value">v${health.protocol_version}</div>
        <div class="status-card-note">WKGDB HTTP/JSON 协议版本</div>
      </article>
    </section>
    <div class="grid-2">
      <section class="card">
        <div class="card-header">
          <div><div class="card-title">数据库能力</div><div class="card-subtitle">来自健康检查 capabilities · 共 ${capabilities.length} 项</div></div>
          <span class="badge ${capabilities.every(([, enabled]) => enabled) ? "success" : "warning"} no-dot">${capabilities.filter(([, enabled]) => enabled).length} / ${capabilities.length} 已启用</span>
        </div>
        <div class="card-body">
          <div class="capability-grid">
            ${capabilities.map(
              ([name, enabled]) => html`
                <div class="capability-item">
                  <span class="cap-name" title="${name}">${name}</span>
                  ${enabled ? html`<span class="badge success no-dot">${icon("check", 12)}支持</span>` : html`<span class="badge warning no-dot">未启用</span>`}
                </div>
              `,
            )}
          </div>
        </div>
      </section>
      <section class="card">
        <div class="card-header">
          <div><div class="card-title">服务限额</div><div class="card-subtitle">来自健康检查 limits · 网关和数据库共同约束请求规模</div></div>
        </div>
        <div class="card-body">
          <div class="meta-list">
            ${limits.map(
              ([name, value]) => html`
                <div class="meta-row">
                  <span>${limitLabels[name] || name}<br /><span class="mono text-small muted">${name}</span></span>
                  <strong class="mono">${formatNumber(value)}</strong>
                </div>
              `,
            )}
          </div>
          <div class="divider"></div>
          <div class="callout">
            ${icon("info", 16)}
            <div>健康检查来自后端服务与 WKGDB 的实时探测。若状态异常，写操作会进入维护提示，请按错误详情排查或在“备份管理”中重新启动本地数据库。</div>
          </div>
        </div>
      </section>
    </div>
    <section class="card">
      <div class="card-body">
        <div class="meta-list">
          <div class="meta-row"><span>本次页面读取时间</span><strong>${formatDateTime(new Date().toISOString())}</strong></div>
          <div class="meta-row"><span>健康接口 status</span><strong class="mono">${health.status}</strong></div>
          <div class="meta-row"><span>恢复接口 recovery_status</span><strong class="mono">${recovery.recovery_status}</strong></div>
        </div>
      </div>
    </section>
  `);
  root.querySelector("[data-status-refresh]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    await ctx.refresh();
  });
  root.querySelector("[data-status-tasks]").addEventListener("click", () => app.taskCenter.open());
  return root;
}
