import { html, renderHtml } from "../../core/dom.js";
import { formatScore } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { renderDataTable } from "../../components/data-table.js";
import { confirmAction } from "../../components/confirm-dialog.js";
import { statusBadge } from "../../components/status-badge.js";
import { tableSkeleton } from "../../components/skeleton.js";
import { toast } from "../../components/toast.js";
import { fetchAllAdmin } from "./admin-kit.js";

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
  let offerings = [];
  let loading = false;
  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Grade workflow</span>
        <h1 class="page-title">成绩发布</h1>
        <p class="page-desc">核对教学班成绩状态并执行锁定与发布。锁定前教师必须已提交全部在读学生成绩；发布前所有成绩必须已锁定。两项操作均需二次确认并记录审计。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-grade-release-refresh>${icon("refresh", 15)}刷新教学班</button>
      </div>
    </div>
    ${!semester?.semester_id
      ? html`<div class="callout warning">${icon("warning", 16)}<div>尚未设置当前学期，无法加载待处理的教学班。请先在学期管理中设置当前学期。</div></div>`
      : html`
          <div class="callout">
            ${icon("info", 16)}
            <div>当前学期：<strong>${semester.academic_year} 第${semester.term}学期（${semester.semester_code}）</strong>。锁定会使成绩停止教师直接修改；发布后学生可查询成绩，教学班成绩进入最终状态。</div>
          </div>
          <section class="card">
            <div class="card-header">
              <div><div class="card-title">当前学期教学班</div><div class="card-subtitle">共 <span data-offering-count>0</span> 个教学班，锁定/发布结果以服务端校验为准</div></div>
            </div>
            <div class="card-body" data-release-host></div>
          </section>
        `}
  `);
  const host = root.querySelector("[data-release-host]");

  function draw() {
    if (!host) return;
    const tableHost = document.createElement("div");
    tableHost.appendChild(
      renderDataTable({
        columns: [
          { label: "教学班", render: (row) => html`<span class="cell-main">${row.course_name}</span><span class="cell-sub mono">${row.course_code} · ${row.section_no} 班 · #${row.offering_id}</span>` },
          { label: "主讲教师", render: (row) => row.primary_teacher_name || "—" },
          { label: "开课状态", render: (row) => statusBadge(row.status) },
          { label: "人数", className: "numeric", render: (row) => `${row.enrolled_count} / ${row.capacity}` },
          { label: "学分", className: "numeric", render: (row) => formatScore(row.credits, 1) },
          {
            label: "成绩操作",
            className: "actions-cell",
            render: (row) => html`
              <div class="row-actions">
                <button class="btn btn-secondary btn-sm" type="button" data-grade-action="lock" data-offering-id="${row.offering_id}" data-write>${icon("lock", 14)}锁定成绩</button>
                <button class="btn btn-primary btn-sm" type="button" data-grade-action="publish" data-offering-id="${row.offering_id}" data-write>${icon("send", 14)}发布成绩</button>
              </div>
            `,
          },
        ],
        rows: offerings,
        rowKey: (row) => row.offering_id,
        emptyTitle: "当前学期暂无教学班",
        emptyDescription: "请先在开课教学班中创建教学班，并完成教师聘任与排课。",
      }),
    );
    host.replaceChildren(tableHost);
    root.querySelector("[data-offering-count]").textContent = String(offerings.length);
  }

  async function load(force = false) {
    if (!host || !semester?.semester_id || loading) return;
    loading = true;
    if (!offerings.length) {
      const card = document.createElement("div");
      card.className = "loading-table";
      card.appendChild(tableSkeleton(6, 6));
      host.replaceChildren(card);
    }
    try {
      offerings = await fetchAllAdmin(ctx, "list_offerings", { semester_id: semester.semester_id });
      draw();
    } catch (error) {
      host.innerHTML = renderHtml(html`<div class="callout warning">${icon("warning", 16)}<div>教学班加载失败：${error?.message || "请稍后重试"}</div></div>`);
    } finally {
      loading = false;
    }
  }

  host?.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-grade-action]");
    if (!button) return;
    const offeringId = Number(button.dataset.offeringId);
    const offering = offerings.find((item) => Number(item.offering_id) === offeringId);
    if (!offering) return;
    const isLock = button.dataset.gradeAction === "lock";
    const accepted = await confirmAction({
      title: isLock ? `锁定「${offering.course_name}」成绩？` : `发布「${offering.course_name}」成绩？`,
      message: isLock
        ? "锁定后，教师不能再直接修改这些成绩，所有在读学生成绩必须已经处于“已提交”状态。"
        : "发布后，学生可以查询最终成绩，选课记录可能转为已完成，且不能直接修改或撤回。",
      details: html`教学班：${offering.course_name} · ${offering.section_no} 班（#${offering.offering_id}）<br />请确认已经完成成绩核对与必要的审批流程。操作成功后会显示审计编号。`,
      confirmText: isLock ? "确认锁定" : "确认发布",
      danger: !isLock,
      iconName: isLock ? "lock" : "send",
    });
    if (!accepted) return;
    const operation = isLock ? "lock_grades" : "publish_grades";
    const scope = String(offeringId);
    const idempotencyKey = app.idempotency.keyFor("admin", operation, scope);
    button.disabled = true;
    button.classList.add("is-loading");
    try {
      const result = await app.api.call("admin", operation, { offering_id: offeringId }, { idempotencyKey });
      app.idempotency.clear("admin", operation, scope);
      toast.operation(result, isLock ? "成绩已锁定" : "成绩已发布");
      await load(true);
    } catch (error) {
      toast.error(error);
    } finally {
      if (button.isConnected) {
        button.disabled = false;
        button.classList.remove("is-loading");
      }
    }
  });

  root.querySelector("[data-grade-release-refresh]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    await load(true);
    button.disabled = false;
    button.classList.remove("is-loading");
  });
  await load(true);
  return root;
}
