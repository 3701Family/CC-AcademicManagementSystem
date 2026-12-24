import { html, renderHtml } from "../../core/dom.js";
import { formatDate, formatDateTime, genderLabel, statusLabel } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { statusBadge } from "../../components/status-badge.js";
import { emptyState } from "../../components/empty-state.js";
import { openFormDialog } from "../../components/form-panel.js";
import { toast } from "../../components/toast.js";
import { fetchAdminOptions } from "./admin-kit.js";

const STUDY_LABELS = {
  active: "在读",
  suspended: "休学",
  leave: "请假",
  graduated: "已毕业",
  withdrawn: "已退学",
};

const STUDY_TRANSITIONS = {
  active: ["suspended", "leave", "graduated", "withdrawn"],
  suspended: ["active", "leave", "withdrawn"],
  leave: ["active", "withdrawn"],
  graduated: [],
  withdrawn: ["active"],
};

function studyBadge(status) {
  return statusBadge(status, STUDY_LABELS[status] || statusLabel(status));
}

function membershipHistory(memberships) {
  return html`
    <section class="card">
      <div class="card-header">
        <div><div class="card-title">班级归属变更历史</div><div class="card-subtitle">每一次分班或调班都会保留记录，供学籍与审计追溯</div></div>
        <span class="tag">${icon("clock", 13)}共 ${memberships.length} 条</span>
      </div>
      <div class="card-body">
        ${memberships.length
          ? html`
              <div class="stack" style="gap:8px">
                ${memberships.map(
                  (row) => html`
                    <div class="list-row">
                      <span class="list-row-icon">${icon("school", 17)}</span>
                      <div class="list-row-main">
                        <div class="list-row-title">${row.class_name || `班级 #${row.class_id}`} ${row.class_code ? html`<span class="course-code">${row.class_code}</span>` : ""} ${row.is_current ? statusBadge("active", "当前班级") : statusBadge("inactive", "历史记录")}</div>
                        <div class="list-row-desc">开始 ${formatDate(row.start_date)} · 结束 ${row.end_date ? formatDate(row.end_date) : "至今"}${row.change_reason ? ` · 原因：${row.change_reason}` : ""}</div>
                      </div>
                      <span class="text-small muted mono">#${row.membership_id}</span>
                    </div>
                  `,
                )}
              </div>
            `
          : emptyState({ iconName: "school", title: "暂无班级归属记录", description: "该学生尚未分配到任何行政班级。", compact: true })}
      </div>
    </section>
  `;
}

export async function render(ctx) {
  const { app } = ctx;
  const studentId = Number(ctx.params.studentId);
  const read = (method, payload) => app.api.read("admin", method, payload, { force: true });
  const [student, profile, affiliation, memberships, { items: classItems, options: classOptions }] = await Promise.all([
    read("get_student", { student_id: studentId }),
    read("get_student_profile", { student_id: studentId }),
    read("get_student_affiliation", { student_id: studentId }),
    read("list_student_memberships", { student_id: studentId }),
    fetchAdminOptions(ctx, "classes"),
  ]);

  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Student record</span>
        <h1 class="page-title">学生详情</h1>
        <p class="page-desc">查看学生学籍档案、班级归属与变更历史；涉及学籍状态变更或调班时，需要二次确认并记录操作原因。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-back-students>${icon("arrow-left", 15)}返回学生列表</button>
        <button class="btn btn-secondary" type="button" data-change-status>${icon("edit", 15)}变更学籍状态</button>
        <button class="btn btn-primary" type="button" data-change-class>${icon("school", 15)}调整班级</button>
      </div>
    </div>
    <section class="detail-hero">
      <div class="detail-hero-main" style="display:flex;align-items:center;gap:15px">
        <span class="avatar avatar-lg">${Array.from(profile.full_name || "学")[0]}</span>
        <div style="min-width:0">
          <div class="detail-hero-kicker">
            ${studyBadge(profile.study_status)}
            ${statusBadge(profile.status)}
            <span class="tag">${profile.college_name || "学院待完善"}</span>
          </div>
          <h2>${profile.full_name} <span style="font-size:16px;font-weight:500;color:var(--muted)">${profile.student_no}</span></h2>
          <p>${profile.major_name || "专业待完善"} · ${profile.class_name || "尚未分班"} · ${profile.grade_year ? `${profile.grade_year} 级` : "年级待完善"} · ${profile.admission_year} 年入学</p>
        </div>
      </div>
      <div class="stat-strip" style="flex:0 1 360px">
        <div><span>学号</span><strong style="font-size:15px" class="mono">${profile.student_no}</strong></div>
        <div><span>学生编号</span><strong>#${profile.student_id}</strong></div>
        <div><span>人员编号</span><strong>#${profile.person_id}</strong></div>
      </div>
    </section>
    <div class="profile-grid">
      <div class="stack">
        <section class="card">
          <div class="card-header">
            <div><div class="card-title">学生个人档案</div><div class="card-subtitle">来自 get_student_profile，包含学籍与个人基础信息</div></div>
          </div>
          <div class="card-body">
            <dl class="description-list borderless">
              <div class="description-item"><dt>姓名</dt><dd>${profile.full_name}</dd></div>
              <div class="description-item"><dt>性别</dt><dd>${genderLabel(profile.gender)}</dd></div>
              <div class="description-item"><dt>出生日期</dt><dd>${formatDate(profile.birth_date)}</dd></div>
              <div class="description-item"><dt>联系电话</dt><dd>${profile.phone || "—"}</dd></div>
              <div class="description-item"><dt>电子邮箱</dt><dd>${profile.email || "—"}</dd></div>
              <div class="description-item"><dt>入学年份</dt><dd>${profile.admission_year}</dd></div>
              <div class="description-item"><dt>学籍状态</dt><dd>${studyBadge(profile.study_status)}</dd></div>
              <div class="description-item"><dt>毕业日期</dt><dd>${formatDate(profile.graduation_date)}</dd></div>
              <div class="description-item"><dt>学院</dt><dd>${profile.college_name || "—"}</dd></div>
              <div class="description-item"><dt>专业</dt><dd>${profile.major_name || "—"}</dd></div>
              <div class="description-item"><dt>当前班级</dt><dd>${profile.class_name || "未分班"}</dd></div>
              <div class="description-item"><dt>预计毕业年份</dt><dd>${profile.expected_graduation_year ?? "—"}</dd></div>
            </dl>
          </div>
        </section>
        <section class="card">
          <div class="card-header">
            <div><div class="card-title">学籍记录摘要</div><div class="card-subtitle">来自 get_student 的学籍归属字段</div></div>
          </div>
          <div class="card-body">
            <dl class="description-list borderless">
              <div class="description-item"><dt>学生编号</dt><dd class="mono">#${student.student_id}</dd></div>
              <div class="description-item"><dt>人员编号</dt><dd class="mono">#${student.person_id}</dd></div>
              <div class="description-item"><dt>学号</dt><dd class="mono">${student.student_no}</dd></div>
              <div class="description-item"><dt>行政班级</dt><dd>${student.class_name || "未分班"}</dd></div>
              <div class="description-item"><dt>专业名称</dt><dd>${student.major_name || "—"}</dd></div>
              <div class="description-item"><dt>学院名称</dt><dd>${student.college_name || "—"}</dd></div>
              <div class="description-item"><dt>学籍状态</dt><dd>${studyBadge(student.study_status)}</dd></div>
              <div class="description-item"><dt>毕业日期</dt><dd>${formatDate(student.graduation_date)}</dd></div>
            </dl>
          </div>
        </section>
      </div>
      <div class="stack">
        <section class="card">
          <div class="card-header">
            <div><div class="card-title">班级归属</div><div class="card-subtitle">来自 get_student_affiliation，用于核对当前归属关系</div></div>
          </div>
          <div class="card-body">
            <dl class="description-list borderless">
              <div class="description-item"><dt>姓名 / 学号</dt><dd>${affiliation.full_name} · ${affiliation.student_no}</dd></div>
              <div class="description-item"><dt>当前班级</dt><dd>${affiliation.class_name || "未分班"}${affiliation.class_code ? `（${affiliation.class_code}）` : ""}</dd></div>
              <div class="description-item"><dt>年级</dt><dd>${affiliation.grade_year ? `${affiliation.grade_year} 级` : "—"}</dd></div>
              <div class="description-item"><dt>学籍状态</dt><dd>${studyBadge(affiliation.study_status)}</dd></div>
              <div class="description-item"><dt>学院</dt><dd>${affiliation.college_name || "—"}</dd></div>
              <div class="description-item"><dt>专业</dt><dd>${affiliation.major_name || "—"}</dd></div>
              <div class="description-item"><dt>入学年份</dt><dd>${affiliation.admission_year}</dd></div>
              <div class="description-item"><dt>预计毕业年份</dt><dd>${affiliation.expected_graduation_year ?? "—"}</dd></div>
            </dl>
          </div>
        </section>
        <section class="card card-tinted">
          <div class="card-body">
            <div class="section-title"><h3>学籍操作提示</h3></div>
            <p class="text-2" style="font-size:12.5px;line-height:1.85">学籍状态变更会影响学生登录、选课与班级归属校验；非在读学生不能调班。学籍状态为“已毕业”或“已退学”后，部分状态变更不可逆，请确认后再操作。</p>
          </div>
        </section>
      </div>
    </div>
    ${membershipHistory(memberships)}
  `);

  root.querySelector("[data-back-students]").addEventListener("click", () => ctx.back());

  const statusTransitions = STUDY_TRANSITIONS[profile.study_status] ?? [];
  const statusButton = root.querySelector("[data-change-status]");
  if (!statusTransitions.length) {
    statusButton.disabled = true;
    statusButton.title = "当前学籍状态没有可变更的目标状态";
  }
  statusButton.addEventListener("click", async () => {
    let result;
    try {
      result = await openFormDialog({
        title: "变更学籍状态",
        subtitle: `${profile.full_name}（${profile.student_no}）· 当前状态：${STUDY_LABELS[profile.study_status] || profile.study_status}`,
        fields: [
          {
            name: "study_status",
            label: "目标学籍状态",
            type: "select",
            required: true,
            placeholder: "请选择目标状态",
            options: statusTransitions.map((value) => ({ value, label: STUDY_LABELS[value] })),
            span: "all",
          },
          { name: "reason", label: "变更原因", type: "textarea", required: true, rows: 4, placeholder: "请填写学籍状态变更原因，例如 休学申请已审批、复学材料齐全等" },
        ],
        intro: html`<div class="callout warning">${icon("warning", 16)}<div>学籍状态变更属于重要操作，提交后会记录审计。状态为“已毕业”或“已退学”时请先确认影响。</div></div>`,
        submitText: "确认变更",
        submitIcon: "check",
        onSubmit: async (values) => app.api.call("admin", "update_student_status", { student_id: studentId, study_status: values.study_status, reason: values.reason }),
      });
    } catch (error) {
      toast.error(error);
      return;
    }
    if (!result) return;
    if (result.status === "unchanged") {
      toast.info("学籍状态未变化");
      return;
    }
    toast.operation(result, "学籍状态已变更");
    await ctx.refresh();
  });

  root.querySelector("[data-change-class]").addEventListener("click", async () => {
    const sameMajorOptions = classItems
      .filter((row) => Number(row.major_id) === Number(profile.major_id) && row.status === "active" && Number(row.class_id) !== Number(profile.class_id))
      .map((row) => ({ value: String(row.class_id), label: `${row.class_name}（${row.class_code}）` }));
    if (!sameMajorOptions.length) {
      toast.info("暂无可调整的目标班级", "调班要求目标班级与当前专业相同、状态正常，且不能是当前班级。");
      return;
    }
    let result;
    try {
      result = await openFormDialog({
        title: "调整学生班级",
        subtitle: `${profile.full_name}（${profile.student_no}）· 当前班级：${profile.class_name || "未分班"}`,
        fields: [
      { name: "class_id", label: "目标班级", type: "select", required: true, valueType: "number", placeholder: "请选择目标班级", options: sameMajorOptions, searchable: true, span: "all", help: "只列出与当前专业相同、状态正常的其他班级。" },
          { name: "reason", label: "调班原因", type: "textarea", required: true, rows: 3, placeholder: "请填写调班原因" },
          { name: "effective_date", label: "生效日期", type: "date", required: false, help: "留空由后端按当日生效。" },
        ],
        submitText: "确认调整",
        submitIcon: "school",
        onSubmit: async (values) =>
          app.api.call("admin", "change_student_class", {
            student_id: studentId,
            class_id: Number(values.class_id),
            reason: values.reason,
            ...(values.effective_date ? { effective_date: values.effective_date } : {}),
          }),
      });
    } catch (error) {
      toast.error(error);
      return;
    }
    if (!result) return;
    if (result.status === "unchanged") {
      toast.info("班级归属未变化");
      return;
    }
    toast.operation(result, "学生班级归属已调整");
    await ctx.refresh();
  });
  return root;
}
