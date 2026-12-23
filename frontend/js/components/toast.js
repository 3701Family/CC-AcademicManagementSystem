import { html, raw, renderHtml } from "../core/dom.js";
import { mapError } from "../core/error-mapper.js";
import { icon } from "./icon.js";

const ICONS = { success: "check-circle", error: "error-circle", warning: "warning", info: "info" };
const TITLES = { success: "操作成功", error: "操作失败", warning: "请注意", info: "提示" };

function ensureRoot() {
  let root = document.getElementById("toast-root");
  if (!root) {
    root = document.createElement("div");
    root.id = "toast-root";
    root.className = "toast-root";
    root.setAttribute("aria-live", "polite");
    root.setAttribute("aria-atomic", "false");
    document.body.appendChild(root);
  }
  return root;
}

export function showToast({ type = "info", title = "", message = "", duration = 4500 } = {}) {
  const root = ensureRoot();
  type = ["success", "error", "warning", "info"].includes(type) ? type : "info";
  const element = document.createElement("div");
  element.className = `toast ${type}`;
  element.setAttribute("role", type === "error" ? "alert" : "status");
  element.innerHTML = renderHtml(html`
    <span class="toast-icon">${icon(ICONS[type], 16)}</span>
    <div class="toast-content">
      <div class="toast-title">${title || TITLES[type]}</div>
      ${message ? html`<div class="toast-message">${message}</div>` : ""}
    </div>
    <button class="toast-close" type="button" aria-label="关闭提示">${icon("x", 15)}</button>
  `);
  root.appendChild(element);
  let timer = null;
  const dismiss = () => {
    clearTimeout(timer);
    if (!element.isConnected || element.classList.contains("leaving")) return;
    element.classList.add("leaving");
    setTimeout(() => element.remove(), 190);
  };
  element.querySelector(".toast-close").addEventListener("click", dismiss);
  timer = setTimeout(dismiss, Math.max(1500, duration));
  return { dismiss, element };
}

export const toast = {
  show: showToast,
  success(title, message = "", options = {}) {
    return showToast({ type: "success", title, message, ...options });
  },
  info(title, message = "", options = {}) {
    return showToast({ type: "info", title, message, ...options });
  },
  warning(title, message = "", options = {}) {
    return showToast({ type: "warning", title, message, duration: 5500, ...options });
  },
  error(title, message = "", options = {}) {
    if (title instanceof Error) {
      const mapped = mapError(title);
      const detail = mapped.detail && typeof mapped.detail === "object" && Object.keys(mapped.detail).length
        ? ` 详情：${JSON.stringify(mapped.detail).slice(0, 260)}`
        : "";
      return showToast({ type: "error", title: mapped.title, message: `${mapped.message}${detail}`, duration: 6500 });
    }
    return showToast({ type: "error", title, message, duration: 6000, ...options });
  },
  operation(result, fallback = "操作已完成") {
    const audit = result?.audit_id ? `审计编号 #${result.audit_id}` : "";
    const message = [result?.message || fallback, audit].filter(Boolean).join(" · ");
    return showToast({ type: "success", title: fallback, message });
  },
};
