import { html, renderHtml } from "../../core/dom.js";
import { formatScore, statusLabel } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { confirmAction } from "../../components/confirm-dialog.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { renderErrorPanel } from "../../components/error-state.js";
import { renderPagination, paginationText } from "../../components/pagination.js";
import { statusBadge } from "../../components/status-badge.js";
import { toast } from "../../components/toast.js";

function capacityView(offering) {
  const capacity = Number(offering.capacity) || 0;
  const enrolled = Number(offering.enrolled_count) || 0;
  const ratio = capacity > 0 ? Math.min(1, enrolled / capacity) : 0;
  const remaining = Math.max(0, capacity - enrolled);
  let tone = "";
  if (ratio >= 1) tone = "danger";
  else if (ratio >= 0.85) tone = "warning";
  return { capacity, enrolled, ratio, remaining, tone };
}

function offeringDetailMarkup(offering) {
  const view = capacityView(offering);
  return html`
    <div class="stack">
      <div class="stat-strip">
        <div><span>已选人数</span><strong>${view.enrolled}</strong></div>
        <div><span>容量</span><strong>${view.capacity}</strong></div>
        <div><span>剩余名额</span><strong>${view.remaining}</strong></div>
        <div><span>学分</span><strong>${formatScore(offering.credits, 1)}</strong></div>
      </div>
      <div class="progress ${view.tone}"><span style="width:${(view.ratio * 100).toFixed(0)}%"></span></div>
      <dl class="description-list">
        <div class="description-item"><dt>课程代码</dt><dd class="mono">${offering.course_code}</dd></div>
        <div class="description-item"><dt>教学班</dt><dd>${offering.section_no} 班</dd></div>
        <div class="description-item"><dt>主讲教师</dt><dd>${offering.primary_teacher_name || "待定"}</dd></div>
        <div class="description-item"><dt>开课状态</dt><dd>${statusBadge(offering.status)}</dd></div>
        <div class="description-item"><dt>成绩构成</dt><dd>平时 ${offering.usual_weight_percent}% · 期末 ${offering.exam_weight_percent}%</dd></div>
        <div class="description-item"><dt>考核方式</dt><dd>${offering.exam_type || "—"}</dd></div>
        <div class="description-item"><dt>开课学期</dt><dd>${offering.semester_code || "当前学期"}</dd></div>
        <div class="description-item"><dt>最低开班人数</dt><dd>${offering.min_students}</dd></div>
        <div class="description-item span-all"><dt>课程类型</dt><dd>${offering.course_type || "—"}</dd></div>
        <div class="description-item span-all"><dt>备注</dt><dd>${offering.remark || "—"}</dd></div>
      </dl>
      ${view.remaining <= 0 ? html`<div class="callout warning">${icon("warning", 16)}<div>该教学班容量已满，当前不能提交选课。</div></div>` : ""}
    </div>
  `;
}

function offeringCard(offering, index) {
  const view = capacityView(offering);
  const unavailable = offering.status !== "open" || view.remaining <= 0;
  const buttonText = view.remaining <= 0 ? "名额已满" : offering.status !== "open" ? "暂不可选" : "确认选课";
  return html`
    <article class="course-card" data-offering-index="${index}">
      <div class="flex items-center justify-between gap-8">
        <span class="course-code">${offering.course_code}</span>
        ${statusBadge(offering.status)}
      </div>
      <div>
        <div class="course-title">${offering.course_name}</div>
        <div class="course-sub">${offering.section_no} 班 · ${offering.primary_teacher_name || "教师待定"}</div>
      </div>
      <div class="course-meta">
        <span>${icon("layers", 14)}${formatScore(offering.credits, 1)} 学分</span>
        <span>${icon("chart", 14)}平时 ${offering.usual_weight_percent}% / 期末 ${offering.exam_weight_percent}%</span>
        ${offering.exam_type ? html`<span>${icon("clipboard", 14)}${offering.exam_type}</span>` : ""}
      </div>
      <div class="course-capacity">
        <div class="course-capacity-label"><span>已选 ${view.enrolled} / ${view.capacity}</span><span>${view.tone === "danger" ? "已满" : `余 ${view.remaining}`}</span></div>
        <div class="progress ${view.tone}"><span style="width:${(view.ratio * 100).toFixed(0)}%"></span></div>
      </div>
      <div class="course-actions">
        <button class="btn btn-ghost" type="button" data-action="detail">${icon("eye", 14)}查看详情</button>
        <button class="btn btn-primary" type="button" data-action="enroll" ${unavailable ? "disabled" : ""} data-write>${icon("plus", 14)}${buttonText}</button>
      </div>
    </article>
  `;
}

