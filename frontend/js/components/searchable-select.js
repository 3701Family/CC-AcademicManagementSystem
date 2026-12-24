import { html, renderHtml } from "../core/dom.js";
import { icon } from "./icon.js";

const MAX_VISIBLE_OPTIONS = 80;
const states = new WeakMap();
let selectCounter = 0;
let openState = null;
let pointerBound = false;

function normalizeOptions(options = []) {
  return (Array.isArray(options) ? options : []).map((option) => {
    if (option && typeof option === "object") {
      return {
        value: String(option.value ?? ""),
        label: String(option.label ?? option.value ?? ""),
        keywords: String(option.keywords ?? option.searchText ?? ""),
      };
    }
    return { value: String(option), label: String(option), keywords: "" };
  });
}

function initialValues(value, multiple) {
  if (multiple) {
    const list = Array.isArray(value) ? value : value === undefined || value === null ? [] : [value];
    return [...new Set(list.map(String).filter((item) => item !== ""))];
  }
  if (value === undefined || value === null || value === "") return [];
  return [String(value)];
}

function closeOnOutsidePointer(event) {
  if (!openState) return;
  if (openState.wrapper.contains(event.target) || openState.menu.contains(event.target)) return;
  closeOpenSearchSelectMenu(false);
}

function bindPointerListener() {
  if (pointerBound || typeof document === "undefined") return;
  pointerBound = true;
  document.addEventListener("pointerdown", closeOnOutsidePointer, true);
}

/**
 * Searchable single/multi select markup used by form-panel and filter-bar.
 * The actual form value lives in hidden inputs so existing FormData/validation
 * code keeps working; call enhanceSearchableSelects(root) after inserting it.
 */
export function searchableSelectHtml({
  id: providedId = "",
  name = "",
  options = [],
  value = "",
  placeholder = "请选择",
  searchPlaceholder = "输入名称或编码搜索",
  multiple = false,
  required = false,
  disabled = false,
  allowEmptyOption = !multiple,
  emptyText = "无匹配选项",
  noOptionsText = "暂无可选项",
  ariaLabel = "",
  extraClass = "",
  describedBy = "",
} = {}) {
  const id = providedId || `search-select-${++selectCounter}`;
  const listId = `${id}-listbox`;
  const normalized = normalizeOptions(options);
  const placeholderText = placeholder === false || placeholder === undefined || placeholder === null || placeholder === "" ? "请选择" : String(placeholder);
  const selected = initialValues(value, multiple);
  const selectedSet = new Set(selected);
  const syntheticEmpty = allowEmptyOption && !multiple && !normalized.some((option) => option.value === "");
  const realEmpty = normalized.find((option) => option.value === "");
  const displayPlaceholder = realEmpty?.label || placeholderText;
  const selectedLabel = selected.length
    ? multiple
      ? `已选 ${selected.length} 项`
      : normalized.find((option) => option.value === selected[0])?.label || selected[0]
    : displayPlaceholder;
  const disabledAttr = disabled ? "disabled" : "";
  const listboxId = listId;

  return html`
    <div
      class="search-select ${extraClass}"
      data-searchable-select
      data-name="${name}"
      data-multiple="${multiple ? "true" : "false"}"
      data-label="${ariaLabel}"
      data-placeholder="${displayPlaceholder}"
    >
      ${selected.map((item) => html`<input type="hidden" name="${name}" value="${item}" data-search-select-value ${disabledAttr} />`)}
      <button
        type="button"
        class="search-select-trigger input ${disabled ? "is-disabled" : ""}"
        id="${id}"
        data-search-select-trigger
        aria-haspopup="listbox"
        aria-expanded="false"
        aria-controls="${listboxId}"
        aria-label="${ariaLabel || name}"
        aria-required="${required ? "true" : "false"}"
        ${describedBy ? html`aria-describedby="${describedBy}"` : ""}
        ${disabledAttr}
      >
        <span class="search-select-value ${selected.length ? "" : "is-placeholder"}" data-search-select-label>${selectedLabel}</span>
        <span class="search-select-chevron" aria-hidden="true">${icon("chevron-down", 15)}</span>
      </button>
      <div class="search-select-menu" data-search-select-menu hidden>
        <div class="search-select-searchrow">
          <span class="search-select-search-icon" aria-hidden="true">${icon("search", 14)}</span>
          <input
            type="search"
            class="input input-sm search-select-query"
            data-search-select-query
            role="combobox"
            aria-autocomplete="list"
            aria-expanded="true"
            aria-controls="${listboxId}"
            aria-label="搜索${ariaLabel || name}"
            autocomplete="off"
            spellcheck="false"
            placeholder="${searchPlaceholder}"
          />
        </div>
        <div class="search-select-options" id="${listboxId}" role="listbox" aria-multiselectable="${multiple ? "true" : "false"}" data-search-select-options>
          ${syntheticEmpty
            ? html`
                <button type="button" class="search-select-option" role="option" data-search-select-option data-value="" data-empty-choice="true" data-search="${placeholderText.toLowerCase()}" id="${listId}-empty" tabindex="-1" aria-selected="${selected.length ? "false" : "true"}">
                  <span class="search-select-check" aria-hidden="true">${icon("check", 14)}</span>
                  <span class="search-select-option-label">${placeholderText}</span>
                </button>
              `
            : ""}
          ${normalized.map(
            (option, index) => html`
              <button
                type="button"
                class="search-select-option"
                role="option"
                data-search-select-option
                data-value="${option.value}"
                data-search="${`${option.label} ${option.keywords}`.toLowerCase()}"
                id="${listId}-opt-${index}"
                tabindex="-1"
                aria-selected="${selectedSet.has(option.value) ? "true" : "false"}"
              >
                <span class="search-select-check" aria-hidden="true">${icon("check", 14)}</span>
                <span class="search-select-option-label">${option.label}</span>
              </button>
            `,
          )}
        </div>
        <div class="search-select-empty" data-search-select-empty hidden>${normalized.length ? emptyText : noOptionsText}</div>
        <div class="search-select-foot">
          <span data-search-select-count></span>
          ${multiple ? html`<button type="button" class="search-select-clear" data-search-select-clear hidden>清空已选</button>` : ""}
        </div>
      </div>
    </div>
  `;
}

