import { routes, routeByName } from "./routes.js";
import { loadPage } from "./page-loader.js";
import { ApiClient } from "./core/api-client.js";
import { CatalogStore } from "./core/catalog.js";
import { cache } from "./core/cache.js";
import { el, html, renderHtml } from "./core/dom.js";
import { mapError } from "./core/error-mapper.js";
import { events, EVENTS } from "./core/events.js";
import { Guard } from "./core/guard.js";
import { IdempotencyVault } from "./core/idempotency.js";
import { closeAllOverlays } from "./core/overlay.js";
import { PageStack } from "./core/page-stack.js";
import { Router } from "./core/router.js";
import { session } from "./core/session.js";
import { TaskCenter } from "./core/task-center.js";
import { createAppShell } from "./components/app-shell.js";
import { renderErrorPanel } from "./components/error-state.js";
import { openFormDialog } from "./components/form-panel.js";
import { pageSkeleton } from "./components/skeleton.js";
import { toast } from "./components/toast.js";
import { confirmAction } from "./components/confirm-dialog.js";
import { icon } from "./components/icon.js";
import { semesterLabel, statusLabel } from "./core/formatter.js";

const defaultConfig = {
  apiBaseUrl: "http://127.0.0.1:8080",
  mode: "browser",
  bootstrapRequired: false,
  preferences: null,
};

class AcademicApp {
  constructor() {
    this.config = { ...defaultConfig, ...(window.__ACADEMIC_CONFIG__ || {}) };
    this.session = session;
    this.api = new ApiClient({ baseUrl: this.config.apiBaseUrl, session, cache });
    this.router = new Router(routes);
    this.stack = new PageStack();
    this.guard = new Guard(routes);
    this.catalog = new CatalogStore(this.api, session);
    this.idempotency = new IdempotencyVault();
    this.taskCenter = new TaskCenter(this);
    this.state = {
      health: { overall: "checking", details: {}, error: null },
      desktopMaintenance: false,
      sidebarOpen: false,
      booted: false,
    };
    this.shell = null;
    this.currentTitle = "工作台";
    this.currentRouteName = "";
    this.preferences = { theme: "light", density: "normal" };
    this.cleanups = [];
    this.pageToken = 0;
    this._routerStarted = false;
    this._unauthorizedLock = false;
    this.bindGlobalEvents();
  }

  bindGlobalEvents() {
    this.api.onUnauthorized = () => this.handleUnauthorized();
    this.api.onHealthUnavailable = () => {
      if (this.state.desktopMaintenance || this.state.health?.overall !== "ok") return;
      this.state.health = { ...this.state.health, overall: "unavailable", error: { message: "后端服务暂不可用" } };
      this.session.setHealth(this.state.health);
    };
    this.router.onChange((matched) => this.onExternalRoute(matched));
    events.on(EVENTS.HEALTH_CHANGED, () => this.shell?.update());
    events.on(EVENTS.SEMESTER_CHANGED, () => this.shell?.update());
    events.on(EVENTS.PERMISSION_CHANGED, () => this.shell?.update());
    events.on(EVENTS.THEME_CHANGED, () => this.shell?.update());

    window.addEventListener("beforeunload", () => {
      this.saveScroll();
      this.shell?.destroy();
      this.shell = null;
    });

    // During maintenance the embedded database is intentionally stopped. Block
    // ordinary write controls but let explicitly marked maintenance actions run.
    document.addEventListener(
      "click",
      (event) => {
        if (this.isWritable()) return;
        const control = event.target.closest?.("[data-write]");
        if (!control || control.closest?.("[data-write-allow]")) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        toast.warning("当前不可写入", "服务不可用或正在维护，普通写操作暂时禁用。");
      },
      true,
    );
  }

  applyPreferences() {
    const fromConfig = this.config.preferences || {};
    let storedTheme = null;
    let storedDensity = null;
    try {
      storedTheme = localStorage.getItem("academic.theme");
      storedDensity = localStorage.getItem("academic.density");
    } catch {
      // localStorage can be unavailable in hardened webviews.
    }
    const theme = storedTheme || fromConfig.theme || "light";
    const density = storedDensity || fromConfig.density || "normal";
    document.documentElement.dataset.theme = theme === "dark" ? "dark" : "light";
    document.documentElement.dataset.density = density === "compact" ? "compact" : "normal";
    this.preferences = { theme: theme === "dark" ? "dark" : "light", density: density === "compact" ? "compact" : "normal" };
  }

