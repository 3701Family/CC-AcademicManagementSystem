import { html } from "../../core/dom.js";
import { formatNumber, formatPercent } from "../../core/formatter.js";
import { kpiCard } from "../../components/kpi-card.js";
import { statusBadge } from "../../components/status-badge.js";
import { buildBarOption } from "../../charts/chart-registry.js";
import { renderReportPage, semesterFilter } from "./report-kit.js";

const ROOM_TYPES = { normal: "普通教室", lab: "实验室", multimedia: "多媒体教室", seminar: "研讨室" };

function config(facade) {
  return {
    facade,
    method: "room_utilization",
    exportMethod: "export_report",
    reportType: "room_utilization",
    eyebrow: "Reporting center",
    title: "教室占用统计",
    description: "按教室查看容量、类型、教学班数量、每周已排节次、可用节次与利用率。可按教学楼名称筛选，辅助发现教室资源紧张或闲置情况。",
    pageSize: 12,
    canExport: (rc) => rc.canExport,
    buildFilters: (rc) => [
      semesterFilter(rc),
      { name: "building", label: "教学楼", type: "text", placeholder: "输入教学楼名称，例如 明德楼" },
    ],
    columns: [
      { label: "教室", render: (row) => html`<span class="cell-main">${row.building} ${row.room_number}</span><span class="cell-sub mono">教室 #${row.classroom_id}</span>` },
      { label: "类型", render: (row) => ROOM_TYPES[row.room_type] || row.room_type || "—" },
      { label: "容量", className: "numeric", render: (row) => `${formatNumber(row.capacity)} 人` },
      { label: "教学班数", className: "numeric", render: (row) => row.offering_count },
      { label: "每周已排节次", className: "numeric", render: (row) => row.scheduled_weekly_periods },
      { label: "可用节次", className: "numeric", render: (row) => row.available_weekly_slots },
      {
        label: "教室利用率",
        render: (row) => {
          const percent = Number(row.utilization_rate) * 100;
          const tone = percent >= 80 ? "warning" : percent >= 40 ? "success" : "";
          return html`
            <div class="progress-row" style="min-width:152px">
              <div class="progress ${tone}"><span style="width:${Math.min(100, percent).toFixed(0)}%"></span></div>
              <span class="progress-value">${formatPercent(row.utilization_rate, 1)}</span>
            </div>
          `;
        },
      },
      { label: "状态", render: (row) => statusBadge(row.status) },
    ],
    rowKey: (row) => row.classroom_id,
    rowDetail: (row) => ({
      title: `${row.building} ${row.room_number}`,
      subtitle: `${ROOM_TYPES[row.room_type] || row.room_type || "教室"} · 教室 #${row.classroom_id}`,
      fields: [
        ["容量", `${formatNumber(row.capacity)} 人`],
        ["教室类型", ROOM_TYPES[row.room_type] || row.room_type || "—"],
        ["教室状态", statusBadge(row.status)],
        ["教学班数", `${row.offering_count} 个`],
        ["每周已排节次", `${row.scheduled_weekly_periods} 节`],
        ["每周可用节次", `${row.available_weekly_slots} 节`],
        ["教室利用率", formatPercent(row.utilization_rate, 2)],
      ],
      note: "教室利用率由后端按每周已排节次与可用节次计算。不同周的排课按该教室的最大占用周节次汇总，统计口径以后端为准。",
    }),
    summary: (rows, data) => {
      const scheduled = rows.reduce((total, row) => total + Number(row.scheduled_weekly_periods || 0), 0);
      const slots = rows.reduce((total, row) => total + Number(row.scheduled_weekly_periods || 0) + Number(row.available_weekly_slots || 0), 0);
      const busy = rows.filter((row) => Number(row.utilization_rate) >= 0.8).length;
      return [
        kpiCard({ label: "教室总数", value: data.total, unit: "间", iconName: "school", tone: "primary", foot: "当前筛选结果" }),
        kpiCard({ label: "本页每周已排", value: scheduled, unit: "节", iconName: "calendar", tone: "accent", foot: "本页教室排课节次合计" }),
        kpiCard({ label: "本页总体利用率", value: slots ? formatPercent(scheduled / slots, 1) : "—", iconName: "chart", tone: "purple", foot: `${scheduled} / ${slots} 节` }),
        kpiCard({ label: "高占用教室", value: busy, unit: "间", iconName: "activity", tone: busy ? "warning" : "success", foot: "本页利用率达到 80%" }),
      ];
    },
    chart: (rows) => {
      const clickRows = [...rows].sort((a, b) => Number(b.utilization_rate || 0) - Number(a.utilization_rate || 0)).slice(0, 8);
      return {
        title: "教室利用率 Top 8",
        subtitle: "当前页教室 · 点击柱条查看教室占用明细",
        modes: ["bar", "table"],
        labels: { bar: "利用率", table: "明细表" },
        clickRows,
        empty: clickRows.length === 0,
        emptyTitle: "暂无可视化教室占用数据",
        emptyDescription: "当前筛选条件下没有教室。",
        buildOption: () =>
          buildBarOption({
            categories: clickRows.map((row) => `${row.building} ${row.room_number}`).reverse(),
            values: clickRows.map((row) => Number((Number(row.utilization_rate) * 100).toFixed(1))).reverse(),
            name: "利用率",
            horizontal: true,
            showValue: true,
            max: 100,
            axisFormatter: (value) => `${value}%`,
          }),
      };
    },
    exportPayload: (query) => ({
      report_type: "room_utilization",
      semester_id: Number(query.semester_id),
      ...(query.building ? { building: query.building } : {}),
    }),
    listTitle: "教室占用明细",
    listSubtitle: (data) => `当前条件共 ${data.total} 间教室`,
    emptyTitle: "暂无教室占用数据",
    emptyDescription: "当前学期尚未创建教室或没有排课记录。",
  };
}

export const render = (ctx) => renderReportPage(ctx, config("reporting"));
export const renderAdmin = (ctx) => renderReportPage(ctx, config("admin"));