function setupSearchableSelect(wrapper) {
  if (states.has(wrapper)) return;
  bindPointerListener();
  const trigger = wrapper.querySelector("[data-search-select-trigger]");
  const menu = wrapper.querySelector("[data-search-select-menu]");
  const query = menu?.querySelector("[data-search-select-query]");
  const optionsHost = menu?.querySelector("[data-search-select-options]");
  const emptyEl = menu?.querySelector("[data-search-select-empty]");
  const countEl = menu?.querySelector("[data-search-select-count]");
  const clearButton = menu?.querySelector("[data-search-select-clear]");
  if (!trigger || !menu || !query || !optionsHost) return;

  const name = wrapper.dataset.name || "";
  const multiple = wrapper.dataset.multiple === "true";
  const disabled = trigger.disabled;
  const optionButtons = [...optionsHost.querySelectorAll("[data-search-select-option]")];
  let selected = new Set(
    [...wrapper.querySelectorAll("input[data-search-select-value]")]
      .map((input) => input.value)
      .filter((value) => value !== ""),
  );
  let visibleOptions = [];
  let activeIndex = -1;
  let viewportListener = null;

  function optionLabel(button) {
    return button?.querySelector(".search-select-option-label")?.textContent ?? "";
  }

  function labelForValue(value) {
    const button = optionButtons.find((item) => item.dataset.emptyChoice !== "true" && item.dataset.value === value);
    return button ? optionLabel(button) : value;
  }

  function updateHiddenInputs() {
    wrapper.querySelectorAll("input[data-search-select-value]").forEach((input) => input.remove());
    for (const value of selected) {
      if (value === "") continue;
      const input = document.createElement("input");
      input.type = "hidden";
      input.name = name;
      input.value = value;
      input.dataset.searchSelectValue = "";
      if (disabled) input.disabled = true;
      wrapper.appendChild(input);
    }
  }

  function refreshSelectionUi() {
    optionButtons.forEach((button) => {
      const isSelected = button.dataset.value === "" ? selected.size === 0 : selected.has(button.dataset.value);
      button.setAttribute("aria-selected", isSelected ? "true" : "false");
    });
    const valueNode = trigger.querySelector("[data-search-select-label]");
    const labels = [...selected].map(labelForValue);
    let display = "";
    if (!labels.length) display = wrapper.dataset.placeholder || "请选择";
    else if (multiple) display = `已选 ${labels.length} 项${labels.length <= 2 ? `：${labels.join("、")}` : `：${labels.slice(0, 2).join("、")} 等`}`;
    else display = labels[0];
    if (valueNode) {
      valueNode.textContent = display;
      valueNode.classList.toggle("is-placeholder", !labels.length);
    }
    trigger.title = labels.length ? labels.join("、") : display;
    if (clearButton) clearButton.hidden = labels.length === 0;
    updateHiddenInputs();
  }

  function emitChange() {
    wrapper.dispatchEvent(
      new CustomEvent("search-select-change", {
        bubbles: true,
        detail: { value: multiple ? [...selected] : [...selected][0] ?? "" },
      }),
    );
  }

  function setSelected(next) {
    if (multiple) selected = new Set(next.map(String).filter((value) => value !== ""));
    else selected = new Set(next.map(String).filter((value) => value !== "").slice(0, 1));
    refreshSelectionUi();
  }

  function paintActive(index) {
    optionButtons.forEach((button) => button.classList.remove("is-active"));
    if (index < 0 || !visibleOptions[index]) {
      activeIndex = -1;
      query.removeAttribute("aria-activedescendant");
      return;
    }
    activeIndex = index;
    const button = visibleOptions[index];
    button.classList.add("is-active");
    query.setAttribute("aria-activedescendant", button.id);
  }

  function applyFilter() {
    const raw = query.value.trim().toLowerCase();
    const tokens = raw ? raw.split(/\s+/).filter(Boolean) : [];
    visibleOptions = [];
    let matches = 0;
    for (const button of optionButtons) {
      const haystack = button.dataset.search || optionLabel(button).toLowerCase();
      const matched = tokens.every((token) => haystack.includes(token));
      if (!matched) {
        button.hidden = true;
        continue;
      }
      matches += 1;
      if (visibleOptions.length < MAX_VISIBLE_OPTIONS) {
        button.hidden = false;
        visibleOptions.push(button);
      } else {
        button.hidden = true;
      }
    }
    if (emptyEl) {
      const hasAnyRealOption = optionButtons.some((button) => button.dataset.value !== "");
      emptyEl.textContent = hasAnyRealOption ? "无匹配选项" : "暂无可选项";
      emptyEl.hidden = matches > 0;
    }
    if (countEl) {
      const capped = matches > MAX_VISIBLE_OPTIONS ? `（仅显示前 ${MAX_VISIBLE_OPTIONS} 项，请继续输入缩小范围）` : "";
      countEl.textContent = raw ? `匹配 ${matches} 项${capped}` : `共 ${matches} 项${capped}`;
    }
    paintActive(visibleOptions.length ? 0 : -1);
    optionsHost.scrollTop = 0;
  }

  function positionMenu() {
    const rect = trigger.getBoundingClientRect();
    const margin = 8;
    const width = Math.min(Math.max(rect.width, 260), window.innerWidth - margin * 2);
    const left = Math.min(Math.max(rect.left, margin), Math.max(margin, window.innerWidth - width - margin));
    menu.style.width = `${width}px`;
    menu.style.left = `${left}px`;
    const spaceBelow = window.innerHeight - rect.bottom - margin;
    const spaceAbove = rect.top - margin;
    const openUp = spaceBelow < 220 && spaceAbove > spaceBelow;
    const available = Math.max(120, Math.min(380, (openUp ? spaceAbove : spaceBelow) - 6));
    menu.style.maxHeight = `${available}px`;
    menu.style.top = openUp ? `${Math.max(margin, rect.top - menu.offsetHeight - 4)}px` : `${rect.bottom + 4}px`;
  }

  function closeMenu(restoreFocus = false) {
    if (openState?.wrapper !== wrapper) return;
    window.removeEventListener("scroll", viewportListener, true);
    window.removeEventListener("resize", viewportListener);
    viewportListener = null;
    menu.hidden = true;
    menu.remove();
    wrapper.classList.remove("is-open");
    trigger.setAttribute("aria-expanded", "false");
    query.removeAttribute("aria-activedescendant");
    openState = null;
    if (restoreFocus && trigger.isConnected) trigger.focus({ preventScroll: true });
  }

  function openMenu() {
    if (disabled || openState?.wrapper === wrapper) return;
    if (openState) closeOpenSearchSelectMenu(false);
    query.value = "";
    applyFilter();
    document.body.appendChild(menu);
    menu.hidden = false;
    wrapper.classList.add("is-open");
    trigger.setAttribute("aria-expanded", "true");
    openState = { wrapper, menu, trigger };
    viewportListener = (event) => {
      if (event.type === "scroll" && menu.contains(event.target)) return;
      closeOpenSearchSelectMenu(false);
    };
    window.addEventListener("scroll", viewportListener, true);
    window.addEventListener("resize", viewportListener);
    positionMenu();
    query.focus({ preventScroll: true });
  }

  function choose(button) {
    if (!button || disabled) return;
    const value = button.dataset.value ?? "";
    if (multiple) {
      if (selected.has(value)) selected.delete(value);
      else if (value !== "") selected.add(value);
      refreshSelectionUi();
      applyFilter();
      emitChange();
      query.focus({ preventScroll: true });
      return;
    }
    setSelected(value === "" ? [] : [value]);
    emitChange();
    closeMenu(true);
  }

  function focusAdjacent(direction) {
    const scope = trigger.closest(".modal-card, .drawer-panel, form, .app-shell") || document;
    const selector = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
    const focusable = [...scope.querySelectorAll(selector)].filter(
      (element) => element.offsetParent !== null && !element.closest("[hidden]") && !element.closest("[data-search-select-menu]"),
    );
    const index = focusable.indexOf(trigger);
    if (index < 0) return false;
    let next = focusable[index + direction];
    if (!next) {
      if (scope.classList?.contains("modal-card") || scope.classList?.contains("drawer-panel")) {
        next = direction > 0 ? focusable[0] : focusable[focusable.length - 1];
      }
    }
    if (!next) return false;
    next.focus({ preventScroll: true });
    return true;
  }

  trigger.addEventListener("click", () => {
    if (openState?.wrapper === wrapper) closeMenu(false);
    else openMenu();
  });
  trigger.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      openMenu();
    }
  });
  query.addEventListener("input", applyFilter);
  query.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (!visibleOptions.length) return;
      const step = event.key === "ArrowDown" ? 1 : -1;
      let next = activeIndex < 0 ? (step > 0 ? 0 : visibleOptions.length - 1) : (activeIndex + step + visibleOptions.length) % visibleOptions.length;
      paintActive(next);
      visibleOptions[next].scrollIntoView({ block: "nearest" });
      return;
    }
    if (event.key === "Enter") {
      event.preventDefault();
      if (activeIndex >= 0 && visibleOptions[activeIndex]) choose(visibleOptions[activeIndex]);
      return;
    }
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      closeMenu(true);
      return;
    }
    if (event.key === "Tab") {
      event.preventDefault();
      const direction = event.shiftKey ? -1 : 1;
      closeMenu(false);
      trigger.focus({ preventScroll: true });
      if (!event.shiftKey) focusAdjacent(1);
      else focusAdjacent(-1);
    }
  });
  menu.addEventListener("mousedown", (event) => {
    // Keep the search input focused while clicking an option; this also keeps
    // the keyboard active-descendant in sync.
    event.preventDefault();
  });
  optionsHost.addEventListener("click", (event) => {
    const button = event.target.closest("[data-search-select-option]");
    if (button) choose(button);
  });
  clearButton?.addEventListener("click", () => {
    setSelected([]);
    applyFilter();
    emitChange();
    query.focus({ preventScroll: true });
  });

  const api = {
    close: (restoreFocus = false) => closeMenu(restoreFocus),
    setValue: (value) => setSelected(initialValues(value, multiple)),
    getValue: () => (multiple ? [...selected] : [...selected][0] ?? ""),
    open: openMenu,
  };
  states.set(wrapper, api);
  refreshSelectionUi();
}