  persistPreferences() {
    try {
      localStorage.setItem("academic.theme", this.preferences.theme);
      localStorage.setItem("academic.density", this.preferences.density);
    } catch {
      // Preferences remain active for this window.
    }
    try {
      window.pywebview?.api?.set_preferences?.(this.preferences);
    } catch {
      // The browser build has no desktop preference bridge.
    }
  }

  toggleTheme() {
    this.preferences.theme = this.preferences.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = this.preferences.theme;
    this.persistPreferences();
    events.emit(EVENTS.THEME_CHANGED, this.preferences);
    this.shell?.update();
  }

  toggleDensity() {
    this.preferences.density = this.preferences.density === "compact" ? "normal" : "compact";
    document.documentElement.dataset.density = this.preferences.density;
    this.persistPreferences();
    this.shell?.update();
  }

  async init() {
    this.applyPreferences();
    try {
      await this.boot();
    } catch (error) {
      console.error("[app] boot failed", error);
      this.state.health = {
        overall: "unavailable",
        details: {},
        error: mapError(error),
      };
      this.session.setHealth(this.state.health);
      this.stack.clear();
      this.destroyShell();
      this.clearLocalSession();
      this.router.replace("service");
      await this.handleRoute(this.router.match(), { initial: true });
    } finally {
      this.state.booted = true;
    }
  }

  async boot() {
    if (!this._routerStarted) {
      this.router.start();
      this._routerStarted = true;
    }
    const healthy = await this.refreshHealth();
    if (!healthy && !this.state.desktopMaintenance) {
      history.replaceState(null, "", "#/service");
      this.stack.clear();
      await this.handleRoute(this.router.match(), { initial: true });
      return;
    }
    if (this.config.bootstrapRequired) {
      history.replaceState(null, "", "#/setup");
      this.stack.clear();
      await this.handleRoute(this.router.match(), { initial: true });
      return;
    }
    if (this.session.token) {
      const restored = await this.restoreSession();
      if (!restored) {
        if (this.state.health.overall === "unavailable") {
          history.replaceState(null, "", "#/service");
          this.stack.clear();
          await this.handleRoute(this.router.match(), { initial: true });
        } else {
          this.router.replace("login");
          await this.handleRoute(this.router.match(), { initial: true });
        }
        return;
      }
    }
    const bootTarget = this.router.match();
    if (!window.location.hash || window.location.hash === "#" || window.location.hash === "#/" || bootTarget?.name === "service") {
      this.router.replace(this.guard.defaultRouteName(this.session));
    }
    await this.handleRoute(this.router.match(), { initial: true });
  }

  async refreshHealth(options = {}) {
    const manual = options === true ? true : Boolean(options?.manual);
    if (this.state.desktopMaintenance) return false;
    let next;
    try {
      const data = await this.api.health();
      const status = data?.status;
      next = {
        overall: status === "ok" ? "ok" : status === "degraded" ? "degraded" : "unavailable",
        data,
        details: data ?? {},
        error: null,
        updatedAt: Date.now(),
      };
    } catch (error) {
      next = { overall: "unavailable", data: null, details: {}, error: mapError(error), updatedAt: Date.now() };
    }
    this.state.health = next;
    this.session.setHealth(next);
    if (manual) {
      if (next.overall === "ok") toast.success("服务正常", "后端网关与数据库连接正常。");
      else toast.error("服务检测未通过", next.error?.message || "服务当前不可用");
    }
    return next.overall === "ok";
  }

  clearLocalSession() {
    session.clear();
    cache.clear();
    this.idempotency.clearAll();
    this.state.sidebarOpen = false;
  }

  async loadCurrentSemester() {
    try {
      const semester = await this.api.call("admin", "get_current_semester", {});
      session.setSemester(semester);
      return semester;
    } catch (error) {
      if (error.kind === "permission") return null;
      throw error;
    }
  }

