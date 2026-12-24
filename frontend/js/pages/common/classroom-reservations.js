import { html, renderHtml } from "../../core/dom.js";
import { createIdempotencyKey } from "../../core/idempotency.js";
import { periodLabel, roleLabel, semesterLabel, weekdayLabel } from "../../core/formatter.js";
import { badge, statusBadge } from "../../components/status-badge.js";
import { icon } from "../../components/icon.js";
import { renderDataTable } from "../../components/data-table.js";
import { renderTableFooter } from "../../components/pagination.js";
import { renderErrorPanel } from "../../components/error-state.js";
import { openFormDialog } from "../../components/form-panel.js";
import { confirmAction } from "../../components/confirm-dialog.js";
import { toast } from "../../components/toast.js";
import { tableSkeleton } from "../../components/skeleton.js";

const ROOM_TYPE_LABELS = {
  normal: "普通教室",
  lab: "实验室",
  multimedia: "多媒体教室",
  seminar: "研讨室",
};

const RESERVATION_STATUS_OPTIONS = [
  { value: "pending", label: "待审核" },
  { value: "approved", label: "已通过" },
  { value: "rejected", label: "已驳回" },
  { value: "cancelled", label: "已取消" },
];

function isoDate(date = new Date()) {
  const pad = (value) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export function roomTypeLabel(value) {
  return ROOM_TYPE_LABELS[value] || value || "—";
}

/**
 * Shared applicant side of classroom reservations for students, teachers and
 * counselors. The facade is taken from the current route (student/teacher/
 * counselor); the backend also verifies that the account owns that role.
 */
export async function render(ctx) {
  const { app } = ctx;
  const facade = ctx.route.facade || "student";
  let semester = app.session.semester;
  if (!semester) {
    try {
      semester = await app.api.call("admin", "get_current_semester", {});
      app.session.setSemester(semester);
    } catch {
      semester = null;
    }
  }

  const today = isoDate();
  const initialDate =
    semester?.start_date && today < String(semester.start_date).slice(0, 10)
      ? String(semester.start_date).slice(0, 10)
      : today;
  const semesterId = semester?.semester_id ? Number(semester.semester_id) : null;
  const PAGE_SIZE = 8;

  let lastAvailabilityQuery = null;
  let availabilityRows = [];
  let availabilityLoading = false;
  let myStatus = "";
  let myPage = 1;
  let myData = null;
  let myLoading = false;

  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Classroom booking</span>
        <h1 class="page-title">教室预约</h1>
        <p class="page-desc">在教学任务的空档中预约教室，用于按座位自习或整间活动。教学排课优先：新排课与已有预约冲突时，系统会自动取消冲突预约。整间活动只能申请完全空闲的时段。</p>
      </div>
    </div>
    ${semester
      ? html`
          <div class="callout">
            ${icon("info", 16)}
            <div>
              当前学期：<strong>${semesterLabel(semester)}</strong>（${String(semester.start_date || "—").slice(0, 10)} 至 ${String(semester.end_date || "—").slice(0, 10)}）。可预约日期必须在学期范围内、前 30 周内且不早于今天；待审核和已通过的预约都会占用座位。整间活动要求该时段没有任何进行中的预约，也没有教学任务。
            </div>
          </div>
        `
      : html`
          <div class="callout warning">
            ${icon("warning", 16)}
            <div>系统尚未设置当前学期。请先由教务管理员设置当前学期，再查询和申请教室预约；下方仍可查看你的历史预约。</div>
          </div>
        `}
    <section class="card">
      <div class="card-header">
        <div>
          <div class="card-title">查找可用教室</div>
          <div class="card-subtitle">按日期和节次查询教学空档；教室类型、座位与占用情况以实时查询为准</div>
        </div>
      </div>
      <div class="card-body stack" style="gap:12px">
        ${semesterId
          ? html`
              <form data-availability-form novalidate autocomplete="off">
                <div class="form-grid">
                  <div class="field">
                    <label for="reservation-date">预约日期<span class="required">*</span></label>
                    <input class="input" id="reservation-date" name="reservation_date" type="date" min="${today}" value="${initialDate}" required />
                    <div class="field-hint">仅可选择当前学期前 30 周内、不早于今天的日期。</div>
                  </div>
                  <div class="field">
                    <label for="reservation-start-period">开始节次<span class="required">*</span></label>
                    <input class="input" id="reservation-start-period" name="start_period" type="number" min="1" max="20" step="1" value="1" required />
                  </div>
                  <div class="field">
                    <label for="reservation-end-period">结束节次<span class="required">*</span></label>
                    <input class="input" id="reservation-end-period" name="end_period" type="number" min="1" max="20" step="1" value="2" required />
                  </div>
                  <div class="field">
                    <label for="reservation-seats">预计用座（选填）</label>
                    <input class="input" id="reservation-seats" name="requested_seats" type="number" min="1" step="1" placeholder="不填则只看有空位的教室" />
                    <div class="field-hint">用于筛出余座足够的教室；实际申请时还会再次确认座位数和用途。</div>
                  </div>
                </div>
                <div class="flex wrap gap-12" style="margin-top:12px;align-items:center">
                  <button class="btn btn-primary" type="submit" data-availability-query>${icon("search", 15)}查询可用教室</button>
                  <span class="text-small muted">节次 1–20。教学任务优先于教室预约。</span>
                </div>
              </form>
            `
          : ""}
        <div data-availability-result></div>
      </div>
    </section>
    <section class="card">
      <div class="card-header">
        <div>
          <div class="card-title">我的预约</div>
          <div class="card-subtitle">只显示本人提交的教室预约；待审核或已通过的预约可取消</div>
        </div>
        <select class="select input-sm" data-my-status aria-label="按预约状态筛选" style="max-width:180px;width:100%">
          <option value="">全部状态</option>
          ${RESERVATION_STATUS_OPTIONS.map((option) => html`<option value="${option.value}">${option.label}</option>`)}
        </select>
      </div>
      <div class="card-body" data-my-result></div>
    </section>
  `);

  const availabilityHost = root.querySelector("[data-availability-result]");
  const availabilityForm = root.querySelector("[data-availability-form]");
  const availabilityButton = root.querySelector("[data-availability-query]");
  const myHost = root.querySelector("[data-my-result]");
  const myStatusSelect = root.querySelector("[data-my-status]");

  function availabilityBadge(row) {
    if (row.teaching_occupied) return badge("教学占用", "danger", { noDot: true });
    if (row.available) return badge("可预约", "success", { noDot: true });
    if (Number(row.remaining_seats) <= 0) return badge("已满", "warning", { noDot: true });
    return badge("余座不足", "warning", { noDot: true });
  }

  function drawAvailability() {
    const wrap = document.createElement("div");
    wrap.className = "stack";
    if (!lastAvailabilityQuery) {
      wrap.innerHTML = renderHtml(html`
        <div class="callout">
          ${icon("info", 16)}
          <div>填写日期和节次后点击“查询可用教室”。结果会同时列出教学占用情况、已预约座位和剩余座位。</div>
        </div>
      `);
      availabilityHost.replaceChildren(wrap);
      return;
    }
    const availableCount = availabilityRows.filter((row) => row.available).length;
    const summary = document.createElement("div");
    summary.className = "flex wrap gap-12";
    summary.style.alignItems = "center";
    summary.innerHTML = renderHtml(html`
      <span class="text-small text-2">
        ${lastAvailabilityQuery.reservation_date} · ${periodLabel(lastAvailabilityQuery.start_period, lastAvailabilityQuery.end_period)} · 共 ${availabilityRows.length} 间，${availableCount} 间可预约
      </span>
    `);
    const tableWrap = document.createElement("div");
    const rows = availabilityRows
      .slice()
      .sort((a, b) => Number(Boolean(b.available)) - Number(Boolean(a.available)) || String(a.building).localeCompare(String(b.building), "zh-CN") || String(a.room_number).localeCompare(String(b.room_number), "zh-CN", { numeric: true }));
    tableWrap.appendChild(
      renderDataTable({
        columns: [
          {
            label: "教室",
            render: (row) => html`<span class="cell-main">${row.building} ${row.room_number}</span><span class="cell-sub">${roomTypeLabel(row.room_type)}</span>`,
          },
          { label: "容量", className: "numeric", render: (row) => row.capacity },
          { label: "已预约", className: "numeric", render: (row) => row.reserved_seats },
          { label: "剩余", className: "numeric", render: (row) => row.remaining_seats },
          {
            label: "状态",
            render: (row) => html`
              ${availabilityBadge(row)}
              ${row.teaching_occupied ? html`<span class="cell-sub">该时段有教学排课</span>` : ""}
            `,
          },
          {
            label: "操作",
            className: "actions-cell",
            render: (row) =>
              html`<button class="btn btn-primary btn-sm" type="button" data-reserve-room="${row.classroom_id}" ${row.available ? "" : "disabled"} data-write>${icon("plus", 14)}申请预约</button>`,
          },
        ],
        rows,
        rowKey: "classroom_id",
        emptyTitle: "当前条件下没有教室",
        emptyDescription: "可以调整日期或节次后重新查询。",
      }),
    );
    wrap.append(summary, tableWrap);
    availabilityHost.replaceChildren(wrap);
  }

  async function loadAvailability(payload) {
    if (availabilityLoading) return;
    if (!payload) return;
    availabilityLoading = true;
    if (availabilityButton) {
      availabilityButton.disabled = true;
      availabilityButton.classList.add("is-loading");
    }
    availabilityHost.innerHTML = renderHtml(html`<div class="loading-panel">${tableSkeleton(6, 3)}</div>`);
    try {
      const rows = await app.api.call(facade, "available_classrooms", payload);
      availabilityRows = Array.isArray(rows) ? rows : [];
      lastAvailabilityQuery = payload;
      drawAvailability();
    } catch (error) {
      availabilityRows = [];
      availabilityHost.replaceChildren(renderErrorPanel(error, { onRetry: () => loadAvailability(payload), compact: true }));
    } finally {
      availabilityLoading = false;
      if (availabilityButton?.isConnected) {
        availabilityButton.disabled = false;
        availabilityButton.classList.remove("is-loading");
      }
    }
  }

  async function openApplyDialog(room, query) {
    const capacity = Number(room.capacity);
    const idempotencyKey = createIdempotencyKey("classroom.reservation");
    const defaultSeats = query.requested_seats && query.requested_seats <= capacity ? String(query.requested_seats) : String(Math.min(1, capacity));
    const result = await openFormDialog({
      title: `申请预约 · ${room.building} ${room.room_number}`,
      subtitle: `${query.reservation_date} ${weekdayLabel(new Date(`${query.reservation_date}T00:00:00`).getDay() || 7)} · ${periodLabel(query.start_period, query.end_period)} · 容量 ${capacity} 人`,
      size: "wide",
      fields: [
        {
          name: "purpose",
          label: "预约用途",
          type: "textarea",
          required: true,
          rows: 3,
          placeholder: "例如：小组自习、班级活动、社团排练",
          validate: (value) => (String(value).length > 200 ? "预约用途不能超过 200 个字符" : ""),
        },
        {
          name: "whole_room",
          label: "整间活动（占用整间容量）",
          type: "checkbox",
          default: false,
          help: "勾选后按教室总容量占用，并忽略下方填写的座位数。整间活动需要该时段完全空闲：不能有教学任务，也不能有任何待审核或已通过的预约（即使剩余座位还够）。普通自习请不勾选并填写实际用座人数。",
        },
        {
          name: "requested_seats",
          label: "预约座位数",
          type: "number",
          required: true,
          min: 1,
          max: capacity,
          default: defaultSeats,
          help: `按座位预约时必填，范围 1–${capacity}；勾选整间活动时将由系统按教室容量占用。`,
        },
      ],
      intro: html`
        <div class="callout">
          ${icon("info", 16)}
          <div>提交后进入待审核状态，管理员批准前也占用座位。教学任务优先；新排课与预约冲突时，该预约会被自动取消。若选择整间活动，只要该时段已有任何进行中的预约或教学任务，提交会被拒绝。</div>
        </div>
      `,
      submitText: "提交预约申请",
      onSubmit: async (values) => {
        const wholeRoom = Boolean(values.whole_room);
        return app.api.call(facade, "apply_classroom_reservation", {
          classroom_id: Number(room.classroom_id),
          semester_id: Number(query.semester_id),
          reservation_date: query.reservation_date,
          start_period: Number(query.start_period),
          end_period: Number(query.end_period),
          purpose: String(values.purpose ?? "").trim(),
          requested_seats: wholeRoom ? capacity : Number(values.requested_seats),
          whole_room: wholeRoom,
          idempotency_key: idempotencyKey,
        });
      },
    });
    if (!result) return;
    toast.operation(result, "预约申请已提交，等待管理员审核");
    await loadMyReservations();
    if (lastAvailabilityQuery) await loadAvailability(lastAvailabilityQuery);
  }

  function myStatusNote(row) {
    if (row.status === "rejected" && row.review_remark) return `审核备注：${row.review_remark}`;
    if (row.status === "cancelled" && row.cancel_reason) return `取消原因：${row.cancel_reason}`;
    if (row.status === "approved" && row.review_remark) return `审核备注：${row.review_remark}`;
    return "";
  }

  function drawMyReservations() {
    const rows = myData?.items ?? [];
    const wrap = document.createElement("div");
    const tableHost = document.createElement("div");
    tableHost.appendChild(
      renderDataTable({
        columns: [
          { label: "预约", render: (row) => html`<span class="cell-main mono">#${row.reservation_id}</span><span class="cell-sub">${roleLabel(row.applicant_role)}</span>` },
          { label: "教室", render: (row) => html`<span class="cell-main">${row.building} ${row.room_number}</span><span class="cell-sub">容量 ${row.classroom_capacity} 人</span>` },
          {
            label: "时间",
            render: (row) => html`<span class="cell-main">${row.reservation_date}</span><span class="cell-sub">${weekdayLabel(row.weekday)} · ${periodLabel(row.start_period, row.end_period)} · 第 ${row.week_no} 周</span>`,
          },
          {
            label: "用座",
            render: (row) => html`<strong>${row.requested_seats}</strong> 人${row.whole_room ? html`<span class="cell-sub">整间活动</span>` : ""}`,
          },
          { label: "用途", render: (row) => row.purpose || "—" },
          {
            label: "状态",
            render: (row) => html`${statusBadge(row.status)}${myStatusNote(row) ? html`<span class="cell-sub">${myStatusNote(row)}</span>` : ""}`,
          },
          {
            label: "操作",
            className: "actions-cell",
            render: (row) =>
              row.status === "pending" || row.status === "approved"
                ? html`<button class="btn btn-danger-soft btn-sm" type="button" data-cancel-reservation="${row.reservation_id}" data-write>${icon("x", 14)}取消预约</button>`
                : html`<span class="muted">—</span>`,
          },
        ],
        rows,
        rowKey: "reservation_id",
        emptyTitle: "暂无教室预约",
        emptyDescription: "查询到合适教室并提交申请后，预约会显示在这里。",
      }),
    );
    wrap.appendChild(tableHost);
    if (myData) {
      wrap.appendChild(
        renderTableFooter({
          page: myData.page || myPage,
          pageSize: myData.page_size || PAGE_SIZE,
          total: myData.total ?? rows.length,
          onChange: (next) => {
            myPage = next;
            loadMyReservations();
          },
        }),
      );
    }
    myHost.replaceChildren(wrap);
  }

  async function loadMyReservations() {
    if (myLoading) return;
    myLoading = true;
    myHost.innerHTML = renderHtml(html`<div class="loading-panel">${tableSkeleton(6, 4)}</div>`);
    let reloadRequested = false;
    try {
      const payload = { page: { page: myPage, page_size: PAGE_SIZE } };
      if (myStatus) payload.status = myStatus;
      myData = await app.api.call(facade, "list_my_classroom_reservations", payload);
      const totalPages = Math.max(1, Math.ceil((myData?.total ?? 0) / (myData?.page_size ?? PAGE_SIZE)));
      if (myPage > totalPages) {
        myPage = totalPages;
        reloadRequested = true;
      } else {
        drawMyReservations();
      }
    } catch (error) {
      myHost.replaceChildren(renderErrorPanel(error, { onRetry: () => loadMyReservations(), compact: true }));
    } finally {
      myLoading = false;
      if (reloadRequested) loadMyReservations();
    }
  }

  async function cancelReservation(row) {
    const confirmed = await confirmAction({
      title: "取消这条教室预约？",
      message: `${row.building} ${row.room_number} · ${row.reservation_date} · ${periodLabel(row.start_period, row.end_period)}`,
      details: html`取消后已占用的座位会立即释放；已存在的教学排课不受影响。`,
      confirmText: "确认取消",
      danger: true,
      requireReason: true,
      reasonLabel: "取消原因",
      reasonRequired: false,
      reasonPlaceholder: "选填，例如 行程变更",
    });
    if (!confirmed) return;
    try {
      const reason = confirmed.reason?.trim() || undefined;
      const result = await app.api.call(facade, "cancel_classroom_reservation", { reservation_id: row.reservation_id, reason });
      toast.operation(result, "教室预约已取消");
      await loadMyReservations();
      if (lastAvailabilityQuery) await loadAvailability(lastAvailabilityQuery);
    } catch (error) {
      toast.error(error);
    }
  }

  availabilityForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (availabilityLoading || !semesterId) return;
    const formData = new FormData(availabilityForm);
    const date = String(formData.get("reservation_date") || "").trim();
    const startPeriod = Number(formData.get("start_period"));
    const endPeriod = Number(formData.get("end_period"));
    const seatsText = String(formData.get("requested_seats") || "").trim();
    if (!date) {
      toast.warning("请选择预约日期");
      return;
    }
    if (!Number.isInteger(startPeriod) || !Number.isInteger(endPeriod) || startPeriod < 1 || startPeriod > 20 || endPeriod < 1 || endPeriod > 20) {
      toast.warning("节次必须是 1–20 的整数");
      return;
    }
    if (endPeriod < startPeriod) {
      toast.warning("结束节次不能早于开始节次");
      return;
    }
    const payload = { semester_id: semesterId, reservation_date: date, start_period: startPeriod, end_period: endPeriod };
    if (seatsText) {
      const seats = Number(seatsText);
      if (!Number.isInteger(seats) || seats < 1) {
        toast.warning("预计用座必须是大于 0 的整数");
        return;
      }
      payload.requested_seats = seats;
    }
    await loadAvailability(payload);
  });

  availabilityHost.addEventListener("click", (event) => {
    const button = event.target.closest("[data-reserve-room]");
    if (!button || button.disabled || !lastAvailabilityQuery) return;
    const room = availabilityRows.find((item) => Number(item.classroom_id) === Number(button.dataset.reserveRoom));
    if (room) {
      button.disabled = true;
      openApplyDialog(room, lastAvailabilityQuery)
        .catch((error) => toast.error(error))
        .finally(() => {
          if (button.isConnected) button.disabled = !room.available;
        });
    }
  });

  myHost.addEventListener("click", (event) => {
    const button = event.target.closest("[data-cancel-reservation]");
    if (!button) return;
    const row = (myData?.items ?? []).find((item) => Number(item.reservation_id) === Number(button.dataset.cancelReservation));
    if (row) cancelReservation(row);
  });

  myStatusSelect.addEventListener("change", () => {
    myStatus = myStatusSelect.value;
    myPage = 1;
    loadMyReservations();
  });

  await Promise.allSettled([loadMyReservations()]);
  return root;
}