function gridSkeleton() {
  return html`
    <div class="course-grid" aria-hidden="true">
      ${Array.from({ length: 6 }, () => html`
        <div class="course-card">
          <span class="skeleton skeleton-line" style="width:34%"></span>
          <span class="skeleton skeleton-title" style="width:72%;margin:2px 0 0"></span>
          <span class="skeleton skeleton-line" style="width:54%"></span>
          <span class="skeleton skeleton-line" style="width:82%"></span>
          <span class="skeleton skeleton-line" style="width:100%;height:7px;margin-top:14px"></span>
          <span class="skeleton skeleton-line" style="width:64%;margin-top:6px"></span>
        </div>
      `)}
    </div>
  `;
}

export async function render(ctx) {
  const { app } = ctx;
  const pageSize = 9;
  let currentPage = Math.max(1, Number(ctx.query.page) || 1);
  let keyword = ctx.node.state.courseKeyword || "";
  let data = null;
  let visibleItems = [];
  let loading = false;

  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Course selection</span>
        <h1 class="page-title">可选课程</h1>
        <p class="page-desc">浏览当前学期开放选课的教学班，确认课程容量、学分与成绩构成后提交选课。选课请求带有幂等保护，网络重试不会重复占用名额。</p>
      </div>
      <div class="page-actions">
        <div class="input-icon" style="width:240px">
          ${icon("search", 15)}
          <input class="input input-sm" type="search" placeholder="在当前页查找课程或教师" data-course-search value="${keyword}" aria-label="在当前页查找课程或教师" />
        </div>
        <button class="btn btn-secondary" type="button" data-course-refresh>${icon("refresh", 15)}刷新</button>
      </div>
    </div>
    <div data-course-body></div>
  `);
  const body = root.querySelector("[data-course-body]");
  const searchInput = root.querySelector("[data-course-search]");

  function drawList() {
    if (!data) return;
    const items = data.items ?? [];
    const normalized = keyword.trim().toLowerCase();
    visibleItems = normalized
      ? items.filter((item) => `${item.course_name} ${item.course_code} ${item.primary_teacher_name || ""} ${item.section_no}`.toLowerCase().includes(normalized))
      : items;
    const section = html`
      ${data.total > 0
        ? html`
            <div class="section-title">
              <h3>${data.semester_code || items[0]?.semester_code || "当前学期"} 可选教学班</h3>
              <span>${normalized ? `当前页匹配 ${visibleItems.length} 门` : `共 ${data.total} 门课程`}</span>
            </div>
            ${visibleItems.length
              ? html`<div class="course-grid">${visibleItems.map((item, index) => offeringCard(item, index))}</div>`
              : html`<div class="card"><div class="card-body">${htmlSafeEmpty("当前页没有匹配的课程", "可以清空搜索关键字，或翻到其他页继续查找。")}</div></div>`}
            <div class="table-footer">
              <span class="table-count">${paginationText(data.total, data.page, data.page_size)}</span>
              <div data-pagination></div>
            </div>
          `
        : html`
            <div class="card">
              <div class="card-body">
                <div class="empty-state">
                  <div class="state-icon">${icon("book", 24)}</div>
                  <div class="state-title">当前学期暂无可选课程</div>
                  <div class="state-desc">只有状态为开放且尚未满员的教学班才会出现在这里。请稍后刷新，或确认教务是否已发布开课计划。</div>
                </div>
              </div>
            </div>
          `}
    `;
    body.innerHTML = renderHtml(section);
    if (data.total > 0) {
      body.querySelector("[data-pagination]")?.replaceWith(
        renderPagination({
          page: data.page,
          pageSize: data.page_size,
          total: data.total,
          onChange: (next) => goPage(next),
        }),
      );
    }
  }

  function htmlSafeEmpty(title, description) {
    return html`
      <div class="empty-state compact">
        <div class="state-icon">${icon("search", 22)}</div>
        <div class="state-title">${title}</div>
        <div class="state-desc">${description}</div>
      </div>
    `;
  }

  async function load(force = false) {
    if (loading) return;
    loading = true;
    let reload = false;
    if (!data) body.innerHTML = renderHtml(gridSkeleton());
    else {
      const existing = body.querySelector(".course-grid");
      if (existing) existing.style.opacity = "0.55";
    }
    try {
      const result = await app.api.read(
        "student",
        "available_courses",
        { page: { page: currentPage, page_size: pageSize } },
        { force },
      );
      const totalPages = Math.max(1, Math.ceil((result.total ?? 0) / (result.page_size ?? pageSize)));
      if (currentPage > totalPages) {
        currentPage = totalPages;
        ctx.setQuery({ ...ctx.query, page: String(currentPage) });
        reload = true;
        return;
      }
      data = result;
      if (data.items?.[0]?.semester_code && !app.session.semester) {
        app.session.setSemester({ semester_id: data.items[0].semester_id, semester_code: data.items[0].semester_code });
      }
      drawList();
    } catch (error) {
      body.replaceChildren(renderErrorPanel(error, { onRetry: () => load(true) }));
    } finally {
      loading = false;
      if (reload) load(force);
    }
  }

  function goPage(next) {
    if (!data || next === currentPage || next < 1) return;
    currentPage = next;
    ctx.node.state.coursePage = next;
    ctx.setQuery({ ...ctx.query, page: String(next) });
    app.shell?.pageScroll.scrollTo({ top: 0, behavior: "smooth" });
    load(false);
  }

  function openOffering(offering) {
    const view = capacityView(offering);
    const available = offering.status === "open" && view.remaining > 0;
    const drawer = openDrawer({
      title: offering.course_name,
      subtitle: `${offering.course_code} · ${offering.section_no} 班`,
      body: offeringDetailMarkup(offering),
      footer: html`
        <button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>
        ${available ? html`<button class="btn btn-primary" type="button" data-drawer-enroll data-write>${icon("plus", 15)}确认选课</button>` : ""}
      `,
    });
    if (available) {
      drawer.footer.querySelector("[data-drawer-enroll]").addEventListener("click", () => {
        drawer.close();
        enroll(offering);
      });
    }
  }

  async function enroll(offering) {
    const view = capacityView(offering);
    const accepted = await confirmAction({
      title: "确认选修这门课程？",
      message: `将为你登记「${offering.course_name}」${offering.section_no} 班。提交前请确认上课时间不与已选课程冲突。`,
      details: html`课程代码 ${offering.course_code} · ${formatScore(offering.credits, 1)} 学分<br />当前已选 ${view.enrolled}/${view.capacity}，剩余 ${view.remaining} 个名额<br />选课成功后可在“已选课程”查看或退课。`,
      confirmText: "确认选课",
      iconName: "book",
    });
    if (!accepted) return;
    const scope = String(offering.offering_id);
    const idempotencyKey = app.idempotency.keyFor("student", "enroll", scope);
    try {
      const result = await app.api.call(
        "student",
        "enroll",
        { offering_id: offering.offering_id },
        { idempotencyKey },
      );
      app.idempotency.clear("student", "enroll", scope);
      toast.operation(result, "选课成功");
      await load(true);
    } catch (error) {
      toast.error(error);
    }
  }

  body.addEventListener("click", (event) => {
    const actionButton = event.target.closest("[data-action]");
    if (!actionButton) return;
    const card = actionButton.closest("[data-offering-index]");
    const offering = visibleItems[Number(card?.dataset.offeringIndex)];
    if (!offering) return;
    if (actionButton.dataset.action === "detail") openOffering(offering);
    if (actionButton.dataset.action === "enroll") enroll(offering);
  });
  searchInput.addEventListener("input", () => {
    keyword = searchInput.value;
    ctx.node.state.courseKeyword = keyword;
    drawList();
  });
  root.querySelector("[data-course-refresh]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    await load(true);
    if (button.isConnected) {
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  });

  load(false);
  return root;
}