  async restoreSession() {
    try {
      const [user, permissions] = await Promise.all([
        this.api.call("auth", "current_user", {}),
        this.api.call("auth", "get_permissions", {}),
      ]);
      session.setUser(user);
      session.setPermissions(permissions);
      await this.loadCurrentSemester();
      this.catalog.load();
      return true;
    } catch (error) {
      if (error.kind === "auth") {
        this.clearLocalSession();
        return false;
      }
      if (["network", "timeout", "unavailable"].includes(error.kind)) {
        this.state.health = { overall: "unavailable", details: {}, error: mapError(error), updatedAt: Date.now() };
        session.setHealth(this.state.health);
        return false;
      }
      this.clearLocalSession();
      toast.error(error);
      return false;
    }
  }

  async completeLogin(loginResult) {
    session.setLogin(loginResult);
    try {
      const [user, permissions] = await Promise.all([
        this.api.call("auth", "current_user", {}),
        this.api.call("auth", "get_permissions", {}),
      ]);
      session.setUser(user);
      session.setPermissions(permissions);
      await this.loadCurrentSemester();
      this.catalog.load();
      toast.success("登录成功", `欢迎回来，${user.username}`);
      await this.navigate("dashboard", {}, {}, { mode: "reset", replaceHistory: true });
    } catch (error) {
      this.clearLocalSession();
      throw error;
    }
  }

  async logout({ confirm = true } = {}) {
    if (confirm) {
      const accepted = await confirmAction({
        title: "退出当前账号",
        message: "退出后需要重新输入账号和密码，未提交的表单内容不会保存。",
        confirmText: "退出登录",
      });
      if (!accepted) return;
    }
    try {
      if (session.token) await this.api.call("auth", "logout", {});
    } catch {
      // Local logout must still work if the gateway disappears mid-request.
    }
    await this.forceLocalLogin("已退出登录");
  }

  async forceLocalLogin(message = "") {
    closeAllOverlays("logout");
    this.clearLocalSession();
    this.taskCenter.close();
    this.stack.clear();
    this.pageToken += 1;
    this.destroyShell();
    this.router.replace("login");
    await this.handleRoute(this.router.match(), { initial: true });
    if (message) toast.success(message);
  }

  handleUnauthorized() {
    if (this._unauthorizedLock) return;
    this._unauthorizedLock = true;
    setTimeout(() => {
      this._unauthorizedLock = false;
    }, 400);
    closeAllOverlays("unauthorized");
    this.clearLocalSession();
    this.taskCenter.close();
    this.stack.clear();
    this.pageToken += 1;
    this.destroyShell();
    this.router.replace("login");
    this.handleRoute(this.router.match(), { initial: true });
    toast.warning("登录已失效", "会话已过期或失效，请重新登录。");
  }

  saveScroll() {
    if (this.shell && this.stack.top) {
      this.stack.top.scrollTop = this.shell.pageScroll.scrollTop;
    }
  }

  cleanupPage() {
    const cleanups = this.cleanups;
    this.cleanups = [];
    for (const cleanup of cleanups) {
      try {
        cleanup();
      } catch (error) {
        console.warn("[page] cleanup failed", error);
      }
    }
  }

  destroyShell() {
    this.cleanupPage();
    if (this.shell) {
      this.shell.destroy();
      this.shell = null;
    }
  }

  createShell() {
    if (this.shell) return this.shell;
    this.shell = createAppShell(this);
    this.shell.update();
    return this.shell;
  }

  rootMatch() {
    return this.router.match(this.router.build("dashboard", {}, {}));
  }

  parentMatch(route) {
    if (!route.parentName) return null;
    const parent = this.router.byName.get(route.parentName);
    if (!parent) return null;
    return this.router.match(this.router.build(parent.name, {}, {}));
  }

