import { html, renderHtml } from "../core/dom.js";
import { mapError } from "../core/error-mapper.js";
import { openOverlay } from "../core/overlay.js";
import { icon } from "./icon.js";
import { enhanceSearchableSelects, searchableSelectHtml } from "./searchable-select.js";

let formCounter = 0;

function normalizeOptions(options = []) {
  return options.map((option) =>
    typeof option === "object" && option !== null
      ? { value: String(option.value ?? ""), label: option.label ?? String(option.value ?? ""), keywords: String(option.keywords ?? option.searchText ?? "") }
      : { value: String(option), label: String(option) },
  );
}

function fieldValue(field, initial) {
  if (Object.hasOwn(initial, field.name)) return initial[field.name];
  if (field.default !== undefined) return field.default;
  if (field.type === "checkbox") return false;
  if (field.type === "checkboxes") return [];
  return "";
}

function renderField(field, formId, initial) {
  if (field.type === "section") {
    return html`<div class="form-section-title ${field.span === "all" ? "span-all" : "span-2"}">${field.label}</div>`;
  }
  const id = `${formId}-${field.name}`;
  const value = fieldValue(field, initial);
  const spanClass = field.span === "all" || field.type === "textarea" || field.type === "checkboxes" ? "span-all" : "";
  const disabled = field.disabled ? "disabled" : "";
  const requiredMark = field.required ? html`<span class="required">*</span>` : "";
  const describedBy = field.help ? `${id}-help` : "";

  if (field.type === "hidden") {
    return html`<input type="hidden" name="${field.name}" value="${value}" />`;
  }

  if (field.type === "checkbox") {
    return html`
      <div class="field ${spanClass}">
        <label class="checkbox-row" for="${id}">
          <input id="${id}" type="checkbox" name="${field.name}" ${value ? "checked" : ""} ${disabled} />
          <span>${field.label}${requiredMark}</span>
        </label>
        ${field.help ? html`<div class="field-hint" id="${id}-help">${field.help}</div>` : ""}
        <div class="field-error" data-error-for="${field.name}"></div>
      </div>
    `;
  }

  if (field.type === "checkboxes") {
    const options = normalizeOptions(
      typeof field.options === "function" ? field.options() : field.options,
    );
    if (field.searchable) {
      return html`
        <div class="field ${spanClass}">
          <label for="${id}">${field.label}${requiredMark}</label>
          ${searchableSelectHtml({
            id,
            name: field.name,
            options,
            value: Array.isArray(value) ? value : [],
            placeholder: field.placeholder === false ? "请选择" : field.placeholder ?? "请选择",
            searchPlaceholder: field.searchPlaceholder ?? `搜索${field.label}`,
            multiple: true,
            required: Boolean(field.required),
            disabled: Boolean(field.disabled),
            allowEmptyOption: false,
            emptyText: field.emptyText ?? "无匹配选项",
            noOptionsText: field.noOptionsText ?? "暂无可选项",
            ariaLabel: field.label,
            describedBy,
          })}
          ${field.help ? html`<div class="field-hint" id="${id}-help">${field.help}</div>` : ""}
          <div class="field-error" data-error-for="${field.name}"></div>
        </div>
      `;
    }
    const selected = new Set((Array.isArray(value) ? value : []).map(String));
    return html`
      <fieldset class="field ${spanClass}" style="border:0; padding:0; margin:0" data-checkbox-group="${field.name}">
        <legend class="field-label">${field.label}${requiredMark}</legend>
        <div class="flex wrap gap-12" style="padding:9px 11px; border:1px solid var(--border-strong); border-radius:var(--radius-sm); background:var(--surface)">
          ${options.map(
            (option) => html`
              <label class="checkbox-row">
                <input type="checkbox" name="${field.name}" value="${option.value}" ${selected.has(option.value) ? "checked" : ""} ${disabled} />
                <span>${option.label}</span>
              </label>
            `,
          )}
        </div>
        ${field.help ? html`<div class="field-hint" id="${id}-help">${field.help}</div>` : ""}
        <div class="field-error" data-error-for="${field.name}"></div>
      </fieldset>
    `;
  }

  const label = html`
    <label for="${id}">${field.label}${requiredMark}</label>
  `;
  let control = "";
  if (field.type === "select") {
    const options = normalizeOptions(typeof field.options === "function" ? field.options() : field.options);
    const placeholder = field.placeholder ?? "请选择";
    if (field.searchable) {
      control = searchableSelectHtml({
        id,
        name: field.name,
        options,
        value,
        placeholder,
        searchPlaceholder: field.searchPlaceholder ?? `搜索${field.label}`,
        multiple: false,
        required: Boolean(field.required),
        disabled: Boolean(field.disabled),
        allowEmptyOption: field.placeholder !== false,
        emptyText: field.emptyText ?? "无匹配选项",
        noOptionsText: field.noOptionsText ?? "暂无可选项",
        ariaLabel: field.label,
        describedBy,
      });
    } else {
      control = html`
        <select class="select" id="${id}" name="${field.name}" aria-required="${field.required ? "true" : "false"}" ${disabled}>
          ${field.placeholder === false ? "" : html`<option value="">${placeholder}</option>`}
          ${options.map(
            (option) => html`<option value="${option.value}" ${String(value) === option.value ? "selected" : ""}>${option.label}</option>`,
          )}
        </select>
      `;
    }
  } else if (field.type === "textarea") {
    control = html`
      <textarea class="textarea" id="${id}" name="${field.name}" rows="${field.rows ?? 3}" placeholder="${field.placeholder ?? ""}" ${disabled} aria-required="${field.required ? "true" : "false"}">${value ?? ""}</textarea>
    `;
  } else {
    const inputType = field.type === "number" || field.type === "decimal" ? "number" : field.type === "date" ? "date" : field.type;
    const step = field.step ?? (field.type === "decimal" ? "0.01" : field.type === "number" ? "1" : undefined);
    control = html`
      <div class="${field.prefix || field.suffix ? "input-suffix" : ""}">
        <input
          class="input"
          id="${id}"
          name="${field.name}"
          type="${inputType || "text"}"
          value="${value ?? ""}"
          placeholder="${field.placeholder ?? ""}"
          ${field.min !== undefined ? html`min="${field.min}"` : ""}
          ${field.max !== undefined ? html`max="${field.max}"` : ""}
          ${step !== undefined ? html`step="${step}"` : ""}
          ${field.autocomplete ? html`autocomplete="${field.autocomplete}"` : ""}
          ${disabled}
          aria-required="${field.required ? "true" : "false"}"
          aria-describedby="${describedBy}"
        />
        ${field.suffix ? html`<span class="suffix">${field.suffix}</span>` : ""}
      </div>
    `;
  }
  return html`
    <div class="field ${spanClass}">
      ${label}
      ${control}
      ${field.help ? html`<div class="field-hint" id="${id}-help">${field.help}</div>` : ""}
      <div class="field-error" data-error-for="${field.name}"></div>
    </div>
  `;
}

