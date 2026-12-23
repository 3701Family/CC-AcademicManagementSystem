import { html } from "../../core/dom.js";
import { formatPercent, formatScore } from "../../core/formatter.js";
import { kpiCard } from "../../components/kpi-card.js";
import { statusBadge } from "../../components/status-badge.js";
import { buildBarOption } from "../../charts/chart-registry.js";
import { collegeFilter, renderReportPage, semesterFilter } from "./report-kit.js";

function config(facade) {
  return {
    facade,
    method: "course_saturation",
    exportMethod: "export_report",
    reportType: "course_saturation",
    eyebrow: "Reporting center",
    title: "课程饱和度",
    description: "查看当前学期各教学班的已选人数占容量比例，快速识别接近满员或已经满员的课程，为后续排课与容量调整提供依据。",
    pageSize: 12,
    canExport: (rc) => rc.canExport,
    buildFilters: (rc) => [semesterFilter(rc), collegeFilter(rc)],
    columns: [
      { label: "教学班", render: (row) => html`<span class="cell-main">${row.course_name}</span><span class="cell-sub mono">${row.course_code} · ${row.section_no} 班</span>` },
      { label: "开课学院", render: (row) => row.college_name || `#${row.college_id}` },
      { label: "主讲教师", render: (row) => row.primary_teacher_name || "—" },
      { label: "已选 / 容量", className: "numeric", render: (row) => `${row.enrolled_count} / ${row.capacity}` },
      {
        label: "课程饱和度",
        render: (row) => {
          const percent = Number(row.saturation_rate) * 100;
          const tone = percent >= 100 ? "danger" : percent >= 85 ? "warning" : percent >= 70 ? "success" : "";
          return html`
            <div class="progress-row" style="min-width:162px">
              <div class="progress ${tone}"><span style="width:${Math.min(100, percent).toFixed(0)}%"></span></div>
              <span class="progress-value">${formatPercent(row.saturation_rate, 1)}</span>
            </div>
          `;
        },
      },
      { label: "开课状态", render: (row) => statusBadge(row.status) },
    ],
    rowKey: (row) => row.offering_id,
    rowDetail: (row) => ({
      title: `${row.course_name} · ${row.section_no} 班`,
      subtitle: `${row.semester_code || "当前学期"} · ${row.college_name || "学院待完善"}`,
      fields: [
        ["课程代码", row.course_code],
        ["主讲教师", row.primary_teacher_name || "—"],
        ["容量", `${row.capacity} 人`],
        ["已选人数", `${row.enrolled_count} 人`],
        ["剩余名额", `${Math.max(0, Number(row.capacity) - Number(row.enrolled_count))} 人`],
        ["课程饱和度", formatPercent(row.saturation_rate, 2)],
        ["开课状态", statusBadge(row.status)],
      ],
      note: "课程饱和度 = 已选人数 ÷ 容量，由后端统一口径计算；饱和度达到 85% 提示为接近满员，达到 100% 提示为已满员。",
    }),
    summary: (rows, data) => {
      const full = rows.filter((row) => Number(row.saturation_rate) >= 1).length;
      const near = rows.filter((row) => Number(row.saturation_rate) >= 0.85 && Number(row.saturation_rate) < 1).length;
      const totalCapacity = rows.reduce((total, row) => total + Number(row.capacity || 0), 0);
      const totalEnrolled = rows.reduce((total, row) => total + Number(row.enrolled_count || 0), 0);
      return [
        kpiCard({ label: "教学班总数", value: data.total, unit: "个", iconName: "layers", tone: "primary", foot: "当前筛选结果" }),
        kpiCard({ label: "已满 / 超容量", value: full, unit: "个", iconName: "warning", tone: full ? "danger" : "success", foot: "本页饱和度达到 100%" }),
        kpiCard({ label: "接近满员", value: near, unit: "个", iconName: "trend-up", tone: near ? "warning" : "accent", foot: "本页饱和度 85%–99%" }),
        kpiCard({ label: "本页总体饱和度", value: totalCapacity ? formatPercent(totalEnrolled / totalCapacity, 1) : "—", iconName: "chart", tone: "purple", foot: `${totalEnrolled} / ${totalCapacity} 人次` }),
      ];
    },
    chart: (rows) => {
      const clickRows = [...rows].sort((a, b) => Number(b.saturation_rate) - Number(a.saturation_rate)).slice(0, 8);
      return {
        title: "课程饱和度 Top 8",
        subtitle: "当前页数据 · 点击柱条查看教学班详情",
        modes: ["bar", "table"],
        labels: { bar: "饱和度", table: "明细表" },
        clickRows,
        empty: clickRows.length === 0,
        emptyTitle: "暂无可视化饱和度数据",
        emptyDescription: "调整筛选条件后重试。",
        buildOption: () =>
          buildBarOption({
            categories: clickRows.map((row) => `${row.course_code}·${row.section_no}班`).reverse(),
            values: clickRows.map((row) => Number((Number(row.saturation_rate) * 100).toFixed(1))).reverse(),
            name: "饱和度",
            horizontal: true,
            showValue: true,
            max: 100,
            axisFormatter: (value) => `${value}%`,
          }),
      };
    },
    exportPayload: (query) => ({
      report_type: "course_saturation",
      semester_id: Number(query.semester_id),
      ...(query.college_id ? { college_id: Number(query.college_id) } : {}),
    }),
    listTitle: "课程饱和度明细",
    listSubtitle: (data) => `当前条件共 ${data.total} 个教学班`,
    emptyTitle: "暂无课程饱和度数据",
    emptyDescription: "当前学期可能尚未开设教学班，或所选学院没有开课记录。",
  };
}

export const render = (ctx) => renderReportPage(ctx, config("reporting"));
export const renderAdmin = (ctx) => renderReportPage(ctx, config("admin"));
