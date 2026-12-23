import { html, renderHtml } from "../../core/dom.js";
import { formatDateTime } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { renderDataTable } from "../../components/data-table.js";
import { openFormDialog } from "../../components/form-panel.js";
import { tableSkeleton } from "../../components/skeleton.js";
import { toast } from "../../components/toast.js";

const VALUE_TYPES = [
  { value: "string", label: "字符串（string）" },
  { value: "int", label: "整数（int）" },
  { value: "decimal", label: "十进制数（decimal）" },
  { value: "bool", label: "布尔值（bool）" },
];

function configTypeBadge(type) {
  return html`<span class="badge neutral no-dot mono">${type}</span>`;
}

export async function render(ctx) {
  const { app } = ctx;
  let configs = [];
  let loading = false;
  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">System operations</span>
        <h1 class="page-title">配置字典</h1>
        <p class="page-desc">维护系统级键值配置。配置值按类型校验并记录更新账号与时间；修改一些关键配置可能影响后续业务规则，请确认含义后再保存。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-configs-refresh>${icon("refresh", 15)}刷新配置</button>
        <button class="btn btn-primary" type="button" data-create-config>${icon("plus", 15)}新增配置</button>
      </div>
    </div>
    <div class="callout">
      ${icon("info", 16)}
      <div>当前默认包含自助注册开关、分页上限与留存天数等配置。修改配置请使用对应的 <span class="mono">value_type</span>，例如布尔值使用 true / false。</div>
    </div>
    <section class="card">
      <div class="card-header"><div><div class="card-title">系统配置</div><div class="card-subtitle" data-config-count>正在读取...</div></div></div>
      <div class="card-body" data-configs-table></div>
    </section>
  `);
  const host = root.querySelector("[data-configs-table]");
  const countHost = root.querySelector("[data-config-count]");

  async function saveConfig(config, actionLabel, reload) {
    const isEdit = Boolean(config);
    const fields = [
      ...(isEdit ? [] : [{ name: "config_key", label: "配置键", type: "text", required: true, placeholder: "例如 academic.allow_self_registration", span: "all" }]),
      {
        name: "config_value",
        label: "配置值",
        type: "text",
        required: true,
        default: config?.config_value ?? "",
        placeholder: "请输入配置值，例如 true 或 200",
        span: "all",
      },
      {
        name: "value_type",
        label: "值类型",
        type: "select",
        required: true,
        placeholder: false,
        default: config?.value_type ?? "string",
        options: VALUE_TYPES,
      },
      {
        name: "description",
        label: "说明",
        type: "textarea",
        required: false,
        rows: 3,
        default: config?.description ?? "",
        placeholder: "选填，说明该配置的用途与取值范围",
      },
    ];
    const result = await openFormDialog({
      title: isEdit ? `编辑配置 · ${config.config_key}` : "新增或覆盖配置",
      subtitle: isEdit ? "配置键不可修改；保存后会按值类型由后端再次校验。" : "配置键相同则覆盖现有配置值，请确认键名准确。",
      fields,
      submitText: "保存配置",
      onSubmit: async (values) =>
        app.api.call("system", "set_config", {
          config_key: isEdit ? config.config_key : values.config_key,
          config_value: values.config_value,
          value_type: values.value_type,
          description: values.description || null,
        }),
    });
    if (result) {
      toast.operation(result, actionLabel);
      await reload(true);
    }
  }

  async function load(force = false) {
    if (loading) return;
    loading = true;
    let reloadRequested = false;
    try {
      const result = await app.api.call("system", "list_configs", {});
      configs = Array.isArray(result) ? result : result?.items ?? [];
      countHost.textContent = `共 ${configs.length} 项配置 · 来源 system.list_configs`;
      const tableHost = document.createElement("div");
      tableHost.appendChild(
        renderDataTable({
          columns: [
            { label: "配置键", render: (row) => html`<span class="cell-main mono" style="font-size:12px">${row.config_key}</span>` },
            { label: "配置值", render: (row) => html`<span class="config-value">${row.config_value ?? "—"}</span>` },
            { label: "类型", render: (row) => configTypeBadge(row.value_type) },
            { label: "说明", render: (row) => html`<span class="text-small text-2">${row.description || "—"}</span>` },
            { label: "最后更新", render: (row) => html`<span>${formatDateTime(row.updated_at)}</span><span class="cell-sub">${row.updated_by ? `账号 #${row.updated_by}` : "系统初始值"}</span>` },
            {
              label: "操作",
              className: "actions-cell",
              render: (row) => html`<button class="btn btn-soft btn-sm" type="button" data-edit-config="${row.config_key}" data-write>${icon("edit", 14)}编辑</button>`,
            },
          ],
          rows: configs,
          rowKey: (row) => row.config_key,
          emptyTitle: "暂无系统配置",
          emptyDescription: "初始化系统后应包含默认配置，也可以点击“新增配置”创建。",
        }),
      );
      host.replaceChildren(tableHost);
      tableHost.addEventListener("click", (event) => {
        const button = event.target.closest("[data-edit-config]");
        if (!button) return;
        const config = configs.find((item) => item.config_key === button.dataset.editConfig);
        if (config) saveConfig(config, "配置已更新", load);
      });
    } catch (error) {
      host.innerHTML = renderHtml(html`<div class="callout warning">${icon("warning", 16)}<div>配置加载失败：${error?.message || "请稍后重试"}</div></div>`);
    } finally {
      loading = false;
      if (reloadRequested) load(force);
    }
  }

  root.querySelector("[data-configs-refresh]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    await load(true);
    if (button.isConnected) {
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  });
  root.querySelector("[data-create-config]").addEventListener("click", () => saveConfig(null, "配置已保存", load));
  const loadingCard = document.createElement("div");
  loadingCard.className = "loading-table";
  loadingCard.appendChild(tableSkeleton(6, 5));
  host.replaceChildren(loadingCard);
  await load(true);
  return root;
}