  buildPageContext(matched) {
    const node = this.stack.top;
    const route = matched.route;
    return {
      app: this,
      route,
      params: matched.params,
      query: matched.query,
      node,
      navigate: (name, params = {}, query = {}, options = {}) => this.navigate(name, params, query, options),
      replace: (name, params = {}, query = {}) => this.navigate(name, params, query, { mode: "replace" }),
      reset: (name, params = {}, query = {}) => this.navigate(name, params, query, { mode: "reset" }),
      back: () => this.back(),
      setQuery: (nextQuery) => {
        if (!node) return;
        node.query = { ...(nextQuery ?? {}) };
        this.router.replace(node.name, node.params, node.query);
      },
      onCleanup: (fn) => {
        if (typeof fn === "function") this.cleanups.push(fn);
      },
      refresh: () => {
        const top = this.stack.top;
        const current = top ? this.router.match(this.router.build(top.name, top.params, top.query)) : matched;
        return this.renderPage(current, { restoreScroll: false });
      },
    };
  }

  async navigate(name, params = {}, query = {}, { mode = "push", replaceHistory = false } = {}) {
    const route = routeByName.get(name);
    if (!route) {
      this.router.replace("not-found");
      return this.handleRoute(this.router.match(), { initial: true });
    }
    let matched;
    try {
      matched = this.router.match(this.router.build(name, params, query));
    } catch {
      this.router.replace("not-found");
      return this.handleRoute(this.router.match(), { initial: true });
    }
    if (mode !== "replace") this.saveScroll();

    if (route.layout === "shell") {
      const check = this.guard.check(route, session);
      if (!check.allowed) return this.redirectGuard(check);
      if (!this.shell) this.createShell();
      const node = this.stack.createNode(matched);
      if (mode === "replace") {
        if (this.stack.depth) this.stack.replace(node);
        else this.stack.reset(node);
      } else if (mode === "reset") {
        this.stack.reset(node);
      } else {
        this.stack.push(node);
      }
      if (mode === "replace" || replaceHistory) this.router.replace(name, params, query);
      else this.router.push(name, params, query);
      this.currentTitle = route.title;
      this.currentRouteName = name;
      this.shell.update();
      await this.renderPage(matched, { restoreScroll: false });
      return;
    }

    this.stack.clear();
    if (mode === "replace") this.router.replace(name, params, query);
    else this.router.push(name, params, query);
    await this.handleRoute(matched, {});
  }

  async back() {
    if (!this.stack.canPop) {
      if (this.stack.depth && this.stack.top?.name !== "dashboard") {
        await this.navigate("dashboard", {}, {}, { mode: "reset", replaceHistory: true });
      }
      return;
    }
    this.saveScroll();
    this.stack.pop();
    const previous = this.stack.top;
    const matched = this.router.match(this.router.build(previous.name, previous.params, previous.query));
    this.router.replace(previous.name, previous.params, previous.query);
    this.cleanupPage();
    await this.handleRoute(matched, { restoring: true });
  }

  async redirectGuard(check) {
    if (check.redirect === "login") {
      this.stack.clear();
      this.pageToken += 1;
      this.destroyShell();
      this.router.replace("login");
      return this.handleRoute(this.router.match(), { initial: true });
    }
    if (check.redirect === "forbidden") {
      this.router.replace("forbidden");
      return this.handleRoute(this.router.match(), { initial: true });
    }
    if (check.redirect === "dashboard") {
      return this.navigate("dashboard", {}, {}, { mode: "reset", replaceHistory: true });
    }
    if (check.redirect === "not-found") {
      this.router.replace("not-found");
      return this.handleRoute(this.router.match(), { initial: true });
    }
  }

  async onExternalRoute(matched) {
    if (!this._routerStarted || !this.state.booted) return;
    this.saveScroll();
    if (!matched) {
      history.replaceState(null, "", "#/not-found");
      return this.handleRoute(this.router.match(), { fromHistory: true });
    }
    await this.handleRoute(matched, { fromHistory: true });
  }

