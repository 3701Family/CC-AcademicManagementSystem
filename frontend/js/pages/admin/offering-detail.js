import { html, renderHtml } from "../../core/dom.js";
import { formatScore, periodLabel, statusLabel, weekdayLabel } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { statusBadge } from "../../components/status-badge.js";
import { emptyState } from "../../components/empty-state.js";
import { openFormDialog } from "../../components/form-panel.js";
import { toast } from "../../components/toast.js";

const STATUS_LABELS = {
  draft: "草稿",
  open: "开放中",
  closed: "已关闭",
  finished: "已结束",
  cancelled: "已取消",
};

const STATUS_TRANSITIONS = {
  draft: ["open", "cancelled"],
  open: ["closed", "cancelled"],
  closed: ["finished"],
  finished: [],
  cancelled: [],
};

function teacherList(teachers) {
  if (!teachers?.length) {
    return emptyState({ iconName: "users", title: "暂未聘任教师", description: "该教学班还没有主讲或其他教学角色记录。", compact: true });
  }
  return html`
    <div class="stack" style="gap:8px">
      ${teachers.map(
        (teacher) => html`
          <div class="list-row">
            <span class="list-row-icon">${icon("user", 17)}</span>
            <div class="list-row-main">
              <div class="list-row-title">${teacher.teacher_name || `教师 #${teacher.teacher_id}`} ${teacher.is_primary ? statusBadge("active", "主讲教师") : ""}</div>
              <div class="list-row-desc">${teacher.employee_no || "工号待完善"} · ${statusLabel(teacher.teaching_role)} · 工作量 ${formatScore(teacher.workload_hours, 1)} 学时</div>
            </div>
            <span class="text-small muted mono">#${teacher.teacher_id}</span>
          </div>
        `,
      )}
    </div>
  `;
}

function scheduleList(schedules) {
  if (!schedules?.length) {
    return emptyState({ iconName: "calendar", title: "尚未排课", description: "该教学班还没有上课时间与教室安排。", compact: true });
  }
  return html`
    <div class="stack" style="gap:8px">
      ${schedules.map(
        (schedule) => html`
          <div class="list-row">
            <span class="list-row-icon">${icon("calendar", 17)}</span>
            <div class="list-row-main">
              <div class="list-row-title">${weekdayLabel(schedule.weekday)} ${periodLabel(schedule.start_period, schedule.end_period)}</div>
              <div class="list-row-desc">${schedule.building || "教学楼"} ${schedule.room_number || ""} · 第 ${schedule.start_week}–${schedule.end_week} 周${schedule.schedule_type ? ` · ${schedule.schedule_type === "lecture" ? "讲授" : schedule.schedule_type}` : ""}</div>
            </div>
            <span class="text-small muted mono">#${schedule.schedule_id}</span>
          </div>
        `,
      )}
    </div>
  `;
}

