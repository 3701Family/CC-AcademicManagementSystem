import { html, renderHtml } from "../../core/dom.js";
import { periodLabel, weekdayLabel } from "../../core/formatter.js";
import { emptyState } from "../../components/empty-state.js";
import { renderDataTable } from "../../components/data-table.js";
import { icon } from "../../components/icon.js";

const SCHEDULE_COLORS = ["#3559d9", "#118679", "#c0761a", "#6d4cc9", "#c34c60", "#2d83b4", "#88702d", "#52843b"];

export function scheduleColor(offeringId) {
  const number = Number(offeringId) || 0;
  return SCHEDULE_COLORS[Math.abs(number) % SCHEDULE_COLORS.length];
}

export function renderTimetableView({
  entries = [],
  initialView = "week",
  onViewChange = null,
  onEntryClick = null,
  emptyTitle = "暂无课程安排",
  emptyDescription = "当前筛选条件下没有排课记录。",
}) {
  const root = document.createElement("div");
  let view = initialView === "list" ? "list" : "week";

  root.addEventListener("click", (event) => {
    const switchButton = event.target.closest("[data-timetable-view]");
    if (switchButton) {
      const next = switchButton.dataset.timetableView;
      if (next !== view) {
        view = next;
        onViewChange?.(view);
        draw();
      }
      return;
    }
    const entryButton = event.target.closest("[data-entry-index]");
    if (entryButton && onEntryClick) {
      const entry = entries[Number(entryButton.dataset.entryIndex)];
      if (entry) onEntryClick(entry);
    }
  });

  function weekMarkup() {
    const periodCount = Math.max(12, ...entries.map((entry) => Number(entry.end_period) || 0));
    const days = [1, 2, 3, 4, 5, 6, 7];
    const periods = Array.from({ length: periodCount }, (_, index) => index + 1);
    const occupied = new Set();
    for (const entry of entries) {
      for (let p = Number(entry.start_period); p <= Number(entry.end_period); p += 1) {
        occupied.add(`${entry.weekday}:${p}`);
      }
    }
    return html`
      <div class="timetable-shell">
        <div class="timetable-grid" style="grid-template-columns:72px repeat(7,minmax(145px,1fr));grid-template-rows:44px repeat(${periodCount},minmax(64px,auto))">
          <div class="timetable-corner" style="grid-column:1;grid-row:1">节次</div>
          ${days.map((day) => html`<div class="timetable-day" style="grid-column:${day + 1};grid-row:1">${weekdayLabel(day)}</div>`)}
          ${periods.map(
            (period) => html`
              <div class="timetable-period" style="grid-column:1;grid-row:${period + 1}">
                <span>第 ${period} 节</span><small>${period <= 4 ? "上午" : period <= 8 ? "下午" : "晚上"}</small>
              </div>
            `,
          )}
          ${days.flatMap((day) =>
            periods.map(
              (period) => html`
                <div class="timetable-cell ${occupied.has(`${day}:${period}`) ? "" : "empty"}" style="grid-column:${day + 1};grid-row:${period + 1}" aria-hidden="true"></div>
              `,
            ),
          )}
          ${entries.map((entry, index) => {
            const span = Math.max(1, Number(entry.end_period) - Number(entry.start_period) + 1);
            const style = `grid-column:${Number(entry.weekday) + 1};grid-row:${Number(entry.start_period) + 1} / span ${span};--schedule-color:${scheduleColor(entry.offering_id)};z-index:2;`;
            const content = html`
              <strong>${entry.course_name}</strong>
              <span>${entry.building} ${entry.room_number} · ${entry.section_no} 班</span>
              <span>${entry.start_week}–${entry.end_week} 周${entry.teacher_name ? html` · ${entry.teacher_name}` : ""}</span>
              ${entry.schedule_type ? html`<span class="schedule-type-badge">${entry.schedule_type === "lecture" ? "讲授" : entry.schedule_type}</span>` : ""}
            `;
            return onEntryClick
              ? html`<button class="schedule-block" type="button" data-entry-index="${index}" style="${style}" title="${entry.course_name} · ${entry.building} ${entry.room_number}">${content}</button>`
              : html`<div class="schedule-block" data-entry-index="${index}" style="${style}" title="${entry.course_name} · ${entry.building} ${entry.room_number}">${content}</div>`;
          })}
        </div>
      </div>
    `;
  }

  function listMarkup() {
    const wrap = document.createElement("div");
    const rows = [...entries].sort((a, b) => Number(a.weekday) - Number(b.weekday) || Number(a.start_period) - Number(b.start_period));
    const table = renderDataTable({
      columns: [
        { label: "星期", render: (entry) => html`<span class="cell-main">${weekdayLabel(entry.weekday)}</span>`, width: "72px" },
        { label: "节次", render: (entry) => periodLabel(entry.start_period, entry.end_period), width: "100px" },
        {
          label: "课程",
          render: (entry) => html`<span class="cell-main">${entry.course_name}</span><span class="cell-sub mono">${entry.course_code} · ${entry.section_no} 班</span>`,
        },
        { label: "教室", render: (entry) => `${entry.building} ${entry.room_number}` },
        { label: "教师", render: (entry) => entry.teacher_name || "—" },
        { label: "周次", render: (entry) => `${entry.start_week}–${entry.end_week} 周` },
        { label: "学分", className: "numeric", render: (entry) => Number(entry.credits ?? 0).toFixed(1) },
      ],
      rows,
      rowKey: (entry) => entry.schedule_id ?? `${entry.offering_id}-${entry.weekday}-${entry.start_period}`,
      onRowClick: onEntryClick,
    });
    wrap.appendChild(table);
    return wrap;
  }

  function draw() {
    if (!entries.length) {
      root.innerHTML = renderHtml(html`
        <div class="card-body">${emptyState({ iconName: "calendar", title: emptyTitle, description: emptyDescription })}</div>
      `);
      return;
    }
    root.innerHTML = renderHtml(html`
      <div class="timetable-toolbar">
        <div class="flex items-center gap-8">
          <span class="tag">${icon("calendar", 13)}共 ${entries.length} 个排课条目</span>
        </div>
        <div class="pills" role="group" aria-label="课表显示方式">
          <button class="pill-btn ${view === "week" ? "active" : ""}" type="button" data-timetable-view="week">${icon("grid", 14)}周视图</button>
          <button class="pill-btn ${view === "list" ? "active" : ""}" type="button" data-timetable-view="list">${icon("list", 14)}列表视图</button>
        </div>
      </div>
      <div data-timetable-host></div>
    `);
    const host = root.querySelector("[data-timetable-host]");
    if (view === "list") host.appendChild(listMarkup());
    else host.innerHTML = renderHtml(weekMarkup());
  }

  draw();
  return root;
}