function collectValues(form, fields, initial) {
  const formData = new FormData(form);
  const values = {};
  const errors = {};
  const raw = {};
  for (const field of fields) {
    if (field.type === "section" || field.type === "hidden" || field.disabled || field.visible === false) continue;
    if (field.type === "checkbox") {
      raw[field.name] = formData.get(field.name) === "on" || Boolean(form.querySelector(`[name="${field.name}"]`)?.checked);
    } else if (field.type === "checkboxes") {
      raw[field.name] = formData.getAll(field.name).map(String);
    } else {
      raw[field.name] = formData.get(field.name);
    }
  }
  for (const field of fields) {
    if (field.type === "section" || field.type === "hidden" || field.disabled || field.visible === false) continue;
    const name = field.name;
    const value = raw[name];
    if (field.type === "checkbox") {
      if (field.required && !value) {
        errors[name] = field.requiredMessage || `请勾选${field.label}`;
      } else {
        values[name] = Boolean(value);
      }
      continue;
    }
    if (field.type === "checkboxes") {
      if (field.required && (!Array.isArray(value) || value.length === 0)) {
        errors[name] = field.requiredMessage || `请选择${field.label}`;
      } else {
        values[name] = Array.isArray(value) ? value : [];
      }
      continue;
    }
    const empty = value === undefined || value === null || (typeof value === "string" && value.trim() === "") || (Array.isArray(value) && value.length === 0);
    if (field.required && empty) {
      errors[name] = field.requiredMessage || `请填写${field.label}`;
      continue;
    }
    let clean = typeof value === "string" && field.trim !== false ? value.trim() : value;
    if (empty) {
      if (field.nullOnEmpty) values[name] = null;
      else if (field.sendEmpty) values[name] = "";
      continue;
    }
    const numericType =
      field.type === "number" ||
      field.type === "decimal" ||
      field.valueType === "number" ||
      field.valueType === "decimal";
    if (numericType) {
      const numeric = Number(clean);
      if (!Number.isFinite(numeric)) {
        errors[name] = `${field.label}必须是数字`;
        continue;
      }
      if ((field.type === "number" || field.valueType === "number") && !Number.isInteger(numeric)) {
        errors[name] = `${field.label}必须是整数`;
        continue;
      }
      if (field.min !== undefined && numeric < Number(field.min)) {
        errors[name] = `${field.label}不能小于 ${field.min}`;
        continue;
      }
      if (field.max !== undefined && numeric > Number(field.max)) {
        errors[name] = `${field.label}不能大于 ${field.max}`;
        continue;
      }
      clean = field.stringify ? String(numeric) : numeric;
    }
    if (field.pattern && !new RegExp(field.pattern).test(String(clean))) {
      errors[name] = field.patternMessage || `${field.label}格式不正确`;
      continue;
    }
    if (typeof field.validate === "function") {
      const message = field.validate(clean, { raw, values, initial });
      if (message) {
        errors[name] = message;
        continue;
      }
    }
    values[name] = clean;
  }
  return { values, errors };
}

