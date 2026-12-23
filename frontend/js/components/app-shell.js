import { html, renderHtml } from "../core/dom.js";
import { createSidebar } from "./sidebar.js";
import { createTopbar, updateTopbar } from "./topbar.js";
import { icon } from "./icon.js";

export function createAppShell(app) {
  const root = document.getElementById("app");
  const element = document.createElement("div");
  element.className = "app-shell";
  element.innerHTML = renderHtml(html`
    <div data-sidebar-slot></div>
    <div class="sidebar-backdrop" data-sidebar-backdrop></div>
    <div class="app-main">
      <div data-topbar-slot></div>
      <div class="maintenance-banner hidden" data-maintenance-banner role="status">
        ${icon("warning", 16)}<span data-maintenance-text></span>
        <button type="button" data-maintenance-action>查看详情</button>
      </div>
      <main class="page-scroll" id="page-scroll" tabindex="-1">
        <div id="page-content" class="page-container"></div>
      </main>
    </div>
  `);
  root.replaceChildren(element);

  const sidebar = createSidebar(app);
  const topbar = createTopbar(app);
  element.querySelector("[data-sidebar-slot]").replaceWith(sidebar);
  element.querySelector("[data-topbar-slot]").replaceWith(topbar);
  const pageScroll = element.querySelector("#page-scroll");
  const pageContent = element.querySelector("#page-content");
  const banner = element.querySelector("[data-maintenance-banner]");
  const bannerText = element.querySelector("[data-maintenance-text]");
  const bannerAction = element.querySelector("[data-maintenance-action]");

  bannerAction.addEventListener("click", () => {
    const health = app.state.health;
    if (health?.overall === "maintenance" && app.session.hasRole("admin") && app.router.byName.has("system.backups")) {
      app.navigate("system.backups");
    } else {
      app.refreshHealth(true);
    }
  });
  element.querySelector("[data-sidebar-backdrop]").addEventListener("click", () => app.closeSidebar());

  const update = () => {
    updateTopbar(topbar, app);
    sidebar.refresh?.();
    const health = app.state.health || {};
    const show = health.overall !== "ok";
    banner.classList.toggle("hidden", !show);
    if (show) {
      const maintenance = health.overall === "maintenance";
      const degraded = health.overall === "degraded";
      bannerText.textContent = maintenance
        ? "维护模式：本地数据库已停止。普通写操作暂不可用，可在备份管理中完成冷备或恢复后重新启动数据库。"
        : degraded
          ? "服务已降级：部分依赖当前不可用，请留意操作结果。"
          : "服务暂不可用：当前无法连接后端服务，普通写操作已禁用。";
      bannerAction.textContent = maintenance && app.session.hasRole("admin") ? "前往备份管理" : "重新检测";
    }
    element.classList.toggle("sidebar-open", Boolean(app.state.sidebarOpen));
  };

  return {
    element,
    sidebar,
    topbar,
    pageScroll,
    pageContent,
    update,
    toggleSidebar() {
      app.state.sidebarOpen = !app.state.sidebarOpen;
      element.classList.toggle("sidebar-open", app.state.sidebarOpen);
    },
    closeSidebar() {
      app.state.sidebarOpen = false;
      element.classList.remove("sidebar-open");
    },
    destroy() {
      topbar._cleanup?.();
      root.replaceChildren();
    },
  };
}
