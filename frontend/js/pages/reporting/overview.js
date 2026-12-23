import { html, renderHtml } from "../../core/dom.js";
import { formatNumber, formatPercent } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { kpiCard } from "../../components/kpi-card.js";
import { createChartCard } from "../../components/chart-card.js";
import { buildBarOption } from "../../charts/chart-registry.js";
import { getReportContext } from "./report-kit.js";

const REPORT_LINKS = [
  ["reporting.enrollment", "enrollment", "选课报表", "查看各教学班容量、已选人数、退课人数与选课饱和度。"],
  ["reporting.saturation", "trend-up", "课程饱和度", "识别接近满员或已满员的教学班，辅助容量调整。"],
  ["reporting.teaching", "users", "教师授课报表", "查看教师承担的教学角色、工作量、班级规模和排课数。"],
  ["reporting.workload", "activity", "教师工作量", "按教师汇总教学班数、总工作量学时与总选课人数。"],
  ["reporting.rooms", "school", "教室占用统计", "查看各教室的每周已排节次、可用节次与利用率。"],
  ["reporting.top", "trend-up", "Top N 课程", "按总选课人数排行查看最受欢迎的课程。"],
  ["reporting.exports", "download", "导出任务", "查看后端生成的报表 CSV 导出任务与文件路径。"],
];

