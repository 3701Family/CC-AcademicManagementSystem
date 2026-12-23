import { html, renderHtml } from "../core/dom.js";
import { icon } from "./icon.js";

function pageItems(current, totalPages) {
  if (totalPages <= 7) return Array.from({ length: totalPages }, (_, index) => index + 1);
  const pages = new Set([1, totalPages, current - 1, current, current + 1]);
  if (current <= 3) [2, 3, 4].forEach((page) => pages.add(page));
  if (current >= totalPages - 2) [totalPages - 3, totalPages - 2, totalPages - 1].forEach((page) => pages.add(page));
  const ordered = [...pages].filter((page) => page >= 1 && page <= totalPages).sort((a, b) => a - b);
  const items = [];
  ordered.forEach((page, index) => {
    if (index > 0 && page - ordered[index - 1] > 1) items.push("...");
    items.push(page);
  });
  return items;
}

export function renderPagination({ page = 1, pageSize = 20, total = 0, onChange } = {}) {
  const totalPages = Math.max(1, Math.ceil(Number(total || 0) / Math.max(1, Number(pageSize || 20))));
  const current = Math.min(Math.max(1, Number(page || 1)), totalPages);
  const nav = document.createElement("nav");
  nav.className = "pagination";
  nav.setAttribute("aria-label", "分页");
  nav.innerHTML = renderHtml(html`
    <button class="page-btn" type="button" data-page="${current - 1}" ${current <= 1 ? "disabled" : ""} aria-label="上一页">${icon("chevron-left", 15)}</button>
    ${pageItems(current, totalPages).map((item) =>
      item === "..."
        ? html`<span class="page-ellipsis">…</span>`
        : html`<button class="page-btn ${item === current ? "active" : ""}" type="button" data-page="${item}" ${item === current ? 'aria-current="page"' : ""}>${item}</button>`,
    )}
    <button class="page-btn" type="button" data-page="${current + 1}" ${current >= totalPages ? "disabled" : ""} aria-label="下一页">${icon("chevron-right", 15)}</button>
  `);
  nav.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-page]");
    if (!button || button.disabled) return;
    const target = Number(button.dataset.page);
    if (target >= 1 && target <= totalPages && target !== current) onChange?.(target);
  });
  return nav;
}

export function paginationText(total, page, pageSize) {
  const safeTotal = Math.max(0, Number(total || 0));
  if (!safeTotal) return "共 0 条";
  const start = (Number(page) - 1) * Number(pageSize) + 1;
  const end = Math.min(safeTotal, Number(page) * Number(pageSize));
  return `第 ${start}–${end} 条，共 ${safeTotal} 条`;
}

export function renderTableFooter({ page, pageSize, total, onChange }) {
  const footer = document.createElement("div");
  footer.className = "table-footer";
  footer.innerHTML = renderHtml(html`
    <span class="table-count">${paginationText(total, page, pageSize)}</span>
    <div data-pagination-slot></div>
  `);
  footer.querySelector("[data-pagination-slot]").replaceWith(renderPagination({ page, pageSize, total, onChange }));
  return footer;
}
