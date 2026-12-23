import { html } from "../../core/dom.js";
import { formatNumber, formatScore } from "../../core/formatter.js";
import { kpiCard } from "../../components/kpi-card.js";
import { buildBarOption } from "../../charts/chart-registry.js";
import { collegeFilter, renderReportPage, semesterFilter, teacherFilter } from "./report-kit.js";

function config(facade) {
  return {
    facade,
    method: "teacher_workload",
    exportMethod: "export_report",
    reportType: "teacher_workload",
    eyebrow: "Reporting center",
    title: "教师工作量",
    description: "按教师汇总当前学期的教学班数量、总工作量学时与总选课人数，用于了解教学任务分布与工作量均衡情况。",
    pageSize: 12,
    canExport: (rc) => rc.canExport,
    buildFilters: (rc) => [semesterFilter(rc), collegeFilter(rc), teacherFilter(rc)],
    columns: [
      { label: "教师", render: (row) => html`<div class="table-primary"><span class="table-avatar">${Array.from(row.teacher_name || "师")[0]}</span><div><span class="cell-main">${row.teacher_name}</span><span class="cell-sub mono">${row.employee_no} · #${row.teacher_id}</span></div></div>` },
      { label: "教学班数", className: "numeric", render: (row) => row.offering_count },
      { label: "总工作量", className: "numeric", render: (row) => html`<strong>${formatScore(row.total_workload_hours, 1)}</strong> <span class="muted">学时</span>` },
      { label: "总选课人数", className: "numeric", render: (row) => formatNumber(row.total_enrolled_count) },
    ],
    rowKey: (row) => row.teacher_id,
    rowDetail: (row) => ({
      title: row.teacher_name,
      subtitle: `${row.employee_no} · 教师 #${row.teacher_id}`,
      fields: [
        ["教学班数", `${row.offering_count} 个`],
        ["总工作量", `${formatScore(row.total_workload_hours, 2)} 学时`],
        ["总选课人数", `${formatNumber(row.total_enrolled_count)} 人次`],
      ],
      note: "教师工作量按该教师在当前学期教学班中的聘任记录汇总，仅统计聘任记录中的工作量学时。",
    }),
    summary: (rows, data) => {
      const offerings = rows.reduce((total, row) => total + Number(row.offering_count || 0), 0);
      const hours = rows.reduce((total, row) => total + Number(row.total_workload_hours || 0), 0);
      const students = rows.reduce((total, row) => total + Number(row.total_enrolled_count || 0), 0);
      return [
        kpiCard({ label: "教师人数", value: data.total, unit: "人", iconName: "users", tone: "primary", foot: "当前筛选结果" }),
        kpiCard({ label: "本页教学班", value: offerings, unit: "个", iconName: "layers", tone: "accent", foot: "按教师汇总的教学班数" }),
        kpiCard({ label: "本页总工作量", value: formatScore(hours, 1), unit: "学时", iconName: "activity", tone: "purple", foot: "教师工作量合计" }),
        kpiCard({ label: "本页选课人数", value: formatNumber(students), unit: "人次", iconName: "chart", tone: "success", foot: "按教师汇总的选课人数" }),
      ];
    },
    chart: (rows) => {
      const clickRows = [...rows].sort((a, b) => Number(b.total_workload_hours || 0) - Number(a.total_workload_hours || 0)).slice(0, 8);
      return {
        title: "教师工作量 Top 8",
        subtitle: "当前页教师 · 点击柱条查看工作量明细",
        modes: ["bar", "table"],
        labels: { bar: "工作量", table: "明细表" },
        clickRows,
        empty: clickRows.length === 0,
        emptyTitle: "暂无教师工作量数据",
        emptyDescription: "当前学期尚未聘任教师或没有工作量记录。",
        buildOption: () =>
          buildBarOption({
            categories: clickRows.map((row) => row.teacher_name).reverse(),
            values: clickRows.map((row) => Number(row.total_workload_hours || 0)).reverse(),
            name: "总工作量（学时）",
            horizontal: true,
            showValue: true,
          }),
      };
    },
    exportPayload: (query) => ({
      report_type: "teacher_workload",
      semester_id: Number(query.semester_id),
      ...(query.college_id ? { college_id: Number(query.college_id) } : {}),
      ...(query.teacher_id ? { teacher_id: Number(query.teacher_id) } : {}),
    }),
    listTitle: "教师工作量明细",
    listSubtitle: (data) => `当前条件共 ${data.total} 名教师`,
    emptyTitle: "暂无教师工作量数据",
    emptyDescription: "当前学期尚未形成教师工作量记录。",
  };
}

export const render = (ctx) => renderReportPage(ctx, config("reporting"));
export const renderAdmin = (ctx) => renderReportPage(ctx, config("admin"));
