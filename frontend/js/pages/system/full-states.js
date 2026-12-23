import { html, renderHtml } from "../../core/dom.js";
import { icon } from "../../components/icon.js";
import { toast } from "../../components/toast.js";

function basePage({ code, iconName, tone = "", title, description, actions = "", extra = "" }) {
  const page = document.createElement("div");
  page.className = "full-state-page";
  page.innerHTML = renderHtml(html`
    <section class="full-state-card">
      <div class="full-state-code">${code}</div>
      <div class="full-state-icon ${tone}">${icon(iconName, 31)}</div>
      <h2>${title}</h2>
      <p>${description}</p>
      ${actions ? html`<div class="full-state-actions">${actions}</div>` : ""}
      ${extra}
    </section>
  `);
  document.title = `${title} · 学业管理系统`;
  return page;
}

export async function renderForbidden(ctx) {
  const { app } = ctx;
  const page = basePage({
    code: "403 · FORBIDDEN",
    iconName: "shield",
    tone: "warning",
    title: "无权访问此页面",
    description: "当前账号缺少访问该页面所需的角色或权限。左侧菜单只展示已被允许的入口，最终授权始终以后端判定为准。",
    actions: html`
      <button class="btn btn-primary" type="button" data-go-dashboard>${icon("dashboard", 16)}返回工作台</button>
      <button class="btn btn-secondary" type="button" data-switch-account>${icon("logout", 16)}切换账号</button>
    `,
  });
  page.querySelector("[data-go-dashboard]").addEventListener("click", () => app.navigate("dashboard", {}, {}, { mode: "replace" }));
  page.querySelector("[data-switch-account]").addEventListener("click", () => app.logout({ confirm: false }));
  return page;
}

export async function renderNotFound(ctx) {
  const { app } = ctx;
  const page = basePage({
    code: "404 · NOT FOUND",
    iconName: "search",
    tone: "warning",
    title: "页面不存在",
    description: "你访问的页面可能已移动、已删除，或者链接本身就是错误的。可以返回工作台继续使用系统。",
    actions: app.session.isAuthenticated
      ? html`<button class="btn btn-primary" type="button" data-go-home>${icon("dashboard", 16)}返回工作台</button>`
      : html`<button class="btn btn-primary" type="button" data-go-home>${icon("arrow-left", 16)}前往登录</button>`,
  });
  page.querySelector("[data-go-home]").addEventListener("click", () => {
    if (app.session.isAuthenticated) app.navigate("dashboard", {}, {}, { mode: "replace" });
    else app.navigate("login", {}, {}, { mode: "replace" });
  });
  return page;
}

export async function renderServiceUnavailable(ctx) {
  const { app } = ctx;
  const health = app.state.health ?? {};
  const maintenance = health.overall === "maintenance";
  const details = health.details || {};
  const title = maintenance ? "正在执行数据库维护" : "服务暂不可用";
  const description = maintenance
    ? "本地数据库已为冷备或恢复停止。请前往系统运维的备份管理完成操作，并在结束后重新启动数据库。"
    : "应用无法连接后端网关、数据库或尚未完成初始化。请确认服务已启动，然后重新检测。";
  const detailEntries = details && typeof details === "object" ? Object.entries(details) : [];
  const page = basePage({
    code: maintenance ? "MAINTENANCE MODE" : "503 · SERVICE UNAVAILABLE",
    iconName: maintenance ? "database" : "warning",
    tone: maintenance ? "warning" : "danger",
    title,
    description,
    actions: html`
      <button class="btn btn-primary" type="button" data-retry-service>${icon("refresh", 16)}重新检测</button>
      ${app.session.isAuthenticated && app.session.hasRole("admin")
        ? html`<button class="btn btn-secondary" type="button" data-go-backups>${icon("database", 16)}备份管理</button>`
        : ""}
      ${app.session.isAuthenticated ? html`<button class="btn btn-ghost" type="button" data-switch-account>${icon("logout", 16)}退出登录</button>` : ""}
    `,
    extra: detailEntries.length
      ? html`<details class="error-detail" style="margin-left:auto;margin-right:auto"><summary>查看诊断信息</summary><pre class="detail-code">${JSON.stringify(details, null, 2)}</pre></details>`
      : "",
  });
  page.querySelector("[data-retry-service]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    await app.retryFromService();
  });
  page.querySelector("[data-go-backups]")?.addEventListener("click", () => app.navigate("system.backups"));
  page.querySelector("[data-switch-account]")?.addEventListener("click", () => app.logout({ confirm: false }));
  return page;
}