export function enhanceSearchableSelects(root) {
  if (!root || typeof root.querySelectorAll !== "function") return;
  root.querySelectorAll("[data-searchable-select]").forEach(setupSearchableSelect);
}

export function closeOpenSearchSelectMenu(restoreFocus = false) {
  if (!openState) return false;
  const state = states.get(openState.wrapper);
  state?.close(restoreFocus);
  return true;
}

export function resetSearchableSelects(root) {
  if (!root) return;
  if (openState && root.contains(openState.wrapper)) closeOpenSearchSelectMenu(false);
  root.querySelectorAll("[data-searchable-select]").forEach((wrapper) => {
    states.get(wrapper)?.setValue([]);
  });
}

export function setSearchableSelectValues(root, values) {
  if (!root) return;
  root.querySelectorAll("[data-searchable-select]").forEach((wrapper) => {
    const name = wrapper.dataset.name;
    if (!Object.hasOwn(values, name)) return;
    states.get(wrapper)?.setValue(values[name]);
  });
}

export function getSearchableSelectValue(target) {
  const wrapper = target?.matches?.("[data-searchable-select]") ? target : target?.querySelector?.("[data-searchable-select]");
  if (!wrapper) return "";
  const state = states.get(wrapper);
  if (state) return state.getValue();
  const values = [...wrapper.querySelectorAll("input[data-search-select-value]")].map((input) => input.value);
  return wrapper.dataset.multiple === "true" ? values : values[0] ?? "";
}
