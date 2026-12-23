import { html, renderHtml } from "../../core/dom.js";
import { icon } from "../../components/icon.js";
import { toast } from "../../components/toast.js";
import { openFormDialog } from "../../components/form-panel.js";
import { ApiError } from "../../core/error-mapper.js";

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
  const canConfigureBackend = app.config.mode === "frontend" && Boolean(window.pywebview?.api?.set_api_url);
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
      ${canConfigureBackend
        ? html`<button class="btn btn-secondary" type="button" data-configure-backend>${icon("settings", 16)}设置后端地址</button>`
        : ""}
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
  page.querySelector("[data-configure-backend]")?.addEventListener("click", async () => {
    const bridge = window.pywebview.api;
    const result = await openFormDialog({
      title: "设置后端服务地址",
      subtitle: "独立前端只包含 pywebview 桌面壳与界面资源，需要连接独立运行的后端服务。",
      fields: [
        {
          name: "api_url",
          label: "后端 HTTP 地址",
          type: "text",
          required: true,
          default: app.config.apiBaseUrl || "http://127.0.0.1:8080",
          placeholder: "http://127.0.0.1:8080",
          span: "all",
          autocomplete: "off",
          validate: (value) => {
            try {
              const parsed = new URL(value);
              if (!["http:", "https:"].includes(parsed.protocol) || !parsed.hostname) return "请输入以 http:// 或 https:// 开头的后端地址";
              return "";
            } catch {
              return "请输入合法的 HTTP(S) 地址，例如 http://127.0.0.1:8080";
            }
          },
          help: "填写独立后端服务的根地址，不要附加 /api 或 /health 路径。",
        },
      ],
      intro: html`<div class="callout">${icon("info", 16)}<div>保存后应用会重新加载并使用新地址。如果后端首次运行，请先启动后端服务并完成管理员初始化。</div></div>`,
      submitText: "保存并重新连接",
      submitIcon: "check",
      allowInMaintenance: true,
      onSubmit: async (values) => {
        const response = await bridge.set_api_url(values.api_url);
        if (!response?.ok) {
          throw new ApiError({ message: response?.message || "无法保存后端地址", kind: "validation", code: "INVALID_ARGUMENT" });
        }
        return response;
      },
    });
    if (!result) return;
    sessionStorage.removeItem("academic.session.v1");
    toast.success("后端地址已保存", "应用即将重新加载并连接新的后端服务。");
    setTimeout(() => window.location.reload(), 500);
  });
  page.querySelector("[data-go-backups]")?.addEventListener("click", () => app.navigate("system.backups"));
  page.querySelector("[data-switch-account]")?.addEventListener("click", () => app.logout({ confirm: false }));
  return page;
}
