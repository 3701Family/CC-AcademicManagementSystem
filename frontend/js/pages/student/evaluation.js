import { html, renderHtml } from "../../core/dom.js";
import { formatScore } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { emptyState } from "../../components/empty-state.js";
import { renderErrorPanel } from "../../components/error-state.js";
import { openFormDialog } from "../../components/form-panel.js";
import { statusBadge } from "../../components/status-badge.js";
import { toast } from "../../components/toast.js";

const SCORE_OPTIONS = [
  { value: "5", label: "5 分 · 非常满意" },
  { value: "4", label: "4 分 · 满意" },
  { value: "3", label: "3 分 · 一般" },
  { value: "2", label: "2 分 · 不太满意" },
  { value: "1", label: "1 分 · 很不满意" },
];

function rowsMarkup(offerings, evaluated) {
  return offerings.map((offering) => {
    const done = evaluated.has(Number(offering.offering_id));
    return html`
      <div class="list-row" data-evaluation-offering="${offering.offering_id}">
        <span class="list-row-icon">${icon("book", 17)}</span>
        <div class="list-row-main">
          <div class="list-row-title">${offering.course_name} <span class="course-code">${offering.course_code}</span> ${statusBadge(offering.enrollment_status)}</div>
          <div class="list-row-desc">${offering.section_no} 班 · ${formatScore(offering.credits, 1)} 学分 · ${offering.semester_code || "当前学期"}${done ? " · 本次会话已提交评价" : ""}</div>
        </div>
        <button class="btn ${done ? "btn-secondary" : "btn-primary"} btn-sm" type="button" data-evaluate-offering="${offering.offering_id}" ${done ? "disabled" : ""} data-write>
          ${icon(done ? "check-circle" : "edit", 14)}${done ? "已评价" : "评价课程"}
        </button>
      </div>
    `;
  });
}

export async function render(ctx) {
  const { app } = ctx;
  let result;
  try {
    result = await app.api.read("student", "selected_courses", { page: { page: 1, page_size: 100 } }, { force: true });
  } catch (error) {
    const root = document.createElement("div");
    root.className = "stack";
    root.appendChild(renderErrorPanel(error, { onRetry: () => ctx.refresh() }));
    return root;
  }
  const offerings = (result.items ?? []).filter((item) => ["enrolled", "completed"].includes(item.enrollment_status));
  const evaluated = new Set((ctx.node.state.evaluatedOfferings ?? []).map(Number));
  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Course feedback</span>
        <h1 class="page-title">课程评价</h1>
        <p class="page-desc">对已选或已完成的课程进行教学反馈。评价开放时间与匿名设置由后端处理，提交成功后不会在前端保存个人评价内容。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-evaluation-refresh>${icon("refresh", 15)}刷新</button>
      </div>
    </div>
    <div class="callout">
      ${icon("info", 16)}
      <div>评价包含教学态度、教学内容和作业量三项，每项 1–5 分。评价是否开放以及是否允许重复提交，均以后端规则为准。</div>
    </div>
    <section class="card">
      <div class="card-header">
        <div><div class="card-title">可评价课程</div><div class="card-subtitle">来自当前已选课程中状态为“在读”或“已完成”的记录</div></div>
      </div>
      <div class="card-body" data-evaluation-list></div>
    </section>
  `);
  const list = root.querySelector("[data-evaluation-list]");

  function drawRows() {
    const marked = new Set((ctx.node.state.evaluatedOfferings ?? []).map(Number));
    if (!offerings.length) {
      list.innerHTML = renderHtml(html`
        ${emptyState({
          iconName: "edit",
          title: "暂无可评价课程",
          description: "只有已选或已完成的课程可以评价。你可以先前往可选课程选择当前学期开放的教学班。",
          action: html`<button class="btn btn-primary btn-sm" type="button" data-go-courses>${icon("arrow-right", 14)}去选课</button>`,
        })}
      `);
      list.querySelector("[data-go-courses]")?.addEventListener("click", () => ctx.navigate("student.available-courses"));
      return;
    }
    list.innerHTML = renderHtml(html`<div class="stack" style="gap:8px">${rowsMarkup(offerings, marked)}</div>`);
  }

  async function evaluate(offering) {
    const submitted = await openFormDialog({
      title: `评价「${offering.course_name}」`,
      subtitle: `${offering.course_code} · ${offering.section_no} 班 · ${offering.semester_code || "当前学期"}`,
      size: "wide",
      fields: [
        { name: "teaching_score", label: "教学态度与讲授", type: "select", required: true, options: SCORE_OPTIONS, placeholder: "请选择评分", span: "all" },
        { name: "content_score", label: "教学内容与收获", type: "select", required: true, options: SCORE_OPTIONS, placeholder: "请选择评分", span: "all" },
        { name: "workload_score", label: "作业量与学习负担", type: "select", required: true, options: SCORE_OPTIONS, placeholder: "请选择评分", span: "all" },
        { name: "comment", label: "文字评价", type: "textarea", rows: 4, placeholder: "可填写对课程内容、教学方式或学习体验的具体建议（选填）" },
        { name: "anonymous", label: "匿名提交评价", type: "checkbox", default: true, help: "匿名仅影响教师端是否展示身份信息，后端仍会保留审计关联。" },
      ],
      submitText: "提交评价",
      submitIcon: "send",
      onSubmit: async (values) => {
        return app.api.call("student", "evaluate", {
          offering_id: offering.offering_id,
          teaching_score: Number(values.teaching_score),
          content_score: Number(values.content_score),
          workload_score: Number(values.workload_score),
          comment: values.comment ?? "",
          anonymous: Boolean(values.anonymous),
        });
      },
    });
    if (!submitted) return;
    const next = new Set((ctx.node.state.evaluatedOfferings ?? []).map(Number));
    next.add(Number(offering.offering_id));
    ctx.node.state.evaluatedOfferings = [...next];
    toast.operation(submitted, "课程评价已提交");
    drawRows();
  }

  list.addEventListener("click", (event) => {
    const button = event.target.closest("[data-evaluate-offering]");
    if (!button) return;
    const offering = offerings.find((item) => Number(item.offering_id) === Number(button.dataset.evaluateOffering));
    if (offering) evaluate(offering);
  });
  root.querySelector("[data-evaluation-refresh]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    try {
      const fresh = await app.api.read("student", "selected_courses", { page: { page: 1, page_size: 100 } }, { force: true });
      offerings.splice(0, offerings.length, ...(fresh.items ?? []).filter((item) => ["enrolled", "completed"].includes(item.enrollment_status)));
      drawRows();
    } catch (error) {
      toast.error(error);
    } finally {
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  });
  drawRows();
  return root;
}
