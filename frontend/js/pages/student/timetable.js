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
          <div class="description-item"><dt>授课教师</dt><dd>${entry.teacher_name || "—"}</dd></div>
          <div class="description-item"><dt>教学班</dt><dd>${entry.section_no} 班</dd></div>
          <div class="description-item"><dt>上课周次</dt><dd>第 ${entry.start_week}–${entry.end_week} 周</dd></div>
          <div class="description-item"><dt>排课类型</dt><dd>${entry.schedule_type === "lecture" ? "讲授" : entry.schedule_type || "—"}</dd></div>
          <div class="description-item"><dt>开课状态</dt><dd>${entry.offering_status || "—"}</dd></div>
          <div class="description-item"><dt>课程编号</dt><dd class="mono">${entry.course_id ?? "—"}</dd></div>
        </dl>
        <div class="callout">${icon("info", 16)}<div>课表时间与教室以教务排课为准。若课程调整，请以新的课表数据为准。</div></div>
      </div>
    `,
    footer: html`<button class="btn btn-secondary" type="button" data-overlay-close>关闭</button>`,
  });
}

export async function render(ctx) {
  const { app } = ctx;
  const entries = await app.api.read("student", "timetable", {});
  if (entries?.length && !app.session.semester) {
    const first = entries[0];
    app.session.setSemester({ semester_id: first.semester_id, semester_code: first.semester_code });
  }
  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">My timetable</span>
        <h1 class="page-title">我的课表</h1>
        <p class="page-desc">按周查看当前学期的课程安排，也可以切换到列表视图核对上课时间、教室与周次。</p>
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
        emptyTitle: "当前学期暂无课表",
        emptyDescription: "如果你已经选课但课表仍为空，可能尚未完成排课，请联系教务确认。",
      }),
    );
  };
  mount(entries);
  root.querySelector("[data-timetable-refresh]").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.classList.add("is-loading");
    try {
      const fresh = await app.api.read("student", "timetable", {}, { force: true });
      mount(fresh);
    } catch (error) {
      app.handleActionError(error);
    } finally {
      button.disabled = false;
      button.classList.remove("is-loading");
    }
  });
  return root;
}
