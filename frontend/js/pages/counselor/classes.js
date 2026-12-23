import { html, renderHtml } from "../../core/dom.js";
import { icon } from "../../components/icon.js";
import { createFilterBar } from "../../components/filter-bar.js";
import { renderPagination, paginationText } from "../../components/pagination.js";
import { renderErrorPanel } from "../../components/error-state.js";
import { statusBadge } from "../../components/status-badge.js";
import { emptyState } from "../../components/empty-state.js";
import { toast } from "../../components/toast.js";

function classCard(klass, index) {
  return html`
    <article class="course-card" data-class-index="${index}">
      <div class="flex items-center justify-between gap-8">
        <span class="course-code">${klass.class_code}</span>
        ${statusBadge(klass.status)}
      </div>
      <div>
        <div class="course-title">${klass.class_name}</div>
        <div class="course-sub">${klass.college_name || "学院待完善"} · ${klass.major_name || "专业待完善"}</div>
      </div>
      <div class="course-meta">
        <span>${icon("calendar", 14)}${klass.grade_year} 级</span>
        <span>${icon("school", 14)}预计 ${klass.expected_graduation_year ?? klass.grade_year + 4} 年毕业</span>
      </div>
      <div class="course-actions">
        <span class="text-small muted">${klass.counselor_name ? `辅导员 ${klass.counselor_name}` : "辅导员待分配"}</span>
        <button class="btn btn-primary" type="button" data-open-class>${icon("arrow-right", 14)}进入班级</button>
      </div>
    </article>
  `;
}

export async function render(ctx) {
  const { app } = ctx;
  const pageSize = 9;
  let query = { ...ctx.query };
  let data = null;
  let loading = false;
  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Assigned classes</span>
        <h1 class="page-title">负责班级</h1>
        <p class="page-desc">查看教务分配给你负责的班级。进入班级后可查看学生名单、成绩统计、学业预警名单、奖学金候选与班级报表。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-classes-refresh>${icon("refresh", 15)}刷新班级</button>
      </div>
    </div>
    <div data-classes-filter></div>
    <div data-classes-body></div>
  `);
  const body = root.querySelector("[data-classes-body]");
  const filter = createFilterBar({
    fields: [
      { name: "keyword", label: "班级 / 专业", type: "search", placeholder: "班级名称、编码或专业" },
      {
        name: "status",
        label: "班级状态",
        type: "select",
        placeholder: "全部状态",
        options: [
          { value: "active", label: "正常" },
          { value: "inactive", label: "停用" },
        ],
      },
    ],
    values: query,
    onSubmit: (values) => {
      query = { ...values, page: "1" };
      ctx.setQuery(query);
      load(false);
    },
    onReset: () => {
      query = { page: "1" };
      ctx.setQuery(query);
      load(false);
    },
  });
  root.querySelector("[data-classes-filter]").replaceWith(filter.element);

  function draw() {
    if (!data) return;
    const items = data.items ?? [];
    body.innerHTML = renderHtml(html`
      <div class="section-title">
        <h3>当前负责的班级</h3>
        <span>共 ${data.total} 个班级</span>
      </div>
      ${items.length
        ? html`
            <div class="course-grid">${items.map((klass, index) => classCard(klass, index))}</div>
            <div class="table-footer">
              <span class="table-count">${paginationText(data.total, data.page, data.page_size)}</span>
              <div data-pagination></div>
            </div>
          `
        : html`
            <section class="card">
              <div class="card-body">
                ${emptyState({ iconName: "school", title: "没有符合条件的负责班级", description: "可以清空筛选条件后重新查询。只有教务为你分配带班关系后，班级才会显示在这里。" })}
              </div>
            </section>
          `}
    `);
    body.querySelector("[data-pagination]")?.replaceWith(
      renderPagination({
        page: data.page,
        pageSize: data.page_size,
        total: data.total,
        onChange: (next) => {
          query = { ...query, page: String(next) };
          ctx.setQuery(query);
          app.shell?.pageScroll.scrollTo({ top: 0, behavior: "smooth" });
          load(false);
        },
      }),
    );
  }

  async function load(force = false) {
    if (loading) return;
    loading = true;
    let reload = false;
    if (!data) {
      body.innerHTML = renderHtml(html`
        <div class="course-grid" aria-hidden="true">
          ${Array.from({ length: 3 }, () => html`
            <div class="course-card">
              <span class="skeleton skeleton-line" style="width:32%"></span>
              <span class="skeleton skeleton-title" style="width:64%"></span>
              <span class="skeleton skeleton-line" style="width:82%"></span>
              <span class="skeleton skeleton-line" style="width:90%;margin-top:18px"></span>
            </div>
          `)}
        </div>
      `);
    }
    try {
      const page = Math.max(1, Number(query.page) || 1);
      const request = { page: { page, page_size: pageSize } };
      if (query.keyword) request.keyword = query.keyword;
      if (query.status) request.status = query.status;
      const result = await app.api.read("counselor", "list_classes", request, { force });
      const totalPages = Math.max(1, Math.ceil((result.total ?? 0) / (result.page_size ?? pageSize)));
      if (page > totalPages) {
        query = { ...query, page: String(totalPages) };
        ctx.setQuery(query);
        reload = true;
        return;
      }
      data = result;
      draw();
    } catch (error) {
      body.replaceChildren(renderErrorPanel(error, { onRetry: () => load(true) }));
    } finally {
      loading = false;
      if (reload) load(force);
    }
  }

  body.addEventListener("click", (event) => {
    const button = event.target.closest("[data-open-class]");
    if (!button) return;
    const card = button.closest("[data-class-index]");
    const klass = data?.items?.[Number(card?.dataset.classIndex)];
    if (klass) ctx.navigate("counselor.class", { classId: klass.class_id });
  });
  root.querySelector("[data-classes-refresh]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    try {
      data = null;
      await load(true);
    } catch (error) {
      toast.error(error);
    } finally {
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  });
  load(false);
  return root;
}
