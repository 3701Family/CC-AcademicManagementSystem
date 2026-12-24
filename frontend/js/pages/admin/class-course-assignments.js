import { html } from "../../core/dom.js";
import { formatDateTime, formatNumber, statusLabel } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { badge } from "../../components/status-badge.js";
import { openFormDialog } from "../../components/form-panel.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { toast } from "../../components/toast.js";
import { fetchAdminOptions, fetchAllAdmin, renderAdminList } from "./admin-kit.js";

function assignmentStatusBadge(status) {
  if (status === "assigned") return badge("已分配", "success", { noDot: true });
  if (status === "existing") return badge("已有分配", "info", { noDot: true });
  return badge(status || "—", "neutral", { noDot: true });
}

function showAssignmentResult(result) {
  const items = result?.items ?? [];
  const drawer = openDrawer({
    title: "行政班课程分配完成",
    subtitle: `${result?.class_name || "行政班"}（${result?.class_code || "—"}）`,
    wide: true,
    body: html`
      <div class="stack">
        <div class="callout">
          ${icon("info", 16)}
          <div>分配已按后端规则为在读学生自动选课；已存在的分配不会重复选课。未成功选课的学生会计入“其他跳过”，例如已退学、学籍非在读、已修完成或已在其他教学班。</div>
        </div>
        <div class="stat-strip">
          <div><span>本次分配教学班</span><strong>${formatNumber(result?.assigned_course_count ?? 0)}</strong></div>
          <div><span>本次新选课</span><strong>${formatNumber(result?.newly_enrolled_count ?? 0)}</strong></div>
          <div><span>已选跳过</span><strong>${formatNumber(result?.already_enrolled_count ?? 0)}</strong></div>
          <div><span>已完成 / 其他跳过</span><strong>${formatNumber(result?.skipped_completed_count ?? 0)} / ${formatNumber(result?.skipped_other_count ?? 0)}</strong></div>
        </div>
        <div data-assignment-result-table></div>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
  const host = drawer.body.querySelector("[data-assignment-result-table]");
  if (!host) return;
  const wrap = document.createElement("div");
  const table = document.createElement("div");
  table.className = "table-wrap";
  table.innerHTML = `<table class="data-table"><thead><tr><th>教学班</th><th>结果</th><th>班级人数</th><th>新选课</th><th>已选</th><th>已完成跳过</th><th>其他跳过</th></tr></thead><tbody>${items
    .map(
      (item) => `<tr>
        <td><span class="cell-main">${escapeCell(item.course_name)}</span><span class="cell-sub mono">${escapeCell(item.course_code)} · ${escapeCell(item.section_no)} 班</span></td>
        <td>${assignmentStatusBadge(item.status).value}</td>
        <td class="numeric">${formatNumber(item.total_students)}</td>
        <td class="numeric"><strong>${formatNumber(item.newly_enrolled_count)}</strong></td>
        <td class="numeric">${formatNumber(item.already_enrolled_count)}</td>
        <td class="numeric">${formatNumber(item.skipped_completed_count)}</td>
        <td class="numeric">${formatNumber(item.skipped_other_count)}</td>
      </tr>`,
    )
    .join("")}</tbody></table>`;
  wrap.appendChild(table);
  host.replaceChildren(wrap);
}

function escapeCell(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

async function loadAssignmentOptions(ctx) {
  const [classes, semesters, offerings] = await Promise.all([
    fetchAllAdmin(ctx, "list_classes"),
    fetchAdminOptions(ctx, "semesters"),
    fetchAllAdmin(ctx, "list_offerings"),
  ]);
  const archivedSemesterIds = new Set(
    (semesters.items ?? []).filter((semester) => semester.status === "archived").map((semester) => Number(semester.semester_id)),
  );
  const classOptions = (classes ?? []).map((item) => ({
    value: String(item.class_id),
    label: `${item.class_name}（${item.class_code}）${item.status === "active" ? "" : " · 已停用"}`,
  }));
  const activeClassOptions = (classes ?? []).filter((item) => item.status === "active").map((item) => ({ value: String(item.class_id), label: `${item.class_name}（${item.class_code}）` }));
  const offeringOptions = (offerings ?? []).map((item) => ({
    value: String(item.offering_id),
    label: `${item.semester_code || "?"} · ${item.course_name}（${item.course_code}）· ${item.section_no} 班 · ${statusLabel(item.status)}`,
  }));
  const eligibleOfferingOptions = (offerings ?? [])
    .filter((item) => !["cancelled", "finished"].includes(item.status) && !archivedSemesterIds.has(Number(item.semester_id)))
    .map((item) => ({
      value: String(item.offering_id),
      label: `${item.semester_code || "?"} · ${item.course_name}（${item.course_code}）· ${item.section_no} 班 · ${statusLabel(item.status)} · 已选 ${item.enrolled_count}/${item.capacity}`,
    }));
  const semesterOptions = (semesters.items ?? []).map((item) => ({
    value: String(item.semester_id),
    label: `${item.academic_year} 第${item.term}学期（${item.semester_code}）${item.is_current ? " · 当前" : ""}`,
  }));
  return { classOptions, activeClassOptions, offeringOptions, eligibleOfferingOptions, semesterOptions };
}

async function openAssignDialog(ctx, reload) {
  const { activeClassOptions, eligibleOfferingOptions } = await loadAssignmentOptions(ctx);
  if (!activeClassOptions.length) {
    toast.info("暂无可用行政班", "请先在班级管理中创建或启用行政班。");
    return;
  }
  if (!eligibleOfferingOptions.length) {
    toast.info("暂无可以分配的教学班", "请先创建教学班，并确认其未取消/未结束且所属学期未归档。");
    return;
  }
  const result = await openFormDialog({
    title: "为行政班分配课程",
    subtitle: "选择行政班和一个或多个教学班；后端会为班级在读学生自动选课",
    size: "xl",
    fields: [
      { name: "class_id", label: "行政班", type: "select", required: true, placeholder: "请选择行政班", options: activeClassOptions, searchable: true, span: "all" },
      {
        name: "offering_ids",
        label: "教学班（可多选）",
        type: "checkboxes",
        required: true,
        options: eligibleOfferingOptions,
        searchable: true,
        span: "all",
        help: "只列出未取消、未结束且所属学期未归档的教学班。一次提交会按一个事务处理：任一教学班容量不足或状态不合法时整批回滚。",
      },
    ],
    intro: html`
      <div class="callout warning">
        ${icon("warning", 16)}
        <div>
          强制预置会绕过选课窗口、先修要求与个人时间冲突检查，直接为班级在读学生批量选课；仍受教学班容量、学籍与有效班级约束。退课可按普通退课流程操作；已存在分配或已选课程的学生会跳过而不会重复。
        </div>
      </div>
    `,
    submitText: "确认分配并自动选课",
    submitIcon: "check",
    onSubmit: async (values) => {
      const offeringIds = (values.offering_ids ?? []).map((value) => Number(value));
      return ctx.app.api.call("admin", "assign_class_courses", {
        class_id: Number(values.class_id),
        offering_ids: offeringIds,
      });
    },
  });
  if (!result) return;
  showAssignmentResult(result);
  toast.success("行政班课程分配完成", `新选课 ${result.newly_enrolled_count ?? 0} 人次，详细结果见弹窗。`);
  await reload(true);
}

export async function render(ctx) {
  const { app } = ctx;
  const { classOptions, offeringOptions, semesterOptions } = await loadAssignmentOptions(ctx);

  return renderAdminList(ctx, {
    eyebrow: "Teaching resources",
    title: "行政班课程分配",
    description: "把教学班课程批量分配给行政班，系统会为班级在读学生自动选课。此操作为强制预置，绕过选课窗口/先修/个人时间冲突检查，但仍校验容量、学籍与班级有效性；分配按整批事务回滚。",
    listMethod: "list_class_course_assignments",
    idKey: "assignment_id",
    pageSize: 10,
    headerActions: [
      { key: "assign", label: "分配课程", icon: "user-plus", tone: "primary", handler: ({ ctx: actionCtx, reload }) => openAssignDialog(actionCtx, reload) },
    ],
    filters: [
      { name: "class_id", label: "行政班", type: "select", valueType: "number", options: classOptions, placeholder: "全部行政班", searchable: true },
      { name: "offering_id", label: "教学班", type: "select", valueType: "number", options: offeringOptions, placeholder: "全部教学班", searchable: true },
      { name: "semester_id", label: "学期", type: "select", valueType: "number", options: semesterOptions, placeholder: "全部学期", searchable: true },
    ],
    columns: [
      {
        label: "行政班",
        render: (row) => html`<span class="cell-main">${row.class_name || `#${row.class_id}`}</span><span class="cell-sub mono">${row.class_code || "—"}</span>`,
      },
      {
        label: "教学班 / 课程",
        render: (row) => html`<span class="cell-main">${row.course_name}（${row.course_code}）</span><span class="cell-sub">${row.semester_code || "—"} · ${row.section_no} 班 · 教学班 #${row.offering_id}</span>`,
      },
      { label: "分配时间", render: (row) => formatDateTime(row.assigned_at) },
      { label: "分配账号", render: (row) => (row.assigned_by ? `#${row.assigned_by}` : "—") },
    ],
    rowKey: "assignment_id",
    emptyTitle: "暂无行政班课程分配",
    emptyDescription: "点击右上角“分配课程”为行政班批量预置教学班课程。",
  });
}
