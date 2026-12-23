import { html, renderHtml } from "../core/dom.js";
import { roleLabel, semesterLabel } from "../core/formatter.js";
import { icon } from "./icon.js";

function healthView(health) {
  const overall = health?.overall || "checking";
  if (overall === "ok") return { cls: "ok", text: "服务正常", title: "后端网关与数据库连接正常" };
  if (overall === "degraded") return { cls: "degraded", text: "服务降级", title: "服务可达，但存在降级项" };
  if (overall === "maintenance") return { cls: "maintenance", text: "维护模式", title: "本地数据库已停止，正在执行冷备或恢复维护" };
  if (overall === "checking") return { cls: "checking", text: "检查中", title: "正在检查服务健康状态" };
  return { cls: "unavailable", text: "服务不可用", title: health?.error?.message || "无法连接后端服务" };
}

export function createTopbar(app) {
  const element = document.createElement("header");
  element.className = "topbar";
  element.innerHTML = renderHtml(html`
    <button class="icon-button topbar-menu" type="button" data-sidebar-toggle aria-label="打开导航">${icon("menu", 20)}</button>
    <div class="topbar-heading">
      <div class="topbar-route" data-topbar-eyebrow>工作空间</div>
      <h1 data-topbar-title>工作台</h1>
    </div>
    <div class="topbar-actions">
      <button class="semester-chip" type="button" data-semester-switch title="查看或切换当前学期">
        ${icon("calendar", 15)}<span class="semester-label" data-semester-label>当前学期</span>
      </button>
      <button class="health-pill" type="button" data-health-pill title="点击重新检测服务状态">
        <span class="health-dot"></span><span class="health-text" data-health-text>检查中</span>
      </button>
      <div class="topbar-divider"></div>
      <button class="icon-button" type="button" data-theme-toggle title="切换浅色 / 深色主题" aria-label="切换主题">${icon("moon", 18)}</button>
      <button class="icon-button" type="button" data-density-toggle title="切换紧凑模式" aria-label="切换紧凑模式">${icon("sliders", 18)}</button>
      <button class="icon-button" type="button" data-task-toggle title="任务中心" aria-label="打开任务中心">${icon("inbox", 18)}</button>
      <div class="user-area">
        <button class="user-button" type="button" data-user-toggle aria-expanded="false" aria-haspopup="menu">
          <span class="avatar" data-user-avatar>学</span>
          <span class="user-meta"><strong data-user-name>未登录</strong><span data-user-role>—</span></span>
          ${icon("chevron-down", 14)}
        </button>
        <div class="popover hidden" data-user-popover role="menu"></div>
      </div>
    </div>
  `);
  const closeUserPopover = () => {
    const popover = element.querySelector("[data-user-popover]");
    const button = element.querySelector("[data-user-toggle]");
    popover?.classList.add("hidden");
    button?.setAttribute("aria-expanded", "false");
  };
  element.addEventListener("click", (event) => {
    if (event.target.closest("[data-sidebar-toggle]")) {
      app.toggleSidebar();
      return;
    }
    if (event.target.closest("[data-semester-switch]")) {
      app.openSemesterSwitcher();
      return;
    }
    if (event.target.closest("[data-health-pill]")) {
      app.refreshHealth(true);
      return;
    }
    if (event.target.closest("[data-theme-toggle]")) {
      app.toggleTheme();
      return;
    }
    if (event.target.closest("[data-density-toggle]")) {
      app.toggleDensity();
      return;
    }
    if (event.target.closest("[data-task-toggle]")) {
      app.taskCenter.toggle();
      return;
    }
    if (event.target.closest("[data-user-toggle]")) {
      const popover = element.querySelector("[data-user-popover]");
      const button = element.querySelector("[data-user-toggle]");
      const willOpen = popover.classList.contains("hidden");
      popover.classList.toggle("hidden", !willOpen);
      button.setAttribute("aria-expanded", String(willOpen));
      return;
    }
    const action = event.target.closest("[data-user-action]");
    if (action) {
      closeUserPopover();
      const name = action.dataset.userAction;
      if (name === "profile") app.navigate("profile");
      else if (name === "tasks") app.taskCenter.open();
      else if (name === "logout") app.logout();
    }
  });
  const onDocumentClick = (event) => {
    if (!element.querySelector(".user-area")?.contains(event.target)) closeUserPopover();
  };
  document.addEventListener("click", onDocumentClick);
  element._cleanup = () => document.removeEventListener("click", onDocumentClick);
  return element;
}

export function updateTopbar(element, app) {
  if (!element) return;
  const { session, state } = app;
  const roleName = roleLabel(session.primaryRole);
  element.querySelector("[data-topbar-title]").textContent = app.currentTitle || "工作台";
  element.querySelector("[data-topbar-eyebrow]").textContent = `${roleName}工作空间`;

  const health = state.health || { overall: "checking" };
  const view = healthView(health);
  const pill = element.querySelector("[data-health-pill]");
  pill.className = `health-pill ${view.cls}`;
  pill.title = `${view.title} · 点击重新检测`;
  element.querySelector("[data-health-text]").textContent = view.text;

  const semesterBtn = element.querySelector("[data-semester-switch]");
  const canSwitch = session.hasPermission("teaching.semester.manage");
  element.querySelector("[data-semester-label]").textContent = session.semester
    ? semesterLabel(session.semester)
    : canSwitch
      ? "设置当前学期"
      : "学期由教务设置";
  semesterBtn.disabled = !canSwitch;
  semesterBtn.title = canSwitch ? "点击切换当前学期" : "当前账号不能切换学期";

  const user = session.user || {};
  const name = user.username || "未登录";
  element.querySelector("[data-user-avatar]").textContent = Array.from(name)[0]?.toUpperCase() || "学";
  element.querySelector("[data-user-name]").textContent = name;
  const roles = (user.roles ?? []).map((role) => roleLabel(role)).join(" / ") || "—";
  element.querySelector("[data-user-role]").textContent = roles;

  const themeButton = element.querySelector("[data-theme-toggle]");
  themeButton.innerHTML = renderHtml(icon(document.documentElement.dataset.theme === "dark" ? "sun" : "moon", 18));
  themeButton.title = document.documentElement.dataset.theme === "dark" ? "切换为浅色主题" : "切换为深色主题";
  const densityButton = element.querySelector("[data-density-toggle]");
  const compact = document.documentElement.dataset.density === "compact";
  densityButton.title = compact ? "切换为标准密度" : "切换为紧凑密度";
  densityButton.classList.toggle("is-active", compact);

  const popover = element.querySelector("[data-user-popover]");
  popover.innerHTML = renderHtml(html`
    <div class="popover-head">
      <strong>${name}</strong>
      <span>${roles}${user.person_id ? ` · 人员 #${user.person_id}` : ""}</span>
    </div>
    ${app.router.byName.has("profile") ? html`<button class="popover-item" type="button" role="menuitem" data-user-action="profile">${icon("user", 16)}个人中心</button>` : ""}
    <button class="popover-item" type="button" role="menuitem" data-user-action="tasks">${icon("inbox", 16)}任务中心</button>
    <div class="popover-sep"></div>
    <button class="popover-item danger" type="button" role="menuitem" data-user-action="logout">${icon("logout", 16)}退出登录</button>
  `);
}
