import { html, renderHtml } from "../../core/dom.js";
import { formatDateTime, formatScore, statusLabel } from "../../core/formatter.js";
import { cache } from "../../core/cache.js";
import { icon } from "../../components/icon.js";
import { renderDataTable } from "../../components/data-table.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { renderErrorPanel } from "../../components/error-state.js";
import { confirmAction } from "../../components/confirm-dialog.js";
import { renderPagination, paginationText } from "../../components/pagination.js";
import { statusBadge } from "../../components/status-badge.js";
import { tableSkeleton } from "../../components/skeleton.js";
import { toast } from "../../components/toast.js";

function scoreCell(value) {
  if (value === null || value === undefined || value === "") return html`<span class="muted">—</span>`;
  const number = Number(value);
  return html`<span class="${Number.isFinite(number) && number < 60 ? "text-danger" : ""}" style="font-weight:650">${formatScore(value, 2)}</span>`;
}

function detailMarkup(enrollment) {
  return html`
    <div class="stack">
      <div class="stat-strip">
        <div><span>总评成绩</span><strong>${scoreCell(enrollment.final_score)}</strong></div>
        <div><span>绩点</span><strong>${formatScore(enrollment.grade_point, 2)}</strong></div>
        <div><span>学分</span><strong>${formatScore(enrollment.credits, 1)}</strong></div>
      </div>
      <dl class="description-list">
        <div class="description-item"><dt>课程代码</dt><dd class="mono">${enrollment.course_code}</dd></div>
        <div class="description-item"><dt>教学班</dt><dd>${enrollment.section_no} 班</dd></div>
        <div class="description-item"><dt>选课状态</dt><dd>${statusBadge(enrollment.enrollment_status)}</dd></div>
        <div class="description-item"><dt>开课状态</dt><dd>${statusBadge(enrollment.offering_status)}</dd></div>
        <div class="description-item"><dt>平时成绩</dt><dd>${scoreCell(enrollment.usual_score)}</dd></div>
        <div class="description-item"><dt>期末成绩</dt><dd>${scoreCell(enrollment.exam_score)}</dd></div>
        <div class="description-item"><dt>成绩状态</dt><dd>${enrollment.grade_status ? statusBadge(enrollment.grade_status) : "—"}</dd></div>
        <div class="description-item"><dt>选课时间</dt><dd>${formatDateTime(enrollment.enrolled_at)}</dd></div>
        <div class="description-item"><dt>退课时间</dt><dd>${formatDateTime(enrollment.dropped_at)}</dd></div>
        <div class="description-item"><dt>退课原因</dt><dd>${enrollment.drop_reason || "—"}</dd></div>
        <div class="description-item span-all"><dt>开课学期</dt><dd>${enrollment.semester_code || "—"}（#${enrollment.semester_id}）</dd></div>
      </dl>
    </div>
  `;
}