  async handleRoute(matched, { initial = false, fromHistory = false, restoring = false } = {}) {
    if (!matched) {
      history.replaceState(null, "", "#/not-found");
      matched = this.router.match();
    }
    const route = matched.route;
    this.currentTitle = route.title;
    this.currentRouteName = route.name;

    if (route.layout === "shell") {
      const check = this.guard.check(route, session);
      if (!check.allowed) return this.redirectGuard(check);
      if (!this.shell) this.createShell();
      const top = this.stack.top;
      const same = top && top.name === matched.name && JSON.stringify(top.params) === JSON.stringify(matched.params);
      if (initial || (!same && fromHistory)) {
        this.stack.hydrate(matched, { defaultRoot: this.rootMatch(), parent: this.parentMatch(route) });
      } else if (fromHistory && same) {
        top.query = { ...matched.query };
      } else if (!same) {
        this.stack.hydrate(matched, { defaultRoot: this.rootMatch(), parent: this.parentMatch(route) });
      }
      this.shell.update();
      await this.renderPage(matched, { restoreScroll: initial || fromHistory || restoring });
      return;
    }

    const check = this.guard.check(route, session);
    if (!check.allowed) return this.redirectGuard(check);
    this.stack.clear();
    this.pageToken += 1;
    this.destroyShell();
    this.cleanupPage();
    await this.renderFullPage(matched);
  }

  async renderFullPage(matched) {
    const token = ++this.pageToken;
    const root = document.getElementById("app");
    document.title = `${matched.route.title} · 学业管理系统`;
    try {
      const render = await loadPage(matched.route);
      if (token !== this.pageToken) return;
      const result = await render(this.buildPageContext(matched));
      if (token !== this.pageToken) return;
      root.replaceChildren(result instanceof Node ? result : el(result));
    } catch (error) {
      if (token !== this.pageToken) return;
      const panel = renderErrorPanel(error, {
        onRetry: () => this.renderFullPage(matched),
      });
      root.replaceChildren(panel);
    }
  }

  async renderPage(matched, { restoreScroll = false } = {}) {
    if (!this.shell) return;
    this.cleanupPage();
    const token = ++this.pageToken;
    const container = this.shell.pageContent;
    document.title = `${matched.route.title} · 学业管理系统`;
    container.replaceChildren(pageSkeleton());
    try {
      const render = await loadPage(matched.route);
      if (token !== this.pageToken) return;
      const node = this.stack.top;
      const result = await render(this.buildPageContext(matched));
      if (token !== this.pageToken) return;
      container.replaceChildren(result instanceof Node ? result : el(result));
      const restoreTo = Number(node?.scrollTop || 0);
      requestAnimationFrame(() => {
        if (!this.shell || token !== this.pageToken) return;
        if (restoreScroll) this.shell.pageScroll.scrollTop = restoreTo;
        else {
          this.shell.pageScroll.scrollTop = 0;
          if (node) node.scrollTop = 0;
        }
      });
    } catch (error) {
      if (token !== this.pageToken) return;
      await this.handlePageError(error, matched);
    }
  }

  async handlePageError(error, matched) {
    if (error?.kind === "auth") return;
    if (error?.kind === "permission") {
      this.router.replace("forbidden");
      return this.handleRoute(this.router.match(), { initial: true });
    }
    if (error?.kind === "not_found") {
      this.router.replace("not-found");
      return this.handleRoute(this.router.match(), { initial: true });
    }
    if (error?.kind === "unavailable") {
      this.state.health = { ...this.state.health, overall: "unavailable", error: mapError(error) };
      this.session.setHealth(this.state.health);
      this.router.replace("service");
      return this.handleRoute(this.router.match(), { initial: true });
    }
    if (!this.shell) return;
    const panel = renderErrorPanel(error, {
      onRetry: () => this.renderPage(matched, { restoreScroll: false }),
      actions: '<button class="btn btn-secondary btn-sm" type="button" data-page-error-back>返回工作台</button>',
    });
    panel.querySelector("[data-page-error-back]")?.addEventListener("click", () => {
      this.navigate("dashboard", {}, {}, { mode: "reset", replaceHistory: true });
    });
    this.shell.pageContent.replaceChildren(panel);
  }

