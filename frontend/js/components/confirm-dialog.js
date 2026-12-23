import { html, renderHtml } from "../core/dom.js";
import { openOverlay } from "../core/overlay.js";
import { icon } from "./icon.js";

/**
 * Danger confirmation. Resolves `{ reason }` on confirmation or `null` on
 * cancel. Callers decide whether a reason is required and display the result.
 */
export function confirmAction({
  title = "确认操作",
  message = "",
  details = "",
  confirmText = "确认",
  cancelText = "取消",
  danger = false,
  requireReason = false,
  reasonLabel = "操作原因",
  reasonPlaceholder = "请说明本次操作的原因",
  reasonRequired = false,
  iconName = danger ? "warning" : "info",
  width = "modal-sm",
  allowInMaintenance = false,
} = {}) {
  return new Promise((resolve) => {
    let settled = false;
    const detailHtml = details
      ? typeof details === "string"
        ? html`<div class="callout ${danger ? "warning" : ""}" style="margin-top:12px">${icon("info", 15)}<div>${details}</div></div>`
        : details
      : "";
    const overlay = openOverlay({
      closeOnBackdrop: false,
      onClose: () => {
        if (!settled) {
          settled = true;
          resolve(null);
        }
      },
      content: html`
        <div class="modal-card ${width}" role="alertdialog" aria-modal="true" aria-labelledby="confirm-title" tabindex="-1">
          <div class="modal-head">
            <div class="confirm-content">
              <span class="confirm-icon ${danger ? "danger" : ""}">${icon(iconName, 20)}</span>
              <div>
                <h4 id="confirm-title">${title}</h4>
                ${message ? html`<p>${message}</p>` : ""}
              </div>
            </div>
            <button class="modal-close" type="button" data-overlay-close aria-label="关闭">${icon("x", 17)}</button>
          </div>
          <div class="modal-body">
            ${detailHtml}
            ${requireReason || reasonRequired
              ? html`
                  <div class="field" style="${details ? "margin-top:14px" : ""}">
                    <label for="confirm-reason">${reasonLabel}${reasonRequired ? html`<span class="required">*</span>` : ""}</label>
                    <textarea class="textarea" id="confirm-reason" data-confirm-reason placeholder="${reasonPlaceholder}" rows="3"></textarea>
                    <div class="field-error hidden" data-reason-error>请填写操作原因</div>
                  </div>
                `
              : ""}
          </div>
          <div class="modal-foot">
            <button class="btn btn-secondary" type="button" data-overlay-close>${cancelText}</button>
            <button class="btn ${danger ? "btn-danger" : "btn-primary"}" type="button" data-confirm ${allowInMaintenance ? "" : "data-write"}>${confirmText}</button>
          </div>
        </div>
      `,
      initialFocus: ".modal-card [data-overlay-close]",
    });
    const modal = overlay.layer.querySelector(".modal-card");
    if (requireReason || reasonRequired) modal.classList.add("modal-wide");
    overlay.layer.querySelector("[data-confirm]").addEventListener("click", () => {
      const reasonInput = overlay.layer.querySelector("[data-confirm-reason]");
      const reason = reasonInput?.value.trim() ?? "";
      if ((requireReason || reasonRequired) && !reason) {
        overlay.layer.querySelector("[data-reason-error]")?.classList.remove("hidden");
        reasonInput?.focus();
        return;
      }
      settled = true;
      overlay.close("confirm");
      resolve({ reason });
    });
  });
}
