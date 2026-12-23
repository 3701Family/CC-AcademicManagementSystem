import { html, renderHtml } from "../core/dom.js";
import { detailEntries, mapError } from "../core/error-mapper.js";
import { icon } from "./icon.js";

export function renderErrorPanel(error, { onRetry = null, retryLabel = "重试", compact = false, actions = [] } = {}) {
  const mapped = mapError(error);
  const entries = detailEntries(mapped.detail);
  const detailText = entries.length ? JSON.stringify(mapped.detail, null, 2) : "";
  const panel = document.createElement("div");
  panel.className = compact ? "error-state compact" : "error-state";
  panel.innerHTML = renderHtml(html`
    <div class="state-icon">${icon("error-circle", 24)}</div>
    <div class="state-title">${mapped.title}</div>
    <div class="state-desc">${mapped.message}${mapped.hint ? html`<br />${mapped.hint}` : ""}</div>
    <div class="state-actions">
      ${onRetry ? html`<button class="btn btn-primary btn-sm" type="button" data-retry>${icon("refresh", 14)}${retryLabel}</button>` : ""}
      ${actions}
    </div>
    ${detailText || mapped.code
      ? html`
          <details class="error-detail">
            <summary>查看错误详情（${mapped.code || "ERROR"}）</summary>
            <pre class="detail-code">${detailText || mapped.code}</pre>
          </details>
        `
      : ""}
  `);
  panel.querySelector("[data-retry]")?.addEventListener("click", () => onRetry?.());
  return panel;
}
