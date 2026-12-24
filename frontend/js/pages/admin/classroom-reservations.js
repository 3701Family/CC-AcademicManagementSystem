import { html } from "../../core/dom.js";
import { formatDateTime, periodLabel, roleLabel, weekdayLabel } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { badge, statusBadge } from "../../components/status-badge.js";
import { openFormDialog } from "../../components/form-panel.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { toast } from "../../components/toast.js";
import { fetchAdminOptions, renderAdminList } from "./admin-kit.js";

const STATUS_OPTIONS = [
  { value: "pending", label: "待审核" },
  { value: "approved", label: "已批准" },
  { value: "rejected", label: "已驳回" },
  { value: "cancelled", label: "已取消" },
];

function reservationSummary(row) {
  return `${row.building} ${row.room_number} · ${row.reservation_date} ${weekdayLabel(row.weekday)} ${periodLabel(row.start_period, row.end_period)}`;
}

export async function render(ctx) {
  const { app } = ctx;
  const { options: classroomOptions } = await fetchAdminOptions(ctx, "classrooms");

  function showReservation(row) {
    openDrawer({
      title: `教室预约 #${row.reservation_id}`,
      subtitle: reservationSummary(row),
      body: html`
        <div class="stack">
          <dl class="description-list">
            <div class="description-item"><dt>预约编号</dt><dd class="mono">#${row.reservation_id}</dd></div>
            <div class="description-item"><dt>申请账号</dt><dd>${row.applicant_username || `#${row.requested_by}`}（${roleLabel(row.applicant_role)}）</dd></div>
            <div class="description-item"><dt>教室</dt><dd>${row.building} ${row.room_number}</dd></div>
            <div class="description-item"><dt>教室容量</dt><dd>${row.classroom_capacity} 人</dd></div>
            <div class="description-item"><dt>学期 / 周次</dt><dd>${row.semester_code || `#${row.semester_id}`} · 第 ${row.week_no} 周</dd></div>
            <div class="description-item"><dt>日期 / 星期</dt><dd>${row.reservation_date} · ${weekdayLabel(row.weekday)}</dd></div>
            <div class="description-item"><dt>节次</dt><dd>${periodLabel(row.start_period, row.end_period)}</dd></div>
            <div class="description-item"><dt>用座</dt><dd>${row.requested_seats} 人${row.whole_room ? "（整间活动）" : ""}</dd></div>
            <div class="description-item"><dt>状态</dt><dd>${statusBadge(row.status)}</dd></div>
            <div class="description-item"><dt>提交时间</dt><dd>${formatDateTime(row.created_at)}</dd></div>
            <div class="description-item"><dt>审核时间</dt><dd>${formatDateTime(row.reviewed_at)}</dd></div>
            <div class="description-item"><dt>审核备注</dt><dd>${row.review_remark || "—"}</dd></div>
            <div class="description-item"><dt>取消原因</dt><dd>${row.cancel_reason || "—"}</dd></div>
            <div class="description-item span-all"><dt>预约用途</dt><dd>${row.purpose || "—"}</dd></div>
          </dl>
          <div class="callout">
            ${icon("info", 16)}
            <div>教学任务优先。批准时会再次校验该时段的教学占用与剩余座位；如果已被新排课占用或座位不足，后端会拒绝批准并保留原因。</div>
          </div>
        </div>
      `,
      footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
    });
  }

  async function review(row, decision, reload) {
    const isApprove = decision === "approved";
    const result = await openFormDialog({
      title: `${isApprove ? "批准" : "驳回"}教室预约 #${row.reservation_id}`,
      subtitle: `预约：${row.applicant_username || `#${row.requested_by}`}（${roleLabel(row.applicant_role)}） · ${row.purpose || "未填写用途"}`,
      fields: [
        {
          name: "remark",
          label: "审核备注（选填）",
          type: "textarea",
          rows: 3,
          placeholder: isApprove ? "例如：已核对教室空档与人数" : "例如：用途或时间冲突，请改期申请",
          validate: (value) => (String(value).length > 200 ? "审核备注不能超过 200 个字符" : ""),
        },
      ],
      intro: html`
        <div class="callout ${isApprove ? "" : "warning"}">
          ${icon(isApprove ? "info" : "warning", 16)}
          <div>
            ${isApprove
              ? "批准时会再次核对教学占用和剩余座位；批准后 pending / approved 的预约仍会占用座位。"
              : "驳回后预约不再占用座位，申请人在“我的预约”中会看到审核备注。"}
          </div>
        </div>
        <dl class="description-list" style="margin-top:10px">
          <div class="description-item"><dt>教室</dt><dd>${row.building} ${row.room_number}</dd></div>
          <div class="description-item"><dt>时间</dt><dd>${row.reservation_date} ${weekdayLabel(row.weekday)} ${periodLabel(row.start_period, row.end_period)}</dd></div>
          <div class="description-item"><dt>用座</dt><dd>${row.requested_seats} 人${row.whole_room ? " · 整间" : ""}</dd></div>
        </dl>
      `,
      submitText: isApprove ? "确认批准" : "确认驳回",
      submitIcon: isApprove ? "check" : "x",
      onSubmit: async (values) => {
        const remark = String(values.remark ?? "").trim();
        return app.api.call("admin", "review_classroom_reservation", {
          reservation_id: row.reservation_id,
          decision,
          ...(remark ? { remark } : {}),
        });
      },
    });
    if (!result) return;
    toast.operation(result, isApprove ? "教室预约已批准" : "教室预约已驳回");
    await reload(true);
  }

  return renderAdminList(ctx, {
    eyebrow: "Classroom operations",
    title: "教室预约审核",
    description: "查看并审核学生、教师、辅导员提交的教室预约。教学任务优先；批准前会再次校验教学占用与剩余座位，新排课与已通过/待审预约冲突时会自动取消预约。",
    listMethod: "list_classroom_reservations",
    idKey: "reservation_id",
    pageSize: 10,
    filters: [
      { name: "status", label: "审核状态", type: "select", options: STATUS_OPTIONS, placeholder: "全部状态" },
      { name: "classroom_id", label: "教室", type: "select", valueType: "number", options: classroomOptions, placeholder: "全部教室", searchable: true },
      { name: "reservation_date", label: "预约日期", type: "date" },
      { name: "reservation_id", label: "预约编号", type: "number", placeholder: "例如 12" },
    ],
    columns: [
      {
        label: "预约",
        render: (row) => html`<span class="cell-main mono">#${row.reservation_id}</span><span class="cell-sub">${row.applicant_username || `#${row.requested_by}`} · ${roleLabel(row.applicant_role)}</span>`,
      },
      {
        label: "教室",
        render: (row) => html`<span class="cell-main">${row.building} ${row.room_number}</span><span class="cell-sub">容量 ${row.classroom_capacity}</span>`,
      },
      {
        label: "时间",
        render: (row) => html`<span class="cell-main">${row.reservation_date}</span><span class="cell-sub">${weekdayLabel(row.weekday)} · ${periodLabel(row.start_period, row.end_period)} · 第 ${row.week_no} 周</span>`,
      },
      {
        label: "用座",
        render: (row) => html`<strong>${row.requested_seats}</strong> 人${row.whole_room ? badge("整间", "info", { noDot: true }) : ""}`,
      },
      { label: "用途", render: (row) => row.purpose || "—" },
      {
        label: "状态",
        render: (row) => html`${statusBadge(row.status)}${row.review_remark ? html`<span class="cell-sub">${row.review_remark}</span>` : ""}${row.cancel_reason ? html`<span class="cell-sub">${row.cancel_reason}</span>` : ""}`,
      },
      { label: "提交时间", render: (row) => formatDateTime(row.created_at) },
    ],
    rowKey: "reservation_id",
    rowClick: (row) => showReservation(row),
    rowActions: [
      { key: "approve", label: "批准", icon: "check", tone: "soft", visible: (row) => row.status === "pending", handler: (row, actionCtx) => review(row, "approved", actionCtx.reload) },
      { key: "reject", label: "驳回", icon: "x", tone: "danger-soft", visible: (row) => row.status === "pending", handler: (row, actionCtx) => review(row, "rejected", actionCtx.reload) },
    ],
    emptyTitle: "暂无教室预约",
    emptyDescription: "学生、教师或辅导员提交预约申请后，会显示在这里等待审核。",
  });
}
