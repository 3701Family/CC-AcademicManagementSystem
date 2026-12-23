import { html, raw, renderHtml } from "../core/dom.js";
import { emptyState } from "./empty-state.js";

function cellContent(column, row, index) {
  if (typeof column.render === "function") {
    const value = column.render(row, index);
    return raw(value === null || value === undefined || value === "" ? "—" : renderHtml(value));
  }
  const value = row?.[column.key];
  return raw(value === null || value === undefined || value === "" ? "—" : renderHtml(value));
}

export function renderDataTable({
  columns = [],
  rows = [],
  loading = false,
  emptyTitle = "暂无数据",
  emptyDescription = "当前筛选条件下没有可展示的记录。",
  rowKey = null,
  onRowClick = null,
  rowClass = null,
  tableClass = "",
}) {
  const wrap = document.createElement("div");
  wrap.className = "table-wrap";
  const colSpan = Math.max(columns.length, 1);
  let bodyHtml;
  if (loading) {
    bodyHtml = raw(Array.from({ length: 5 })
      .map(
        () => html`
          <tr aria-hidden="true">
            ${columns.map(() => html`<td><span class="skeleton skeleton-line" style="width:72%; margin:0"></span></td>`)}
          </tr>
        `,
      )
      .join(""));
  } else if (!rows.length) {
    bodyHtml = html`<tr><td colspan="${colSpan}" class="table-empty">${emptyState({ title: emptyTitle, description: emptyDescription, compact: true })}</td></tr>`;
  } else {
    bodyHtml = raw(rows
      .map((row, index) => {
        const key = typeof rowKey === "function" ? rowKey(row, index) : rowKey ? row?.[rowKey] ?? index : index;
        const extraClass = typeof rowClass === "function" ? rowClass(row, index) ?? "" : "";
        const clickable = typeof onRowClick === "function" ? "clickable" : "";
        return html`
          <tr data-row-index="${index}" data-row-key="${key}" class="${clickable} ${extraClass}">
            ${columns.map(
              (column) => html`
                <td class="${column.className ?? ""} ${column.primary ? "primary-cell" : ""}" style="${column.width ? `width:${column.width};` : ""}">
                  ${cellContent(column, row, index)}
                </td>
              `,
            )}
          </tr>
        `;
      })
      .join(""));
  }
  wrap.innerHTML = renderHtml(html`
    <table class="data-table ${tableClass}">
      <thead>
        <tr>
          ${columns.map(
            (column) => html`<th class="${column.headerClass ?? ""}" scope="col" style="${column.width ? `width:${column.width};` : ""}">${column.label}</th>`,
          )}
        </tr>
      </thead>
      <tbody>${bodyHtml}</tbody>
    </table>
  `);
  if (typeof onRowClick === "function") {
    wrap.addEventListener("click", (event) => {
      if (event.target.closest("button, a, input, select, textarea, label, [data-row-action]")) return;
      const tr = event.target.closest("tr[data-row-index]");
      if (!tr || tr.classList.contains("table-empty-row")) return;
      const row = rows[Number(tr.dataset.rowIndex)];
      if (row) onRowClick(row, event);
    });
  }
  return wrap;
}
