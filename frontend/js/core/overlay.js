import { renderHtml } from "./dom.js";
import { closeOpenSearchSelectMenu } from "../components/searchable-select.js";

const stack = [];
let keyboardBound = false;

function focusableElements(root) {
  return Array.from(
    root.querySelectorAll(
      'button:not([disabled]), [href], input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
    ),
  ).filter((element) => element.offsetParent !== null || element === document.activeElement);
}

function handleKeydown(event) {
  const top = stack[stack.length - 1];
  if (!top) return;
  if (event.key === "Escape") {
    if (closeOpenSearchSelectMenu(true)) {
      event.preventDefault();
      return;
    }
    if (!top.closeOnEscape) return;
    event.preventDefault();
    top.close("escape");
    return;
  }
  if (event.key !== "Tab") return;
  const focusable = focusableElements(top.element);
  if (!focusable.length) {
    event.preventDefault();
    top.element.focus?.();
    return;
  }
  const first = focusable[0];
  const last = focusable[focusable.length - 1];
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault();
    first.focus();
  }
}

/**
 * Mount a focus-contained overlay. Overlays stack naturally; Escape closes only
 * the top layer, so a confirm dialog above a form never dismisses the form.
 */
export function openOverlay({
  layerClass = "modal-layer",
  backdropClass = "modal-backdrop",
  content,
  closeOnBackdrop = true,
  closeOnEscape = true,
  onClose = null,
  initialFocus = null,
}) {
  const host = document.getElementById("overlay-root") || document.body;
  const previouslyFocused = document.activeElement;
  const layer = document.createElement("div");
  layer.className = layerClass;
  layer.innerHTML = `<div class="${backdropClass}" data-overlay-backdrop></div>${renderHtml(content)}`;
  host.appendChild(layer);

  let closed = false;
  const entry = {
    element: layer,
    closeOnEscape,
    close(reason = "dismiss") {
      if (closed) return;
      closed = true;
      closeOpenSearchSelectMenu(false);
      const index = stack.indexOf(entry);
      if (index >= 0) stack.splice(index, 1);
      layer.classList.add("is-closing");
      layer.remove();
      if (previouslyFocused instanceof HTMLElement && document.contains(previouslyFocused)) {
        previouslyFocused.focus?.({ preventScroll: true });
      }
      onClose?.(reason);
    },
  };
  stack.push(entry);

  if (!keyboardBound) {
    document.addEventListener("keydown", handleKeydown, true);
    keyboardBound = true;
  }

  layer.addEventListener("mousedown", (event) => {
    if (!closeOnBackdrop) return;
    if (event.target.matches("[data-overlay-backdrop]")) entry.close("backdrop");
  });
  layer.addEventListener("click", (event) => {
    const closeButton = event.target.closest?.("[data-overlay-close]");
    if (closeButton && layer.contains(closeButton)) entry.close("dismiss");
  });

  setTimeout(() => {
    const target =
      (typeof initialFocus === "string" ? layer.querySelector(initialFocus) : initialFocus) ||
      layer.querySelector("[autofocus]") ||
      layer.querySelector("input:not([type=hidden]):not([disabled]):not([data-search-select-query])") ||
      layer.querySelector(".modal-card, .drawer-panel, .task-center-panel");
    target?.focus?.({ preventScroll: true });
  }, 20);

  return { layer, element: layer, close: entry.close };
}

export function hasOpenOverlay() {
  return stack.length > 0;
}

export function closeAllOverlays(reason = "reset") {
  for (const entry of [...stack].reverse()) {
    entry.close(reason);
  }
}
