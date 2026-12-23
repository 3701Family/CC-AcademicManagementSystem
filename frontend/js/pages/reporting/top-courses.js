import { html } from "../../core/dom.js";
import { formatNumber, formatPercent } from "../../core/formatter.js";
import { kpiCard } from "../../components/kpi-card.js";
import { buildBarOption } from "../../charts/chart-registry.js";
import { collegeFilter, renderReportPage, semesterFilter } from "./report-kit.js";

function config(facade) {
  return {
    facade,
    method: "top_courses",
    exportMethod: "export_report",
    reportType: "top_courses",
    eyebrow: "Reporting center",
    title: "Top N 课程",
    description: "按总选课人数查看当前学期最受欢迎的课程排行。可调整返回数量并按学院筛选；同一结果可切换柱状图、表格并导出当前排行。",
    paginated: false,
    defaults: { limit: "10" },
    canExport: (rc) => rc.canExport,
    buildFilters: (rc) => [
      semesterFilter(rc),
      collegeFilter(rc),
      {
        name: "limit",
        label: "返回数量",
        type: "select",
        valueType: "number",
        placeholder: false,
        options: [5, 10, 15, 20, 30].map((value) => ({ value: String(value), label: `Top ${value}` })),
      },
    ],
    columns: [
      { label: "排名", render: (row, index) => html`<span class="badge ${index < 3 ? "warning" : "neutral"} no-dot">#${index + 1}</span>` },
      { label: "课程", render: (row) => html`<span class="cell-main">${row.course_name}</span><span class="cell-sub mono">${row.course_code} · 课程 #${row.course_id}</span>` },
      { label: "开课学院", render: (row) => row.college_name || `#${row.college_id}` },
      { label: "教学班数", className: "numeric", render: (row) => row.offering_count },
      { label: "总容量", className: "numeric", render: (row) => formatNumber(row.total_capacity) },
      { label: "总选课人数", className: "numeric", render: (row) => html`<strong>${formatNumber(row.total_enrolled)}</strong>` },
      { label: "整体饱和度", className: "numeric", render: (row) => formatPercent(row.saturation_rate, 1) },
    ],
    rowKey: (row) => row.course_id,
    rowDetail: (row) => ({
      title: row.course_name,
      subtitle: `${row.course_code} · ${row.college_name || "学院待完善"}`,
      fields: [
        ["课程", `${row.course_name}（${row.course_code}）`],
        ["开课学院", row.college_name],
        ["教学班数量", `${row.offering_count} 个`],
        ["总容量", `${formatNumber(row.total_capacity)} 人次`],
        ["总选课人数", `${formatNumber(row.total_enrolled)} 人次`],
        ["整体饱和度", formatPercent(row.saturation_rate, 2)],
      ],
      note: "Top N 课程按后端返回的总选课人数排行统计，课程容量与选课人数由各教学班汇总。",
    }),
    summary: (rows) => {
      const enrolled = rows.reduce((total, row) => total + Number(row.total_enrolled || 0), 0);
      const capacity = rows.reduce((total, row) => total + Number(row.total_capacity || 0), 0);
      const offerings = rows.reduce((total, row) => total + Number(row.offering_count || 0), 0);
      return [
        kpiCard({ label: "上榜课程", value: rows.length, unit: "门", iconName: "trend-up", tone: "primary", foot: `共覆盖 ${offerings} 个教学班` }),
        kpiCard({ label: "总选课人数", value: formatNumber(enrolled), unit: "人次", iconName: "users", tone: "accent", foot: "上榜课程已选人数合计" }),
        kpiCard({ label: "总容量", value: formatNumber(capacity), unit: "人次", iconName: "layers", tone: "purple", foot: "上榜课程容量合计" }),
        kpiCard({ label: "整体饱和度", value: capacity ? formatPercent(enrolled / capacity, 1) : "—", iconName: "chart", tone: "success", foot: "已选人数 ÷ 容量" }),
      ];
    },
    chart: (rows) => ({
      title: "Top N 课程选课人数",
      subtitle: "点击柱条查看课程选课汇总",
      modes: ["bar", "table"],
      labels: { bar: "选课人数", table: "排行明细" },
      empty: rows.length === 0,
      emptyTitle: "暂无 Top N 排行",
      emptyDescription: "当前学期暂无选课数据，或筛选条件下没有课程。",
      buildOption: () =>
        buildBarOption({
          categories: rows.map((row) => row.course_code),
          values: rows.map((row) => Number(row.total_enrolled || 0)),
          name: "总选课人数",
          showValue: true,
        }),
    }),
    exportPayload: (query) => ({
      report_type: "top_courses",
      semester_id: Number(query.semester_id),
      limit: Number(query.limit || 10),
      ...(query.college_id ? { college_id: Number(query.college_id) } : {}),
    }),
    listTitle: "Top N 课程排行",
    listSubtitle: (data) => `共 ${data.total} 门课程`,
    footNote: "排行由后端按总选课人数计算",
    emptyTitle: "暂无 Top N 课程数据",
    emptyDescription: "当前学期暂无选课数据，或所选学院没有课程。",
  };
}

export const render = (ctx) => renderReportPage(ctx, config("reporting"));
export const renderAdmin = (ctx) => renderReportPage(ctx, config("admin"));
