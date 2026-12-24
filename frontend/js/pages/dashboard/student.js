import { html, renderHtml } from "../../core/dom.js";
import {
  formatPercent,
  formatScore,
  periodLabel,
  semesterLabel,
  statusLabel,
  weekdayLabel,
} from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { kpiCard } from "../../components/kpi-card.js";
import { emptyState } from "../../components/empty-state.js";
import { statusBadge } from "../../components/status-badge.js";
import { createChartCard } from "../../components/chart-card.js";
import { buildBarOption } from "../../charts/chart-registry.js";
import { openAiSummaryDialog } from "../common/ai-summary.js";

function greeting(hour) {
  if (hour < 6) return "夜深了";
  if (hour < 12) return "上午好";
  if (hour < 14) return "中午好";
  if (hour < 18) return "下午好";
  return "晚上好";
}

export async function render(ctx) {
  const { app } = ctx;
  const reads = await Promise.allSettled([
    app.api.read("student", "profile", {}),
    app.api.read("student", "selected_courses", { page: { page: 1, page_size: 100 } }),
    app.api.read("student", "grades", { page: { page: 1, page_size: 100 } }),
    app.api.read("student", "timetable", {}),
    app.api.read("student", "available_courses", { page: { page: 1, page_size: 1 } }),
  ]);
  if (reads.every((item) => item.status === "rejected")) throw reads[0].reason;
  const valueOf = (index, fallback) => (reads[index].status === "fulfilled" ? reads[index].value : fallback);
  const profile = valueOf(0, { full_name: app.session.user?.username, student_no: "—", major_name: "—", class_name: "—" });
  const selectedPage = valueOf(1, { items: [], total: 0 });
  const gradesPage = valueOf(2, { items: [], total: 0 });
  const timetable = valueOf(3, []);
  const availablePage = valueOf(4, { total: 0 });
  const readErrors = reads.map((item, index) => (item.status === "rejected" ? ["学籍", "已选课程", "成绩", "课表", "可选课程"][index] : null)).filter(Boolean);

  const selected = selectedPage.items ?? [];
  const activeSelected = selected.filter((item) => ["enrolled", "completed"].includes(item.enrollment_status));
  const graded = (gradesPage.items ?? []).filter((item) => item.final_score !== null && item.final_score !== undefined && item.final_score !== "");
  const scoreNumbers = graded.map((item) => Number(item.final_score)).filter(Number.isFinite);
  const average = scoreNumbers.length ? scoreNumbers.reduce((a, b) => a + b, 0) / scoreNumbers.length : null;
  const credits = activeSelected.reduce((total, item) => total + (Number(item.credits) || 0), 0);
  const passedCount = scoreNumbers.filter((value) => value >= 60).length;
  const passRate = scoreNumbers.length ? passedCount / scoreNumbers.length : null;

  const now = new Date();
  const today = now.getDay() === 0 ? 7 : now.getDay();
  const todayClasses = timetable
    .filter((entry) => Number(entry.weekday) === today)
    .sort((a, b) => Number(a.start_period) - Number(b.start_period));
  const recentGrades = [...graded].slice(0, 6);
  if (!app.session.semester && (timetable[0]?.semester_code || selected[0]?.semester_code)) {
    const sample = timetable[0] ?? selected[0];
    app.session.setSemester({ semester_id: sample.semester_id, semester_code: sample.semester_code });
  }
  const semesterText = app.session.semester?.semester_code || selected[0]?.semester_code || "当前学期";
  const greetingName = profile.full_name || app.session.user?.username || "同学";
  const todayText = new Intl.DateTimeFormat("zh-CN", { dateStyle: "full" }).format(now);

  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Student workspace</span>
        <h1 class="page-title">${greeting(now.getHours())}，${greetingName}</h1>
        <p class="page-desc">${todayText}。这里汇总了你的选课、课表与成绩情况，帮助你快速安排今天的学习。</p>
      </div>
    </div>
    ${readErrors.length
      ? html`<div class="callout warning">${icon("warning", 16)}<div>部分数据暂时无法加载：${readErrors.join("、")}。可以稍后刷新页面重试。</div></div>`
      : ""}
    <section class="hero-card">
      <div class="hero-main">
        <div class="hero-kicker">${icon("book", 14)} ${semesterText}</div>
        <h2>${profile.full_name || "同学"}，今天也要稳步向前。</h2>
        <p>${profile.major_name || "专业信息待完善"}${profile.class_name ? ` · ${profile.class_name}` : ""}${profile.student_no ? ` · 学号 ${profile.student_no}` : ""}</p>
        <div class="hero-meta">
          <span>${icon("users", 14)}${profile.class_name || "暂未分班"}</span>
          <span>${icon("calendar", 14)}${todayClasses.length ? `今日 ${todayClasses.length} 门课程` : "今日暂无课程"}</span>
          ${profile.study_status ? html`<span>${icon("shield", 14)}学籍${statusLabel(profile.study_status)}</span>` : ""}
        </div>
      </div>
      <div class="hero-actions">
        <button class="btn btn-primary" type="button" data-student-ai-summary>${icon("activity", 15)}AI 学情总结</button>
        <button class="btn btn-secondary" type="button" data-go-available>${icon("plus", 15)}浏览可选课程</button>
        <button class="btn btn-secondary" type="button" data-go-timetable>${icon("calendar", 15)}查看完整课表</button>
      </div>
    </section>
    <div class="kpi-grid">
      ${kpiCard({ label: "可选课程", value: availablePage.total ?? 0, unit: "门", iconName: "book", tone: "primary", foot: "当前学期开放教学班" })}
      ${kpiCard({ label: "已选学分", value: formatScore(credits, 1), unit: "学分", iconName: "layers", tone: "accent", foot: `${activeSelected.length} 门在读 / 已完成课程` })}
      ${kpiCard({ label: "平均成绩", value: average === null ? "—" : formatScore(average, 1), iconName: "trend-up", tone: "purple", foot: graded.length ? `基于 ${scoreNumbers.length} 门已出分课程` : "暂无已出分成绩" })}
      ${kpiCard({ label: "及格率", value: passRate === null ? "—" : formatPercent(passRate, 1), iconName: "check-circle", tone: "success", foot: graded.length ? `${passedCount} / ${scoreNumbers.length} 门达到 60 分` : "暂无成绩记录" })}
    </div>
    <div class="dashboard-quick">
      <section class="card">
        <div class="card-header">
          <div><div class="card-title">今日课程</div><div class="card-subtitle">${weekdayLabel(today)} · 按节次顺序排列</div></div>
          <button class="btn btn-ghost btn-sm" type="button" data-go-timetable>查看课表 ${icon("arrow-right", 14)}</button>
        </div>
        <div class="card-body">
          ${todayClasses.length
            ? html`
                <div class="dashboard-list">
                  ${todayClasses.slice(0, 6).map(
                    (entry) => html`
                      <div class="dashboard-item">
                        <div class="dashboard-item-time">${periodLabel(entry.start_period, entry.end_period).replace("第 ", "").replace(" 节", "")}<span>节</span></div>
                        <div class="dashboard-item-main">
                          <div class="dashboard-item-title">${entry.course_name}</div>
                          <div class="dashboard-item-desc">${entry.building} ${entry.room_number} · ${entry.teacher_name || "教师待定"} · ${entry.start_week}–${entry.end_week} 周</div>
                        </div>
                        <span class="tag">${entry.section_no} 班</span>
                      </div>
                    `,
                  )}
                </div>
              `
            : emptyState({ iconName: "calendar", title: "今天没有课程安排", description: "可以查看完整课表，提前安排本周的学习计划。", compact: true })}
        </div>
      </section>
      <section class="card">
        <div class="card-header">
          <div><div class="card-title">快捷入口</div><div class="card-subtitle">常用学生服务</div></div>
        </div>
        <div class="card-body">
          <div class="dashboard-links">
            <button class="dashboard-link" type="button" data-go-available><span>${icon("book", 16)}可选课程</span>${icon("chevron-right", 15)}</button>
            <button class="dashboard-link" type="button" data-go-selected><span>${icon("clipboard", 16)}已选课程与退课</span>${icon("chevron-right", 15)}</button>
            <button class="dashboard-link" type="button" data-go-grades><span>${icon("chart", 16)}我的成绩</span>${icon("chevron-right", 15)}</button>
            <button class="dashboard-link" type="button" data-go-evaluation><span>${icon("edit", 16)}课程评价</span>${icon("chevron-right", 15)}</button>
          </div>
        </div>
      </section>
    </div>
    <div class="grid-2">
      <section class="card">
        <div class="card-header">
          <div><div class="card-title">最近成绩</div><div class="card-subtitle">已出分课程 · 最近 ${recentGrades.length} 条</div></div>
          <button class="btn btn-ghost btn-sm" type="button" data-go-grades>全部成绩 ${icon("arrow-right", 14)}</button>
        </div>
        <div class="card-body">
          ${recentGrades.length
            ? html`
                <div class="stack" style="gap:8px">
                  ${recentGrades.map(
                    (grade) => html`
                      <div class="list-row">
                        <span class="list-row-icon">${icon("chart", 16)}</span>
                        <div class="list-row-main">
                          <div class="list-row-title">${grade.course_name} ${statusBadge(grade.grade_status)}</div>
                          <div class="list-row-desc">${grade.course_code} · ${grade.semester_code || "—"} · ${formatScore(grade.credits, 1)} 学分</div>
                        </div>
                        <strong style="font-family:var(--font-display);font-size:20px;color:${Number(grade.final_score) < 60 ? "var(--danger)" : "var(--text)"}">${formatScore(grade.final_score, 1)}</strong>
                      </div>
                    `,
                  )}
                </div>
              `
            : emptyState({ iconName: "chart", title: "暂无已发布成绩", description: "教师提交并发布成绩后，会显示在这里。", compact: true })}
        </div>
      </section>
      <div data-student-chart></div>
    </div>
  `);

  const go = (route) => ctx.navigate(route);
  root.querySelectorAll("[data-go-available]").forEach((button) => button.addEventListener("click", () => go("student.available-courses")));
  root.querySelectorAll("[data-go-timetable]").forEach((button) => button.addEventListener("click", () => go("student.timetable")));
  root.querySelector("[data-go-selected]")?.addEventListener("click", () => go("student.selected-courses"));
  root.querySelectorAll("[data-go-grades]").forEach((button) => button.addEventListener("click", () => go("student.grades")));
  root.querySelector("[data-go-evaluation]")?.addEventListener("click", () => go("student.evaluation"));
  root.querySelector("[data-student-ai-summary]")?.addEventListener("click", () => {
    openAiSummaryDialog({
      app,
      audience: "student",
      payload: {},
      title: "AI 学情总结",
      subtitle: "基于当前学期已发布的成绩、选课与课表生成",
    }).catch((error) => app.handleActionError(error));
  });

  const chartHost = root.querySelector("[data-student-chart]");
  const chartRows = graded.slice(0, 8);
  if (chartHost) {
    const chart = createChartCard({
      title: "成绩概览",
      subtitle: "最近已出分课程的总评成绩",
      modes: ["bar", "table"],
      defaultMode: "bar",
      labels: { bar: "成绩柱状图", table: "成绩表" },
      empty: chartRows.length === 0,
      emptyTitle: "暂无可视化成绩",
      emptyDescription: "发布成绩后，这里会生成柱状图。",
      height: "short",
      buildOption: () =>
        buildBarOption({
          categories: chartRows.map((item) => item.course_name),
          values: chartRows.map((item) => Number(item.final_score)),
          name: "总评成绩",
          max: 100,
          showValue: true,
        }),
      table: {
        columns: [
          { label: "课程", render: (row) => row.course_name },
          { label: "总评", className: "numeric", render: (row) => formatScore(row.final_score, 1) },
          { label: "绩点", className: "numeric", render: (row) => formatScore(row.grade_point, 2) },
        ],
        rows: chartRows,
        rowKey: (row) => row.grade_id ?? row.offering_id,
      },
      onItemClick: () => go("student.grades"),
    });
    chartHost.replaceWith(chart.element);
    ctx.onCleanup(() => chart.destroy());
  }
  return root;
}
