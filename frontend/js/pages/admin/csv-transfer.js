import { html, renderHtml } from "../../core/dom.js";
import { formatBytes, formatNumber } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { toast } from "../../components/toast.js";
import { confirmAction } from "../../components/confirm-dialog.js";
import { renderErrorPanel } from "../../components/error-state.js";
import { tableSkeleton } from "../../components/skeleton.js";
import { saveTextFile } from "../../core/desktop.js";

const MODE_LABELS = {
  skip_existing: "已存在时跳过",
  fail_existing: "已存在时记为错误",
};

function emptyDraft() {
  return {
    inputMode: "file",
    mode: "skip_existing",
    fileName: null,
    fileSize: 0,
    fileContent: null,
    pasteText: "",
    result: null,
  };
}

function modeLabel(mode) {
  return MODE_LABELS[mode] || mode;
}

function renderImportResult(result, datasets) {
  const dataset = datasets.find((item) => item.name === result.dataset);
  const errors = result.errors || [];
  const hasErrors = Number(result.error_rows) > 0;
  return html`
    <section class="card" data-csv-result>
      <div class="card-header">
        <div>
          <div class="card-title">${hasErrors ? "导入完成，部分行未导入" : "导入完成"}</div>
          <div class="card-subtitle">${dataset?.title || result.dataset} · ${modeLabel(result.mode)} · 逐行处理，成功行不回滚</div>
        </div>
        <span class="badge ${hasErrors ? "warning" : "success"} no-dot">${hasErrors ? "部分成功" : "全部成功"}</span>
      </div>
      <div class="card-body stack" style="gap:12px">
        <div class="stat-strip">
          <div><span>数据总行数</span><strong>${formatNumber(result.total_rows)}</strong></div>
          <div><span>新建行</span><strong style="color:var(--success)">${formatNumber(result.created_rows)}</strong></div>
          <div><span>跳过行</span><strong>${formatNumber(result.skipped_rows)}</strong></div>
          <div><span>错误行</span><strong style="color:${hasErrors ? "var(--danger)" : "inherit"}">${formatNumber(result.error_rows)}</strong></div>
        </div>
        ${result.errors_truncated
          ? html`<div class="callout warning">${icon("warning", 16)}<div>错误行过多，后端只返回了前 ${formatNumber(errors.length)} 条逐行错误；其余错误行已计入“错误行”数量。</div></div>`
          : ""}
        ${hasErrors
          ? html`
              <div>
                <div class="section-title"><h3>逐行错误</h3><span>${formatNumber(errors.length)} 条明细</span></div>
                ${errors.length
                  ? html`
                      <div class="table-wrap csv-error-wrap">
                        <table class="data-table">
                          <thead><tr><th scope="col" style="width:90px">CSV 行号</th><th scope="col" style="width:160px">字段</th><th scope="col">错误信息</th></tr></thead>
                          <tbody>
                            ${errors.map(
                              (error) => html`
                                <tr>
                                  <td>${error.row ?? "—"}</td>
                                  <td>${error.field ? html`<span class="mono">${error.field}</span>` : html`<span class="muted">—</span>`}</td>
                                  <td class="csv-error-message">${error.message || "该行导入失败"}</td>
                                </tr>
                              `,
                            )}
                          </tbody>
                        </table>
                      </div>
                    `
                  : html`<div class="callout warning">${icon("warning", 16)}<div>后端报告有错误行，但没有返回逐行错误明细。</div></div>`}
              </div>
            `
          : html`<div class="callout success">${icon("check-circle", 16)}<div>所有数据行均处理成功。后续可继续导入其他数据集，或到业务页面核对新建的数据。</div></div>`}
      </div>
    </section>
  `;
}

