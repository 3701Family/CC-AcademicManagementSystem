import { html, renderHtml } from "../core/dom.js";

export function tableSkeleton(columns = 5, rows = 5) {
  const wrap = document.createElement("div");
  wrap.className = "table-wrap";
  wrap.innerHTML = renderHtml(html`
    <table class="data-table" aria-hidden="true">
      <thead><tr>${Array.from({ length: columns }, () => html`<th><span class="skeleton skeleton-line" style="width:54%;margin:0"></span></th>`)}</tr></thead>
      <tbody>
        ${Array.from({ length: rows }, () => html`<tr>${Array.from({ length: columns }, (_, i) => html`<td><span class="skeleton skeleton-line" style="width:${i === 0 ? 76 : 54}%;margin:0"></span></td>`)}</tr>`)}
      </tbody>
    </table>
  `);
  return wrap;
}

export function dashboardSkeleton() {
  const wrap = document.createElement("div");
  wrap.className = "loading-panel";
  wrap.innerHTML = renderHtml(html`
    <div class="skeleton skeleton-block" style="height:178px"></div>
    <div class="loading-kpis">
      <span class="skeleton"></span><span class="skeleton"></span><span class="skeleton"></span><span class="skeleton"></span>
    </div>
    <div class="loading-table">
      <span class="skeleton skeleton-title"></span>
      ${Array.from({ length: 4 }, () => html`<div class="skeleton-row"><span class="skeleton skeleton-line"></span><span class="skeleton skeleton-line"></span><span class="skeleton skeleton-line"></span><span class="skeleton skeleton-line"></span></div>`)}
    </div>
  `);
  return wrap;
}

export function pageSkeleton() {
  const wrap = document.createElement("div");
  wrap.className = "loading-panel";
  wrap.innerHTML = renderHtml(html`
    <span class="skeleton skeleton-title" style="width:240px"></span>
    <span class="skeleton skeleton-line" style="width:460px;max-width:90%"></span>
    <div class="loading-kpis">
      <span class="skeleton"></span><span class="skeleton"></span><span class="skeleton"></span><span class="skeleton"></span>
    </div>
    <div class="loading-table">
      ${Array.from({ length: 5 }, () => html`<div class="skeleton-row"><span class="skeleton skeleton-line"></span><span class="skeleton skeleton-line"></span><span class="skeleton skeleton-line"></span><span class="skeleton skeleton-line"></span></div>`)}
    </div>
  `);
  return wrap;
}
