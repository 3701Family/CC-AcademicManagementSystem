import { html, renderHtml } from "../../core/dom.js";
import { formatDateTime, formatScore } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { renderDataTable } from "../../components/data-table.js";
import { openFormDialog } from "../../components/form-panel.js";
import { tableSkeleton } from "../../components/skeleton.js";
import { toast } from "../../components/toast.js";

const RULE_LABELS = {
  pass_score: "及格分数线",
  good_score: "良好分数线",
  excellent_score: "优秀分数线",
  warning_average_score: "学业预警平均分阈值",
  warning_failed_courses: "学业预警不及格门数阈值",
  scholarship_min_average: "奖学金候选最低平均分",
};

export async function render(ctx) {
  const { app } = ctx;
  let thresholds = [];
  let loading = false;
  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">System operations</span>
        <h1 class="page-title">规则阈值</h1>
        <p class="page-desc">维护成绩等级、学业预警与奖学金候选的数值阈值。修改后后端会清理阈值缓存并用于后续统计与名单计算，已有报表数据会在重新查询时按新口径计算。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-thresholds-refresh>${icon("refresh", 15)}刷新阈值</button>
      </div>
    </div>
    <div class="callout">
      ${icon("info", 16)}
      <div>阈值由后端规则统一解释：及格线、优秀线等用于成绩统计；预警平均分与不及格门数用于学业预警；奖学金最低平均分用于候选提醒。所有数值必须是非负有限数。</div>
    </div>
    <section class="card">
      <div class="card-header"><div><div class="card-title">规则阈值列表</div><div class="card-subtitle" data-threshold-count>正在读取...</div></div></div>
      <div class="card-body" data-thresholds-table></div>
    </section>
  `);
  const host = root.querySelector("[data-thresholds-table]");
  const countHost = root.querySelector("[data-threshold-count]");

  async function editThreshold(threshold, reload) {
    const result = await openFormDialog({
      title: `编辑阈值 · ${RULE_LABELS[threshold.rule_key] || threshold.rule_key}`,
      subtitle: `规则键 ${threshold.rule_key} · 当前值 ${formatScore(threshold.numeric_value, 2)}`,
      fields: [
        {
          name: "numeric_value",
          label: "阈值",
          type: "decimal",
          required: true,
          min: 0,
          step: "0.01",
          default: threshold.numeric_value,
          span: "all",
          help: "请输入非负的十进制数值，例如 60 或 85.0。",
        },
        { name: "description", label: "说明", type: "textarea", required: false, rows: 3, default: threshold.description ?? "", placeholder: "选填，说明该阈值的业务含义" },
      ],
      submitText: "保存阈值",
      onSubmit: async (values) =>
        app.api.call("system", "set_threshold", {
          rule_key: threshold.rule_key,
          numeric_value: Number(values.numeric_value),
          description: values.description || null,
        }),
    });
    if (result) {
      toast.operation(result, "规则阈值已更新");
      await reload(true);
    }
  }

  async function load(force = false) {
    if (loading) return;
    loading = true;
    try {
      const result = await app.api.call("system", "list_thresholds", {});
      thresholds = Array.isArray(result) ? result : result?.items ?? [];
      countHost.textContent = `共 ${thresholds.length} 项阈值 · 来源 system.list_thresholds`;
      const tableHost = document.createElement("div");
      tableHost.appendChild(
        renderDataTable({
          columns: [
            { label: "规则键", render: (row) => html`<span class="cell-main">${RULE_LABELS[row.rule_key] || row.rule_key}</span><span class="cell-sub mono">${row.rule_key}</span>` },
            { label: "阈值", className: "numeric", render: (row) => html`<strong style="font-size:16px">${formatScore(row.numeric_value, 2)}</strong>` },
            { label: "说明", render: (row) => html`<span class="text-small text-2">${row.description || "—"}</span>` },
            { label: "最后更新", render: (row) => html`<span>${formatDateTime(row.updated_at)}</span><span class="cell-sub">${row.updated_by ? `账号 #${row.updated_by}` : "系统初始值"}</span>` },
            {
              label: "操作",
              className: "actions-cell",
              render: (row) => html`<button class="btn btn-soft btn-sm" type="button" data-edit-threshold="${row.rule_key}" data-write>${icon("edit", 14)}编辑</button>`,
            },
          ],
          rows: thresholds,
          rowKey: (row) => row.rule_key,
          emptyTitle: "暂无规则阈值",
          emptyDescription: "后端规则配置应包含默认阈值，若为空请检查数据库初始化状态。",
        }),
      );
      host.replaceChildren(tableHost);
      tableHost.addEventListener("click", (event) => {
        const button = event.target.closest("[data-edit-threshold]");
        if (!button) return;
        const threshold = thresholds.find((item) => item.rule_key === button.dataset.editThreshold);
        if (threshold) editThreshold(threshold, load);
      });
    } catch (error) {
      host.innerHTML = renderHtml(html`<div class="callout warning">${icon("warning", 16)}<div>阈值加载失败：${error?.message || "请稍后重试"}</div></div>`);
    } finally {
      loading = false;
    }
  }

  root.querySelector("[data-thresholds-refresh]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    await load(true);
    if (button.isConnected) {
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  });
  const loadingCard = document.createElement("div");
  loadingCard.className = "loading-table";
  loadingCard.appendChild(tableSkeleton(5, 6));
  host.replaceChildren(loadingCard);
  await load(true);
  return root;
}
