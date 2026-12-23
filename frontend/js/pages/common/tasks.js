import { html, renderHtml } from "../../core/dom.js";
import { loadTaskCenterData, renderTaskSections } from "../../core/task-center.js";
import { renderErrorPanel } from "../../components/error-state.js";
import { icon } from "../../components/icon.js";
import { toast } from "../../components/toast.js";

export async function render(ctx) {
  const { app } = ctx;
  const root = document.createElement("div");
  root.className = "stack";
  let disposed = false;
  let timer = null;
  let loading = false;

  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Operations watch</span>
        <h1 class="page-title">任务中心</h1>
        <p class="page-desc">集中查看导出、冷备、缓存清理与数据库恢复状态。这里只读取任务记录，不会在后台替你执行危险操作。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-tasks-refresh>${icon("refresh", 15)}立即刷新</button>
      </div>
    </div>
    <section class="card">
      <div class="card-header">
        <div><div class="card-title">最近任务</div><div class="card-subtitle">页面打开期间每 20 秒自动刷新一次</div></div>
      </div>
      <div class="card-body" data-tasks-body>
        <div class="task-loading">正在读取任务...</div>
      </div>
    </section>
  `);
  const body = root.querySelector("[data-tasks-body]");
  const refreshButton = root.querySelector("[data-tasks-refresh]");

  async function load(silent = false) {
    if (loading || disposed) return;
    loading = true;
    if (!silent) refreshButton.classList.add("is-loading");
    try {
      const data = await loadTaskCenterData(app);
      if (disposed) return;
      body.innerHTML = renderHtml(renderTaskSections(data));
    } catch (error) {
      if (disposed) return;
      body.replaceChildren(renderErrorPanel(error, { onRetry: () => load(false), compact: true }));
      if (!silent) toast.error(error);
    } finally {
      loading = false;
      refreshButton.classList.remove("is-loading");
    }
  }

  refreshButton.addEventListener("click", async () => {
    await load(false);
    if (!disposed) toast.info("任务列表已刷新");
  });
  ctx.onCleanup(() => {
    disposed = true;
    clearInterval(timer);
  });
  await load(true);
  timer = setInterval(() => load(true), 20000);
  return root;
}
