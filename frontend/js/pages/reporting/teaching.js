import { html } from "../../core/dom.js";
import { formatScore } from "../../core/formatter.js";
import { kpiCard } from "../../components/kpi-card.js";
import { statusBadge } from "../../components/status-badge.js";
import { buildBarOption } from "../../charts/chart-registry.js";
import { collegeFilter, renderReportPage, semesterFilter, teacherFilter } from "./report-kit.js";

function config(facade) {
  return {
    facade,
    method: "teacher_teaching_report",
    exportMethod: "export_report",
    reportType: "teacher_teaching",
    eyebrow: "Reporting center",
    title: "教师授课报表",
    description: "查看教师在各教学班承担的教学角色、工作量、班级规模与排课情况。可按学院与教师筛选，并将当前结果导出为 CSV。",
    pageSize: 12,
    canExport: (rc) => rc.canExport,
    buildFilters: (rc) => [semesterFilter(rc), collegeFilter(rc), teacherFilter(rc)],
    columns: [
      { label: "教师", render: (row) => html`<span class="cell-main">${row.teacher_name}</span><span class="cell-sub mono">${row.employee_no} · #${row.teacher_id}</span>` },
      { label: "课程与教学班", render: (row) => html`<span class="cell-main">${row.course_name}</span><span class="cell-sub mono">${row.course_code} · ${row.section_no} 班 · ${row.semester_code || "—"}</span>` },
      { label: "教学角色", render: (row) => statusBadge(row.teaching_role, { lecturer: "主讲", assistant: "助教", coordinator: "协调" }[row.teaching_role] || row.teaching_role) },
      { label: "工作量（学时）", className: "numeric", render: (row) => formatScore(row.workload_hours, 1) },
      { label: "学生人数", className: "numeric", render: (row) => `${row.enrolled_count} / ${row.capacity}` },
      { label: "排课数", className: "numeric", render: (row) => row.schedule_count },
      { label: "开课状态", render: (row) => statusBadge(row.offering_status) },
    ],
    rowKey: (row) => `${row.teacher_id}-${row.offering_id}-${row.teaching_role}`,
    rowDetail: (row) => ({
      title: `${row.teacher_name} · ${row.course_name}`,
      subtitle: `${row.employee_no} · ${row.semester_code || "当前学期"} · ${row.teaching_role === "lecturer" ? "主讲" : row.teaching_role === "assistant" ? "助教" : "协调"}`,
      fields: [
        ["教师", `${row.teacher_name}（#${row.teacher_id}）`],
        ["工号", row.employee_no],
        ["课程", `${row.course_name}（${row.course_code}）`],
        ["教学班", `${row.section_no} 班（#${row.offering_id}）`],
        ["教学角色", row.teaching_role],
        ["工作量", `${formatScore(row.workload_hours, 2)} 学时`],
        ["学生人数", `${row.enrolled_count} / ${row.capacity}`],
        ["排课数量", `${row.schedule_count}`],
        ["开课状态", statusBadge(row.offering_status)],
      ],
      note: "教师授课报表按教师与教学班的聘任记录汇总。工作量来自教学班教师聘任信息，统计口径以后端为准。",
    }),
    summary: (rows, data) => {
      const uniqueTeachers = new Set(rows.map((row) => row.teacher_id)).size;
      const hours = rows.reduce((total, row) => total + Number(row.workload_hours || 0), 0);
      const enrolled = rows.reduce((total, row) => total + Number(row.enrolled_count || 0), 0);
      const scheduled = rows.reduce((total, row) => total + Number(row.schedule_count || 0), 0);
      return [
        kpiCard({ label: "授课记录", value: data.total, unit: "条", iconName: "clipboard", tone: "primary", foot: `本页涉及 ${uniqueTeachers} 名教师` }),
        kpiCard({ label: "本页工作量", value: formatScore(hours, 1), unit: "学时", iconName: "activity", tone: "accent", foot: "按聘任记录汇总" }),
        kpiCard({ label: "本页覆盖学生", value: enrolled, unit: "人次", iconName: "users", tone: "purple", foot: "各教学班已选人数之和" }),
        kpiCard({ label: "本页排课数", value: scheduled, unit: "节", iconName: "calendar", tone: "success", foot: "教学班排课安排数量" }),
      ];
    },
    chart: (rows) => {
      const clickRows = [...rows].sort((a, b) => Number(b.workload_hours || 0) - Number(a.workload_hours || 0)).slice(0, 8);
      return {
        title: "教师授课工作量 Top 8",
        subtitle: "当前页授课记录 · 点击柱条查看教师与教学班明细",
        modes: ["bar", "table"],
        labels: { bar: "工作量", table: "明细表" },
        clickRows,
        empty: clickRows.length === 0,
        emptyTitle: "暂无可视化授课数据",
        emptyDescription: "当前学期暂无教师聘任记录。",
        buildOption: () =>
          buildBarOption({
            categories: clickRows.map((row) => `${row.teacher_name}·${row.course_code}`).reverse(),
            values: clickRows.map((row) => Number(row.workload_hours || 0)).reverse(),
            name: "工作量（学时）",
            horizontal: true,
            showValue: true,
          }),
      };
    },
    exportPayload: (query) => ({
      report_type: "teacher_teaching",
      semester_id: Number(query.semester_id),
      ...(query.college_id ? { college_id: Number(query.college_id) } : {}),
      ...(query.teacher_id ? { teacher_id: Number(query.teacher_id) } : {}),
    }),
    listTitle: "教师授课明细",
    listSubtitle: (data) => `当前条件共 ${data.total} 条授课记录`,
    emptyTitle: "暂无教师授课数据",
    emptyDescription: "当前学期可能尚未聘任教师或尚未创建教学班。",
  };
}

export const render = (ctx) => renderReportPage(ctx, config("reporting"));
export const renderAdmin = (ctx) => renderReportPage(ctx, config("admin"));
