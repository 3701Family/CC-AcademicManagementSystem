import { html, renderHtml } from "../../core/dom.js";
import { formatScore, periodLabel, weekdayLabel } from "../../core/formatter.js";
import { icon } from "../../components/icon.js";
import { openDrawer } from "../../components/detail-drawer.js";
import { renderTimetableView } from "../common/timetable-view.js";

function openEntry(entry) {
  openDrawer({
    title: entry.course_name,
    subtitle: `${entry.course_code} · ${entry.section_no} 班 · ${entry.semester_code || "当前学期"}`,
    body: html`
      <div class="stack">
        <div class="stat-strip">
          <div><span>上课时间</span><strong style="font-size:15px">${weekdayLabel(entry.weekday)} ${periodLabel(entry.start_period, entry.end_period)}</strong></div>
          <div><span>上课教室</span><strong style="font-size:15px">${entry.building} ${entry.room_number}</strong></div>
          <div><span>学分</span><strong>${formatScore(entry.credits, 1)}</strong></div>
        </div>
        <dl class="description-list">
          <div class="description-item"><dt>教学班</dt><dd>${entry.section_no} 班</dd></div>
          <div class="description-item"><dt>授课教师</dt><dd>${entry.teacher_name || "—"}</dd></div>
          <div class="description-item"><dt>上课周次</dt><dd>第 ${entry.start_week}–${entry.end_week} 周</dd></div>
          <div class="description-item"><dt>排课类型</dt><dd>${entry.schedule_type === "lecture" ? "讲授" : entry.schedule_type || "—"}</dd></div>
          <div class="description-item"><dt>开课状态</dt><dd>${entry.offering_status || "—"}</dd></div>
          <div class="description-item"><dt>开课编号</dt><dd class="mono">#${entry.offering_id}</dd></div>
        </dl>
        <div class="callout">${icon("info", 16)}<div>如需查看学生名单或录入成绩，请前往“我的教学班”进入对应教学班。</div></div>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

export async function render(ctx) {
  const { app } = ctx;
  const entries = await app.api.read("teacher", "timetable", {});
  if (entries?.length && !app.session.semester) {
    const first = entries[0];
    app.session.setSemester({ semester_id: first.semester_id, semester_code: first.semester_code });
  }
  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">Teaching schedule</span>
        <h1 class="page-title">我的课表</h1>
        <p class="page-desc">查看当前学期的授课时间、教室与周次安排。周视图便于查看整体节奏，列表视图便于核对每一次课。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-secondary" type="button" data-timetable-refresh>${icon("refresh", 15)}刷新课表</button>
      </div>
    </div>
    <section class="card">
      <div class="card-body" data-timetable-host></div>
    </section>
  `);
  const host = root.querySelector("[data-timetable-host]");
  const mount = (data) => {
    host.replaceChildren(
      renderTimetableView({
        entries: data,
        initialView: ctx.node.state.timetableView || "week",
        onViewChange: (view) => {
          ctx.node.state.timetableView = view;
        },
        onEntryClick: openEntry,
        emptyTitle: "当前学期暂无授课安排",
        emptyDescription: "如果你已有教学班但课表为空，可能尚未排课，请联系教务确认。",
      }),
    );
  };
  mount(entries);
  root.querySelector("[data-timetable-refresh]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    try {
      mount(await app.api.read("teacher", "timetable", {}, { force: true }));
    } catch (error) {
      app.handleActionError(error);
    } finally {
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  });
  return root;
}
