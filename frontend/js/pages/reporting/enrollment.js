import { html } from "../../core/dom.js";
import { formatPercent, formatScore } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { kpiCard } from "../../components/kpi-card.js";
import { statusBadge } from "../../components/status-badge.js";
import { buildBarOption } from "../../charts/chart-registry.js";
import { collegeFilter, renderReportPage, semesterFilter } from "./report-kit.js";

function config(facade) {
  return {
    facade,
    method: "enrollment_report",
    exportMethod: "export_report",
    reportType: "enrollment",
    eyebrow: "Reporting center",
    title: "选课报表",
    description: "按教学班查看当前学期的容量、已选人数、退课人数与选课饱和度。可以使用学院筛选与图表/表格切换，并导出当前筛选结果为 CSV。",
    pageSize: 12,
    canExport: (rc) => rc.canExport,
    buildFilters: (rc) => [semesterFilter(rc), collegeFilter(rc)],
    columns: [
      { label: "教学班", render: (row) => html`<span class="cell-main">${row.course_name}</span><span class="cell-sub mono">${row.course_code} · ${row.section_no} 班 · #${row.offering_id}</span>` },
      { label: "开课学院", render: (row) => row.college_name || `#${row.college_id}` },
      { label: "容量", className: "numeric", render: (row) => row.capacity },
      { label: "已选人数", className: "numeric", render: (row) => html`<strong>${row.enrolled_count}</strong>` },
      { label: "退课人数", className: "numeric", render: (row) => row.dropped_count },
      {
        label: "选课饱和度",
        render: (row) => {
          const percent = Number(row.saturation_rate) * 100;
          const tone = percent >= 100 ? "danger" : percent >= 85 ? "warning" : "";
          return html`
            <div class="progress-row" style="min-width:152px">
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
        ["教学班", `${row.section_no} 班（#${row.offering_id}）`],
        ["开课学院", row.college_name],
        ["容量", `${row.capacity} 人`],
        ["已选人数", `${row.enrolled_count} 人`],
        ["退课人数", `${row.dropped_count} 人`],
        ["选课饱和度", formatPercent(row.saturation_rate, 2)],
        ["开课状态", statusBadge(row.status)],
      ],
      note: "选课人数与退课人数由后端选课报表直接返回。饱和度为已选人数占容量的比例。",
    }),
    summary: (rows, data) => {
      const enrolled = rows.reduce((total, row) => total + Number(row.enrolled_count || 0), 0);
      const capacity = rows.reduce((total, row) => total + Number(row.capacity || 0), 0);
      const dropped = rows.reduce((total, row) => total + Number(row.dropped_count || 0), 0);
      const full = rows.filter((row) => Number(row.saturation_rate) >= 1).length;
      return [
        kpiCard({ label: "教学班总数", value: data.total, unit: "个", iconName: "layers", tone: "primary", foot: "当前筛选结果" }),
        kpiCard({ label: "本页已选人次", value: enrolled, unit: "人次", iconName: "users", tone: "accent", foot: `本页容量合计 ${capacity}` }),
        kpiCard({ label: "本页退课人次", value: dropped, unit: "人次", iconName: "trend-down", tone: "warning", foot: "已退课选课记录" }),
        kpiCard({ label: "已满教学班", value: full, unit: "个", iconName: "chart", tone: full ? "danger" : "success", foot: `本页总体饱和度 ${capacity ? formatPercent(enrolled / capacity, 1) : "—"}` }),
      ];
    },
    chart: (rows) => {
      const clickRows = [...rows].sort((a, b) => Number(b.enrolled_count) - Number(a.enrolled_count)).slice(0, 8);
      return {
        title: "教学班选课人数 Top 8",
        subtitle: "当前页数据 · 点击柱条查看教学班选课明细",
        modes: ["bar", "table"],
        labels: { bar: "已选人数", table: "明细表" },
        clickRows,
        empty: clickRows.length === 0,
        emptyTitle: "暂无可视化选课数据",
        emptyDescription: "调整学期或学院筛选条件后重试。",
        buildOption: (mode) =>
          buildBarOption({
            categories: clickRows.map((row) => `${row.course_code}·${row.section_no}班`),
            values: clickRows.map((row) => Number(row.enrolled_count)),
            name: "已选人数",
            showValue: true,
          }),
      };
    },
    exportPayload: (query) => ({
      report_type: "enrollment",
      semester_id: Number(query.semester_id),
      ...(query.college_id ? { college_id: Number(query.college_id) } : {}),
    }),
    listTitle: "选课报表明细",
    listSubtitle: (data) => `当前条件共 ${data.total} 个教学班`,
    emptyTitle: "暂无选课报表数据",
    emptyDescription: "当前学期可能尚未创建教学班，或所选学院没有开课记录。",
  };
}

export const render = (ctx) => renderReportPage(ctx, config("reporting"));
export const renderAdmin = (ctx) => renderReportPage(ctx, config("admin"));
