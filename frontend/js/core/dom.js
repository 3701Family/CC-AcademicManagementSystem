/**
 * Small DOM and template helpers. `html` escapes every interpolated value by
 * default; use `raw` only for markup created by this application.
 */

class SafeHtml {
  constructor(value) {
    this.value = value;
  }

  toString() {
    return this.value;
  }
}

function renderValue(value) {
  if (value === null || value === undefined || value === false || value === true) {
    return "";
  }
  if (value instanceof SafeHtml) {
    return value.value;
  }
  if (Array.isArray(value)) {
    return value.map(renderValue).join("");
  }
  return escapeHtml(String(value));
}

export function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function html(strings, ...values) {
  let output = strings[0];
  for (let index = 0; index < values.length; index += 1) {
    output += renderValue(values[index]) + strings[index + 1];
  }
  return new SafeHtml(output);
}

export function raw(value) {
  return new SafeHtml(String(value ?? ""));
}

export function renderHtml(value) {
  return value instanceof SafeHtml ? value.value : renderValue(value);
}

export function qs(selector, root = document) {
  return root.querySelector(selector);
}

export function qsa(selector, root = document) {
  return Array.from(root.querySelectorAll(selector));
}

export function el(markup) {
  const template = document.createElement("template");
  template.innerHTML = renderHtml(markup).trim();
  return template.content.firstElementChild;
}

export function on(root, eventName, selector, handler) {
  const listener = (event) => {
    const target = event.target instanceof Element ? event.target.closest(selector) : null;
    if (target && root.contains(target)) {
      handler(event, target);
    }
  };
  root.addEventListener(eventName, listener);
  return () => root.removeEventListener(eventName, listener);
}

export function debounce(fn, delay = 250) {
  let handle = null;
  return (...args) => {
    clearTimeout(handle);
    handle = setTimeout(() => fn(...args), delay);
  };
}

export function uid(prefix = "ui") {
  const random = globalThis.crypto?.randomUUID?.() ?? Math.random().toString(36).slice(2);
  return `${prefix}-${random}`;
}

export function nextFrame() {
  return new Promise((resolve) => requestAnimationFrame(() => resolve()));
}

export function scrollIntoViewIfNeeded(element) {
  element?.scrollIntoView?.({ block: "nearest", behavior: "smooth" });
}