export async function render(ctx) {
  const { app } = ctx;
  const state = {
    datasets: [],
    selected: null,
    drafts: new Map(),
    busy: false,
  };
  let detailHost = null;
  let datasetHost = null;

  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Data exchange</span>
        <h1 class="page-title">CSV 导入导出</h1>
        <p class="page-desc">按数据集批量导出或导入管理员维护的基础数据。导入只创建新记录，不会更新已有记录；支持重复记录跳过或报错，并返回带 CSV 行号的逐行错误结果。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-csv-audit>${icon("list", 15)}查看审计</button>
        <button class="btn btn-primary" type="button" data-csv-refresh>${icon("refresh", 15)}刷新数据集</button>
      </div>
    </div>
    <div class="callout">
      ${icon("info", 16)}
      <div><strong>使用边界：</strong>CSV 批量导入只处理基础数据新增，不替代选课、成绩录入等业务流程。学生选课、教师成绩等业务仍请使用对应页面。每次导入/导出的审计动作记为 <span class="mono">data.csv.import</span> / <span class="mono">data.csv.export</span>。</div>
    </div>
    <div data-csv-body></div>
  `);
  const body = root.querySelector("[data-csv-body]");
  const refreshButton = root.querySelector("[data-csv-refresh]");
  root.querySelector("[data-csv-audit]").addEventListener("click", () => ctx.navigate("admin.audit"));

  function draftFor(name) {
    if (!state.drafts.has(name)) state.drafts.set(name, emptyDraft());
    return state.drafts.get(name);
  }

  function selectedDataset() {
    return state.datasets.find((item) => item.name === state.selected) || state.datasets[0] || null;
  }

  function loadingMarkup() {
    const card = document.createElement("section");
    card.className = "card";
    const inner = document.createElement("div");
    inner.className = "card-body loading-table";
    inner.appendChild(tableSkeleton(3, 4));
    card.appendChild(inner);
    return card;
  }

  function renderDetail() {
    if (!detailHost) return;
    const dataset = selectedDataset();
    if (!dataset) return;
    const draft = draftFor(dataset.name);
    const required = new Set(dataset.required_columns || []);
    const importColumns = dataset.import_columns || [];
    const exportColumns = dataset.export_columns || [];
    detailHost.innerHTML = renderHtml(html`
      <section class="card">
        <div class="card-header">
          <div>
            <div class="card-title">${dataset.title} <span class="tag mono">${dataset.name}</span></div>
            <div class="card-subtitle">${dataset.description || "管理员基础数据集"}</div>
          </div>
          <div class="flex wrap gap-12 text-small text-2">
            <span>${icon("file", 14)} 导入 ${importColumns.length} 列</span>
            <span>${icon("download", 14)} 导出 ${exportColumns.length} 列</span>
            <span>${icon("warning", 14)} 必填 ${required.size} 列</span>
          </div>
        </div>
        <div class="card-body">
          <div class="csv-detail-section" style="margin-top:0;padding-top:0;border-top:0">
            <div class="section-title"><h3>导出 CSV</h3><span>UTF-8 · 带 BOM</span></div>
            <p class="text-small text-2" style="margin-bottom:10px">导出当前数据集的全部记录，或下载只有表头的空白模板。账号导出不会包含口令或口令哈希。</p>
            <div class="flex wrap gap-12">
              <button class="btn btn-primary" type="button" data-csv-action="export">${icon("download", 15)}导出数据 CSV</button>
              <button class="btn btn-secondary" type="button" data-csv-action="template">${icon("file", 15)}下载空白模板</button>
            </div>
          </div>
          <div class="csv-detail-section">
            <div class="section-title"><h3>导入 CSV</h3><span>只新增 · 不更新已有记录</span></div>
            <div class="form-grid">
              <div class="field">
                <label for="csv-mode">重复记录处理</label>
                <select class="select" id="csv-mode" name="mode" data-csv-mode>
                  <option value="skip_existing" ${draft.mode === "skip_existing" ? "selected" : ""}>跳过已存在（skip_existing）</option>
                  <option value="fail_existing" ${draft.mode === "fail_existing" ? "selected" : ""}>已存在记为错误（fail_existing）</option>
                </select>
                <div class="field-hint">已有记录默认跳过，也可改为记为错误；两种模式都不会更新已有记录。</div>
              </div>
              <div class="field">
                <div class="field-label">CSV 输入方式</div>
                <div class="csv-input-modes" role="group" aria-label="CSV 输入方式">
                  <button class="csv-input-mode ${draft.inputMode === "file" ? "is-active" : ""}" type="button" data-csv-input-mode="file" aria-pressed="${draft.inputMode === "file"}">${icon("upload", 14)}上传文件</button>
                  <button class="csv-input-mode ${draft.inputMode === "paste" ? "is-active" : ""}" type="button" data-csv-input-mode="paste" aria-pressed="${draft.inputMode === "paste"}">${icon("edit", 14)}粘贴文本</button>
                </div>
                <div class="field-hint">选择本地文件上传，或直接粘贴 CSV 文本；两种方式的导入结果一致。</div>
              </div>
            </div>
            <div class="stack" style="gap:10px;margin-top:12px">
              <div data-csv-input-panel="file" ${draft.inputMode === "file" ? "" : "hidden"}>
                <label class="csv-dropzone" for="csv-file-input">
                  <span class="csv-dropzone-icon">${icon("upload", 20)}</span>
                  <span class="csv-dropzone-text">
                    <strong>${draft.fileName || "选择 CSV 文件"}</strong>
                    <span>${draft.fileName ? `${formatBytes(draft.fileSize)} · 点击可重新选择文件` : "点击选择 UTF-8 编码的 .csv 文件，支持导出文件或表头模板填写后重新导入"}</span>
                  </span>
                  <input class="sr-only" id="csv-file-input" type="file" accept=".csv,text/csv" data-csv-file />
                </label>
              </div>
              <div data-csv-input-panel="paste" ${draft.inputMode === "paste" ? "" : "hidden"}>
                <label class="field-label" for="csv-paste">CSV 文本</label>
                <textarea class="textarea" id="csv-paste" data-csv-paste rows="9" placeholder="第一行是表头，例如：college_code,college_name；随后每行一条记录">${draft.pasteText}</textarea>
                <div class="field-hint">第一行是表头，列名不区分大小写；导出的 CSV 和空白模板可以直接重新导入。</div>
              </div>
              <div class="callout">
                ${icon("info", 16)}
                <div>文件编码必须为 UTF-8。导入按行提交，单行失败不会回滚之前已成功的行；默认请求体上限为 1 MB，可在独立后端启动时用 <span class="mono">--max-body-bytes</span> 调大。</div>
              </div>
              <div class="flex wrap gap-12" style="align-items:center">
                <button class="btn btn-primary" type="button" data-csv-import data-write>${icon("upload", 15)}开始导入</button>
                <span class="text-small muted">导入完成/失败均可重新选择文件；每个数据集的上传草稿会单独保留。</span>
              </div>
            </div>
          </div>
          <div class="csv-detail-section">
            <div class="section-title"><h3>列定义</h3><span>必填列以 * 标记</span></div>
            <div class="stack" style="gap:10px">
              <div>
                <div class="field-label">导入列 <span class="text-small muted">（${importColumns.length} 列）</span></div>
                <div class="csv-chips">${importColumns.map((column) => html`<span class="csv-chip ${required.has(column) ? "required" : ""}">${column}${required.has(column) ? " *" : ""}</span>`)}</div>
              </div>
              <div>
                <div class="field-label">导出列 <span class="text-small muted">（${exportColumns.length} 列，含 ID 核对列）</span></div>
                <div class="csv-chips">${exportColumns.map((column) => html`<span class="csv-chip">${column}</span>`)}</div>
              </div>
              <div class="field-hint">导入时 *_id 列主要用于核对，优先使用编码、工号、学号、人员身份字段或邮箱等自然键。人员引用可通过 person_id、person_id_number、person_email、person_full_name 或 full_name 关联。</div>
            </div>
          </div>
        </div>
      </section>
      ${draft.result ? renderImportResult(draft.result, state.datasets) : ""}
    `);
  }

  function drawWorkspace() {
    body.innerHTML = renderHtml(html`
      <div class="csv-workspace">
        <div class="stack">
          <section class="card">
            <div class="card-header">
              <div><div class="card-title">数据集</div><div class="card-subtitle">共 ${state.datasets.length} 个管理员基础数据集</div></div>
            </div>
            <div class="card-body">
              <div class="csv-dataset-list" data-csv-dataset-list>
                ${state.datasets.map(
                  (dataset) => html`
                    <button class="csv-dataset-item ${dataset.name === state.selected ? "is-active" : ""}" type="button" data-csv-dataset="${dataset.name}">
                      <span class="csv-dataset-glyph">${icon("file", 16)}</span>
                      <span class="csv-dataset-label">
                        <span class="csv-dataset-name">${dataset.title}</span>
                        <span class="csv-dataset-key">${dataset.name}</span>
                      </span>
                    </button>
                  `,
                )}
              </div>
            </div>
          </section>
          <div class="callout warning">
            ${icon("warning", 16)}
            <div><strong>建议导入顺序：</strong>学院 → 专业 → 班级 → 人员 → 账号 → 辅导员/教师/学生 → 课程 → 先修关系 → 学期 → 教室 → 教学班 → 教学班聘任 → 排课。</div>
          </div>
        </div>
        <div data-csv-detail></div>
      </div>
    `);
    datasetHost = body.querySelector("[data-csv-dataset-list]");
    detailHost = body.querySelector("[data-csv-detail]");
    datasetHost.addEventListener("click", (event) => {
      const button = event.target.closest("[data-csv-dataset]");
      if (!button || state.busy) return;
      const name = button.dataset.csvDataset;
      if (name === state.selected) return;
      state.selected = name;
      ctx.setQuery({ dataset: name });
      datasetHost.querySelectorAll("[data-csv-dataset]").forEach((item) => item.classList.toggle("is-active", item.dataset.csvDataset === name));
      renderDetail();
    });
    detailHost.addEventListener("input", (event) => {
      const textarea = event.target.closest("[data-csv-paste]");
      if (!textarea || !state.selected) return;
      draftFor(state.selected).pasteText = textarea.value;
    });
    detailHost.addEventListener("change", async (event) => {
      if (!state.selected) return;
      const datasetName = state.selected;
      const draft = draftFor(datasetName);
      if (event.target.matches("[data-csv-mode]")) {
        draft.mode = event.target.value;
        return;
      }
      const input = event.target.closest("[data-csv-file]");
      if (!input) return;
      const file = input.files?.[0];
      if (!file) {
        draft.fileName = null;
        draft.fileSize = 0;
        draft.fileContent = null;
        renderDetail();
        return;
      }
      try {
        const buffer = await file.arrayBuffer();
        const content = new TextDecoder("utf-8", { fatal: true }).decode(buffer);
        draft.fileName = file.name;
        draft.fileSize = file.size;
        draft.fileContent = content;
        const limit = Number(app.state.health?.data?.limits?.max_request_bytes || 0);
        if (limit > 0 && file.size > limit) {
          toast.warning("文件可能超过请求体上限", `文件 ${formatBytes(file.size)}，当前服务请求体上限约 ${formatBytes(limit)}；可拆分文件或在后端启动参数中调大 --max-body-bytes。`);
        }
        if (state.selected === datasetName) renderDetail();
      } catch {
        draft.fileName = null;
        draft.fileSize = 0;
        draft.fileContent = null;
        toast.error("CSV 文件读取失败", "请确认文件是 UTF-8 编码的文本 CSV，然后再试一次。");
        if (state.selected === datasetName) renderDetail();
      }
    });
    detailHost.addEventListener("click", async (event) => {
      if (state.busy || !state.selected) return;
      const modeButton = event.target.closest("[data-csv-input-mode]");
      if (modeButton) {
        const draft = draftFor(state.selected);
        const mode = modeButton.dataset.csvInputMode;
        if (mode !== draft.inputMode) {
          draft.inputMode = mode;
          renderDetail();
        }
        return;
      }
      const exportButton = event.target.closest("[data-csv-action]");
      if (exportButton) {
        await handleExport(exportButton.dataset.csvAction, exportButton);
        return;
      }
      const importButton = event.target.closest("[data-csv-import]");
      if (importButton) await handleImport(importButton);
    });
    renderDetail();
  }

  function currentSelection() {
    const dataset = selectedDataset();
    if (!dataset) return null;
    return { dataset, draft: draftFor(dataset.name) };
  }

  async function handleExport(action, button) {
    const selection = currentSelection();
    if (!selection) return;
    const { dataset, draft } = selection;
    state.busy = true;
    button.disabled = true;
    button.classList.add("is-loading");
    try {
      if (action === "export") {
        const result = await app.api.call("admin", "export_csv", { dataset: dataset.name, template: false });
        const filename = result?.file_name || `${dataset.name}.csv`;
        const saved = await saveTextFile({ filename, content: result?.content || "\uFEFF" });
        if (saved?.cancelled) return;
        if (!saved?.ok) {
          toast.error("CSV 保存失败", saved?.message || "无法保存导出的 CSV 文件。");
          return;
        }
        toast.success("CSV 已导出", `${filename} · ${formatNumber(result?.row_count ?? 0)} 行${saved.path ? ` · ${saved.path}` : ""}`);
      } else if (action === "template") {
        const downloaded = await app.api.csvDownload(dataset.name, { template: true });
        const filename = downloaded.fileName || `${dataset.name}-template.csv`;
        const saved = await saveTextFile({ filename, content: downloaded.content });
        if (saved?.cancelled) return;
        if (!saved?.ok) {
          toast.error("模板保存失败", saved?.message || "无法保存 CSV 模板文件。");
          return;
        }
        toast.success("CSV 模板已下载", `${filename} · 仅有表头，可直接填写后导入${saved.path ? ` · ${saved.path}` : ""}`);
      }
    } catch (error) {
      toast.error(error);
    } finally {
      state.busy = false;
      if (button.isConnected) {
        button.disabled = false;
        button.classList.remove("is-loading");
      }
    }
  }

  async function handleImport(button) {
    const selection = currentSelection();
    if (!selection) return;
    const { dataset, draft } = selection;
    const select = detailHost.querySelector("[data-csv-mode]");
    const mode = select?.value || draft.mode || "skip_existing";
    draft.mode = mode;
    const textarea = detailHost.querySelector("[data-csv-paste]");
    const pasteText = textarea ? textarea.value : draft.pasteText;
    const content = draft.inputMode === "file" ? draft.fileContent : pasteText;
    if (!content || !String(content).trim()) {
      toast.warning("还没有可导入的 CSV 内容", draft.inputMode === "file" ? "请先选择一个 UTF-8 编码的 CSV 文件。" : "请先把 CSV 文本粘贴到输入框。");
      return;
    }
    const confirmed = await confirmAction({
      title: `导入 CSV 到「${dataset.title}」？`,
      message: "导入只创建新记录，不会更新已有记录；单行失败不会回滚之前成功的行。请确认数据集、CSV 列名和重复处理模式都正确。",
      details: html`
        数据集：<strong>${dataset.title}</strong>（<span class="mono">${dataset.name}</span>）<br />
        输入方式：${draft.inputMode === "file" ? `上传文件 ${draft.fileName || ""}` : "粘贴文本"}<br />
        重复处理：${modeLabel(mode)}<br />
        必填列：<span class="mono">${(dataset.required_columns || []).join(", ")}</span>
      `,
      confirmText: "开始导入",
      iconName: "upload",
    });
    if (!confirmed) return;
    state.busy = true;
    button.disabled = true;
    button.classList.add("is-loading");
    try {
      const result = draft.inputMode === "file"
        ? await app.api.csvUpload(dataset.name, content, { mode })
        : await app.api.call("admin", "import_csv", { dataset: dataset.name, content, mode });
      draft.result = result;
      if (Number(result.error_rows) > 0) {
        toast.warning("CSV 导入部分完成", `新建 ${result.created_rows} 行，跳过 ${result.skipped_rows} 行，错误 ${result.error_rows} 行；请查看逐行错误。`);
      } else {
        toast.success("CSV 导入完成", `新建 ${result.created_rows} 行，跳过 ${result.skipped_rows} 行，没有错误行。`);
      }
      renderDetail();
      detailHost.querySelector("[data-csv-result]")?.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (error) {
      toast.error(error);
    } finally {
      state.busy = false;
      if (button.isConnected) {
        button.disabled = false;
        button.classList.remove("is-loading");
      }
    }
  }

  async function loadDatasets(force = false) {
    body.replaceChildren(loadingMarkup());
    detailHost = null;
    try {
      const result = await app.api.call("admin", "list_csv_datasets", {});
      state.datasets = Array.isArray(result) ? result : result?.items || [];
      if (!state.datasets.length) throw new Error("后端未返回任何可用的 CSV 数据集");
      const requested = ctx.query.dataset;
      if (!state.selected || !state.datasets.some((item) => item.name === state.selected)) {
        state.selected = state.datasets.some((item) => item.name === requested) ? requested : state.datasets[0].name;
      }
      ctx.setQuery({ dataset: state.selected });
      drawWorkspace();
    } catch (error) {
      body.replaceChildren(renderErrorPanel(error, { onRetry: () => loadDatasets(true) }));
    }
  }

  refreshButton.addEventListener("click", async () => {
    if (state.busy) return;
    refreshButton.disabled = true;
    refreshButton.classList.add("is-loading");
    try {
      await loadDatasets(true);
    } finally {
      if (refreshButton.isConnected) {
        refreshButton.disabled = false;
        refreshButton.classList.remove("is-loading");
      }
    }
  });

  await loadDatasets(true);
  return root;
}
