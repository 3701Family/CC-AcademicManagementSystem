import { html, renderHtml } from "../../core/dom.js";
import { roleLabel, statusLabel } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";

const roleLoaders = {
  student: () => import("./student.js"),
  teacher: () => import("./teacher.js"),
  counselor: () => import("./counselor.js"),
  admin: () => import("./admin.js"),
};

async function renderFallback(ctx) {
  const { app } = ctx;
  const user = app.session.user;
  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <section class="hero-card">
      <div class="hero-main">
        <div class="hero-kicker">${icon("dashboard", 14)} Academic Workspace</div>
        <h2>你好，${user?.username ?? "同学"}</h2>
        <p>欢迎进入学业管理系统。当前角色为 ${roleLabel(app.session.primaryRole)}。系统正在加载与你角色相关的工作台内容。</p>
        <div class="hero-meta">
          <span>${icon("user", 14)}${roleLabel(app.session.primaryRole)}</span>
          <span>${icon("calendar", 14)}${app.session.semester?.semester_code ?? "当前学期由教务设置"}</span>
          <span>${icon("shield", 14)}权限 ${app.session.permissions.length} 项</span>
        </div>
      </div>
    </section>
    <section class="card">
      <div class="card-body">
        <div class="section-title"><h3>工作台已就绪</h3><span>${statusLabel("ok")}</span></div>
        <p class="text-2" style="line-height:1.8">请从左侧菜单进入各业务模块。你只能看到当前账号有权访问的功能，具体数据操作由后端接口完成并记录审计。</p>
      </div>
    </section>
  `);
  return root;
}

export async function render(ctx) {
  const role = ctx.app.session.primaryRole;
  const loader = roleLoaders[role];
  if (loader) {
    try {
      const module = await loader();
      if (typeof module.render === "function") return await module.render(ctx);
    } catch (error) {
      if (error?.kind) throw error;
      console.warn("[dashboard] role module unavailable, using fallback", error);
    }
  }
  return renderFallback(ctx);
}
