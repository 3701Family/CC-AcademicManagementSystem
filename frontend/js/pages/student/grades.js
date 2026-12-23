import { html, renderHtml } from "../../core/dom.js";
import { formatNumber, formatPercent, formatScore } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { renderDataTable } from "../../components/data-table.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { renderErrorPanel } from "../../components/error-state.js";
import { kpiCard } from "../../components/kpi-card.js";
import { renderPagination, paginationText } from "../../components/pagination.js";
import { tableSkeleton } from "../../components/skeleton.js";
import { statusBadge } from "../../components/status-badge.js";

function score(value, digits = 2) {
  if (value === null || value === undefined || value === "") return html`<span class="muted">—</span>`;
  const number = Number(value);
  return html`<span class="${Number.isFinite(number) && number < 60 ? "text-danger" : ""}">${formatScore(value, digits)}</span>`;
}

function openGradeDetail(grade) {
  openDrawer({
    title: grade.course_name,
    subtitle: `${grade.course_code} · ${grade.semester_code || "—"}`,
    body: html`
      <div class="stack">
        <div class="stat-strip">
          <div><span>最终成绩</span><strong>${formatScore(grade.final_score, 2)}</strong></div>
          <div><span>绩点</span><strong>${formatScore(grade.grade_point, 2)}</strong></div>
          <div><span>学分</span><strong>${formatScore(grade.credits, 1)}</strong></div>
        </div>
        <dl class="description-list">
          <div class="description-item"><dt>平时成绩</dt><dd>${score(grade.usual_score)}</dd></div>
          <div class="description-item"><dt>期末成绩</dt><dd>${score(grade.exam_score)}</dd></div>
          <div class="description-item"><dt>成绩状态</dt><dd>${grade.grade_status ? statusBadge(grade.grade_status) : "—"}</dd></div>
          <div class="description-item"><dt>选课状态</dt><dd>${statusBadge(grade.enrollment_status)}</dd></div>
          <div class="description-item"><dt>课程编号</dt><dd class="mono">${grade.course_id ?? grade.course_code}</dd></div>
          <div class="description-item"><dt>开课编号</dt><dd class="mono">#${grade.offering_id}</dd></div>
          <div class="description-item span-all"><dt>成绩记录</dt><dd>成绩编号 #${grade.grade_id}</dd></div>
        </dl>
        <div class="callout">${icon("info", 16)}<div>成绩由任课教师录入，经管理员锁定并发布后生效。若对成绩有疑问，请按学校流程联系任课教师申请复核。</div></div>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

export async function render(ctx) {
  const { app } = ctx;
  const pageSize = 12;
  let currentPage = Math.max(1, Number(ctx.query.page) || 1);
  let keyword = ctx.node.state.gradeKeyword || "";
  let data = null;
  let visibleItems = [];
  let loading = false;
  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Academic record</span>
        <h1 class="page-title">我的成绩</h1>
        <p class="page-desc">按学期查看课程成绩、绩点与发布状态。统计指标基于当前页已返回的成绩计算，完整成绩请翻页查看。</p>
      </div>
      <div class="page-actions">
        <div class="input-icon" style="width:230px">
          ${icon("search", 15)}
          <input class="input input-sm" type="search" placeholder="在当前页查找课程" data-grade-search value="${keyword}" aria-label="在当前页查找课程" />
        </div>
        <button class="btn btn-secondary" type="button" data-grade-refresh>${icon("refresh", 15)}刷新</button>
      </div>
    </div>
    <div data-grade-body></div>
  `);
  const body = root.querySelector("[data-grade-body]");
  const searchInput = root.querySelector("[data-grade-search]");

  const columns = [
    {
      label: "课程",
      render: (row) => html`<span class="cell-main">${row.course_name}</span><span class="cell-sub mono">${row.course_code}</span>`,
    },
    { label: "学期", render: (row) => row.semester_code || "—" },
    { label: "学分", className: "numeric", render: (row) => formatScore(row.credits, 1) },
    { label: "平时", className: "numeric", render: (row) => score(row.usual_score) },
    { label: "期末", className: "numeric", render: (row) => score(row.exam_score) },
    { label: "总评", className: "numeric", render: (row) => score(row.final_score) },
    { label: "绩点", className: "numeric", render: (row) => formatScore(row.grade_point, 2) },
    { label: "状态", render: (row) => statusBadge(row.grade_status) },
    { label: "选课状态", render: (row) => statusBadge(row.enrollment_status) },
  ];

  function draw() {
    if (!data) return;
    const items = data.items ?? [];
    const normalized = keyword.trim().toLowerCase();
    visibleItems = normalized
      ? items.filter((item) => `${item.course_name} ${item.course_code} ${item.semester_code || ""}`.toLowerCase().includes(normalized))
      : items;
    const graded = items.filter((item) => item.final_score !== null && item.final_score !== undefined && item.final_score !== "");
    const scoreNumbers = graded.map((item) => Number(item.final_score)).filter(Number.isFinite);
    const average = scoreNumbers.length ? scoreNumbers.reduce((a, b) => a + b, 0) / scoreNumbers.length : null;
    const maximum = scoreNumbers.length ? Math.max(...scoreNumbers) : null;
    const passed = scoreNumbers.filter((value) => value >= 60).length;
    const passRate = scoreNumbers.length ? passed / scoreNumbers.length : null;
    const published = items.filter((item) => item.grade_status === "published").length;
    body.innerHTML = renderHtml(html`
      <div class="stack">
        <div class="kpi-grid">
          ${kpiCard({ label: "本页已出分课程", value: graded.length, unit: `/ ${items.length} 门`, iconName: "chart", tone: "primary", foot: `已发布 ${published} 门` })}
          ${kpiCard({ label: "本页平均分", value: average === null ? "—" : formatScore(average, 1), iconName: "trend-up", tone: "accent", foot: "按已出分课程计算" })}
          ${kpiCard({ label: "本页最高分", value: maximum === null ? "—" : formatScore(maximum, 1), iconName: "activity", tone: "purple", foot: "最终成绩最高值" })}
          ${kpiCard({ label: "本页及格率", value: passRate === null ? "—" : formatPercent(passRate, 1), iconName: "check-circle", tone: "success", foot: `${passed} / ${scoreNumbers.length} 门达到 60 分` })}
        </div>
        <section class="card">
          <div class="card-header">
            <div><div class="card-title">成绩明细</div><div class="card-subtitle">${normalized ? `当前页匹配 ${visibleItems.length} 条` : `共 ${data.total} 条成绩记录`}</div></div>
          </div>
          <div class="card-body" data-grade-table></div>
        </section>
      </div>
    `);
    const tableHost = body.querySelector("[data-grade-table]");
    tableHost.appendChild(
      renderDataTable({
        columns,
        rows: visibleItems,
        rowKey: (row) => row.grade_id ?? row.offering_id,
        onRowClick: openGradeDetail,
        emptyTitle: normalized ? "当前页没有匹配的成绩" : "暂无成绩记录",
        emptyDescription: normalized ? "可以清空搜索关键字，或翻到其他页继续查找。" : "当教师提交成绩并经教务发布后，成绩会出现在这里。",
      }),
    );
    const footer = document.createElement("div");
    footer.className = "table-footer";
    footer.innerHTML = renderHtml(html`<span class="table-count">${paginationText(data.total, data.page, data.page_size)}</span><div></div>`);
    footer.lastElementChild.replaceWith(
      renderPagination({ page: data.page, pageSize: data.page_size, total: data.total, onChange: (next) => goPage(next) }),
    );
    tableHost.appendChild(footer);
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
      inner.appendChild(tableSkeleton(8, 6));
      card.appendChild(inner);
      body.replaceChildren(card);
    }
    try {
      const result = await app.api.read(
        "student",
        "grades",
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

  searchInput.addEventListener("input", () => {
    keyword = searchInput.value;
    ctx.node.state.gradeKeyword = keyword;
    draw();
  });
  root.querySelector("[data-grade-refresh]").addEventListener("click", async (event) => {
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
