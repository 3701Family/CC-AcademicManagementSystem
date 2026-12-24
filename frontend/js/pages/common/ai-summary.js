import { html } from "../../core/dom.js";
import { formatDateTime } from "../../core/formatter.js";
import { openFormDialog } from "../../components/form-panel.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { icon } from "../../components/icon.js";

/**
 * Ask for an optional focus and generate an AI summary through the caller's
 * role facade. Returns the AiSummaryDTO, or null when the user cancels.
 */
export async function openAiSummaryDialog({ app, audience, payload = {}, title, subtitle = "" }) {
  const result = await openFormDialog({
    title,
    subtitle,
    size: "wide",
    fields: [
      {
        name: "focus",
        label: "补充关注点（选填）",
        type: "textarea",
        rows: 3,
        placeholder: "例如：重点分析不及格风险，并给出下一阶段的学习建议",
        help: "最长 500 个字符。留空时，AI 会根据当前学期的数据自行确定重点。",
        validate: (value) => (String(value).length > 500 ? "补充关注点不能超过 500 个字符" : ""),
      },
    ],
    intro: html`
      <div class="callout">
        ${icon("info", 16)}
        <div>
          AI 将读取当前账号有权查看的学业数据并生成总结，可能需要数秒。生成内容仅供参考，请以正式成绩和教务通知为准。
        </div>
      </div>
    `,
    submitText: "生成总结",
    submitIcon: "activity",
    onSubmit: async (values) => {
      const focus = String(values.focus ?? "").trim();
      return app.api.call(audience, "ai_summary", { ...payload, ...(focus ? { focus } : {}) });
    },
  });
  if (!result) return null;
  showAiSummaryResult(result);
  return result;
}

/** Render an AiSummaryDTO in a read-only drawer. Summary text is escaped. */
export function showAiSummaryResult(result) {
  openDrawer({
    title: result?.title || "AI 总结",
    subtitle: `AI 生成 · ${formatDateTime(result?.generated_at)}`,
    wide: true,
    body: html`
      <div class="stack">
        <div class="callout">
          ${icon("info", 16)}
          <div>本内容由 AI 根据当前账号权限范围内的数据生成，仅供参考，请以正式成绩和教务通知为准。</div>
        </div>
        <div class="ai-summary-text">${result?.summary || "（没有生成文本）"}</div>
        <dl class="description-list">
          <div class="description-item"><dt>总结类型</dt><dd>${result?.report_type || "—"}</dd></div>
          <div class="description-item"><dt>模型</dt><dd>${result?.model || "—"}</dd></div>
          <div class="description-item"><dt>生成时间</dt><dd>${formatDateTime(result?.generated_at)}</dd></div>
          <div class="description-item"><dt>审计编号</dt><dd class="mono">${result?.audit_id ? `#${result.audit_id}` : "—"}</dd></div>
        </dl>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}