  async retryFromService() {
    if (this.state.desktopMaintenance) {
      toast.info("维护模式", "请先在备份管理中启动本地数据库。");
      return;
    }
    const healthy = await this.refreshHealth();
    if (!healthy) {
      toast.error("服务仍不可用", "请确认后端网关与数据库已启动后再重试。");
      return;
    }
    if (this.config.bootstrapRequired) {
      await this.navigate("setup", {}, {}, { mode: "replace" });
      return;
    }
    if (session.token && !session.isAuthenticated) {
      const restored = await this.restoreSession();
      if (!restored) {
        if (this.state.health.overall !== "unavailable") await this.navigate("login", {}, {}, { mode: "replace" });
        return;
      }
    }
    const target = session.isAuthenticated ? "dashboard" : "login";
    await this.navigate(target, {}, {}, { mode: "replace" });
  }

  async setDesktopMaintenance(enabled, { skipRefresh = false } = {}) {
    this.state.desktopMaintenance = Boolean(enabled);
    if (enabled) {
      this.state.health = {
        overall: "maintenance",
        details: { note: "本地 WKGDB 已为冷备/恢复停止" },
        error: null,
      };
      session.setHealth(this.state.health);
    } else if (!skipRefresh) {
      await this.refreshHealth();
    }
  }

  isWritable() {
    return this.guard.canWrite(this.state.health);
  }

  async openSemesterSwitcher() {
    if (!session.hasPermission("teaching.semester.manage")) {
      toast.info("无法切换学期", "当前账号没有教学学期管理权限。");
      return;
    }
    let semesters;
    try {
      const page = await this.api.call("admin", "list_semesters", { page: { page: 1, page_size: 100 } });
      semesters = page?.items ?? [];
    } catch (error) {
      this.handleActionError(error);
      return;
    }
    if (!semesters.length) {
      toast.info("暂无学期", "请先在学期管理中创建学期。");
      if (routeByName.has("admin.semesters")) await this.navigate("admin.semesters");
      return;
    }
    const options = semesters
      .filter((semester) => semester.status !== "archived" || semester.is_current)
      .map((semester) => ({
        value: String(semester.semester_id),
        label: `${semesterLabel(semester)} · ${statusLabel(semester.status)}${semester.is_current ? " · 当前" : ""}`,
      }));
    if (!options.length) {
      toast.warning("没有可选学期", "已归档学期不能设为当前学期。");
      return;
    }
    const selected = await openFormDialog({
      title: "切换当前学期",
      subtitle: "切换后将刷新全局学期上下文、清理缓存，并返回工作台重新加载数据。",
      fields: [
        {
          name: "semester_id",
          label: "目标学期",
          type: "select",
          required: true,
          placeholder: false,
          options,
          default: session.semester ? String(session.semester.semester_id) : options[0].value,
          searchable: true,
          span: "all",
        },
      ],
      intro: html`<div class="callout">${icon("info", 16)}<div>切换当前学期会影响选课、课表、开课与报表等依赖学期的页面。此操作会记录审计。</div></div>`,
      submitText: "确认切换",
      onSubmit: async (values) => {
        const semesterId = Number(values.semester_id);
        if (session.semester && Number(session.semester.semester_id) === semesterId) return null;
        await this.api.call("admin", "set_current_semester", { semester_id: semesterId });
        const next = await this.api.call("admin", "get_current_semester", {});
        return next;
      },
    });
    if (!selected) return;
    session.setSemester(selected);
    cache.clear();
    this.idempotency.clearAll();
    for (const node of this.stack.items) node.state = {};
    toast.success("当前学期已切换", `全局学期已更新为 ${semesterLabel(selected)}，依赖缓存已清理。`);
    await this.navigate("dashboard", {}, {}, { mode: "reset", replaceHistory: true });
  }

  handleActionError(error) {
    const mapped = mapError(error);
    if (error?.kind === "auth") return;
    if (error?.kind === "permission") {
      toast.error("没有访问权限", mapped.message);
      return;
    }
    toast.error(mapped.title, mapped.message);
  }

  toggleSidebar() {
    this.state.sidebarOpen = !this.state.sidebarOpen;
    this.shell?.element.classList.toggle("sidebar-open", this.state.sidebarOpen);
  }

  closeSidebar() {
    this.state.sidebarOpen = false;
    this.shell?.element.classList.remove("sidebar-open");
  }
}

const app = new AcademicApp();
window.academicApp = app;
app.init();