export async function render(ctx) {
  const { app } = ctx;
  const pageSize = 10;
  let currentPage = Math.max(1, Number(ctx.query.page) || 1);
  let keyword = ctx.node.state.selectedKeyword || "";
  let data = null;
  let visibleItems = [];
  let loading = false;
  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">My enrollment</span>
        <h1 class="page-title">已选课程</h1>
        <p class="page-desc">查看当前与历史选课记录、成绩进度与状态。退课需要填写原因，提交后由后端校验规则并记录审计。</p>
      </div>
      <div class="page-actions">
        <div class="input-icon" style="width:230px">
          ${icon("search", 15)}
          <input class="input input-sm" type="search" placeholder="在当前页查找课程" data-selected-search value="${keyword}" aria-label="在当前页查找课程" />
        </div>
        <button class="btn btn-secondary" type="button" data-selected-refresh>${icon("refresh", 15)}刷新</button>
        <button class="btn btn-primary" type="button" data-go-available>${icon("plus", 15)}去选课</button>
      </div>
    </div>
    <div data-selected-body></div>
  `);
  const body = root.querySelector("[data-selected-body]");
  const searchInput = root.querySelector("[data-selected-search]");

  const columns = [
    {
      label: "课程",
      render: (row) => html`
        <span class="cell-main">${row.course_name}</span>
        <span class="cell-sub mono">${row.course_code} · ${row.section_no} 班</span>
      `,
    },
    { label: "学期", render: (row) => row.semester_code || `#${row.semester_id ?? "—"}` },
    { label: "学分", className: "numeric", render: (row) => formatScore(row.credits, 1) },
    {
      label: "总评",
      className: "numeric",
      render: (row) => scoreCell(row.final_score),
    },
    {
      label: "选课状态",
      render: (row) => statusBadge(row.enrollment_status),
    },
    {
      label: "成绩状态",
      render: (row) => (row.grade_status ? statusBadge(row.grade_status) : "—"),
    },
    {
      label: "操作",
      className: "actions-cell",
      render: (row) => html`
        <div class="row-actions">
          <button class="btn btn-ghost btn-sm" type="button" data-row-action="detail">${icon("eye", 14)}详情</button>
          ${row.enrollment_status === "enrolled"
            ? html`<button class="btn btn-danger-soft btn-sm" type="button" data-row-action="drop" data-write>${icon("x", 14)}退课</button>`
            : ""}
        </div>
      `,
    },
  ];

  function draw() {
    if (!data) return;
    const items = data.items ?? [];
    const normalized = keyword.trim().toLowerCase();
    visibleItems = normalized
      ? items.filter((item) => `${item.course_name} ${item.course_code} ${item.section_no} ${item.semester_code || ""}`.toLowerCase().includes(normalized))
      : items;
    const card = document.createElement("section");
    card.className = "card";
    card.innerHTML = renderHtml(html`
      <div class="card-header">
        <div><div class="card-title">选课记录</div><div class="card-subtitle">${normalized ? `当前页匹配 ${visibleItems.length} 条` : `共 ${data.total} 条记录`}</div></div>
      </div>
      <div class="card-body" data-selected-table></div>
    `);
    const tableHost = card.querySelector("[data-selected-table]");
    tableHost.appendChild(
      renderDataTable({
        columns,
        rows: visibleItems,
        rowKey: (row) => row.enrollment_id ?? row.offering_id,
        emptyTitle: normalized ? "当前页没有匹配的课程" : "还没有已选课程",
        emptyDescription: normalized ? "可以清空搜索关键字，或翻到其他页继续查找。" : "前往可选课程页面，选择当前学期开放的教学班。",
      }),
    );
    const footer = document.createElement("div");
    footer.className = "table-footer";
    footer.innerHTML = renderHtml(html`<span class="table-count">${paginationText(data.total, data.page, data.page_size)}</span><div></div>`);
    footer.lastElementChild.replaceWith(
      renderPagination({
        page: data.page,
        pageSize: data.page_size,
        total: data.total,
        onChange: (next) => goPage(next),
      }),
    );
    tableHost.appendChild(footer);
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
      const result = await app.api.read(
        "student",
        "selected_courses",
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
      draw();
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
    ctx.setQuery({ ...ctx.query, page: String(next) });
    app.shell?.pageScroll.scrollTo({ top: 0, behavior: "smooth" });
    load(false);
  }

  function openDetail(enrollment) {
    openDrawer({
      title: enrollment.course_name,
      subtitle: `${enrollment.course_code} · ${enrollment.section_no} 班 · ${enrollment.semester_code || "当前学期"}`,
      body: detailMarkup(enrollment),
      footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
    });
  }

  async function dropCourse(enrollment) {
    const accepted = await confirmAction({
      title: `确认退选「${enrollment.course_name}」？`,
      message: "退课后该教学班名额将释放，已选状态会变更为“已退课”。此操作会记录审计。",
      details: html`课程：${enrollment.course_name}（${enrollment.course_code}）· ${enrollment.section_no} 班<br />请填写真实退课原因，便于教务留档。`,
      confirmText: "确认退课",
      danger: true,
      requireReason: true,
      reasonLabel: "退课原因",
      reasonRequired: true,
      reasonPlaceholder: "例如：课程时间冲突、学习计划调整等",
    });
    if (!accepted) return;
    const reason = accepted.reason;
    const scope = `${enrollment.offering_id}:${reason}`;
    const idempotencyKey = app.idempotency.keyFor("student", "drop", scope);
    try {
      const result = await app.api.call(
        "student",
        "drop",
        { offering_id: enrollment.offering_id, reason },
        { idempotencyKey },
      );
      app.idempotency.clear("student", "drop", scope);
      toast.operation(result, "退课成功");
      await load(true);
    } catch (error) {
      toast.error(error);
    }
  }

  body.addEventListener("click", (event) => {
    const button = event.target.closest("[data-row-action]");
    if (!button) return;
    const rowElement = button.closest("tr[data-row-index]");
    const enrollment = visibleItems[Number(rowElement?.dataset.rowIndex)];
    if (!enrollment) return;
    if (button.dataset.rowAction === "detail") openDetail(enrollment);
    if (button.dataset.rowAction === "drop") dropCourse(enrollment);
  });
  searchInput.addEventListener("input", () => {
    keyword = searchInput.value;
    ctx.node.state.selectedKeyword = keyword;
    draw();
  });
  root.querySelector("[data-selected-refresh]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    cache.clear();
    await load(true);
    if (button.isConnected) {
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  });
  root.querySelector("[data-go-available]").addEventListener("click", () => ctx.navigate("student.available-courses"));

  load(false);
  return root;
}
