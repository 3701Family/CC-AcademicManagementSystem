import { html } from "../core/dom.js";
import { statusLabel, statusTone } from "../core/formatter.js";

export function badge(text, tone = "neutral", { noDot = false } = {}) {
  return html`<span class="badge ${tone} ${noDot ? "no-dot" : ""}">${text}</span>`;
}

export function statusBadge(status, label = null) {
  if (status === null || status === undefined || status === "") return badge("—", "neutral");
  return badge(label ?? statusLabel(status), statusTone(status));
}

export function roleBadge(role, label) {
  return html`<span class="role-pill">${label || role}</span>`;
}
