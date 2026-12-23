import { html, renderHtml } from "../../core/dom.js";
import { cache } from "../../core/cache.js";
import { formatDateTime, roleLabel, safeText, statusLabel } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { renderErrorPanel } from "../../components/error-state.js";
import { openFormDialog } from "../../components/form-panel.js";
import { toast } from "../../components/toast.js";
import { statusBadge } from "../../components/status-badge.js";

function roleBadges(roles) {
  return (roles ?? []).map((role) => html`<span class="role-pill">${icon("shield", 12)}${roleLabel(role)}</span>`);
}

function accountInfo(ctx, studentProfile) {
  const { session } = ctx.app;
  const user = session.user ?? {};
  return html`
    <section class="detail-hero">
      <div class="detail-hero-main" style="display:flex;align-items:center;gap:15px">
        <span class="avatar avatar-lg">${Array.from(user.username ?? "学")[0]?.toUpperCase() || "学"}</span>
        <div style="min-width:0">
          <div class="detail-hero-kicker">${roleBadges(user.roles)}</div>
          <h2>${user.username ?? "—"}</h2>
          <p>${studentProfile?.full_name ? `${studentProfile.full_name} · ${studentProfile.student_no}` : `账号 #${user.account_id ?? "—"} · 人员 #${user.person_id ?? "—"}`}</p>
        </div>
      </div>
      <div class="detail-hero-actions">
        <button class="btn btn-secondary" type="button" data-profile-refresh>${icon("refresh", 15)}刷新</button>
        <button class="btn btn-secondary" type="button" data-role-request>${icon("user-plus", 15)}角色申请</button>
        <button class="btn btn-primary" type="button" data-change-password>${icon("key", 15)}修改密码</button>
      </div>
    </section>
  `;
}

function accountCard(ctx) {
  const { session } = ctx.app;
  const user = session.user ?? {};
  return html`
    <section class="card">
      <div class="card-header">
        <div><div class="card-title">账号与会话</div><div class="card-subtitle">当前浏览器会话中保存的身份信息</div></div>
      </div>
      <div class="card-body">
        <dl class="description-list borderless">
          <div class="description-item"><dt>用户名</dt><dd>${user.username ?? "—"}</dd></div>
          <div class="description-item"><dt>当前角色</dt><dd>${(user.roles ?? []).map((role) => roleLabel(role)).join(" / ") || "—"}</dd></div>
          <div class="description-item"><dt>账号编号</dt><dd class="mono">#${user.account_id ?? "—"}</dd></div>
          <div class="description-item"><dt>人员编号</dt><dd class="mono">#${user.person_id ?? "—"}</dd></div>
          <div class="description-item"><dt>会话有效期至</dt><dd>${formatDateTime(user.expires_at)}</dd></div>
          <div class="description-item"><dt>当前学期</dt><dd>${session.semester?.semester_code ?? "由教务设置"}</dd></div>
        </dl>
        <div class="callout" style="margin-top:14px">
          ${icon("shield", 16)}
          <div>登录令牌只保存在内存与 sessionStorage，不写入 localStorage。关闭窗口或会话失效后需要重新登录。</div>
        </div>
      </div>
    </section>
  `;
}

function studentCard(profile) {
  if (!profile) return "";
  const rows = [
    ["学号", profile.student_no],
    ["姓名", profile.full_name],
    ["学院", profile.college_name],
    ["专业", profile.major_name],
    ["班级", profile.class_name || "未分班"],
    ["入学年份", profile.admission_year],
    ["学籍状态", statusBadge(profile.study_status)],
    ["年级", profile.grade_year ? `${profile.grade_year} 级` : "—"],
    ["手机", profile.phone],
    ["电子邮箱", profile.email],
  ];
  return html`
    <section class="card">
      <div class="card-header">
        <div><div class="card-title">学籍信息</div><div class="card-subtitle">来自学生本人档案接口，只展示当前登录学生自己的信息</div></div>
      </div>
      <div class="card-body">
        <dl class="description-list borderless">
          ${rows.map(([label, value]) => html`<div class="description-item"><dt>${label}</dt><dd>${value === null || value === undefined || value === "" ? "—" : value}</dd></div>`)}
        </dl>
      </div>
    </section>
  `;
}

function securityCard() {
  return html`
    <section class="card">
      <div class="card-header">
        <div><div class="card-title">账号安全与申请</div><div class="card-subtitle">密码修改与角色申请均由后端校验并记录审计</div></div>
      </div>
      <div class="card-body stack" style="gap:12px">
        <div class="list-row">
          <span class="list-row-icon">${icon("key", 17)}</span>
          <div class="list-row-main"><div class="list-row-title">修改登录密码</div><div class="list-row-desc">修改成功后当前会话会失效，需要使用新密码重新登录。</div></div>
          <button class="btn btn-secondary btn-sm" type="button" data-change-password>修改密码</button>
        </div>
        <div class="list-row">
          <span class="list-row-icon">${icon("user-plus", 17)}</span>
          <div class="list-row-main"><div class="list-row-title">申请新的角色</div><div class="list-row-desc">提交后等待管理员审核，审批结果不会自动改变当前会话权限。</div></div>
          <button class="btn btn-secondary btn-sm" type="button" data-role-request>提交申请</button>
        </div>
      </div>
    </section>
  `;
}

function permissionsCard(session) {
  const permissions = session.permissions ?? [];
  return html`
    <section class="card">
      <div class="card-header">
        <div><div class="card-title">当前权限</div><div class="card-subtitle">共 ${permissions.length} 项，前端仅用于隐藏入口，最终授权以后端为准</div></div>
      </div>
      <div class="card-body">
        <div class="flex wrap gap-8" style="max-height:220px;overflow:auto;padding-right:3px">
          ${permissions.length
            ? permissions.map((code) => html`<span class="tag mono" title="${code}">${code}</span>`)
            : html`<span class="muted">当前账号暂时没有附加权限</span>`}
        </div>
      </div>
    </section>
  `;
}

export async function render(ctx) {
  const { app } = ctx;
  const root = document.createElement("div");
  root.className = "stack";
  let studentProfile = null;

  const openRoleRequest = async () => {
    const existing = new Set(app.session.roles ?? []);
    const options = [
      { value: "student", label: "学生" },
      { value: "teacher", label: "教师" },
      { value: "counselor", label: "辅导员" },
    ].filter((option) => !existing.has(option.value));
    if (!options.length) {
      toast.info("无需申请", "当前账号已拥有全部可申请的角色。");
      return;
    }
    const result = await openFormDialog({
      title: "提交角色申请",
      subtitle: "管理员将审核你的申请。提交申请不等于立即获得权限。",
      fields: [
        { name: "role_code", label: "申请角色", type: "select", options, required: true, placeholder: false, span: "all" },
        { name: "reason", label: "申请理由", type: "textarea", required: true, rows: 4, placeholder: "请说明申请该角色的原因与相关依据", max: undefined },
      ],
      submitText: "提交角色申请",
      submitIcon: "send",
      onSubmit: async (values) => {
        const operation = await app.api.call("auth", "submit_role_request", values);
        return operation;
      },
    });
    if (result) toast.operation(result, "角色申请已提交");
  };

  const openPasswordChange = async () => {
    const result = await openFormDialog({
      title: "修改登录密码",
      subtitle: "修改成功后所有会话都会失效，需要使用新密码重新登录。",
      fields: [
        { name: "old_password", label: "当前密码", type: "password", required: true, autocomplete: "current-password" },
        {
          name: "new_password",
          label: "新密码",
          type: "password",
          required: true,
          autocomplete: "new-password",
          validate: (value, { raw }) => (value === raw.old_password ? "新密码不能与当前密码相同" : ""),
        },
        {
          name: "confirm_password",
          label: "确认新密码",
          type: "password",
          required: true,
          autocomplete: "new-password",
          validate: (value, { raw }) => (value !== raw.new_password ? "两次输入的新密码不一致" : ""),
        },
      ],
      submitText: "修改密码",
      submitIcon: "key",
      onSubmit: async (values) => {
        return app.api.call("auth", "change_password", {
          old_password: values.old_password,
          new_password: values.new_password,
        });
      },
    });
    if (result) {
      const audit = result.audit_id ? `审计编号 #${result.audit_id}` : "";
      await app.forceLocalLogin(`密码已修改${audit ? `（${audit}）` : ""}，请使用新密码重新登录`);
    }
  };

  const draw = () => {
    root.innerHTML = renderHtml(html`
      <div class="page-head">
        <div class="page-head-main">
          <span class="eyebrow">Personal center</span>
          <h1 class="page-title">个人中心</h1>
          <p class="page-desc">查看当前账号信息、会话状态与权限范围，并管理登录密码和角色申请。</p>
        </div>
      </div>
      ${accountInfo(ctx, studentProfile)}
      <div class="profile-grid">
        <div class="stack">
          ${accountCard(ctx)}
          ${studentCard(studentProfile)}
        </div>
        <div class="stack">
          ${securityCard()}
          ${permissionsCard(app.session)}
        </div>
      </div>
    `);
    root.querySelectorAll("[data-change-password]").forEach((button) => button.addEventListener("click", openPasswordChange));
    root.querySelectorAll("[data-role-request]").forEach((button) => button.addEventListener("click", openRoleRequest));
    root.querySelector("[data-profile-refresh]")?.addEventListener("click", async (event) => {
      const button = event.currentTarget;
      button.disabled = true;
      button.classList.add("is-loading");
      cache.clear();
      await load(true);
    });
  };

  const load = async (force = false) => {
    if (!root.firstElementChild) {
      root.innerHTML = renderHtml(html`
        <div class="page-head"><div class="page-head-main"><span class="eyebrow">Personal center</span><h1 class="page-title">个人中心</h1></div></div>
        <div class="loading-table"><span class="skeleton skeleton-title"></span><div class="skeleton-row"><span class="skeleton skeleton-line"></span><span class="skeleton skeleton-line"></span><span class="skeleton skeleton-line"></span><span class="skeleton skeleton-line"></span></div><div class="skeleton-row"><span class="skeleton skeleton-line"></span><span class="skeleton skeleton-line"></span><span class="skeleton skeleton-line"></span><span class="skeleton skeleton-line"></span></div></div>
      `);
    }
    try {
      if (app.session.hasRole("student")) {
        studentProfile = await app.api.read("student", "profile", {}, { force });
      }
      draw();
    } catch (error) {
      const wrap = document.createElement("div");
      wrap.className = "stack";
      wrap.appendChild(renderErrorPanel(error, { onRetry: () => load(true) }));
      root.replaceChildren(wrap);
    }
  };

  await load(false);
  return root;
}
