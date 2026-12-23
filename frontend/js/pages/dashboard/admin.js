import { html, renderHtml } from "../../core/dom.js";
import { formatDateTime, formatPercent, formatScore } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { kpiCard } from "../../components/kpi-card.js";
import { emptyState } from "../../components/empty-state.js";
import { createChartCard } from "../../components/chart-card.js";
import { buildBarOption } from "../../charts/chart-registry.js";

function greeting(hour) {
  if (hour < 6) return "夜深了";
  if (hour < 12) return "上午好";
  if (hour < 14) return "中午好";
  if (hour < 18) return "下午好";
  return "晚上好";
}

function canNavigate(app, name) {
  return app.router.byName.has(name);
}

export async function render(ctx) {
  const { app } = ctx;
  let semester = app.session.semester;
  if (!semester) {
    try {
      semester = await app.api.call("admin", "get_current_semester", {});
      app.session.setSemester(semester);
    } catch {
      semester = null;
    }
  }
  const semesterId = semester?.semester_id;
  const reads = await Promise.allSettled([
    app.api.read("admin", "list_students", { page: { page: 1, page_size: 1 }, status: "active" }),
    app.api.read("admin", "list_teachers", { page: { page: 1, page_size: 1 }, status: "active" }),
    app.api.read("admin", "list_courses", { page: { page: 1, page_size: 1 }, status: "active" }),
    app.api.read("admin", "list_offerings", { page: { page: 1, page_size: 1 }, ...(semesterId ? { semester_id: semesterId } : {}) }),
    app.api.read("admin", "list_accounts", { page: { page: 1, page_size: 1 } }),
    app.api.read("admin", "list_colleges", { page: { page: 1, page_size: 1 } }),
    app.api.read("admin", "list_majors", { page: { page: 1, page_size: 1 } }),
    app.api.read("admin", "list_classes", { page: { page: 1, page_size: 1 } }),
    app.api.read("admin", "list_registration_requests", { page: { page: 1, page_size: 1 }, status: "pending" }),
    app.api.read("admin", "list_role_requests", { page: { page: 1, page_size: 1 }, status: "pending" }),
    app.api.read("admin", "list_grade_changes", { page: { page: 1, page_size: 1 }, status: "pending" }),
    app.api.read("admin", "list_audit", { page: { page: 1, page_size: 6 } }),
    semesterId ? app.api.read("admin", "course_saturation", { semester_id: semesterId, page: { page: 1, page_size: 100 } }) : Promise.resolve(null),
    semesterId ? app.api.read("admin", "enrollment_report", { semester_id: semesterId, page: { page: 1, page_size: 100 } }) : Promise.resolve(null),
  ]);
  if (reads.slice(0, 12).every((item) => item.status === "rejected")) throw reads[0].reason;
  const val = (index, fallback = null) => (reads[index].status === "fulfilled" ? reads[index].value : fallback);
  const total = (index) => val(index)?.total ?? 0;
  const hasPartial = reads.some((item) => item.status === "rejected");
  const studentTotal = total(0);
  const teacherTotal = total(1);
  const courseTotal = total(2);
  const offeringTotal = total(3);
  const accountTotal = total(4);
  const collegeTotal = total(5);
  const majorTotal = total(6);
  const classTotal = total(7);
  const pendingRegistration = total(8);
  const pendingRole = total(9);
  const pendingGrade = total(10);
  const pendingTotal = pendingRegistration + pendingRole + pendingGrade;
  const recentAudit = val(11)?.items ?? [];
  const saturation = val(12)?.items ?? [];
  const enrollmentRows = val(13)?.items ?? [];
  const adminName = app.session.user?.username || "管理员";
  const now = new Date();

  const saturationTop = [...saturation]
    .sort((a, b) => Number(b.saturation_rate) - Number(a.saturation_rate))
    .slice(0, 8)
    .map((row) => ({ ...row, ratePercent: Number(row.saturation_rate) * 100 }));
  const enrollmentTop = [...enrollmentRows]
    .sort((a, b) => Number(b.enrolled_count) - Number(a.enrolled_count))
    .slice(0, 8)
    .map((row) => ({ ...row, shortLabel: `${row.course_code} · ${row.section_no}班` }));

  const pendingCards = [
    { key: "registrations", route: "admin.registrations", label: "注册申请审核", count: pendingRegistration, icon: "clipboard", hint: "新用户等待开通账号" },
    { key: "role-requests", route: "admin.role-requests", label: "角色申请审核", count: pendingRole, icon: "user-plus", hint: "已有账号申请新角色" },
    { key: "grade-changes", route: "admin.grade-changes", label: "成绩修改审核", count: pendingGrade, icon: "edit", hint: "教师申请更正已锁定/发布成绩" },
  ];

  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Administration workspace</span>
        <h1 class="page-title">${greeting(now.getHours())}，${adminName}</h1>
        <p class="page-desc">从全局视角查看学校组织、人员、教学运行和待办审批情况。所有管理操作均通过后端权限校验并记录审计。</p>
      </div>
    </div>
    ${hasPartial ? html`<div class="callout warning">${icon("warning", 16)}<div>部分统计或待办数据暂时无法加载，以下数字可能不完整。可以刷新页面重试。</div></div>` : ""}
    ${!semesterId ? html`<div class="callout warning">${icon("warning", 16)}<div>尚未设置当前学期，教学运行与报表统计暂不可用。请先在“学期管理”中创建并设置当前学期。</div></div>` : ""}
    <section class="hero-card">
      <div class="hero-main">
        <div class="hero-kicker">${icon("shield", 14)} ${semester?.semester_code || "学业管理系统 · 管理中心"}</div>
        <h2>${adminName}，今天从全局看板开始。</h2>
        <p>当前有 ${studentTotal} 名在册学生、${teacherTotal} 名在岗教师、${courseTotal} 门在库课程和 ${offeringTotal} 个当前学期教学班。还有 ${pendingTotal} 项审批待处理。</p>
        <div class="hero-meta">
          <span>${icon("school", 14)}${collegeTotal} 个学院 · ${majorTotal} 个专业 · ${classTotal} 个班级</span>
          <span>${icon("user", 14)}${accountTotal} 个登录账号</span>
          <span>${icon("calendar", 14)}${semester?.semester_code || "当前学期未设置"}</span>
        </div>
      </div>
      <div class="hero-actions">
        <button class="btn btn-secondary" type="button" data-go="reporting.overview" ${canNavigate(app, "reporting.overview") ? "" : "disabled"}>${icon("chart", 15)}报表中心</button>
        <button class="btn btn-secondary" type="button" data-go="system.status" ${canNavigate(app, "system.status") ? "" : "disabled"}>${icon("activity", 15)}系统状态</button>
        <button class="btn btn-secondary" type="button" data-go="admin.semesters" ${canNavigate(app, "admin.semesters") ? "" : "disabled"}>${icon("calendar", 15)}学期管理</button>
      </div>
    </section>
    <div class="kpi-grid">
      ${kpiCard({ label: "在册学生", value: studentTotal, unit: "人", iconName: "users", tone: "primary", foot: `覆盖 ${classTotal} 个班级` })}
      ${kpiCard({ label: "在岗教师", value: teacherTotal, unit: "人", iconName: "user", tone: "accent", foot: `当前 ${offeringTotal} 个教学班` })}
      ${kpiCard({ label: "在库课程", value: courseTotal, unit: "门", iconName: "book", tone: "purple", foot: `${collegeTotal} 个开课学院` })}
      ${kpiCard({ label: "待办审批", value: pendingTotal, unit: "项", iconName: "clipboard", tone: pendingTotal ? "warning" : "success", foot: `注册 ${pendingRegistration} · 角色 ${pendingRole} · 成绩 ${pendingGrade}` })}
    </div>
    <div class="grid-2">
      <div data-admin-saturation-chart></div>
      <div data-admin-enrollment-chart></div>
    </div>
    <div class="grid-2">
      <section class="card">
        <div class="card-header">
          <div><div class="card-title">待办审批</div><div class="card-subtitle">需要管理员及时处理的申请与审核</div></div>
          <span class="badge ${pendingTotal ? "warning" : "success"}">${pendingTotal} 项</span>
        </div>
        <div class="card-body">
          <div class="stack" style="gap:8px">
            ${pendingCards.map(
              (item) => html`
                <div class="list-row">
                  <span class="list-row-icon" style="${item.count ? "background:var(--warning-bg);color:var(--warning)" : ""}">${icon(item.icon, 17)}</span>
                  <div class="list-row-main">
                    <div class="list-row-title">${item.label} ${item.count ? html`<span class="badge warning">${item.count} 项待处理</span>` : html`<span class="badge success">已清空</span>`}</div>
                    <div class="list-row-desc">${item.hint}</div>
                  </div>
                  <button class="btn btn-secondary btn-sm" type="button" data-go="${item.route}" ${canNavigate(app, item.route) ? "" : "disabled"}>进入处理 ${icon("arrow-right", 14)}</button>
                </div>
              `,
            )}
          </div>
        </div>
      </section>
      <section class="card">
        <div class="card-header">
          <div><div class="card-title">最近管理操作</div><div class="card-subtitle">来自管理操作审计日志 · 最近 ${recentAudit.length} 条</div></div>
          <button class="btn btn-ghost btn-sm" type="button" data-go="admin.audit" ${canNavigate(app, "admin.audit") ? "" : "disabled"}>全部审计 ${icon("arrow-right", 14)}</button>
        </div>
        <div class="card-body">
          ${recentAudit.length
            ? html`
                <div class="stack" style="gap:8px">
                  ${recentAudit.map(
                    (log) => html`
                      <div class="list-row">
                        <span class="list-row-icon">${icon(log.result === "failed" ? "error-circle" : "activity", 16)}</span>
                        <div class="list-row-main">
                          <div class="list-row-title"><span class="mono" style="font-size:12px">${log.action}</span> ${log.result === "success" ? html`<span class="badge success no-dot">成功</span>` : html`<span class="badge danger no-dot">${log.result || "已记录"}</span>`}</div>
                          <div class="list-row-desc">${log.actor_username} · ${formatDateTime(log.created_at)}${log.target_type ? ` · ${log.target_type} #${log.target_id ?? "—"}` : ""}</div>
                        </div>
                        <span class="text-small muted mono">#${log.audit_id}</span>
                      </div>
                    `,
                  )}
                </div>
              `
            : emptyState({ iconName: "list", title: "暂无审计日志", description: "管理操作完成后，审计记录会显示在这里。", compact: true })}
        </div>
      </section>
    </div>
    <section class="card">
      <div class="card-header">
        <div><div class="card-title">快捷管理入口</div><div class="card-subtitle">按业务域进入管理中心的两级分组页面</div></div>
      </div>
      <div class="card-body">
        <div class="module-grid">
          ${[
            ["admin.colleges", "school", "组织与人员", "学院、专业、班级、学生、教师与辅导员"],
            ["admin.courses", "book", "教学资源", "课程先修、教室、开课、排课与教师聘任"],
            ["admin.semesters", "calendar", "学期与流程", "学期状态、当前学期与成绩锁定发布"],
            ["admin.role-requests", "shield", "审批与权限", "注册申请、角色申请、账号与角色权限"],
            ["admin.grade-changes", "edit", "学业与审计", "成绩修改审核与管理操作审计"],
            ["reporting.overview", "chart", "报表与导出", "选课、饱和度、教师与教室统计"],
          ].map(
            ([route, iconName, title, desc]) => html`
              <button class="module-card" type="button" data-go="${route}" ${canNavigate(app, route) ? "" : "disabled"}>
                <span class="module-icon">${icon(iconName, 18)}</span>
                <span><strong>${title}</strong><span>${desc}</span></span>
              </button>
            `,
          )}
        </div>
      </div>
    </section>
  `);
  root.querySelectorAll("[data-go]").forEach((button) =>
    button.addEventListener("click", () => {
      if (button.disabled) return;
      ctx.navigate(button.dataset.go);
    }),
  );

  const charts = [];
  const saturationHost = root.querySelector("[data-admin-saturation-chart]");
  const saturationChart = createChartCard({
    title: "课程饱和度 Top 8",
    subtitle: "当前学期已选人数占容量比例，接近满员或超容量会高亮",
    modes: ["bar", "table"],
    labels: { bar: "饱和度", table: "明细表" },
    empty: saturationTop.length === 0,
    emptyTitle: "暂无课程饱和度数据",
    emptyDescription: "设置当前学期并有开课教学班后，这里会显示各教学班的选课饱和度。",
    height: "short",
    buildOption: () =>
      buildBarOption({
        categories: saturationTop.map((row) => `${row.course_code}·${row.section_no}班`).reverse(),
        values: saturationTop.map((row) => Number(row.ratePercent.toFixed(1))).reverse(),
        name: "饱和度",
        horizontal: true,
        showValue: true,
        axisFormatter: (value) => `${value}%`,
      }),
    table: {
      columns: [
        { label: "教学班", render: (row) => html`<span class="cell-main">${row.course_name}</span><span class="cell-sub mono">${row.course_code} · ${row.section_no} 班</span>` },
        { label: "已选 / 容量", className: "numeric", render: (row) => `${row.enrolled_count} / ${row.capacity}` },
        {
          label: "饱和度",
          className: "numeric",
          render: (row) => {
            const percent = Number(row.saturation_rate) * 100;
            return html`<span class="${percent >= 100 ? "text-danger" : percent >= 85 ? "text-warning" : ""}" style="font-weight:650">${formatPercent(row.saturation_rate, 1)}</span>`;
          },
        },
      ],
      rows: saturationTop,
      rowKey: (row) => row.offering_id,
    },
    onItemClick: () => {
      if (canNavigate(app, "admin.reports.saturation")) ctx.navigate("admin.reports.saturation");
    },
  });
  saturationHost.replaceWith(saturationChart.element);
  charts.push(saturationChart);

  const enrollmentHost = root.querySelector("[data-admin-enrollment-chart]");
  const enrollmentChart = createChartCard({
    title: "教学班选课人数 Top 8",
    subtitle: "当前学期选课报表 · 已选人数与容量",
    modes: ["bar", "table"],
    labels: { bar: "选课人数", table: "选课明细" },
    empty: enrollmentTop.length === 0,
    emptyTitle: "暂无选课报表数据",
    emptyDescription: "当前学期产生选课记录后，这里会显示选课人数排行。",
    height: "short",
    buildOption: () =>
      buildBarOption({
        categories: enrollmentTop.map((row) => row.shortLabel),
        values: enrollmentTop.map((row) => Number(row.enrolled_count) || 0),
        name: "已选人数",
        showValue: true,
      }),
    table: {
      columns: [
        { label: "教学班", render: (row) => html`<span class="cell-main">${row.course_name}</span><span class="cell-sub mono">${row.course_code} · ${row.section_no} 班</span>` },
        { label: "已选", className: "numeric", render: (row) => row.enrolled_count },
        { label: "容量", className: "numeric", render: (row) => row.capacity },
        { label: "退课", className: "numeric", render: (row) => row.dropped_count ?? "—" },
        { label: "饱和度", className: "numeric", render: (row) => formatPercent(row.saturation_rate, 1) },
      ],
      rows: enrollmentTop,
      rowKey: (row) => row.offering_id,
    },
    onItemClick: () => {
      if (canNavigate(app, "admin.reports.enrollment")) ctx.navigate("admin.reports.enrollment");
    },
  });
  enrollmentHost.replaceWith(enrollmentChart.element);
  charts.push(enrollmentChart);
  ctx.onCleanup(() => charts.forEach((chart) => chart.destroy()));
  return root;
}
