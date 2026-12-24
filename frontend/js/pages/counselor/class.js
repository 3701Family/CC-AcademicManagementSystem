import { html, renderHtml } from "../../core/dom.js";
import { ApiError } from "../../core/error-mapper.js";
import {
  formatDate,
  formatPercent,
  formatScore,
  genderLabel,
  statusLabel,
} from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { renderDataTable } from "../../components/data-table.js";
import { renderTableFooter, paginationText } from "../../components/pagination.js";
import { renderErrorPanel } from "../../components/error-state.js";
import { statusBadge } from "../../components/status-badge.js";
import { kpiCard } from "../../components/kpi-card.js";
import { emptyState } from "../../components/empty-state.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { createChartCard } from "../../components/chart-card.js";
import { buildBarOption, buildPieOption } from "../../charts/chart-registry.js";
import { tableSkeleton } from "../../components/skeleton.js";
import { toast } from "../../components/toast.js";
import { saveTextFile } from "../../core/desktop.js";
import { openAiSummaryDialog } from "../common/ai-summary.js";

const TABS = [
  { key: "students", label: "班级学生", icon: "users" },
  { key: "stats", label: "成绩统计", icon: "chart" },
  { key: "warnings", label: "学业预警", icon: "warning" },
  { key: "scholarships", label: "奖学金候选", icon: "trend-up" },
  { key: "report", label: "班级报表", icon: "clipboard" },
];

function scoreHtml(value, digits = 2) {
  if (value === null || value === undefined || value === "") return html`<span class="muted">—</span>`;
  const number = Number(value);
  return html`<span class="${Number.isFinite(number) && number < 60 ? "text-danger" : ""}" style="font-weight:650">${formatScore(value, digits)}</span>`;
}

