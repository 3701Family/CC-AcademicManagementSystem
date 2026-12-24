import { html, renderHtml } from "../../core/dom.js";
import { ApiError, mapError } from "../../core/error-mapper.js";
import { cache } from "../../core/cache.js";
import {
  formatNumber,
  formatPercent,
  formatScore,
  periodLabel,
  statusLabel,
  weekdayLabel,
} from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { renderDataTable } from "../../components/data-table.js";
import { renderTableFooter } from "../../components/pagination.js";
import { renderErrorPanel } from "../../components/error-state.js";
import { statusBadge } from "../../components/status-badge.js";
import { kpiCard } from "../../components/kpi-card.js";
import { emptyState } from "../../components/empty-state.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { openFormDialog } from "../../components/form-panel.js";
import { confirmAction } from "../../components/confirm-dialog.js";
import { createChartCard } from "../../components/chart-card.js";
import { buildBarOption, buildPieOption } from "../../charts/chart-registry.js";
import { tableSkeleton } from "../../components/skeleton.js";
import { toast } from "../../components/toast.js";
import { openAiSummaryDialog } from "../common/ai-summary.js";

const TABS = [
  { key: "roster", label: "学生名单", icon: "users" },
  { key: "entry", label: "成绩录入", icon: "edit" },
  { key: "stats", label: "成绩统计", icon: "chart" },
  { key: "change", label: "成绩修改申请", icon: "clipboard" },
];

function scoreHtml(value, digits = 2) {
  if (value === null || value === undefined || value === "") return html`<span class="muted">—</span>`;
  const number = Number(value);
  return html`<span class="${Number.isFinite(number) && number < 60 ? "text-danger" : ""}" style="font-weight:650">${formatScore(value, digits)}</span>`;
}

function gradeStatusBadge(status) {
  return status ? statusBadge(status) : html`<span class="badge neutral">未录入</span>`;
}

function formatEntry(value) {
  if (value === null || value === undefined || value === "") return "";
  return String(value);
}

