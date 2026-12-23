import { html, renderHtml } from "../../core/dom.js";
import { formatScore } from "../../core/formatter.js";
import { cache } from "../../core/cache.js";
import { icon } from "../../components/icon.js";
import { createFilterBar } from "../../components/filter-bar.js";
import { renderDataTable } from "../../components/data-table.js";
import { renderTableFooter } from "../../components/pagination.js";
import { renderErrorPanel } from "../../components/error-state.js";
import { statusBadge } from "../../components/status-badge.js";
import { tableSkeleton } from "../../components/skeleton.js";
import { toast } from "../../components/toast.js";

const STATUS_OPTIONS = [
  { value: "open", label: "开放中" },
  { value: "draft", label: "草稿" },
  { value: "closed", label: "已关闭" },
  { value: "finished", label: "已结束" },
  { value: "cancelled", label: "已取消" },
];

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
        <span class="eyebrow">My teaching</span>
        <h1 class="page-title">我的教学班</h1>
        <p class="page-desc">查看本人授课的教学班，进入后可查看学生名单、录入与提交成绩、查看统计图表并提交成绩修改申请。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-offerings-refresh>${icon("refresh", 15)}刷新教学班</button>
      </div>
    </div>
    <div data-offerings-filter></div>
    <div data-offerings-body></div>
  `);
  const filterHost = root.querySelector("[data-offerings-filter]");
  const body = root.querySelector("[data-offerings-body]");

  const filter = createFilterBar({
    fields: [
      { name: "keyword", label: "课程 / 教学班", type: "search", placeholder: "课程名称、代码或说明" },
      { name: "status", label: "开课状态", type: "select", options: STATUS_OPTIONS, placeholder: "全部状态" },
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
  filterHost.replaceWith(filter.element);

  const columns = [
    {
      label: "课程与教学班",
      render: (row) => html`
        <span class="cell-main">${row.course_name}</span>
        <span class="cell-sub mono">${row.course_code} · ${row.section_no} 班${row.primary_teacher_name ? ` · ${row.primary_teacher_name}` : ""}</span>
      `,
    },
    { label: "学期", render: (row) => row.semester_code || `#${row.semester_id}` },
    { label: "开课状态", render: (row) => statusBadge(row.status) },
    {
      label: "人数",
      render: (row) => {
        const capacity = Number(row.capacity) || 0;
        const enrolled = Number(row.enrolled_count) || 0;
        const ratio = capacity > 0 ? Math.min(1, enrolled / capacity) : 0;
        const tone = ratio >= 1 ? "danger" : ratio >= 0.85 ? "warning" : "";
        return html`
          <div class="progress-row" style="min-width:132px">
            <div class="progress ${tone}"><span style="width:${(ratio * 100).toFixed(0)}%"></span></div>
            <span class="progress-value">${enrolled} / ${capacity}</span>
          </div>
        `;
      },
    },
    { label: "学分", className: "numeric", render: (row) => formatScore(row.credits, 1) },
    {
      label: "成绩构成",
      render: (row) => html`<span class="nowrap">平时 ${row.usual_weight_percent}% · 期末 ${row.exam_weight_percent}%</span>`,
    },
    {
      label: "操作",
      className: "actions-cell",
      render: (row) => html`
        <div class="row-actions">
          <button class="btn btn-soft btn-sm" type="button" data-open-offering="${row.offering_id}">${icon("arrow-right", 14)}进入教学班</button>
        </div>
      `,
    },
  ];

  function draw() {
    if (!data) return;
    const card = document.createElement("section");
    card.className = "card";
    card.innerHTML = renderHtml(html`
      <div class="card-header">
        <div><div class="card-title">教学班列表</div><div class="card-subtitle">当前条件共 ${data.total} 个教学班</div></div>
      </div>
      <div class="card-body" data-offerings-table></div>
    `);
    const host = card.querySelector("[data-offerings-table]");
    host.appendChild(
      renderDataTable({
        columns,
        rows: data.items ?? [],
        rowKey: (row) => row.offering_id,
        onRowClick: (row) => ctx.navigate("teacher.offering", { offeringId: row.offering_id }),
        emptyTitle: "没有符合条件的教学班",
        emptyDescription: "可以清空筛选条件后重新查询，或联系教务确认开课安排。",
      }),
    );
    host.appendChild(
      renderTableFooter({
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
    body.replaceChildren(card);
  }

  async function load(force = false) {
    if (loading) return;
    loading = true;
    let reload = false;
    if (!data) {
      const card = document.createElement("section");
      card.className = "card";
      const inner = document.createElement("div");
      inner.className = "card-body";
      inner.appendChild(tableSkeleton(7, 6));
      card.appendChild(inner);
      body.replaceChildren(card);
    }
    try {
      const page = Math.max(1, Number(query.page) || 1);
      const request = { page: { page, page_size: pageSize } };
      if (query.keyword) request.keyword = query.keyword;
      if (query.status) request.status = query.status;
      const result = await app.api.read("teacher", "list_offerings", request, { force });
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
    const button = event.target.closest("[data-open-offering]");
    if (!button) return;
    ctx.navigate("teacher.offering", { offeringId: button.dataset.openOffering });
  });
  root.querySelector("[data-offerings-refresh]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    cache.clear();
    data = null;
    await load(true);
    if (button.isConnected) {
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  });
  load(false);
  return root;
}