function showFieldErrors(layer, form, errors) {
  form.querySelectorAll("[data-error-for]").forEach((node) => {
    node.textContent = "";
  });
  form.querySelectorAll(".is-invalid").forEach((node) => node.classList.remove("is-invalid"));
  for (const [name, message] of Object.entries(errors)) {
    const text = layer.querySelector(`[data-error-for="${CSS.escape(name)}"]`);
    if (text) text.textContent = message;
    for (const input of form.querySelectorAll(`[name="${CSS.escape(name)}"]`)) {
      input.classList.add("is-invalid");
      input.closest("[data-searchable-select]")?.classList.add("is-invalid");
    }
    form.querySelector(`[data-searchable-select][data-name="${CSS.escape(name)}"]`)?.classList.add("is-invalid");
  }
  const first = Object.keys(errors)[0];
  if (first) {
    const firstControl = form.querySelector(`[name="${CSS.escape(first)}"]`);
    const searchTrigger =
      firstControl?.closest("[data-searchable-select]")?.querySelector("[data-search-select-trigger]") ||
      form.querySelector(`[data-searchable-select][data-name="${CSS.escape(first)}"] [data-search-select-trigger]`);
    (searchTrigger || firstControl)?.focus();
  }
}

/**
 * Open a modal form built from field metadata. The submit callback owns the
 * network call, so the button stays disabled while it runs; failures keep the
 * form and its values open for correction or an idempotent retry.
 */
export function openFormDialog({
  title,
  subtitle = "",
  fields = [],
  initial = {},
  submitText = "保存",
  cancelText = "取消",
  size = "",
  intro = "",
  onSubmit,
  onClose = null,
  submitIcon = "check",
  allowInMaintenance = false,
}) {
  return new Promise((resolve) => {
    let settled = false;
    const formId = `academic-form-${++formCounter}`;
    const visibleFields = fields.filter((field) => field.visible !== false);
    const content = html`
      <div class="modal-card ${size === "wide" ? "modal-wide" : size === "xl" ? "modal-xl" : ""}" role="dialog" aria-modal="true" aria-labelledby="${formId}-title" tabindex="-1">
        <header class="modal-head">
          <div>
            <div class="modal-title" id="${formId}-title">${title}</div>
            ${subtitle ? html`<div class="modal-subtitle">${subtitle}</div>` : ""}
          </div>
          <button class="modal-close" type="button" data-overlay-close aria-label="关闭表单">${icon("x", 18)}</button>
        </header>
        <div class="modal-body">
          ${intro}
          <form id="${formId}" class="form-grid" novalidate autocomplete="off">
            <div class="form-error-banner span-all hidden" data-form-error role="alert"></div>
            ${visibleFields.map((field) => renderField(field, formId, initial))}
          </form>
        </div>
        <footer class="modal-foot">
          <button class="btn btn-secondary" type="button" data-overlay-close>${cancelText}</button>
          <button class="btn btn-primary" type="submit" form="${formId}" data-submit ${allowInMaintenance ? "" : "data-write"}>
            ${icon(submitIcon, 16)}<span>${submitText}</span>
          </button>
        </footer>
      </div>
    `;
    const overlay = openOverlay({
      content,
      closeOnBackdrop: false,
      onClose: () => {
        if (!settled) {
          settled = true;
          onClose?.("dismiss");
          resolve(null);
        }
      },
    });
    enhanceSearchableSelects(overlay.layer);
    const form = overlay.layer.querySelector("form");
    const errorBanner = overlay.layer.querySelector("[data-form-error]");
    let submitting = false;
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (submitting) return;
      errorBanner.classList.add("hidden");
      const { values, errors } = collectValues(form, visibleFields, initial);
      showFieldErrors(overlay.layer, form, errors);
      if (Object.keys(errors).length) return;
      const submitButton = overlay.layer.querySelector("[data-submit]");
      submitting = true;
      submitButton.disabled = true;
      submitButton.classList.add("is-loading");
      try {
        const result = await onSubmit(values, { form, overlay });
        settled = true;
        overlay.close("submitted");
        onClose?.("submitted");
        resolve(result ?? true);
      } catch (error) {
        const mapped = mapError(error);
        errorBanner.replaceChildren();
        errorBanner.innerHTML = renderHtml(
          html`${icon("error-circle", 17)}<div><strong>${mapped.title}：</strong>${mapped.message}${mapped.code ? html` <span class="mono">(${mapped.code})</span>` : ""}</div>`,
        );
        errorBanner.classList.remove("hidden");
        errorBanner.scrollIntoView({ block: "nearest" });
      } finally {
        submitting = false;
        submitButton.disabled = false;
        submitButton.classList.remove("is-loading");
      }
    });
  });
}

export function formField(label, name, type = "text", extra = {}) {
  return { label, name, type, ...extra };
}