function studentDetailDrawer(row) {
  openDrawer({
    title: row.full_name,
    subtitle: `${row.student_no}${row.class_code ? ` · ${row.class_code}` : ""}`,
    body: html`
      <div class="stack">
        <div class="stat-strip">
          <div><span>总评</span><strong>${formatScore(row.final_score, 2)}</strong></div>
          <div><span>绩点</span><strong>${formatScore(row.grade_point, 2)}</strong></div>
          <div><span>成绩版本</span><strong>${row.grade_version ?? "—"}</strong></div>
        </div>
        <dl class="description-list">
          <div class="description-item"><dt>选课状态</dt><dd>${statusBadge(row.enrollment_status)}</dd></div>
          <div class="description-item"><dt>成绩状态</dt><dd>${gradeStatusBadge(row.grade_status)}</dd></div>
          <div class="description-item"><dt>平时成绩</dt><dd>${formatScore(row.usual_score, 2)}</dd></div>
          <div class="description-item"><dt>期末成绩</dt><dd>${formatScore(row.exam_score, 2)}</dd></div>
          <div class="description-item"><dt>学生编号</dt><dd class="mono">#${row.student_id}</dd></div>
          <div class="description-item"><dt>成绩编号</dt><dd class="mono">${row.grade_id ? `#${row.grade_id}` : "—"}</dd></div>
          <div class="description-item span-all"><dt>选课记录</dt><dd class="mono">#${row.enrollment_id}</dd></div>
        </dl>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

export async function render(ctx) {
  const { app } = ctx;
  const offeringId = Number(ctx.params.offeringId);
  const offeringsPage = await app.api.read("teacher", "list_offerings", { page: { page: 1, page_size: 200 } }, { force: true });
  const offering = (offeringsPage.items ?? []).find((item) => Number(item.offering_id) === offeringId);
  if (!offering) {
    throw new ApiError({
      message: "教学班不存在，或不属于当前教师。",
      status: 404,
      code: "NOT_FOUND",
      kind: "not_found",
      operation: "teacher.list_offerings",
    });
  }
  if (!app.session.semester && offering.semester_code) {
    app.session.setSemester({ semester_id: offering.semester_id, semester_code: offering.semester_code });
  }

  let currentQuery = { ...ctx.query };
  let activeTab = TABS.some((tab) => tab.key === currentQuery.tab) ? currentQuery.tab : ctx.node.state.offeringTab || "roster";
  if (!TABS.some((tab) => tab.key === activeTab)) activeTab = "roster";
  let tabToken = 0;
  let statsChart = null;

  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Teaching offering</span>
        <h1 class="page-title">教学班详情</h1>
        <p class="page-desc">管理学生名单与成绩，查看统计图表，并在需要时提交成绩修改申请。所有操作均只针对当前教师本人授课的教学班。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-back-offerings>${icon("arrow-left", 15)}返回教学班列表</button>
        <button class="btn btn-primary" type="button" data-offering-ai-summary>${icon("activity", 15)}AI 教学总结</button>
      </div>
    </div>
    <section class="detail-hero">
      <div class="detail-hero-main">
        <div class="detail-hero-kicker">
          <span class="course-code">${offering.course_code}</span>
          ${statusBadge(offering.status)}
          <span class="tag">${offering.semester_code || "当前学期"}</span>
        </div>
        <h2>${offering.course_name} · ${offering.section_no} 班</h2>
        <p>主讲教师 ${offering.primary_teacher_name || "待定"} · ${formatScore(offering.credits, 1)} 学分 · 平时 ${offering.usual_weight_percent}% / 期末 ${offering.exam_weight_percent}%${offering.exam_type ? ` · ${offering.exam_type}` : ""}</p>
      </div>
      <div class="stat-strip" style="flex:0 1 420px">
        <div><span>在选人数</span><strong>${offering.enrolled_count} <small style="font-size:12px;color:var(--muted)">/ ${offering.capacity}</small></strong></div>
        <div><span>最低开班</span><strong>${offering.min_students}</strong></div>
        <div><span>课程类型</span><strong style="font-size:15px">${offering.course_type || "—"}</strong></div>
      </div>
    </section>
    <section class="card">
      <div class="tabs" role="tablist" aria-label="教学班功能">
        ${TABS.map(
          (tab) => html`
            <button class="tab-btn ${tab.key === activeTab ? "active" : ""}" type="button" role="tab" aria-selected="${tab.key === activeTab}" data-offering-tab="${tab.key}">
              ${icon(tab.icon, 15)}${tab.label}
            </button>
          `,
        )}
      </div>
      <div class="card-body" data-offering-tab-body></div>
    </section>
  `);
  const body = root.querySelector("[data-offering-tab-body]");
  const tabButtons = [...root.querySelectorAll("[data-offering-tab]")];
  root.querySelector("[data-back-offerings]").addEventListener("click", () => ctx.navigate("teacher.offerings"));
  root.querySelector("[data-offering-ai-summary]").addEventListener("click", () => {
    openAiSummaryDialog({
      app,
      audience: "teacher",
      payload: { offering_id: offeringId },
      title: "AI 教学总结",
      subtitle: `${offering.course_name} · ${offering.section_no} 班`,
    }).catch((error) => app.handleActionError(error));
  });
  const activateTabButton = (tabKey) => {
    tabButtons.forEach((button) => {
      const active = button.dataset.offeringTab === tabKey;
      button.classList.toggle("active", active);
      button.setAttribute("aria-selected", String(active));
    });
  };

  root.querySelector(".tabs").addEventListener("click", (event) => {
    const button = event.target.closest("[data-offering-tab]");
    if (!button) return;
    const next = button.dataset.offeringTab;
    if (next === activeTab) return;
    activeTab = next;
    ctx.node.state.offeringTab = next;
    currentQuery = { tab: next };
    ctx.setQuery(currentQuery);
    activateTabButton(next);
    renderTab();
  });

  ctx.onCleanup(() => {
    tabToken += 1;
    statsChart?.destroy();
    statsChart = null;
  });

  const rosterColumns = [
    {
      label: "学生",
      render: (row) => html`
        <div class="table-primary">
          <span class="table-avatar">${Array.from(row.full_name || "学")[0]}</span>
          <div><span class="cell-main">${row.full_name}</span><span class="cell-sub mono">${row.student_no}${row.class_code ? ` · ${row.class_code}` : ""}</span></div>
        </div>
      `,
    },
    { label: "选课状态", render: (row) => statusBadge(row.enrollment_status) },
    { label: "平时", className: "numeric", render: (row) => scoreHtml(row.usual_score) },
    { label: "期末", className: "numeric", render: (row) => scoreHtml(row.exam_score) },
    { label: "总评", className: "numeric", render: (row) => scoreHtml(row.final_score) },
    { label: "绩点", className: "numeric", render: (row) => formatScore(row.grade_point, 2) },
    { label: "成绩状态", render: (row) => gradeStatusBadge(row.grade_status) },
  ];

  async function renderRoster(token) {
    const pageNo = Math.max(1, Number(currentQuery.roster_page) || 1);
    const pageSize = 15;
    const result = await app.api.read("teacher", "roster", { offering_id: offeringId, page: { page: pageNo, page_size: pageSize } }, { force: true });
    if (token !== tabToken) return;
    const host = document.createElement("div");
    host.className = "stack";
    host.innerHTML = renderHtml(html`
      <div class="grade-toolbar">
        <div class="grade-legend">共 ${result.total} 名学生 · 第 ${result.page} / ${Math.max(1, Math.ceil(result.total / result.page_size))} 页</div>
        <button class="btn btn-secondary btn-sm" type="button" data-tab-refresh>${icon("refresh", 14)}刷新名单</button>
      </div>
      <div data-roster-table></div>
    `);
    const tableHost = host.querySelector("[data-roster-table]");
    tableHost.appendChild(
      renderDataTable({
        columns: rosterColumns,
        rows: result.items ?? [],
        rowKey: (row) => row.enrollment_id,
        onRowClick: studentDetailDrawer,
        emptyTitle: "教学班暂无学生",
        emptyDescription: "只有完成选课的学生才会出现在教学班名单中。",
      }),
    );
    tableHost.appendChild(
      renderTableFooter({
        page: result.page,
        pageSize: result.page_size,
        total: result.total,
        onChange: (next) => {
          currentQuery = { ...currentQuery, roster_page: String(next) };
          ctx.setQuery(currentQuery);
          renderTab();
        },
      }),
    );
    host.querySelector("[data-tab-refresh]").addEventListener("click", async (event) => {
      const button = event.currentTarget;
      button.disabled = true;
      button.classList.add("is-loading");
      await renderTab(true);
    });
    body.replaceChildren(host);
  }

  function collectEntries(host, rows) {
    const entries = [];
    const errors = [];
    host.querySelectorAll("tr[data-row-index]").forEach((tr) => {
      const row = rows[Number(tr.dataset.rowIndex)];
      if (!row || row.enrollment_status !== "enrolled" || !["draft", "submitted", null, undefined].includes(row.grade_status)) return;
      const usualInput = tr.querySelector('[data-grade-field="usual_score"]');
      const examInput = tr.querySelector('[data-grade-field="exam_score"]');
      if (!usualInput || !examInput || usualInput.disabled || examInput.disabled) return;
      const usualRaw = usualInput.value.trim();
      const examRaw = examInput.value.trim();
      if (usualRaw === "" && examRaw === "") return;
      if (usualRaw === "" || examRaw === "") {
        errors.push(`${row.full_name}：请同时填写平时成绩和考试成绩`);
        usualInput.classList.toggle("is-invalid", usualRaw === "");
        examInput.classList.toggle("is-invalid", examRaw === "");
        return;
      }
      const usual = Number(usualRaw);
      const exam = Number(examRaw);
      if (!Number.isFinite(usual) || !Number.isFinite(exam) || usual < 0 || usual > 100 || exam < 0 || exam > 100) {
        errors.push(`${row.full_name}：成绩必须是 0–100 之间的数字`);
        usualInput.classList.toggle("is-invalid", !Number.isFinite(usual) || usual < 0 || usual > 100);
        examInput.classList.toggle("is-invalid", !Number.isFinite(exam) || exam < 0 || exam > 100);
        return;
      }
      entries.push({ enrollment_id: row.enrollment_id, usual_score: usualRaw, exam_score: examRaw });
    });
    return { entries, errors };
  }

  async function renderEntry(token) {
    const pageNo = Math.max(1, Number(currentQuery.entry_page) || 1);
    const pageSize = 20;
    const result = await app.api.read("teacher", "roster", { offering_id: offeringId, page: { page: pageNo, page_size: pageSize } }, { force: true });
    if (token !== tabToken) return;
    const totalPages = Math.max(1, Math.ceil((result.total ?? 0) / (result.page_size ?? pageSize)));
    if (pageNo > totalPages) {
      currentQuery = { ...currentQuery, entry_page: String(totalPages) };
      ctx.setQuery(currentQuery);
      return renderEntry(token);
    }
    const rows = result.items ?? [];
    const host = document.createElement("div");
    host.className = "stack";
    if (!rows.length) {
      host.innerHTML = renderHtml(html`
        <div class="callout">${icon("info", 16)}<div>该教学班暂无学生，无法录入成绩。</div></div>
        ${emptyState({ iconName: "edit", title: "没有可录入的成绩", description: "学生完成选课后，教师才能录入平时成绩与考试成绩。" })}
      `);
      body.replaceChildren(host);
      return;
    }
    host.innerHTML = renderHtml(html`
      <div class="callout">
        ${icon("info", 16)}
        <div>成绩按“平时 ${offering.usual_weight_percent}% + 期末 ${offering.exam_weight_percent}%”计算。可直接修改“草稿”或“已提交”状态的成绩；已锁定或已发布的成绩只能通过成绩修改申请处理。</div>
      </div>
      <div class="grade-toolbar">
        <div class="grade-legend">共 ${result.total} 名学生 · 每页 ${result.page_size} 人 · 当前第 ${result.page} 页</div>
        <div class="btn-group">
          <button class="btn btn-secondary btn-sm" type="button" data-tab-refresh>${icon("refresh", 14)}刷新</button>
          <button class="btn btn-secondary btn-sm" type="button" data-save-grades data-write>${icon("check", 14)}保存本页成绩</button>
          <button class="btn btn-primary btn-sm" type="button" data-submit-grades data-write>${icon("send", 14)}提交全部成绩</button>
        </div>
      </div>
      <div class="table-wrap">
        <table class="data-table grade-table">
          <thead><tr>
            <th>学生</th><th>选课状态</th><th>平时成绩</th><th>考试成绩</th><th class="numeric">总评</th><th>成绩状态</th>
          </tr></thead>
          <tbody>
            ${rows.map((row, index) => {
              const editable = row.enrollment_status === "enrolled" && ["draft", "submitted", null, undefined].includes(row.grade_status);
              return html`
                <tr data-row-index="${index}">
                  <td>
                    <span class="cell-main">${row.full_name}</span>
                    <span class="cell-sub mono">${row.student_no}${row.class_code ? ` · ${row.class_code}` : ""}</span>
                  </td>
                  <td>${statusBadge(row.enrollment_status)}</td>
                  <td>
                    ${editable
                      ? html`<input class="input grade-input" type="number" min="0" max="100" step="0.01" inputmode="decimal" data-grade-field="usual_score" data-enrollment-id="${row.enrollment_id}" value="${formatEntry(row.usual_score)}" placeholder="0–100" aria-label="${row.full_name} 平时成绩" />`
                      : html`<span>${scoreHtml(row.usual_score)}</span>`}
                  </td>
                  <td>
                    ${editable
                      ? html`<input class="input grade-input" type="number" min="0" max="100" step="0.01" inputmode="decimal" data-grade-field="exam_score" data-enrollment-id="${row.enrollment_id}" value="${formatEntry(row.exam_score)}" placeholder="0–100" aria-label="${row.full_name} 考试成绩" />`
                      : html`<span>${scoreHtml(row.exam_score)}</span>`}
                  </td>
                  <td class="numeric">${scoreHtml(row.final_score)}</td>
                  <td>${gradeStatusBadge(row.grade_status)}</td>
                </tr>
              `;
            })}
          </tbody>
        </table>
      </div>
      <div data-entry-pagination></div>
    `);
    host.querySelector("[data-entry-pagination]").replaceWith(
      renderTableFooter({
        page: result.page,
        pageSize: result.page_size,
        total: result.total,
        onChange: (next) => {
          currentQuery = { ...currentQuery, entry_page: String(next) };
          ctx.setQuery(currentQuery);
          renderTab();
        },
      }),
    );
    host.querySelector("[data-tab-refresh]").addEventListener("click", () => renderTab(true));

    host.querySelector("[data-save-grades]").addEventListener("click", async (event) => {
      const button = event.currentTarget;
      const { entries, errors } = collectEntries(host, rows);
      if (errors.length) {
        toast.error("成绩校验未通过", errors[0]);
        return;
      }
      if (!entries.length) {
        toast.info("没有需要保存的成绩", "请先在表格中输入平时成绩和考试成绩。");
        return;
      }
      button.disabled = true;
      button.classList.add("is-loading");
      const scope = JSON.stringify({ offering_id: offeringId, entries });
      const idempotencyKey = app.idempotency.keyFor("teacher", "enter_grades", scope);
      try {
        const operation = await app.api.call("teacher", "enter_grades", { offering_id: offeringId, entries }, { idempotencyKey });
        app.idempotency.clear("teacher", "enter_grades", scope);
        toast.operation(operation, "本页成绩已保存");
        await renderTab(true);
      } catch (error) {
        toast.error(error);
      } finally {
        if (button.isConnected) {
          button.disabled = false;
          button.classList.remove("is-loading");
        }
      }
    });

    host.querySelector("[data-submit-grades]").addEventListener("click", async () => {
      const accepted = await confirmAction({
        title: "提交全部成绩？",
        message: "提交后所有学生成绩将进入“已提交”状态，等待管理员锁定与发布。锁定前教师仍可修改草稿或已提交成绩。",
        details: html`教学班：${offering.course_name} · ${offering.section_no} 班<br />请确认全部在读学生均已录入平时成绩和考试成绩。`,
        confirmText: "提交全部成绩",
        iconName: "send",
      });
      if (!accepted) return;
      const scope = String(offeringId);
      const idempotencyKey = app.idempotency.keyFor("teacher", "submit_grades", scope);
      try {
        const operation = await app.api.call("teacher", "submit_grades", { offering_id: offeringId }, { idempotencyKey });
        app.idempotency.clear("teacher", "submit_grades", scope);
        toast.operation(operation, "成绩已提交");
        await renderTab(true);
      } catch (error) {
        toast.error(error);
      }
    });
    body.replaceChildren(host);
  }

  async function showBandDrilldown(band) {
    const drawerHost = document.createElement("div");
    drawerHost.innerHTML = renderHtml(html`<div class="task-loading">正在读取该分数段学生名单...</div>`);
    openDrawer({
      title: `${offering.course_name} · ${band.label}`,
      subtitle: `分数段 ${formatScore(band.min_score, 2)} – ${formatScore(band.max_score, 2)} · 共 ${band.count} 人`,
      body: drawerHost,
      footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
      wide: true,
    });
    try {
      const roster = await app.api.read("teacher", "roster", { offering_id: offeringId, page: { page: 1, page_size: 200 } }, { force: true });
      const low = Number(band.min_score);
      const high = Number(band.max_score);
      const students = (roster.items ?? []).filter((row) => row.final_score !== null && row.final_score !== undefined && Number(row.final_score) >= low && Number(row.final_score) <= high);
      if (!drawerHost.isConnected) return;
      const wrap = document.createElement("div");
      wrap.className = "stack";
      wrap.innerHTML = renderHtml(html`<div class="callout">${icon("info", 16)}<div>名单来自当前教学班同一份学生成绩数据，按最终成绩落在该分数段筛选。</div></div>`);
      wrap.appendChild(
        renderDataTable({
          columns: [
            { label: "学生", render: (row) => html`<span class="cell-main">${row.full_name}</span><span class="cell-sub mono">${row.student_no}${row.class_code ? ` · ${row.class_code}` : ""}</span>` },
            { label: "平时", className: "numeric", render: (row) => formatScore(row.usual_score, 2) },
            { label: "期末", className: "numeric", render: (row) => formatScore(row.exam_score, 2) },
            { label: "总评", className: "numeric", render: (row) => scoreHtml(row.final_score) },
            { label: "成绩状态", render: (row) => gradeStatusBadge(row.grade_status) },
          ],
          rows: students,
          rowKey: (row) => row.enrollment_id,
          onRowClick: studentDetailDrawer,
          emptyTitle: "该分数段暂无学生",
          emptyDescription: "统计结果与当前名单不一致时，请刷新成绩统计后重试。",
        }),
      );
      drawerHost.replaceChildren(wrap);
    } catch (error) {
      if (!drawerHost.isConnected) return;
      drawerHost.replaceChildren(renderErrorPanel(error, { compact: true, onRetry: () => showBandDrilldown(band) }));
    }
  }

  async function renderStats(token) {
    const stats = await app.api.read("teacher", "grade_statistics", { offering_id: offeringId }, { force: true });
    if (token !== tabToken) return;
    const bands = stats.bands ?? [];
    const host = document.createElement("div");
    host.className = "stack";
    host.innerHTML = renderHtml(html`
      <div class="kpi-grid">
        ${kpiCard({ label: "教学班学生", value: stats.student_count, unit: "人", iconName: "users", tone: "primary", foot: `已出分 ${stats.graded_count} 人` })}
        ${kpiCard({ label: "平均成绩", value: stats.average_score === null ? "—" : formatScore(stats.average_score, 1), iconName: "trend-up", tone: "accent", foot: "统计口径以后端为准" })}
        ${kpiCard({ label: "最高分", value: stats.maximum_score === null ? "—" : formatScore(stats.maximum_score, 1), iconName: "activity", tone: "purple", foot: "已出分成绩最高值" })}
        ${kpiCard({ label: "最低分", value: stats.minimum_score === null ? "—" : formatScore(stats.minimum_score, 1), iconName: "chart", tone: "warning", foot: "已出分成绩最低值" })}
        ${kpiCard({ label: "及格率", value: formatPercent(stats.pass_rate, 1), iconName: "check-circle", tone: "success", foot: "达到及格线及以上的比例" })}
      </div>
      <div data-stats-chart></div>
      <div class="callout">${icon("info", 16)}<div>点击柱状图柱条或环形图片段，可下钻查看该分数段的学生名单。统计与图表共享后端返回的同一份结果，不在前端重复聚合。</div></div>
    `);
    const chartHost = host.querySelector("[data-stats-chart]");
    const chart = createChartCard({
      title: "分数段分布",
      subtitle: "优秀 / 良好 / 及格 / 不及格，口径由后端规则阈值决定",
      modes: ["bar", "pie", "table"],
      labels: { bar: "柱状图", pie: "环形图", table: "分数段表" },
      defaultMode: "bar",
      height: "short",
      empty: !bands.length || bands.every((band) => Number(band.count) === 0),
      emptyTitle: "暂无成绩分布",
      emptyDescription: "录入并保存成绩后，这里会展示各分数段人数。",
      buildOption: (mode) => {
        const items = bands.map((band) => ({ name: band.label, value: Number(band.count) || 0 }));
        if (mode === "pie") return buildPieOption({ items, donut: true, name: "人数" });
        return buildBarOption({ categories: bands.map((band) => band.label), values: bands.map((band) => Number(band.count) || 0), name: "人数", showValue: true });
      },
      table: {
        columns: [
          { label: "分数段", render: (row) => row.label },
          { label: "最低分", className: "numeric", render: (row) => formatScore(row.min_score, 2) },
          { label: "最高分", className: "numeric", render: (row) => formatScore(row.max_score, 2) },
          { label: "人数", className: "numeric", render: (row) => row.count },
          { label: "占比", className: "numeric", render: (row) => (stats.graded_count ? formatPercent(Number(row.count) / Number(stats.graded_count), 1) : "—") },
        ],
        rows: bands,
        rowKey: (row) => row.label,
      },
      onItemClick: (params) => {
        const band = bands[params.dataIndex];
        if (band) showBandDrilldown(band);
      },
    });
    chartHost.replaceWith(chart.element);
    statsChart = chart;
    body.replaceChildren(host);
  }

  async function renderChangeRequests(token) {
    const roster = await app.api.read("teacher", "roster", { offering_id: offeringId, page: { page: 1, page_size: 200 } }, { force: true });
    if (token !== tabToken) return;
    const eligible = (roster.items ?? []).filter((row) => row.grade_id && ["locked", "published"].includes(row.grade_status));
    const requested = new Set(ctx.node.state.pendingChangeGrades ?? []);
    const host = document.createElement("div");
    host.className = "stack";
    host.innerHTML = renderHtml(html`
      <div class="callout">
        ${icon("info", 16)}
        <div>只有已锁定或已发布的成绩才能提交修改申请。申请提交后进入管理员审核，审核结果不会直接修改本页面状态；同一成绩不能同时存在两条待审核申请。</div>
      </div>
      <div data-change-table></div>
    `);
    const tableHost = host.querySelector("[data-change-table]");
    if (!eligible.length) {
      tableHost.replaceWith(
        (() => {
          const wrap = document.createElement("div");
          wrap.innerHTML = renderHtml(emptyState({ iconName: "clipboard", title: "暂无可申请修改的成绩", description: "成绩经管理员锁定或发布后，如发现录入错误，可在此提交成绩修改申请。", compact: true }));
          return wrap;
        })(),
      );
    } else {
      tableHost.appendChild(
        renderDataTable({
          columns: [
            { label: "学生", render: (row) => html`<span class="cell-main">${row.full_name}</span><span class="cell-sub mono">${row.student_no}</span>` },
            { label: "总评", className: "numeric", render: (row) => scoreHtml(row.final_score) },
            { label: "成绩状态", render: (row) => gradeStatusBadge(row.grade_status) },
            { label: "成绩版本", className: "numeric", render: (row) => row.grade_version ?? "—" },
            {
              label: "操作",
              className: "actions-cell",
              render: (row) => {
                const pending = requested.has(Number(row.grade_id));
                return html`<button class="btn btn-soft btn-sm" type="button" data-request-change="${row.grade_id}" ${pending ? "disabled" : ""} data-write>${icon(pending ? "clock" : "edit", 14)}${pending ? "已提交申请" : "申请修改"}</button>`;
              },
            },
          ],
          rows: eligible,
          rowKey: (row) => row.grade_id,
          emptyTitle: "暂无可申请修改的成绩",
        }),
      );
      tableHost.addEventListener("click", async (event) => {
        const button = event.target.closest("[data-request-change]");
        if (!button) return;
        const row = eligible.find((item) => Number(item.grade_id) === Number(button.dataset.requestChange));
        if (!row) return;
        const submitted = await openFormDialog({
          title: "申请修改成绩",
          subtitle: `${row.full_name}（${row.student_no}）· 当前总评 ${formatScore(row.final_score, 2)} 分`,
          fields: [
            { name: "new_score", label: "修改后总评成绩", type: "decimal", required: true, min: 0, max: 100, step: "0.01", span: "all", help: "请输入 0–100 之间的成绩，后端会重新计算绩点。" },
            { name: "reason", label: "修改原因", type: "textarea", required: true, rows: 4, placeholder: "请说明成绩录入错误或需要修改的具体原因" },
          ],
          submitText: "提交修改申请",
          submitIcon: "send",
          onSubmit: async (values) => {
            const payload = { grade_id: row.grade_id, new_score: Number(values.new_score), reason: values.reason };
            const scope = JSON.stringify(payload);
            const idempotencyKey = app.idempotency.keyFor("teacher", "request_grade_change", scope);
            const operation = await app.api.call("teacher", "request_grade_change", payload, { idempotencyKey });
            app.idempotency.clear("teacher", "request_grade_change", scope);
            return operation;
          },
        });
        if (submitted) {
          toast.operation(submitted, "成绩修改申请已提交");
          const next = new Set(ctx.node.state.pendingChangeGrades ?? []);
          next.add(Number(row.grade_id));
          ctx.node.state.pendingChangeGrades = [...next];
          renderTab();
        }
      });
    }
    body.replaceChildren(host);
  }

  async function renderTab(force = false) {
    const token = ++tabToken;
    statsChart?.destroy();
    statsChart = null;
    body.innerHTML = renderHtml(html`
      <div class="loading-panel" style="padding-top:6px">
        ${tableSkeleton(6, 5)}
      </div>
    `);
    try {
      if (activeTab === "roster") await renderRoster(token);
      else if (activeTab === "entry") await renderEntry(token);
      else if (activeTab === "stats") await renderStats(token);
      else if (activeTab === "change") await renderChangeRequests(token);
    } catch (error) {
      if (token !== tabToken) return;
      body.replaceChildren(renderErrorPanel(error, { onRetry: () => renderTab(true) }));
    }
  }

  ctx.onCleanup(() => {
    statsChart?.destroy();
    statsChart = null;
  });
  await renderTab();
  return root;
}