export async function render(ctx) {
  const { app } = ctx;
  const offeringId = Number(ctx.params.offeringId);
  const [offering, detail] = await Promise.all([
    app.api.read("admin", "get_offering", { offering_id: offeringId }, { force: true }),
    app.api.read("admin", "get_offering_detail", { offering_id: offeringId }, { force: true }),
  ]);
  const targets = (STATUS_TRANSITIONS[offering.status] ?? []).filter((status) => status !== offering.status);
  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Offering detail</span>
        <h1 class="page-title">教学班详情</h1>
        <p class="page-desc">核对开课信息、教师聘任与排课安排，并按状态流转规则变更教学班状态。所有状态变更均记录审计。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-back-offerings>${icon("arrow-left", 15)}返回开课列表</button>
        <button class="btn btn-secondary" type="button" data-change-offering-status>${icon("edit", 15)}变更开课状态</button>
      </div>
    </div>
    <section class="detail-hero">
      <div class="detail-hero-main">
        <div class="detail-hero-kicker">
          <span class="course-code">${offering.course_code}</span>
          ${statusBadge(offering.status)}
          <span class="tag">${offering.semester_code || `学期 #${offering.semester_id}`}</span>
        </div>
        <h2>${offering.course_name} · ${offering.section_no} 班</h2>
        <p>主讲教师 ${offering.primary_teacher_name || "待指定"} · ${formatScore(offering.credits, 1)} 学分 · 平时 ${offering.usual_weight_percent}% / 期末 ${offering.exam_weight_percent}%${offering.exam_type ? ` · ${offering.exam_type}` : ""}</p>
      </div>
      <div class="stat-strip" style="flex:0 1 400px">
        <div><span>已选人数</span><strong>${offering.enrolled_count} <small style="font-size:12px;color:var(--muted)">/ ${offering.capacity}</small></strong></div>
        <div><span>聘任教师</span><strong>${detail.teachers?.length ?? 0}</strong></div>
        <div><span>排课安排</span><strong>${detail.schedules?.length ?? 0}</strong></div>
      </div>
    </section>
    <div class="grid-2">
      <section class="card">
        <div class="card-header"><div><div class="card-title">开课信息</div><div class="card-subtitle">来自 get_offering 与 get_offering_detail</div></div></div>
        <div class="card-body">
          <dl class="description-list borderless">
            <div class="description-item"><dt>开课编号</dt><dd class="mono">#${offering.offering_id}</dd></div>
            <div class="description-item"><dt>课程编号</dt><dd class="mono">#${offering.course_id} · ${offering.course_code}</dd></div>
            <div class="description-item"><dt>教学班号</dt><dd>${offering.section_no} 班</dd></div>
            <div class="description-item"><dt>开课状态</dt><dd>${statusBadge(offering.status)}</dd></div>
            <div class="description-item"><dt>容量</dt><dd>${offering.capacity} 人</dd></div>
            <div class="description-item"><dt>已选人数</dt><dd>${offering.enrolled_count} 人</dd></div>
            <div class="description-item"><dt>最低开班人数</dt><dd>${offering.min_students} 人</dd></div>
            <div class="description-item"><dt>成绩权重</dt><dd>平时 ${offering.usual_weight_percent}% · 期末 ${offering.exam_weight_percent}%</dd></div>
            <div class="description-item"><dt>考核方式</dt><dd>${offering.exam_type || "—"}</dd></div>
            <div class="description-item"><dt>课程类型</dt><dd>${offering.course_type || "—"}</dd></div>
            <div class="description-item span-all"><dt>备注</dt><dd>${offering.remark || "—"}</dd></div>
          </dl>
        </div>
      </section>
      <div class="stack">
        <section class="card">
          <div class="card-header">
            <div><div class="card-title">教师聘任</div><div class="card-subtitle">主讲教师与协助教学角色</div></div>
            <button class="btn btn-ghost btn-sm" type="button" data-go-offering-teachers>聘任管理 ${icon("arrow-right", 14)}</button>
          </div>
          <div class="card-body">${teacherList(detail.teachers)}</div>
        </section>
        <section class="card">
          <div class="card-header">
            <div><div class="card-title">排课安排</div><div class="card-subtitle">上课时间、教室与周次</div></div>
            <button class="btn btn-ghost btn-sm" type="button" data-go-schedules>排课管理 ${icon("arrow-right", 14)}</button>
          </div>
          <div class="card-body">${scheduleList(detail.schedules)}</div>
        </section>
      </div>
    </div>
    <div class="callout">${icon("info", 16)}<div>开课状态按“草稿 → 开放中 → 已关闭 → 已结束”流转，部分状态可转为已取消。开放教学班必须设置有效的主讲教师；排课需要教室与教师时间均无冲突。</div></div>
  `);
  root.querySelector("[data-back-offerings]").addEventListener("click", () => ctx.back());
  root.querySelector("[data-go-offering-teachers]").addEventListener("click", () => {
    if (app.router.byName.has("admin.offering-teachers")) ctx.navigate("admin.offering-teachers", {}, { offering_id: String(offeringId) });
  });
  root.querySelector("[data-go-schedules]").addEventListener("click", () => {
    if (app.router.byName.has("admin.schedules")) ctx.navigate("admin.schedules", {}, { offering_id: String(offeringId) });
  });
  const statusButton = root.querySelector("[data-change-offering-status]");
  if (!targets.length) {
    statusButton.disabled = true;
    statusButton.title = "当前开课状态没有可变更的目标状态";
  }
  statusButton.addEventListener("click", async () => {
    let result;
    try {
      result = await openFormDialog({
        title: "变更开课状态",
        subtitle: `${offering.course_name} · ${offering.section_no} 班 · 当前状态：${STATUS_LABELS[offering.status] || offering.status}`,
        fields: [
          {
            name: "status",
            label: "目标状态",
            type: "select",
            required: true,
            placeholder: false,
            options: targets.map((value) => ({ value, label: STATUS_LABELS[value] || value })),
            span: "all",
          },
        ],
        intro: html`<div class="callout warning">${icon("warning", 16)}<div>开课状态会影响学生是否可选、退课、排课与成绩录入。请确认已经满足目标状态所需条件。</div></div>`,
        submitText: "确认变更",
        onSubmit: async (values) => app.api.call("admin", "update_offering_status", { offering_id: offeringId, status: values.status }),
      });
    } catch (error) {
      toast.error(error);
      return;
    }
    if (!result) return;
    if (result.status === "unchanged") {
      toast.info("开课状态未变化");
      return;
    }
    toast.operation(result, "开课状态已变更");
    await ctx.refresh();
  });
  return root;
}
