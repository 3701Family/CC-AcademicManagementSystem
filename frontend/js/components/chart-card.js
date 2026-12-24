import { html, renderHtml } from "../core/dom.js";
import { events, EVENTS } from "../core/events.js";
import { disposeChart, downloadChartPng, ensureEcharts } from "../charts/chart-adapter.js";
import { renderDataTable } from "./data-table.js";
import { icon } from "./icon.js";

/**
 * Shared chart/table card. A single data source drives every mode; chart
 * clicks call onItemClick for drill-down without issuing a duplicate query.
 */
export function createChartCard({
  title = "",
  subtitle = "",
  modes = ["bar", "pie", "table"],
  defaultMode = modes[0],
  labels = {},
  buildOption,
  table = null,
  onItemClick = null,
  empty = false,
  emptyTitle = "暂无可视化数据",
  emptyDescription = "当前条件下还没有统计数据。",
  height = "",
  className = "",
} = {}) {
  const modeMeta = {
    bar: { label: labels.bar || "柱状图", icon: "chart" },
    pie: { label: labels.pie || "饼图", icon: "pie" },
    table: { label: labels.table || "表格", icon: "list" },
  };
  const visibleModes = modes.filter((mode) => (mode !== "table" || table) && modeMeta[mode]);
  let mode = visibleModes.includes(defaultMode) ? defaultMode : visibleModes[0];
  const element = document.createElement("section");
  element.className = `card chart-card ${className}`;
  element.innerHTML = renderHtml(html`
    <div class="card-header">
      <div>
        <div class="card-title">${title}</div>
        ${subtitle ? html`<div class="card-subtitle">${subtitle}</div>` : ""}
      </div>
      <div class="chart-head-actions">
        ${visibleModes.length > 1
          ? html`
              <div class="pills" role="group" aria-label="图表显示方式">
                ${visibleModes.map(
                  (item) => html`<button class="pill-btn ${item === mode ? "active" : ""}" type="button" data-chart-mode="${item}">${icon(modeMeta[item].icon, 14)}${modeMeta[item].label}</button>`,
                )}
              </div>
            `
          : ""}
        <button class="btn btn-ghost btn-sm" type="button" data-chart-export title="导出 PNG">${icon("download", 14)}导出</button>
      </div>
    </div>
    <div class="chart-body" data-chart-body></div>
  `);
  const body = element.querySelector("[data-chart-body]");
  let chart = null;
  let destroyed = false;
  let resizeObserver = null;
  let renderVersion = 0;

  function renderEmpty() {
    body.innerHTML = renderHtml(html`
      <div class="empty-state compact">
        <div class="state-icon">${icon("chart", 24)}</div>
        <div class="state-title">${emptyTitle}</div>
        <div class="state-desc">${emptyDescription}</div>
      </div>
    `);
  }

  function renderTableMode() {
    disposeChart(chart);
    chart = null;
    body.replaceChildren();
    if (!table) {
      renderEmpty();
      return;
    }
    const wrap = document.createElement("div");
    wrap.className = "table-wrap flat";
    const tableNode = renderDataTable({
      columns: table.columns ?? [],
      rows: table.rows ?? [],
      emptyTitle: emptyTitle,
      emptyDescription: emptyDescription,
      rowKey: table.rowKey,
      onRowClick: table.onRowClick,
      loading: Boolean(table.loading),
    });
    wrap.replaceWith(tableNode);
    body.appendChild(tableNode);
  }

  async function renderChartMode() {
    if (!buildOption) {
      renderEmpty();
      return;
    }
    if (empty) {
      renderEmpty();
      return;
    }
    const version = ++renderVersion;
    disposeChart(chart);
    chart = null;
    body.innerHTML = renderHtml(html`
      <div class="chart-canvas ${height === "short" ? "chart-short" : height === "tall" ? "chart-tall" : ""}" data-chart-canvas></div>
    `);
    const canvas = body.querySelector("[data-chart-canvas]");
    try {
      const echarts = await ensureEcharts();
      // ChartCard is often configured before its root is inserted into the
      // document. When ECharts is already cached the promise above resolves in
      // a microtask, so yield to layout first; otherwise deep links such as
      // "?tab=stats" initialize an ECharts instance on a detached node and the
      // canvas never appears.
      if (!canvas.isConnected) {
        await new Promise((resolve) => requestAnimationFrame(resolve));
      }
      if (destroyed || version !== renderVersion || !canvas.isConnected) return;
      const option = buildOption(mode);
      if (!option) {
        renderEmpty();
        return;
      }
      chart = echarts.init(canvas, null, { renderer: "canvas" });
      chart.setOption(option, true);
      if (typeof onItemClick === "function") {
        chart.on("click", (params) => onItemClick(params, mode));
      }
      resizeObserver?.disconnect();
      resizeObserver = new ResizeObserver(() => {
        if (chart && !chart.isDisposed?.()) chart.resize();
      });
      resizeObserver.observe(canvas);
    } catch (error) {
      if (destroyed || version !== renderVersion) return;
      body.replaceChildren();
      const failed = document.createElement("div");
      failed.className = "error-state compact";
      failed.innerHTML = renderHtml(html`
        <div class="state-icon">${icon("error-circle", 22)}</div>
        <div class="state-title">图表加载失败</div>
        <div class="state-desc">${error?.message || "本地图表资源不可用"}</div>
        <div class="state-actions"><button class="btn btn-secondary btn-sm" type="button" data-chart-retry>${icon("refresh", 14)}重试</button></div>
      `);
      failed.querySelector("[data-chart-retry]").addEventListener("click", renderChartMode);
      body.appendChild(failed);
    }
  }

  function renderMode() {
    element.querySelectorAll("[data-chart-mode]").forEach((button) => {
      button.classList.toggle("active", button.dataset.chartMode === mode);
    });
    const exportButton = element.querySelector("[data-chart-export]");
    if (exportButton) exportButton.classList.toggle("hidden", mode === "table" || empty);
    if (mode === "table") renderTableMode();
    else renderChartMode();
  }

  element.addEventListener("click", (event) => {
    const modeButton = event.target.closest("[data-chart-mode]");
    if (modeButton) {
      mode = modeButton.dataset.chartMode;
      renderMode();
      return;
    }
    if (event.target.closest("[data-chart-export]")) {
      if (chart) downloadChartPng(chart, title || "chart");
    }
  });

  const unsubscribeTheme = events.on(EVENTS.THEME_CHANGED, () => {
    if (!destroyed) setTimeout(renderMode, 0);
  });

  renderMode();
  return {
    element,
    setMode(nextMode) {
      if (visibleModes.includes(nextMode)) {
        mode = nextMode;
        renderMode();
      }
    },
    refresh: renderMode,
    destroy() {
      destroyed = true;
      unsubscribeTheme?.();
      resizeObserver?.disconnect();
      disposeChart(chart);
      chart = null;
    },
  };
}
