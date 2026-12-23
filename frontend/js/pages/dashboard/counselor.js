import { html, renderHtml } from "../../core/dom.js";
import { formatPercent, formatScore } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { kpiCard } from "../../components/kpi-card.js";
import { emptyState } from "../../components/empty-state.js";
import { statusBadge } from "../../components/status-badge.js";
import { createChartCard } from "../../components/chart-card.js";
import { buildBarOption } from "../../charts/chart-registry.js";

function greeting(hour) {
  if (hour < 6) return "夜深了";
  if (hour < 12) return "上午好";
  if (hour < 14) return "中午好";
  if (hour < 18) return "下午好";
  return "晚上好";
}

export async function render(ctx) {
  const { app } = ctx;
  const classesPage = await app.api.read("counselor", "list_classes", { page: { page: 1, page_size: 100 } }, { force: true });
  const classes = classesPage.items ?? [];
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
  const summaries = [];
  let detailIssue = false;
  if (semesterId && classes.length) {
    const reads = await Promise.allSettled(
      classes.flatMap((klass) => [
        app.api.read("counselor", "class_report", { class_id: klass.class_id, semester_id: semesterId }, { force: true }),
        app.api.read("counselor", "warning_students", { class_id: klass.class_id, semester_id: semesterId, page: { page: 1, page_size: 5 } }, { force: true }),
        app.api.read("counselor", "scholarship_candidates", { class_id: klass.class_id, semester_id: semesterId, page: { page: 1, page_size: 5 } }, { force: true }),
      ]),
    );
    classes.forEach((klass, index) => {
      const reportResult = reads[index * 3];
      const warningResult = reads[index * 3 + 1];
      const candidateResult = reads[index * 3 + 2];
      if (reportResult?.status !== "fulfilled" || warningResult?.status !== "fulfilled" || candidateResult?.status !== "fulfilled") detailIssue = true;
      summaries.push({
        klass,
        report: reportResult?.status === "fulfilled" ? reportResult.value : null,
        warnings: warningResult?.status === "fulfilled" ? warningResult.value?.items ?? [] : [],
        candidates: candidateResult?.status === "fulfilled" ? candidateResult.value?.items ?? [] : [],
      });
    });
  }
  const warnings = summaries.flatMap((item) => item.warnings.map((warning) => ({ ...warning, class_id: item.klass.class_id, class_name: item.klass.class_name })));
  warnings.sort((a, b) => (a.warning_level === "serious" ? -1 : 0) - (b.warning_level === "serious" ? -1 : 0) || Number(a.average_score) - Number(b.average_score));
  const candidates = summaries.flatMap((item) => item.candidates.map((candidate) => ({ ...candidate, class_id: item.klass.class_id, class_name: item.klass.class_name })));
  candidates.sort((a, b) => Number(b.average_score) - Number(a.average_score));
  const totalStudents = summaries.reduce((total, item) => total + (item.report?.student_count ?? 0), 0);
  const totalWarnings = summaries.reduce((total, item) => total + (item.report?.warning_count ?? 0), 0);
  const totalCandidates = summaries.reduce((total, item) => total + (item.report?.scholarship_candidate_count ?? 0), 0);
  const counselorName = classes.find((klass) => klass.counselor_name)?.counselor_name || app.session.user?.username || "辅导员";
  const chartRows = summaries
    .filter((item) => item.report && item.report.graded_count > 0)
    .map((item) => ({
      class_id: item.klass.class_id,
      label: item.klass.class_name,
      average_score: item.report.average_score,
      pass_rate: item.report.pass_rate,
      graded_count: item.report.graded_count,
      warning_count: item.report.warning_count,
    }));
  const now = new Date();
  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Counselor workspace</span>
        <h1 class="page-title">${greeting(now.getHours())}，${counselorName} 老师</h1>
        <p class="page-desc">查看你负责班级的学生规模、学业表现与预警情况，及时发现需要帮助的学生，并跟进奖学金候选提醒。</p>
      </div>
    </div>
    ${!semesterId
      ? html`<div class="callout warning">${icon("warning", 16)}<div>系统中尚未设置当前学期，班级学业统计暂不可用。请联系教务管理员设置当前学期后重试。</div></div>`
      : detailIssue
        ? html`<div class="callout warning">${icon("warning", 16)}<div>部分班级的统计或名单暂时无法加载，相关数字可能不完整。可以刷新页面重试。</div></div>`
        : ""}
    <section class="hero-card">
      <div class="hero-main">
        <div class="hero-kicker">${icon("users", 14)} ${semester?.semester_code || "当前学期"}</div>
        <h2>${counselorName} 老师，关注每一位学生的成长。</h2>
        <p>你负责 ${classes.length} 个班级，共有 ${totalStudents} 名学生。当前有 ${totalWarnings} 名学生触发学业预警，${totalCandidates} 名学生进入奖学金候选范围。</p>
        <div class="hero-meta">
          <span>${icon("school", 14)}${classes.length} 个负责班级</span>
          <span>${icon("users", 14)}${totalStudents} 名学生</span>
          <span>${icon("warning", 14)}${totalWarnings} 条学业预警</span>
        </div>
      </div>
      <div class="hero-actions">
        <button class="btn btn-secondary" type="button" data-go-classes>${icon("school", 15)}负责班级</button>
        ${classes[0] ? html`<button class="btn btn-secondary" type="button" data-open-first-class>${icon("activity", 15)}查看班级报表</button>` : ""}
      </div>
    </section>
    <div class="kpi-grid">
      ${kpiCard({ label: "负责班级", value: classes.length, unit: "个", iconName: "school", tone: "primary", foot: "由教务分配带班关系" })}
      ${kpiCard({ label: "覆盖学生", value: totalStudents, unit: "人", iconName: "users", tone: "accent", foot: "按负责班级汇总" })}
      ${kpiCard({ label: "学业预警", value: totalWarnings, unit: "人", iconName: "warning", tone: totalWarnings ? "warning" : "success", foot: "由班级报表口径汇总" })}
      ${kpiCard({ label: "奖学金候选", value: totalCandidates, unit: "人", iconName: "trend-up", tone: "purple", foot: "达到平均分且无不及格课程" })}
    </div>
    <div class="grid-2">
      <section class="card">
        <div class="card-header">
          <div><div class="card-title">学业预警提醒</div><div class="card-subtitle">按预警等级与平均分排序，点击可下钻学生详情</div></div>
          <span class="badge warning">${totalWarnings} 条</span>
        </div>
        <div class="card-body">
          ${warnings.length
            ? html`
                <div class="stack" style="gap:8px">
                  ${warnings.slice(0, 6).map(
                    (warning) => html`
                      <div class="list-row">
                        <span class="list-row-icon" style="${warning.warning_level === "serious" ? "background:var(--danger-bg);color:var(--danger)" : "background:var(--warning-bg);color:var(--warning)"}">${icon("warning", 17)}</span>
                        <div class="list-row-main">
                          <div class="list-row-title">${warning.full_name} ${statusBadge(warning.warning_level)} <span class="tag">${warning.class_code || warning.class_name}</span></div>
                          <div class="list-row-desc">平均分 ${formatScore(warning.average_score, 1)} · 不及格 ${warning.failed_courses} 门 / 共 ${warning.total_courses} 门 · ${warning.reasons.join("、") || "达到预警阈值"}</div>
                        </div>
                        <button class="btn btn-ghost btn-sm" type="button" data-open-warning="${warning.class_id}">查看 ${icon("arrow-right", 14)}</button>
                      </div>
                    `,
                  )}
                </div>
              `
            : emptyState({ iconName: "check-circle", title: "暂无学业预警学生", description: "当前学期负责班级没有学生触发预警阈值。", compact: true })}
        </div>
      </section>
      <div data-counselor-chart></div>
    </div>
    <div class="grid-2">
      <section class="card">
        <div class="card-header">
          <div><div class="card-title">奖学金候选提醒</div><div class="card-subtitle">达到后端配置的平均分与无不及格课程条件</div></div>
          <span class="badge purple">${totalCandidates} 人</span>
        </div>
        <div class="card-body">
          ${candidates.length
            ? html`
                <div class="stack" style="gap:8px">
                  ${candidates.slice(0, 6).map(
                    (candidate) => html`
                      <div class="list-row">
                        <span class="list-row-icon" style="background:var(--purple-bg);color:var(--purple)">${icon("trend-up", 17)}</span>
                        <div class="list-row-main">
                          <div class="list-row-title">${candidate.full_name} <span class="tag">${candidate.class_code || candidate.class_name}</span></div>
                          <div class="list-row-desc">平均分 ${formatScore(candidate.average_score, 2)} · 已修课程 ${candidate.total_courses} 门 · 不及格 ${candidate.failed_courses} 门</div>
                        </div>
                        <button class="btn btn-ghost btn-sm" type="button" data-open-candidate="${candidate.class_id}">查看 ${icon("arrow-right", 14)}</button>
                      </div>
                    `,
                  )}
                </div>
              `
            : emptyState({ iconName: "trend-up", title: "暂无奖学金候选学生", description: "当前班级中没有学生同时满足成绩排名与无不及格课程条件。", compact: true })}
        </div>
      </section>
      <section class="card">
        <div class="card-header">
          <div><div class="card-title">负责班级</div><div class="card-subtitle">点击进入班级查看学生、统计与名单</div></div>
          <button class="btn btn-ghost btn-sm" type="button" data-go-classes>全部班级 ${icon("arrow-right", 14)}</button>
        </div>
        <div class="card-body">
          ${classes.length
            ? html`
                <div class="stack" style="gap:8px">
                  ${classes.slice(0, 5).map((klass) => {
                    const summary = summaries.find((item) => item.klass.class_id === klass.class_id);
                    return html`
                      <div class="list-row">
                        <span class="list-row-icon">${icon("school", 17)}</span>
                        <div class="list-row-main">
                          <div class="list-row-title">${klass.class_name} <span class="course-code">${klass.class_code}</span></div>
                          <div class="list-row-desc">${klass.major_name || "专业待完善"} · ${summary?.report?.student_count ?? "—"} 名学生${summary?.report?.average_score != null ? ` · 平均分 ${formatScore(summary.report.average_score, 1)}` : ""}</div>
                        </div>
                        <button class="btn btn-secondary btn-sm" type="button" data-open-class="${klass.class_id}">进入班级 ${icon("arrow-right", 14)}</button>
                      </div>
                    `;
                  })}
                </div>
              `
            : emptyState({ iconName: "school", title: "暂无负责班级", description: "教务管理员为你分配带班关系后，班级会出现在这里。" })}
        </div>
      </section>
    </div>
  `);
  root.querySelectorAll("[data-go-classes]").forEach((button) => button.addEventListener("click", () => ctx.navigate("counselor.classes")));
  root.querySelector("[data-open-first-class]")?.addEventListener("click", () =>
    ctx.navigate("counselor.class", { classId: classes[0].class_id }, { tab: "report" }),
  );
  root.querySelectorAll("[data-open-class]").forEach((button) =>
    button.addEventListener("click", () => ctx.navigate("counselor.class", { classId: button.dataset.openClass })),
  );
  root.querySelectorAll("[data-open-warning]").forEach((button) =>
    button.addEventListener("click", () => ctx.navigate("counselor.class", { classId: button.dataset.openWarning }, { tab: "warnings" })),
  );
  root.querySelectorAll("[data-open-candidate]").forEach((button) =>
    button.addEventListener("click", () => ctx.navigate("counselor.class", { classId: button.dataset.openCandidate }, { tab: "scholarships" })),
  );
  const chartHost = root.querySelector("[data-counselor-chart]");
  if (chartHost) {
    const chart = createChartCard({
      title: "负责班级平均分",
      subtitle: "当前学期已发布成绩 · 点击柱条进入班级成绩统计",
      modes: ["bar", "table"],
      labels: { bar: "平均分", table: "班级表" },
      empty: chartRows.length === 0,
      emptyTitle: "暂无班级成绩统计",
      emptyDescription: "当前学期有已发布成绩后，这里会生成班级平均分对比。",
      height: "short",
      buildOption: () =>
        buildBarOption({
          categories: chartRows.map((row) => row.label),
          values: chartRows.map((row) => Number(row.average_score ?? 0)),
          name: "平均分",
          max: 100,
          showValue: true,
        }),
      table: {
        columns: [
          { label: "班级", render: (row) => row.label },
          { label: "平均分", className: "numeric", render: (row) => formatScore(row.average_score, 1) },
          { label: "及格率", className: "numeric", render: (row) => formatPercent(row.pass_rate, 1) },
          { label: "预警人数", className: "numeric", render: (row) => row.warning_count },
        ],
        rows: chartRows,
        rowKey: (row) => row.class_id,
      },
      onItemClick: (params) => {
        const row = chartRows[params.dataIndex];
        if (row) ctx.navigate("counselor.class", { classId: row.class_id }, { tab: "stats" });
      },
    });
    chartHost.replaceWith(chart.element);
    ctx.onCleanup(() => chart.destroy());
  }
  return root;
}