export async function render(ctx) {
  const { app } = ctx;
  const rc = await getReportContext(ctx);
  const semesterId = rc.semester?.semester_id;
  const reads = semesterId
    ? await Promise.allSettled([
        app.api.read("reporting", "enrollment_report", { semester_id: semesterId, page: { page: 1, page_size: 100 } }),
        app.api.read("reporting", "course_saturation", { semester_id: semesterId, page: { page: 1, page_size: 100 } }),
        app.api.read("reporting", "teacher_workload", { semester_id: semesterId, page: { page: 1, page_size: 100 } }),
        app.api.read("reporting", "room_utilization", { semester_id: semesterId, page: { page: 1, page_size: 100 } }),
      ])
    : [];
  const val = (index) => (reads[index]?.status === "fulfilled" ? reads[index].value : null);
  const enrollment = val(0);
  const saturation = val(1);
  const workload = val(2);
  const rooms = val(3);
  const hasPartial = reads.some((item) => item.status === "rejected");
  const enrolledTotal = (enrollment?.items ?? []).reduce((total, row) => total + Number(row.enrolled_count || 0), 0);
  const saturationTop = [...(saturation?.items ?? [])]
    .sort((a, b) => Number(b.saturation_rate) - Number(a.saturation_rate))
    .slice(0, 8);
  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Reporting center</span>
        <h1 class="page-title">报表总览</h1>
        <p class="page-desc">从选课、课程饱和度、教师授课与工作量、教室占用等维度了解教学运行情况。所有统计均可切换图表或表格并导出 CSV。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-open-task-center>${icon("inbox", 15)}任务中心</button>
        <button class="btn btn-secondary" type="button" data-overview-refresh>${icon("refresh", 15)}刷新概览</button>
      </div>
    </div>
    ${!semesterId ? html`<div class="callout warning">${icon("warning", 16)}<div>系统中尚未设置当前学期。报表总览的统计卡片暂不可用，请联系教务管理员设置当前学期。</div></div>` : ""}
    ${semesterId && hasPartial ? html`<div class="callout warning">${icon("warning", 16)}<div>部分统计接口暂时无法加载，以下指标可能不完整。</div></div>` : ""}
    <section class="hero-card">
      <div class="hero-main">
        <div class="hero-kicker">${icon("chart", 14)} ${rc.semester?.semester_code || "当前学期未设置"}</div>
        <h2>用数据看清教学运行，用报表支持管理决策。</h2>
        <p>报表口径全部来自后端 Reporting 门面或管理门面的统计接口，不在前端重复聚合。点击下方报表卡片进入详细分析，表格与图表共享同一份查询结果。</p>
        <div class="hero-meta">
          <span>${icon("layers", 14)}教学班 ${enrollment?.total ?? "—"}</span>
          <span>${icon("users", 14)}本页已选 ${formatNumber(enrolledTotal)} 人次</span>
          <span>${icon("activity", 14)}教师 ${workload?.total ?? "—"} 人 · 教室 ${rooms?.total ?? "—"} 间</span>
        </div>
      </div>
      <div class="hero-actions">
        <button class="btn btn-secondary" type="button" data-go="reporting.enrollment">${icon("chart", 15)}进入选课报表</button>
        <button class="btn btn-secondary" type="button" data-go="reporting.saturation">${icon("trend-up", 15)}查看课程饱和度</button>
      </div>
    </section>
    <div class="kpi-grid">
      ${kpiCard({ label: "教学班", value: enrollment?.total ?? "—", unit: "个", iconName: "layers", tone: "primary", foot: "当前学期选课报表范围" })}
      ${kpiCard({ label: "已选人次", value: formatNumber(enrolledTotal), unit: "人次", iconName: "users", tone: "accent", foot: "本页教学班已选人数合计" })}
      ${kpiCard({ label: "授课教师", value: workload?.total ?? "—", unit: "人", iconName: "activity", tone: "purple", foot: "教师工作量报表范围" })}
      ${kpiCard({ label: "教室", value: rooms?.total ?? "—", unit: "间", iconName: "school", tone: "success", foot: "教室占用统计范围" })}
    </div>
    ${semesterId ? html`<div data-overview-chart></div>` : ""}
    <div class="report-overview-grid">
      ${REPORT_LINKS.map(
        ([route, iconName, title, desc]) => html`
          <button class="report-link-card" type="button" data-go="${route}">
            <div class="report-link-head"><span class="report-link-icon">${icon(iconName, 19)}</span><span class="report-link-arrow">${icon("arrow-right", 18)}</span></div>
            <div><strong>${title}</strong><p>${desc}</p></div>
          </button>
        `,
      )}
    </div>
  `);
  root.querySelectorAll("[data-go]").forEach((button) => button.addEventListener("click", () => ctx.navigate(button.dataset.go)));
  root.querySelector("[data-open-task-center]").addEventListener("click", () => app.taskCenter.open());
  root.querySelector("[data-overview-refresh]").addEventListener("click", () => ctx.refresh());

  const chartHost = root.querySelector("[data-overview-chart]");
  if (chartHost) {
    const chart = createChartCard({
      title: "课程饱和度 Top 8",
      subtitle: "当前学期全部教学班 · 点击柱条进入课程饱和度报表",
      modes: ["bar", "table"],
      labels: { bar: "饱和度", table: "明细表" },
      empty: saturationTop.length === 0,
      emptyTitle: "暂无课程饱和度数据",
      emptyDescription: "当前学期尚未创建教学班或暂无容量数据。",
      height: "short",
      buildOption: () =>
        buildBarOption({
          categories: saturationTop.map((row) => `${row.course_code}·${row.section_no}班`).reverse(),
          values: saturationTop.map((row) => Number((Number(row.saturation_rate) * 100).toFixed(1))).reverse(),
          name: "饱和度",
          horizontal: true,
          showValue: true,
          max: 100,
          axisFormatter: (value) => `${value}%`,
        }),
      table: {
        columns: [
          { label: "课程", render: (row) => html`<span class="cell-main">${row.course_name}</span><span class="cell-sub mono">${row.course_code} · ${row.section_no} 班</span>` },
          { label: "已选 / 容量", className: "numeric", render: (row) => `${row.enrolled_count} / ${row.capacity}` },
          { label: "饱和度", className: "numeric", render: (row) => formatPercent(row.saturation_rate, 1) },
        ],
        rows: saturationTop,
        rowKey: (row) => row.offering_id,
      },
      onItemClick: () => ctx.navigate("reporting.saturation"),
    });
    chartHost.replaceWith(chart.element);
    ctx.onCleanup(() => chart.destroy());
  }
  return root;
}
