import { html, renderHtml } from "../core/dom.js";
import { icon } from "./icon.js";
import { enhanceSearchableSelects, resetSearchableSelects, searchableSelectHtml } from "./searchable-select.js";

function normalizeOptions(options = []) {
  return options.map((option) =>
    typeof option === "object" && option !== null
      ? { value: String(option.value ?? ""), label: option.label ?? String(option.value ?? "") }
      : { value: String(option), label: String(option) },
  );
}

function renderFilterField(field, current) {
  const value = current ?? "";
  const id = `filter-${field.name}`;
  if (field.type === "select") {
    if (field.searchable) {
      return html`
        <div class="filter-field">
          <label for="${id}">${field.label}</label>
          ${searchableSelectHtml({
            id,
            name: field.name,
            options: typeof field.options === "function" ? field.options() : field.options,
            value: current ?? "",
            placeholder: field.placeholder ?? "全部",
            searchPlaceholder: field.searchPlaceholder ?? `搜索${field.label}`,
            allowEmptyOption: true,
            ariaLabel: field.label,
          })}
        </div>
      `;
    }
    return html`
      <div class="filter-field">
        <label for="${id}">${field.label}</label>
        <select class="select input-sm" id="${id}" name="${field.name}">
          <option value="">${field.placeholder ?? "全部"}</option>
          ${normalizeOptions(typeof field.options === "function" ? field.options() : field.options).map(
            (option) => html`<option value="${option.value}" ${String(value) === option.value ? "selected" : ""}>${option.label}</option>`,
          )}
        </select>
      </div>
    `;
  }
  const type = field.type === "date" ? "date" : field.type === "number" ? "number" : "text";
  const isSearch = ["keyword", "search"].includes(field.name) || field.type === "search";
  return html`
    <div class="filter-field ${isSearch ? "filter-search" : ""}">
      <label for="${id}">${field.label}</label>
      ${isSearch
        ? html`
            <div class="input-icon">
              ${icon("search", 15)}
              <input class="input input-sm" id="${id}" name="${field.name}" type="search" value="${value}" placeholder="${field.placeholder ?? "输入关键字"}" />
            </div>
          `
        : html`<input class="input input-sm" id="${id}" name="${field.name}" type="${type}" value="${value}" placeholder="${field.placeholder ?? ""}" ${field.min !== undefined ? html`min="${field.min}"` : ""} ${field.max !== undefined ? html`max="${field.max}"` : ""} />`}
    </div>
  `;
}

export function createFilterBar({ fields = [], values = {}, onSubmit, onReset, actions = "" }) {
  const form = document.createElement("form");
  form.className = "filter-bar";
  form.setAttribute("role", "search");
  form.innerHTML = renderHtml(html`
    <div class="filter-fields">
      ${fields.map((field) => renderFilterField(field, values[field.name]))}
    </div>
    <div class="filter-actions">
      ${actions}
      <button class="btn btn-secondary btn-sm" type="button" data-filter-reset>${icon("rotate-ccw", 14)}重置</button>
      <button class="btn btn-primary btn-sm" type="submit">${icon("search", 14)}查询</button>
    </div>
  `);
  enhanceSearchableSelects(form);
  const getValues = () => {
    const data = new FormData(form);
    const result = {};
    for (const field of fields) {
      const value = data.get(field.name);
      if (value !== null && String(value).trim() !== "") result[field.name] = String(value).trim();
    }
    return result;
  };
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    onSubmit?.(getValues());
  });
  form.querySelector("[data-filter-reset]").addEventListener("click", () => {
    form.querySelectorAll("input, select").forEach((input) => {
      if (input.tagName === "SELECT") input.selectedIndex = 0;
      else input.value = "";
    });
    resetSearchableSelects(form);
    if (onReset) onReset();
    else onSubmit?.({});
  });
  return { element: form, getValues, form };
}
