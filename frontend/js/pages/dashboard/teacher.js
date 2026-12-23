import { html, renderHtml } from "../../core/dom.js";
import { formatNumber, formatPercent, formatScore, periodLabel, semesterLabel, weekdayLabel } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { kpiCard } from "../../components/kpi-card.js";
import { emptyState } from "../../components/empty-state.js";
import { statusBadge } from "../../components/status-badge.js";
import { createChartCard } from "../../components/chart-card.js";
import { buildBarOption } from "../../charts/chart-registry.js";

function greeting(hour) {
  if (hour < 6) return "夜深了";
  if (hour < 12) return "上午好";
  if (hour < 14) return "中午好";
  if (hour < 18) return "下午好";
  return "晚上好";
}

export async function render(ctx) {
  const { app } = ctx;
  const [timetableResult, offeringsResult] = await Promise.allSettled([
    app.api.read("teacher", "timetable", {}),
    app.api.read("teacher", "list_offerings", { page: { page: 1, page_size: 100 } }),
  ]);
  if (timetableResult.status === "rejected" && offeringsResult.status === "rejected") throw offeringsResult.reason;
  const timetable = timetableResult.status === "fulfilled" ? timetableResult.value ?? [] : [];
  const allOfferings = offeringsResult.status === "fulfilled" ? offeringsResult.value?.items ?? [] : [];
  if (!app.session.semester) {
    const firstEntry = timetable[0];
    if (firstEntry?.semester_code) {
      app.session.setSemester({ semester_id: firstEntry.semester_id, semester_code: firstEntry.semester_code });
    }
  }
  const activeOfferings = allOfferings.filter((item) => ["open", "closed"].includes(item.status));
  const detailReads = await Promise.allSettled(
    activeOfferings.flatMap((offering) => [
      app.api.read("teacher", "grade_statistics", { offering_id: offering.offering_id }),
      app.api.read("teacher", "roster", { offering_id: offering.offering_id, page: { page: 1, page_size: 200 } }),
    ]),
  );
  const statsByOffering = new Map();
  const rosterByOffering = new Map();
  activeOfferings.forEach((offering, index) => {
    const statResult = detailReads[index * 2];
    const rosterResult = detailReads[index * 2 + 1];
    if (statResult?.status === "fulfilled") statsByOffering.set(offering.offering_id, statResult.value);
    if (rosterResult?.status === "fulfilled") rosterByOffering.set(offering.offering_id, rosterResult.value);
  });

  const studentTotal = activeOfferings.reduce((total, item) => total + (Number(item.enrolled_count) || 0), 0);
  let ungraded = 0;
  let submitted = 0;
  for (const roster of rosterByOffering.values()) {
    for (const row of roster.items ?? []) {
      if (row.enrollment_status !== "enrolled") continue;
      if (row.grade_status === null || row.grade_status === undefined || row.final_score === null || row.final_score === undefined) ungraded += 1;
      else if (row.grade_status === "submitted") submitted += 1;
    }
  }
  const pendingTotal = ungraded + submitted;
  const gradedOfferings = activeOfferings.filter((item) => (statsByOffering.get(item.offering_id)?.graded_count ?? 0) > 0);
  const chartRows = gradedOfferings.map((offering) => {
    const stats = statsByOffering.get(offering.offering_id);
    return {
      offering_id: offering.offering_id,
      label: `${offering.course_name} ${offering.section_no}班`,
      course_name: offering.course_name,
      average_score: stats?.average_score ?? null,
      pass_rate: stats?.pass_rate ?? 0,
      graded_count: stats?.graded_count ?? 0,
      student_count: stats?.student_count ?? 0,
    };
  });
  const today = new Date();
  const todayWeekday = today.getDay() === 0 ? 7 : today.getDay();
  const todayClasses = timetable
    .filter((entry) => Number(entry.weekday) === todayWeekday)
    .sort((a, b) => Number(a.start_period) - Number(b.start_period));
  const teacherName = allOfferings.find((item) => item.primary_teacher_name)?.primary_teacher_name || app.session.user?.username || "老师";
  const semesterText = app.session.semester?.semester_code || allOfferings[0]?.semester_code || "当前学期";
  const partialIssue = timetableResult.status === "rejected" || offeringsResult.status === "rejected" || detailReads.some((item) => item.status === "rejected");
  const overviewOfferings = [...allOfferings].sort((a, b) => String(b.semester_code ?? "").localeCompare(String(a.semester_code ?? ""))).slice(0, 6);

  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Faculty workspace</span>
        <h1 class="page-title">${greeting(today.getHours())}，${teacherName} 老师</h1>
        <p class="page-desc">查看当前学期的教学班、待处理成绩和今日授课安排。你可以从这里快速进入成绩录入与统计分析。</p>
      </div>
    </div>
    ${partialIssue
      ? html`<div class="callout warning">${icon("warning", 16)}<div>部分教学班的名单或统计暂时无法加载，相关数字可能不完整。可以刷新页面重试。</div></div>`
      : ""}
    <section class="hero-card">
      <div class="hero-main">
        <div class="hero-kicker">${icon("users", 14)} ${semesterText}</div>
        <h2>${teacherName} 老师，教学工作有序推进。</h2>
        <p>当前学期共有 ${activeOfferings.length} 个可操作教学班，${studentTotal} 人次在授学生。请及时完成成绩录入与提交，便于教务锁定与发布。</p>
        <div class="hero-meta">
          <span>${icon("layers", 14)}${allOfferings.length} 个教学班</span>
          <span>${icon("calendar", 14)}${todayClasses.length ? `今日 ${todayClasses.length} 个授课安排` : "今日无授课安排"}</span>
          <span>${icon("clipboard", 14)}${pendingTotal} 项成绩待处理</span>
        </div>
      </div>
      <div class="hero-actions">
        <button class="btn btn-secondary" type="button" data-go-offerings>${icon("layers", 15)}我的教学班</button>
        <button class="btn btn-secondary" type="button" data-go-timetable>${icon("calendar", 15)}我的课表</button>
      </div>
    </section>
    <div class="kpi-grid">
      ${kpiCard({ label: "教学班总数", value: allOfferings.length, unit: "个", iconName: "layers", tone: "primary", foot: `当前学期可操作 ${activeOfferings.length} 个` })}
      ${kpiCard({ label: "在授学生", value: studentTotal, unit: "人次", iconName: "users", tone: "accent", foot: "开放或已关闭教学班" })}
      ${kpiCard({ label: "待处理成绩", value: pendingTotal, unit: "项", iconName: "clipboard", tone: pendingTotal ? "warning" : "success", foot: `未录入 ${ungraded} · 待提交 ${submitted}` })}
      ${kpiCard({ label: "已出分教学班", value: gradedOfferings.length, unit: "个", iconName: "chart", tone: "purple", foot: `共 ${studentTotal} 人次` })}
    </div>
    <div class="grid-2">
      <section class="card">
        <div class="card-header">
          <div><div class="card-title">今日授课</div><div class="card-subtitle">${weekdayLabel(todayWeekday)} · 按节次顺序排列</div></div>
          <button class="btn btn-ghost btn-sm" type="button" data-go-timetable>完整课表 ${icon("arrow-right", 14)}</button>
        </div>
        <div class="card-body">
          ${todayClasses.length
            ? html`
                <div class="dashboard-list">
                  ${todayClasses.map(
                    (entry) => html`
                      <div class="dashboard-item">
                        <div class="dashboard-item-time">${periodLabel(entry.start_period, entry.end_period).replace("第 ", "").replace(" 节", "")}<span>节</span></div>
                        <div class="dashboard-item-main">
                          <div class="dashboard-item-title">${entry.course_name}</div>
                          <div class="dashboard-item-desc">${entry.building} ${entry.room_number} · ${entry.section_no} 班 · ${entry.start_week}–${entry.end_week} 周</div>
                        </div>
                        <span class="tag">${entry.credits ?? "—"} 学分</span>
                      </div>
                    `,
                  )}
                </div>
              `
            : emptyState({ iconName: "calendar", title: "今天没有授课安排", description: "可以在我的课表中查看本周的教学安排。", compact: true })}
        </div>
      </section>
      <div data-teacher-chart></div>
    </div>
    <section class="card">
      <div class="card-header">
        <div><div class="card-title">教学班概览</div><div class="card-subtitle">最近的教学班与成绩统计摘要</div></div>
        <button class="btn btn-ghost btn-sm" type="button" data-go-offerings>查看全部 ${icon("arrow-right", 14)}</button>
      </div>
      <div class="card-body">
        ${overviewOfferings.length
          ? html`
              <div class="stack" style="gap:8px">
                ${overviewOfferings.map((offering) => {
                  const stats = statsByOffering.get(offering.offering_id);
                  return html`
                    <div class="list-row">
                      <span class="list-row-icon">${icon("book", 17)}</span>
                      <div class="list-row-main">
                        <div class="list-row-title">${offering.course_name} <span class="course-code">${offering.course_code}</span> ${statusBadge(offering.status)}</div>
                        <div class="list-row-desc">${offering.section_no} 班 · ${offering.semester_code || "—"} · ${offering.enrolled_count}/${offering.capacity} 人${stats?.average_score != null ? ` · 平均分 ${formatScore(stats.average_score, 1)}` : ""}</div>
                      </div>
                      <button class="btn btn-secondary btn-sm" type="button" data-open-offering="${offering.offering_id}">进入教学班 ${icon("arrow-right", 14)}</button>
                    </div>
                  `;
                })}
              </div>
            `
          : emptyState({ iconName: "layers", title: "暂无教学班", description: "教务完成开课与教师聘任后，你负责的教学班将显示在这里。" })}
      </div>
    </section>
  `);
  root.querySelectorAll("[data-go-offerings]").forEach((button) => button.addEventListener("click", () => ctx.navigate("teacher.offerings")));
  root.querySelectorAll("[data-go-timetable]").forEach((button) => button.addEventListener("click", () => ctx.navigate("teacher.timetable")));
  root.querySelectorAll("[data-open-offering]").forEach((button) =>
    button.addEventListener("click", () => ctx.navigate("teacher.offering", { offeringId: button.dataset.openOffering })),
  );

  const chartHost = root.querySelector("[data-teacher-chart]");
  if (chartHost) {
    const chart = createChartCard({
      title: "各教学班平均分",
      subtitle: "来自教师成绩统计接口，仅显示已有出分成绩的教学班",
      modes: ["bar", "table"],
      labels: { bar: "平均分", table: "统计表" },
      empty: chartRows.length === 0,
      emptyTitle: "暂无成绩统计",
      emptyDescription: "完成成绩录入后，这里会生成班级平均分图表。",
      height: "short",
      buildOption: () =>
        buildBarOption({
          categories: chartRows.map((row) => row.label),
          values: chartRows.map((row) => Number(row.average_score ?? 0)),
          name: "平均分",
          max: 100,
          showValue: true,
        }),
      table: {
        columns: [
          { label: "教学班", render: (row) => row.label },
          { label: "平均分", className: "numeric", render: (row) => formatScore(row.average_score, 1) },
          { label: "及格率", className: "numeric", render: (row) => formatPercent(row.pass_rate, 1) },
        ],
        rows: chartRows,
        rowKey: (row) => row.offering_id,
      },
      onItemClick: (params) => {
        const row = chartRows[params.dataIndex];
        if (row) ctx.navigate("teacher.offering", { offeringId: row.offering_id }, { tab: "stats" });
      },
    });
    chartHost.replaceWith(chart.element);
    ctx.onCleanup(() => chart.destroy());
  }
  return root;
}
