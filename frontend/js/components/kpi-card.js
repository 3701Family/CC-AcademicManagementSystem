import { html } from "../core/dom.js";
import { icon } from "./icon.js";

export function kpiCard({
  label,
  value,
  unit = "",
  iconName = "chart",
  tone = "primary",
  foot = "",
  hint = "",
  loading = false,
}) {
  return html`
    <article class="kpi-card" data-tone="${tone}">
      <div class="kpi-top">
        <span class="kpi-label">${label}</span>
        <span class="kpi-icon">${icon(iconName, 18)}</span>
      </div>
      ${loading
        ? html`<span class="skeleton" style="width:96px;height:31px;margin-top:7px"></span>`
        : html`<div class="kpi-value">${value}${unit ? html`<small>${unit}</small>` : ""}</div>`}
      ${foot || hint ? html`<div class="kpi-foot">${foot || hint}</div>` : ""}
    </article>
  `;
}
