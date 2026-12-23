import { html, renderHtml } from "../core/dom.js";
import { openOverlay } from "../core/overlay.js";
import { icon } from "./icon.js";

function injectBody(container, body) {
  if (body === null || body === undefined) return;
  if (body instanceof Node) {
    container.replaceChildren(body);
  } else {
    container.innerHTML = renderHtml(body);
  }
}

/**
 * Lightweight details live in a drawer and intentionally do not touch the page
 * stack. For complex editing, callers push an independent route instead.
 */
export function openDrawer({
  title = "详情",
  subtitle = "",
  body = "",
  footer = null,
  wide = false,
  id = "detail-drawer",
  onClose = null,
} = {}) {
  const content = html`
    <aside class="drawer-panel ${wide ? "drawer-wide" : ""}" role="dialog" aria-modal="true" aria-labelledby="${id}-title" tabindex="-1">
      <header class="drawer-head">
        <div>
          <div class="drawer-title" id="${id}-title">${title}</div>
          ${subtitle ? html`<div class="drawer-subtitle">${subtitle}</div>` : ""}
        </div>
        <button class="drawer-close" type="button" data-overlay-close aria-label="关闭抽屉">${icon("x", 18)}</button>
      </header>
      <div class="drawer-body" data-drawer-body></div>
      ${footer ? html`<footer class="drawer-foot" data-drawer-foot></footer>` : ""}
    </aside>
  `;
  const overlay = openOverlay({ layerClass: "drawer-layer", backdropClass: "drawer-backdrop", content, onClose });
  const bodyElement = overlay.layer.querySelector("[data-drawer-body]");
  const footerElement = overlay.layer.querySelector("[data-drawer-foot]");
  injectBody(bodyElement, body);
  if (footerElement) injectBody(footerElement, footer);
  return {
    close: () => overlay.close("close"),
    body: bodyElement,
    footer: footerElement,
    layer: overlay.layer,
  };
}
