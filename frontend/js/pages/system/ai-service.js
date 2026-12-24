import { html, renderHtml } from "../../core/dom.js";
import { formatDateTime } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { openFormDialog } from "../../components/form-panel.js";
import { tableSkeleton } from "../../components/skeleton.js";
import { toast } from "../../components/toast.js";

function sourceLabel(source) {
  return source === "database" ? "应用内配置" : "启动环境变量 / 默认值";
}

export async function render(ctx) {
  const { app } = ctx;
  let config = null;
  let loading = false;
  let testing = false;
  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">System operations</span>
        <h1 class="page-title">AI 服务配置</h1>
        <p class="page-desc">配置学生、教师、辅导员“AI 总结”使用的模型服务。支持任何 OpenAI Chat Completions 兼容接口；保存后立即生效，不需要重启应用。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-ai-refresh>${icon("refresh", 15)}刷新</button>
        <button class="btn btn-secondary" type="button" data-ai-test data-write disabled>${icon("activity", 15)}测试连接</button>
        <button class="btn btn-primary" type="button" data-ai-edit data-write disabled>${icon("edit", 15)}编辑配置</button>
      </div>
    </div>
    <div class="callout">
      ${icon("info", 16)}
      <div>在“编辑配置”中填写服务地址、API Key、模型并勾选启用即可。API Key 保存后不会回显；留空表示沿用原密钥。AI 总结只会读取当前角色权限内的数据，生成结果仅供参考。</div>
    </div>
    <section class="card">
      <div class="card-header"><div><div class="card-title">当前 AI 服务</div><div class="card-subtitle" data-ai-source>正在读取配置...</div></div></div>
      <div class="card-body" data-ai-body></div>
    </section>
    <section class="card" data-ai-test-card hidden>
      <div class="card-header"><div><div class="card-title">连接测试结果</div><div class="card-subtitle">测试请求只发送“请回复连接正常”，不会携带学生或教师数据</div></div></div>
      <div class="card-body" data-ai-test-result></div>
    </section>
  `);
  const body = root.querySelector("[data-ai-body]");
  const sourceHost = root.querySelector("[data-ai-source]");
  const refreshButton = root.querySelector("[data-ai-refresh]");
  const testButton = root.querySelector("[data-ai-test]");
  const editButton = root.querySelector("[data-ai-edit]");
  const testCard = root.querySelector("[data-ai-test-card]");
  const testResultHost = root.querySelector("[data-ai-test-result]");

  function renderConfig() {
    if (!config) return;
    sourceHost.textContent = `配置来源：${sourceLabel(config.source)}${config.updated_at ? ` · 最后更新 ${formatDateTime(config.updated_at)}` : ""}`;
    const status = config.enabled
      ? html`<span class="badge success no-dot">已启用</span>`
      : html`<span class="badge neutral no-dot">未启用</span>`;
    const keyState = config.api_key_configured
      ? html`<span class="badge success no-dot">已配置</span><span class="cell-sub">出于安全考虑不显示密钥内容</span>`
      : html`<span class="badge neutral no-dot">未配置</span><span class="cell-sub">如果目标服务无需鉴权，可以留空</span>`;
    body.innerHTML = renderHtml(html`
      <dl class="description-list">
        <div class="description-item"><dt>服务状态</dt><dd>${status}</dd></div>
        <div class="description-item"><dt>服务地址</dt><dd class="mono">${config.base_url}</dd></div>
        <div class="description-item"><dt>模型</dt><dd class="mono">${config.model}</dd></div>
        <div class="description-item"><dt>API Key</dt><dd>${keyState}</dd></div>
        <div class="description-item"><dt>超时</dt><dd>${config.timeout_seconds} 秒</dd></div>
        <div class="description-item"><dt>最大输出 Token</dt><dd>${config.max_output_tokens}${config.max_output_tokens > 0 ? "" : "（不发送该参数）"}</dd></div>
        <div class="description-item"><dt>温度</dt><dd>${config.temperature}</dd></div>
        <div class="description-item"><dt>配置来源</dt><dd>${sourceLabel(config.source)}</dd></div>
      </dl>
    `);
    testButton.disabled = !config.enabled;
    editButton.disabled = false;
  }

  async function load(force = false) {
    if (loading) return;
    loading = true;
    try {
      config = await app.api.call("system", "get_ai_config", {});
      renderConfig();
      if (config.source !== "database") {
        sourceHost.textContent += " · 保存后将使用应用内配置并立即生效";
      }
    } catch (error) {
      body.innerHTML = renderHtml(html`<div class="callout warning">${icon("warning", 16)}<div>AI 服务配置加载失败：${error?.message || "请稍后重试"}</div></div>`);
      sourceHost.textContent = "读取失败";
    } finally {
      loading = false;
    }
  }

  async function editConfig() {
    if (!config) return;
    const result = await openFormDialog({
      title: "编辑 AI 服务配置",
      subtitle: "保存后立即生效，无需重启应用",
      size: "wide",
      fields: [
        { name: "enabled", label: "启用 AI 总结功能", type: "checkbox", default: config.enabled, help: "关闭后学生、教师、辅导员的 AI 总结调用会显示未启用提示。" },
        { name: "base_url", label: "服务地址 Base URL", type: "text", required: true, default: config.base_url, placeholder: "https://api.openai.com/v1", span: "all", help: "OpenAI Chat Completions 兼容地址。系统实际请求 {Base URL}/chat/completions；如果地址已包含 /chat/completions 则不会重复拼接。" },
        { name: "model", label: "模型名称", type: "text", required: true, default: config.model, placeholder: "例如 gpt-4o-mini、deepseek-chat", help: "按模型服务商提供的实际模型 ID 填写。" },
        { name: "api_key", label: "API Key", type: "password", required: false, default: "", placeholder: config.api_key_configured ? "已配置；留空保持不变" : "填写服务商提供的 API Key（若无需鉴权可留空）", autocomplete: "new-password", span: "all", help: "保存后不会回显。留空表示沿用已保存密钥；首次配置且未填时沿用启动环境变量或其他已有配置。" },
        { name: "clear_api_key", label: "清除已保存的 API Key", type: "checkbox", default: false, help: "勾选后保存会清除当前密钥；不能同时填写新 API Key。" },
        { name: "timeout_seconds", label: "请求超时（秒）", type: "number", required: true, min: 1, step: 1, default: config.timeout_seconds, help: "等待模型返回的最长时间，必须大于 0。" },
        { name: "max_output_tokens", label: "最大输出 Token", type: "number", required: true, min: 0, step: 1, default: config.max_output_tokens, help: "限制总结长度；0 表示不发送 max_tokens 参数。" },
        { name: "temperature", label: "温度", type: "number", required: true, min: 0, max: 2, step: 0.1, default: config.temperature, help: "0–2，越高回答越发散；总结建议保持较低值。" },
      ],
      submitText: "保存并立即生效",
      onSubmit: async (values) => {
        const apiKey = String(values.api_key ?? "").trim();
        return app.api.call("system", "set_ai_config", {
          enabled: Boolean(values.enabled),
          base_url: String(values.base_url ?? "").trim(),
          model: String(values.model ?? "").trim(),
          api_key: apiKey || null,
          clear_api_key: Boolean(values.clear_api_key),
          timeout_seconds: Number(values.timeout_seconds),
          max_output_tokens: Number(values.max_output_tokens),
          temperature: Number(values.temperature),
        });
      },
    });
    if (result) {
      toast.operation(result, "AI 服务配置已保存并立即生效");
      testCard.hidden = true;
      await load(true);
    }
  }

  async function testConnection() {
    if (!config || testing) return;
    testing = true;
    testButton.disabled = true;
    testButton.classList.add("is-loading");
    try {
      const result = await app.api.call("system", "test_ai_config", {});
      testCard.hidden = false;
      testResultHost.innerHTML = renderHtml(html`
        <div class="callout">
          ${icon("check-circle", 16)}
          <div><strong>连接成功</strong> · 模型：<span class="mono">${result.model || config.model}</span> · 审计编号 #${result.audit_id || "—"}<br />模型回复：${result.message}</div>
        </div>
      `);
      toast.success("AI 服务连接正常", result.message || "模型已返回响应");
    } catch (error) {
      testCard.hidden = false;
      testResultHost.innerHTML = renderHtml(html`
        <div class="callout warning">${icon("warning", 16)}<div><strong>连接失败</strong>：${error?.message || "无法连接 AI 服务"}<br />请检查服务地址、API Key、模型名称及网络后重试。</div></div>
      `);
      toast.error(error);
    } finally {
      testing = false;
      if (testButton.isConnected) {
        testButton.disabled = !config?.enabled;
        testButton.classList.remove("is-loading");
      }
    }
  }

  refreshButton.addEventListener("click", async () => {
    refreshButton.disabled = true;
    await load(true);
    if (refreshButton.isConnected) refreshButton.disabled = false;
  });
  editButton.addEventListener("click", editConfig);
  testButton.addEventListener("click", testConnection);

  body.innerHTML = renderHtml(html`<div class="loading-panel">${tableSkeleton(4, 4)}</div>`);
  await load(true);
  return root;
}