function openStudentDrawer(student) {
  openDrawer({
    title: student.full_name,
    subtitle: `${student.student_no}${student.class_code ? ` · ${student.class_code}` : ""}`,
    body: html`
      <div class="stack">
        <dl class="description-list">
          <div class="description-item"><dt>学号</dt><dd class="mono">${student.student_no}</dd></div>
          <div class="description-item"><dt>姓名</dt><dd>${student.full_name}</dd></div>
          <div class="description-item"><dt>学院</dt><dd>${student.college_name || "—"}</dd></div>
          <div class="description-item"><dt>专业</dt><dd>${student.major_name || "—"}</dd></div>
          <div class="description-item"><dt>当前班级</dt><dd>${student.class_name || "—"}${student.class_code ? `（${student.class_code}）` : ""}</dd></div>
          <div class="description-item"><dt>年级</dt><dd>${student.grade_year ? `${student.grade_year} 级` : "—"}</dd></div>
          <div class="description-item"><dt>入学年份</dt><dd>${student.admission_year}</dd></div>
          <div class="description-item"><dt>毕业日期</dt><dd>${formatDate(student.graduation_date)}</dd></div>
          <div class="description-item"><dt>学籍状态</dt><dd>${statusBadge(student.study_status)}</dd></div>
          <div class="description-item"><dt>档案状态</dt><dd>${statusBadge(student.status)}</dd></div>
        </dl>
        <div class="callout">${icon("info", 16)}<div>这里展示的是辅导员负责班级范围的学生基本信息。更完整的个人档案与联系信息由管理员维护。</div></div>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

function openWarningDrawer(warning, klass) {
  openDrawer({
    title: `${warning.full_name} · 学业预警`,
    subtitle: `${warning.student_no} · ${warning.class_code || warning.class_name || ""}`,
    body: html`
      <div class="stack">
        <div class="stat-strip">
          <div><span>平均分</span><strong>${formatScore(warning.average_score, 2)}</strong></div>
          <div><span>不及格课程</span><strong>${warning.failed_courses}</strong></div>
          <div><span>已修课程</span><strong>${warning.total_courses}</strong></div>
        </div>
        <dl class="description-list">
          <div class="description-item"><dt>预警等级</dt><dd>${statusBadge(warning.warning_level)}</dd></div>
          <div class="description-item"><dt>行政班级</dt><dd>${klass.class_name}（${klass.class_code}）</dd></div>
          <div class="description-item span-all"><dt>预警原因</dt><dd>${(warning.reasons ?? []).length ? warning.reasons.join("；") : "达到后端预警规则阈值"}</dd></div>
        </dl>
        <div class="callout warning">${icon("warning", 16)}<div>预警结果来自当前学期已发布成绩，阈值由系统规则配置。请结合学生实际情况开展学业帮扶与沟通。</div></div>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

function openCandidateDrawer(candidate, klass) {
  openDrawer({
    title: `${candidate.full_name} · 奖学金候选`,
    subtitle: `${candidate.student_no} · ${candidate.class_code || candidate.class_name || ""}`,
    body: html`
      <div class="stack">
        <div class="stat-strip">
          <div><span>平均分</span><strong>${formatScore(candidate.average_score, 2)}</strong></div>
          <div><span>已修课程</span><strong>${candidate.total_courses}</strong></div>
          <div><span>不及格课程</span><strong>${candidate.failed_courses}</strong></div>
        </div>
        <dl class="description-list">
          <div class="description-item"><dt>学号</dt><dd class="mono">${candidate.student_no}</dd></div>
          <div class="description-item"><dt>姓名</dt><dd>${candidate.full_name}</dd></div>
          <div class="description-item span-all"><dt>行政班级</dt><dd>${klass.class_name}（${klass.class_code}）</dd></div>
        </dl>
        <div class="callout success">${icon("check-circle", 16)}<div>该学生达到后端当前配置的奖学金平均分阈值，且没有不及格课程。候选资格仅作提醒，最终评定以学校评审结果为准。</div></div>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

function buildBandsChart({ title, subtitle, bands, gradedCount, emptyText = "当前学期暂无已发布成绩。" }) {
  const list = bands ?? [];
  return createChartCard({
    title,
    subtitle,
    modes: ["bar", "pie", "table"],
    labels: { bar: "柱状图", pie: "环形图", table: "分数段表" },
    defaultMode: "bar",
    height: "short",
    empty: !list.length || list.every((band) => Number(band.count) === 0),
    emptyTitle: "暂无成绩分布",
    emptyDescription: emptyText,
    buildOption: (mode) => {
      const items = list.map((band) => ({ name: band.label, value: Number(band.count) || 0 }));
      if (mode === "pie") return buildPieOption({ items, donut: true, name: "人数" });
      return buildBarOption({ categories: list.map((band) => band.label), values: list.map((band) => Number(band.count) || 0), name: "人数", showValue: true });
    },
    table: {
      columns: [
        { label: "分数段", render: (row) => row.label },
        { label: "最低分", className: "numeric", render: (row) => formatScore(row.min_score, 2) },
        { label: "最高分", className: "numeric", render: (row) => formatScore(row.max_score, 2) },
        { label: "人数", className: "numeric", render: (row) => row.count },
        { label: "占比", className: "numeric", render: (row) => (gradedCount ? formatPercent(Number(row.count) / Number(gradedCount), 1) : "—") },
      ],
      rows: list,
      rowKey: (row) => row.label,
    },
  });
}

function csvCell(value) {
  const text = String(value ?? "");
  return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

async function downloadCsv(filename, headers, rows) {
  const lines = [headers.map(csvCell).join(","), ...rows.map((row) => row.map(csvCell).join(","))];
  return saveTextFile({ filename, content: `\ufeff${lines.join("\r\n")}\r\n` });
}

export async function render(ctx) {
  const { app } = ctx;
  const classId = Number(ctx.params.classId);
  const classesPage = await app.api.read("counselor", "list_classes", { page: { page: 1, page_size: 100 } }, { force: true });
  const klass = (classesPage.items ?? []).find((item) => Number(item.class_id) === classId);
  if (!klass) {
    throw new ApiError({ message: "班级不存在，或不属于当前辅导员负责范围。", status: 404, code: "NOT_FOUND", kind: "not_found" });
  }
  let semester = app.session.semester;
  if (!semester) {
    try {
      semester = await app.api.call("admin", "get_current_semester", {});
      app.session.setSemester(semester);
    } catch {
      semester = null;
    }
  }
  const semesterId = semester?.semester_id;
  const noSemesterHtml = html`
    <div class="callout warning">
      ${icon("warning", 16)}
      <div>系统中尚未设置当前学期，这项班级统计暂不可用。请联系教务管理员设置当前学期后刷新页面。</div>
    </div>
  `;
  let currentQuery = { ...ctx.query };
  let activeTab = TABS.some((tab) => tab.key === currentQuery.tab) ? currentQuery.tab : ctx.node.state.classTab || "students";
  if (!TABS.some((tab) => tab.key === activeTab)) activeTab = "students";
  let tabToken = 0;
  let activeChart = null;

  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Assigned class</span>
        <h1 class="page-title">班级详情</h1>
        <p class="page-desc">查看负责班级的学生名单、成绩统计、学业预警、奖学金候选与综合报表。这里展示的数据仅限当前学期与你负责的班级。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-back-classes>${icon("arrow-left", 15)}返回负责班级</button>
        <button class="btn btn-primary" type="button" data-class-ai-summary>${icon("activity", 15)}AI 班级学情总结</button>
      </div>
    </div>
    <section class="detail-hero">
      <div class="detail-hero-main">
        <div class="detail-hero-kicker">
          <span class="course-code">${klass.class_code}</span>
          ${statusBadge(klass.status)}
          <span class="tag">${semester?.semester_code || "当前学期"}</span>
        </div>
        <h2>${klass.class_name}</h2>
        <p>${klass.college_name || "学院待完善"} · ${klass.major_name || "专业待完善"} · ${klass.grade_year} 级 · 辅导员 ${klass.counselor_name || "待分配"}</p>
      </div>
      <div class="stat-strip" style="flex:0 1 420px">
        <div><span>年级</span><strong style="font-size:17px">${klass.grade_year} 级</strong></div>
        <div><span>预计毕业</span><strong>${klass.expected_graduation_year ?? klass.grade_year + 4}</strong></div>
        <div><span>班级状态</span><strong style="font-size:15px">${statusLabel(klass.status)}</strong></div>
      </div>
    </section>
    <section class="card">
      <div class="tabs" role="tablist" aria-label="班级功能">
        ${TABS.map(
          (tab) => html`
            <button class="tab-btn ${tab.key === activeTab ? "active" : ""}" type="button" role="tab" aria-selected="${tab.key === activeTab}" data-class-tab="${tab.key}">
              ${icon(tab.icon, 15)}${tab.label}
            </button>
          `,
        )}
      </div>
      <div class="card-body" data-class-tab-body></div>
    </section>
  `);
  const body = root.querySelector("[data-class-tab-body]");
  const tabButtons = [...root.querySelectorAll("[data-class-tab]")];
  root.querySelector("[data-back-classes]").addEventListener("click", () => ctx.navigate("counselor.classes"));
  root.querySelector("[data-class-ai-summary]").addEventListener("click", () => {
    if (!semesterId) {
      toast.info("暂无当前学期", "请先由教务管理员设置当前学期，再生成 AI 班级学情总结。");
      return;
    }
    openAiSummaryDialog({
      app,
      audience: "counselor",
      payload: { class_id: classId, semester_id: semesterId },
      title: "AI 班级学情总结",
      subtitle: `${klass.class_name} · ${semester?.semester_code || "当前学期"}`,
    }).catch((error) => app.handleActionError(error));
  });

  const activateButtons = (tabKey) => {
    tabButtons.forEach((button) => {
      const active = button.dataset.classTab === tabKey;
      button.classList.toggle("active", active);
      button.setAttribute("aria-selected", String(active));
    });
  };
  root.querySelector(".tabs").addEventListener("click", (event) => {
    const button = event.target.closest("[data-class-tab]");
    if (!button) return;
    const next = button.dataset.classTab;
    if (next === activeTab) return;
    activeTab = next;
    ctx.node.state.classTab = next;
    currentQuery = { tab: next };
    ctx.setQuery(currentQuery);
    activateButtons(next);
    renderTab();
  });

  const clearChart = () => {
    activeChart?.destroy();
    activeChart = null;
  };
  ctx.onCleanup(() => {
    tabToken += 1;
    clearChart();
  });

  function setChart(host, chart) {
    clearChart();
    host.replaceWith(chart.element);
    activeChart = chart;
  }

  async function renderStudents(token) {
    const page = Math.max(1, Number(currentQuery.students_page) || 1);
    const pageSize = 15;
    const result = await app.api.read("counselor", "list_class_students", { class_id: classId, page: { page, page_size: pageSize } }, { force: true });
    if (token !== tabToken) return;
    const totalPages = Math.max(1, Math.ceil((result.total ?? 0) / (result.page_size ?? pageSize)));
    if (page > totalPages) {
      currentQuery = { ...currentQuery, students_page: String(totalPages) };
      ctx.setQuery(currentQuery);
      return renderStudents(token);
    }
    const host = document.createElement("div");
    host.className = "stack";
    host.innerHTML = renderHtml(html`
      <div class="grade-toolbar">
        <div class="grade-legend">共 ${result.total} 名学生 · 第 ${result.page} / ${totalPages} 页</div>
        <button class="btn btn-secondary btn-sm" type="button" data-class-tab-refresh>${icon("refresh", 14)}刷新名单</button>
      </div>
      <div data-class-students-table></div>
    `);
    const tableHost = host.querySelector("[data-class-students-table]");
    tableHost.appendChild(
      renderDataTable({
        columns: [
          {
            label: "学生",
            render: (row) => html`
              <div class="table-primary">
                <span class="table-avatar">${Array.from(row.full_name || "学")[0]}</span>
                <div><span class="cell-main">${row.full_name}</span><span class="cell-sub mono">${row.student_no}</span></div>
              </div>
            `,
          },
          { label: "专业", render: (row) => row.major_name || "—" },
          { label: "班级", render: (row) => row.class_name || row.class_code || "—" },
          { label: "入学年份", className: "numeric", render: (row) => row.admission_year },
          { label: "学籍状态", render: (row) => statusBadge(row.study_status) },
          { label: "档案状态", render: (row) => statusBadge(row.status) },
        ],
        rows: result.items ?? [],
        rowKey: (row) => row.student_id,
        onRowClick: openStudentDrawer,
        emptyTitle: "班级暂无学生",
        emptyDescription: "只有当前仍在班级中且档案正常的学生会显示在名单中。",
      }),
    );
    tableHost.appendChild(
      renderTableFooter({
        page: result.page,
        pageSize: result.page_size,
        total: result.total,
        onChange: (next) => {
          currentQuery = { ...currentQuery, students_page: String(next) };
          ctx.setQuery(currentQuery);
          renderTab();
        },
      }),
    );
    host.querySelector("[data-class-tab-refresh]").addEventListener("click", () => renderTab());
    body.replaceChildren(host);
  }

  async function renderStats(token) {
    if (!semesterId) {
      body.innerHTML = renderHtml(noSemesterHtml);
      return;
    }
    const stats = await app.api.read("counselor", "class_grade_statistics", { class_id: classId, semester_id: semesterId }, { force: true });
    if (token !== tabToken) return;
    const host = document.createElement("div");
    host.className = "stack";
    host.innerHTML = renderHtml(html`
      <div class="callout">${icon("info", 16)}<div>统计范围为 ${klass.class_name} 在当前学期已发布成绩的课程；平均分、及格率与分数段口径均以后端规则为准。</div></div>
      <div class="kpi-grid">
        ${kpiCard({ label: "班级学生", value: stats.student_count, unit: "人", iconName: "users", tone: "primary", foot: `已出分 ${stats.graded_count} 人` })}
        ${kpiCard({ label: "平均成绩", value: stats.average_score === null ? "—" : formatScore(stats.average_score, 1), iconName: "trend-up", tone: "accent", foot: "已发布成绩平均分" })}
        ${kpiCard({ label: "最高分", value: stats.maximum_score === null ? "—" : formatScore(stats.maximum_score, 1), iconName: "activity", tone: "purple", foot: "已发布成绩最高值" })}
        ${kpiCard({ label: "最低分", value: stats.minimum_score === null ? "—" : formatScore(stats.minimum_score, 1), iconName: "chart", tone: "warning", foot: "已发布成绩最低值" })}
        ${kpiCard({ label: "及格率", value: formatPercent(stats.pass_rate, 1), iconName: "check-circle", tone: "success", foot: "达到及格线及以上的比例" })}
      </div>
      <div data-class-stats-chart></div>
    `);
    const chart = buildBandsChart({
      title: "班级分数段分布",
      subtitle: `${klass.class_name} · 已发布成绩 ${stats.graded_count} 门次`,
      bands: stats.bands,
      gradedCount: stats.graded_count,
    });
    setChart(host.querySelector("[data-class-stats-chart]"), chart);
    body.replaceChildren(host);
  }

  async function renderWarnings(token) {
    if (!semesterId) {
      body.innerHTML = renderHtml(noSemesterHtml);
      return;
    }
    const page = Math.max(1, Number(currentQuery.warnings_page) || 1);
    const pageSize = 12;
    const result = await app.api.read("counselor", "warning_students", { class_id: classId, semester_id: semesterId, page: { page, page_size: pageSize } }, { force: true });
    if (token !== tabToken) return;
    const totalPages = Math.max(1, Math.ceil((result.total ?? 0) / (result.page_size ?? pageSize)));
    if (page > totalPages) {
      currentQuery = { ...currentQuery, warnings_page: String(totalPages) };
      ctx.setQuery(currentQuery);
      return renderWarnings(token);
    }
    const host = document.createElement("div");
    host.className = "stack";
    host.innerHTML = renderHtml(html`
      <div class="callout warning">${icon("warning", 16)}<div>预警名单由后端依据平均分与不及格课程数阈值生成：平均分偏低或不及格课程达到阈值均会列入。点击学生行可下钻查看详情。</div></div>
      <div class="grade-toolbar">
        <div class="grade-legend">共 ${result.total} 名预警学生</div>
        <button class="btn btn-secondary btn-sm" type="button" data-class-tab-refresh>${icon("refresh", 14)}刷新名单</button>
      </div>
      <div data-class-warnings-table></div>
    `);
    const tableHost = host.querySelector("[data-class-warnings-table]");
    const rows = result.items ?? [];
    tableHost.appendChild(
      renderDataTable({
        columns: [
          { label: "学生", render: (row) => html`<span class="cell-main">${row.full_name}</span><span class="cell-sub mono">${row.student_no}${row.class_code ? ` · ${row.class_code}` : ""}</span>` },
          { label: "平均分", className: "numeric", render: (row) => scoreHtml(row.average_score) },
          { label: "不及格课程", className: "numeric", render: (row) => html`<span class="text-danger" style="font-weight:650">${row.failed_courses}</span> / ${row.total_courses}` },
          { label: "预警等级", render: (row) => statusBadge(row.warning_level) },
          { label: "预警原因", render: (row) => html`<span class="text-small text-2">${(row.reasons ?? []).join("；") || "达到预警阈值"}</span>` },
          { label: "操作", className: "actions-cell", render: () => html`<button class="btn btn-ghost btn-sm" type="button" data-warning-detail>${icon("eye", 14)}详情</button>` },
        ],
        rows,
        rowKey: (row) => row.student_id,
        onRowClick: (row) => openWarningDrawer(row, klass),
        emptyTitle: "暂无学业预警学生",
        emptyDescription: "当前学期负责班级中没有学生触发预警阈值。",
      }),
    );
    tableHost.addEventListener("click", (event) => {
      const button = event.target.closest("[data-warning-detail]");
      if (!button) return;
      const tr = button.closest("tr[data-row-index]");
      const warning = rows[Number(tr?.dataset.rowIndex)];
      if (warning) openWarningDrawer(warning, klass);
    });
    tableHost.appendChild(
      renderTableFooter({
        page: result.page,
        pageSize: result.page_size,
        total: result.total,
        onChange: (next) => {
          currentQuery = { ...currentQuery, warnings_page: String(next) };
          ctx.setQuery(currentQuery);
          renderTab();
        },
      }),
    );
    host.querySelector("[data-class-tab-refresh]").addEventListener("click", () => renderTab());
    body.replaceChildren(host);
  }

  async function exportCandidates() {
    if (!semesterId) return;
    try {
      const all = await app.api.read("counselor", "scholarship_candidates", { class_id: classId, semester_id: semesterId, page: { page: 1, page_size: 200 } }, { force: true });
      const rows = all.items ?? [];
      if (!rows.length) {
        toast.info("暂无可导出内容", "当前班级没有奖学金候选学生。");
        return;
      }
      const saved = await downloadCsv(
        `${klass.class_code}-${semester?.semester_code || "current"}-奖学金候选.csv`,
        ["序号", "学号", "姓名", "行政班级", "平均分", "已修课程数", "不及格课程数"],
        rows.map((row, index) => [index + 1, row.student_no, row.full_name, row.class_code || klass.class_code, formatScore(row.average_score, 2), row.total_courses, row.failed_courses]),
      );
      if (saved?.cancelled) return;
      if (!saved?.ok) {
        toast.error("导出失败", saved?.message || "无法保存候选名单 CSV 文件。");
        return;
      }
      toast.success("候选名单已导出", saved.path ? `已保存到 ${saved.path}，共 ${rows.length} 条候选记录。` : `已生成 CSV 文件，共 ${rows.length} 条候选记录。`);
    } catch (error) {
      toast.error(error);
    }
  }

  async function renderScholarships(token) {
    if (!semesterId) {
      body.innerHTML = renderHtml(noSemesterHtml);
      return;
    }
    const page = Math.max(1, Number(currentQuery.scholarships_page) || 1);
    const pageSize = 12;
    const result = await app.api.read("counselor", "scholarship_candidates", { class_id: classId, semester_id: semesterId, page: { page, page_size: pageSize } }, { force: true });
    if (token !== tabToken) return;
    const totalPages = Math.max(1, Math.ceil((result.total ?? 0) / (result.page_size ?? pageSize)));
    if (page > totalPages) {
      currentQuery = { ...currentQuery, scholarships_page: String(totalPages) };
      ctx.setQuery(currentQuery);
      return renderScholarships(token);
    }
    const host = document.createElement("div");
    host.className = "stack";
    host.innerHTML = renderHtml(html`
      <div class="grade-toolbar">
        <div class="grade-legend">共 ${result.total} 名候选学生 · 依据后端阈值与无不及格条件</div>
        <div class="btn-group">
          <button class="btn btn-secondary btn-sm" type="button" data-class-tab-refresh>${icon("refresh", 14)}刷新名单</button>
          <button class="btn btn-primary btn-sm" type="button" data-export-candidates ${result.total ? "" : "disabled"}>${icon("download", 14)}导出 CSV</button>
        </div>
      </div>
      <div data-class-candidates-table></div>
    `);
    const rows = result.items ?? [];
    const tableHost = host.querySelector("[data-class-candidates-table]");
    tableHost.appendChild(
      renderDataTable({
        columns: [
          { label: "学生", render: (row) => html`<span class="cell-main">${row.full_name}</span><span class="cell-sub mono">${row.student_no}${row.class_code ? ` · ${row.class_code}` : ""}</span>` },
          { label: "平均分", className: "numeric", render: (row) => html`<span style="font-weight:650;color:var(--success)">${formatScore(row.average_score, 2)}</span>` },
          { label: "已修课程", className: "numeric", render: (row) => row.total_courses },
          { label: "不及格课程", className: "numeric", render: (row) => row.failed_courses },
          { label: "操作", className: "actions-cell", render: () => html`<button class="btn btn-ghost btn-sm" type="button" data-candidate-detail>${icon("eye", 14)}详情</button>` },
        ],
        rows,
        rowKey: (row) => row.student_id,
        onRowClick: (row) => openCandidateDrawer(row, klass),
        emptyTitle: "暂无奖学金候选学生",
        emptyDescription: "当前班级中没有学生同时满足平均分阈值与无不及格课程条件。",
      }),
    );
    tableHost.addEventListener("click", (event) => {
      const button = event.target.closest("[data-candidate-detail]");
      if (!button) return;
      const tr = button.closest("tr[data-row-index]");
      const candidate = rows[Number(tr?.dataset.rowIndex)];
      if (candidate) openCandidateDrawer(candidate, klass);
    });
    tableHost.appendChild(
      renderTableFooter({
        page: result.page,
        pageSize: result.page_size,
        total: result.total,
        onChange: (next) => {
          currentQuery = { ...currentQuery, scholarships_page: String(next) };
          ctx.setQuery(currentQuery);
          renderTab();
        },
      }),
    );
    host.querySelector("[data-class-tab-refresh]").addEventListener("click", () => renderTab());
    host.querySelector("[data-export-candidates]").addEventListener("click", (event) => {
      const button = event.currentTarget;
      button.disabled = true;
      button.classList.add("is-loading");
      exportCandidates().finally(() => {
        if (button.isConnected) {
          button.disabled = false;
          button.classList.remove("is-loading");
        }
      });
    });
    body.replaceChildren(host);
  }

  async function renderReport(token) {
    if (!semesterId) {
      body.innerHTML = renderHtml(noSemesterHtml);
      return;
    }
    const report = await app.api.read("counselor", "class_report", { class_id: classId, semester_id: semesterId }, { force: true });
    if (token !== tabToken) return;
    const host = document.createElement("div");
    host.className = "stack";
    host.innerHTML = renderHtml(html`
      <div class="callout">${icon("clipboard", 16)}<div>班级报表汇总当前学期已发布成绩的平均分、及格率、分数段、预警人数与奖学金候选人数，统计口径以后端为准。</div></div>
      <div class="kpi-grid">
        ${kpiCard({ label: "班级学生", value: report.student_count, unit: "人", iconName: "users", tone: "primary", foot: `已出分 ${report.graded_count} 人次` })}
        ${kpiCard({ label: "班级平均分", value: report.average_score === null ? "—" : formatScore(report.average_score, 1), iconName: "chart", tone: "accent", foot: "已发布成绩" })}
        ${kpiCard({ label: "及格率", value: formatPercent(report.pass_rate, 1), iconName: "check-circle", tone: "success", foot: "达到及格线及以上的比例" })}
        ${kpiCard({ label: "预警学生", value: report.warning_count, unit: "人", iconName: "warning", tone: report.warning_count ? "warning" : "success", foot: "触发后端预警规则" })}
        ${kpiCard({ label: "奖学金候选", value: report.scholarship_candidate_count, unit: "人", iconName: "trend-up", tone: "purple", foot: "达到候选条件" })}
      </div>
      <div data-class-report-chart></div>
    `);
    const chart = buildBandsChart({
      title: "班级成绩分布",
      subtitle: `${klass.class_name} · ${semester?.semester_code || "当前学期"} · 已发布成绩 ${report.graded_count} 门次`,
      bands: report.bands,
      gradedCount: report.graded_count,
    });
    setChart(host.querySelector("[data-class-report-chart]"), chart);
    body.replaceChildren(host);
  }

  async function renderTab() {
    const token = ++tabToken;
    clearChart();
    body.innerHTML = renderHtml(html`<div class="loading-panel" style="padding-top:6px">${tableSkeleton(6, 5)}</div>`);
    try {
      if (activeTab === "students") await renderStudents(token);
      else if (activeTab === "stats") await renderStats(token);
      else if (activeTab === "warnings") await renderWarnings(token);
      else if (activeTab === "scholarships") await renderScholarships(token);
      else if (activeTab === "report") await renderReport(token);
    } catch (error) {
      if (token !== tabToken) return;
      body.replaceChildren(renderErrorPanel(error, { onRetry: () => renderTab() }));
    }
  }

  await renderTab();
  return root;
}
