import { html } from "../../core/dom.js";
import { formatDateTime, formatScore } from "../../core/formatter.js";
import { confirmAction } from "../../components/confirm-dialog.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { openFormDialog } from "../../components/form-panel.js";
import { statusBadge } from "../../components/status-badge.js";
import { toast } from "../../components/toast.js";
import { icon } from "../../components/icon.js";
import { renderAdminList } from "./admin-kit.js";

function openGradeChangeDetail(row) {
  openDrawer({
    title: `成绩修改申请 #${row.change_id}`,
    subtitle: `${row.course_name || "课程"} · ${row.student_name || "学生"}（${row.student_no || "—"}）`,
    body: html`
      <div class="stack">
        <div class="stat-strip">
          <div><span>原成绩</span><strong>${formatScore(row.old_score, 2)}</strong></div>
          <div><span>申请修改为</span><strong style="color:var(--primary)">${formatScore(row.new_score, 2)}</strong></div>
          <div><span>当前状态</span><strong style="font-size:15px">${statusBadge(row.request_status)}</strong></div>
        </div>
        <dl class="description-list">
          <div class="description-item"><dt>申请编号</dt><dd class="mono">#${row.change_id}</dd></div>
          <div class="description-item"><dt>成绩编号</dt><dd class="mono">#${row.grade_id}</dd></div>
          <div class="description-item"><dt>教学班编号</dt><dd class="mono">#${row.offering_id}</dd></div>
          <div class="description-item"><dt>学生编号</dt><dd class="mono">#${row.student_id}</dd></div>
          <div class="description-item"><dt>课程</dt><dd>${row.course_name || "—"}（${row.course_code || "—"}）</dd></div>
          <div class="description-item"><dt>申请时间</dt><dd>${formatDateTime(row.requested_at)}</dd></div>
          <div class="description-item span-all"><dt>修改原因</dt><dd>${row.reason || "—"}</dd></div>
          <div class="description-item"><dt>审核时间</dt><dd>${formatDateTime(row.reviewed_at)}</dd></div>
          <div class="description-item"><dt>审核备注</dt><dd>${row.review_remark || "—"}</dd></div>
        </dl>
        <div class="callout">${icon("info", 16)}<div>审核通过会立即以修改后成绩更新总评与绩点，并记录审计；驳回不会修改原成绩。已处理的申请不能再次审核。</div></div>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

export async function render(ctx) {
  const { app } = ctx;

  async function approve(row, { reload }) {
    const result = await openFormDialog({
      title: `通过成绩修改申请 #${row.change_id}`,
      subtitle: `${row.course_name || "课程"} · ${row.student_name || row.student_no || "学生"} · ${formatScore(row.old_score, 2)} → ${formatScore(row.new_score, 2)}`,
      fields: [{ name: "remark", label: "审核备注", type: "textarea", required: false, rows: 3, placeholder: "选填，例如 已核对原始试卷与录入记录" }],
      intro: html`<div class="callout warning">${icon("warning", 16)}<div>审核通过后将立即更新总评成绩与绩点并写入审计日志。请确认已核实修改依据。</div></div>`,
      submitText: "确认通过",
      submitIcon: "check",
      onSubmit: async (values) => {
        const payload = { change_id: row.change_id, approved: true, remark: values.remark || "" };
        const scope = JSON.stringify(payload);
        const idempotencyKey = app.idempotency.keyFor("admin", "review_grade_change", scope);
        const operation = await app.api.call("admin", "review_grade_change", payload, { idempotencyKey });
        app.idempotency.clear("admin", "review_grade_change", scope);
        return operation;
      },
    });
    if (result) {
      toast.operation(result, "成绩修改申请已通过");
      await reload(true);
    }
  }

  async function reject(row, { reload }) {
    const accepted = await confirmAction({
      title: `驳回成绩修改申请 #${row.change_id}？`,
      message: `${row.course_name || "课程"} · ${row.student_name || row.student_no || "学生"} · 申请将成绩由 ${formatScore(row.old_score, 2)} 修改为 ${formatScore(row.new_score, 2)}。`,
      confirmText: "确认驳回",
      danger: true,
      requireReason: true,
      reasonLabel: "驳回原因",
      reasonRequired: true,
      reasonPlaceholder: "请填写驳回原因",
    });
    if (!accepted) return;
    try {
      const payload = { change_id: row.change_id, approved: false, remark: accepted.reason };
      const scope = JSON.stringify(payload);
      const idempotencyKey = app.idempotency.keyFor("admin", "review_grade_change", scope);
      const operation = await app.api.call("admin", "review_grade_change", payload, { idempotencyKey });
      app.idempotency.clear("admin", "review_grade_change", scope);
      toast.operation(operation, "成绩修改申请已驳回");
      await reload(true);
    } catch (error) {
      toast.error(error);
    }
  }

  return renderAdminList(ctx, {
    eyebrow: "Academic governance",
    title: "成绩修改审核",
    description: "集中查看教师提交的成绩修改申请并作出审核决定。审核通过会立即更新总评与绩点，驳回保留原成绩；所有决定都有审计记录。",
    listMethod: "list_grade_changes",
    idKey: "change_id",
    filters: [
      {
        name: "status",
        label: "申请状态",
        type: "select",
        placeholder: "全部状态",
        options: [
          { value: "pending", label: "待审核" },
          { value: "approved", label: "已通过" },
          { value: "rejected", label: "已驳回" },
        ],
      },
    ],
    columns: [
      { label: "课程与教学班", render: (row) => html`<span class="cell-main">${row.course_name || "—"}</span><span class="cell-sub mono">${row.course_code || "—"} · 开课 #${row.offering_id}</span>` },
      { label: "学生", render: (row) => html`<span class="cell-main">${row.student_name || `学生 #${row.student_id}`}</span><span class="cell-sub mono">${row.student_no || "—"} · 成绩 #${row.grade_id}</span>` },
      {
        label: "成绩变更",
        render: (row) => html`<span class="nowrap"><span class="muted">${formatScore(row.old_score, 2)}</span> ${icon("arrow-right", 13)} <strong style="color:var(--primary)">${formatScore(row.new_score, 2)}</strong></span>`,
      },
      { label: "修改原因", render: (row) => html`<span class="text-small text-2">${row.reason || "—"}</span>` },
      { label: "状态", render: (row) => statusBadge(row.request_status) },
      { label: "申请时间", render: (row) => formatDateTime(row.requested_at) },
    ],
    rowClick: (row) => openGradeChangeDetail(row),
    rowActions: [
      { key: "view", label: "详情", icon: "eye", handler: (row) => openGradeChangeDetail(row) },
      { key: "approve", label: "通过", icon: "check", tone: "soft", visible: (row) => row.request_status === "pending", handler: (row, api) => approve(row, api) },
      { key: "reject", label: "驳回", icon: "x", tone: "danger-soft", visible: (row) => row.request_status === "pending", handler: (row, api) => reject(row, api) },
    ],
    emptyTitle: "暂无成绩修改申请",
    emptyDescription: "当前筛选条件下没有教师提交的成绩修改申请。",
  });
}
