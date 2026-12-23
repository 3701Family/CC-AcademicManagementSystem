import { html } from "../core/dom.js";
import { icon } from "./icon.js";

export function emptyState({ title = "暂无数据", description = "", iconName = "inbox", action = "", compact = false } = {}) {
  return html`
    <div class="empty-state ${compact ? "compact" : ""}">
      <div class="state-icon">${icon(iconName, 24)}</div>
      <div class="state-title">${title}</div>
      ${description ? html`<div class="state-desc">${description}</div>` : ""}
      ${action ? html`<div class="state-actions">${action}</div>` : ""}
    </div>
  `;
}
