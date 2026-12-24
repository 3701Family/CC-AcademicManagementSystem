const loaders = {
  "auth-login": () => import("./pages/auth/login.js"),
  "auth-register": () => import("./pages/auth/register.js"),
  "auth-setup": () => import("./pages/auth/setup.js"),
  dashboard: () => import("./pages/dashboard/dashboard.js"),
  profile: () => import("./pages/common/profile.js"),
  tasks: () => import("./pages/common/tasks.js"),
  "student-available-courses": () => import("./pages/student/available-courses.js"),
  "student-selected-courses": () => import("./pages/student/selected-courses.js"),
  "student-timetable": () => import("./pages/student/timetable.js"),
  "student-grades": () => import("./pages/student/grades.js"),
  "student-evaluation": () => import("./pages/student/evaluation.js"),
  "classroom-reservations": () => import("./pages/common/classroom-reservations.js"),
  "teacher-offerings": () => import("./pages/teacher/offerings.js"),
  "teacher-offering": () => import("./pages/teacher/offering.js"),
  "teacher-timetable": () => import("./pages/teacher/timetable.js"),
  "counselor-classes": () => import("./pages/counselor/classes.js"),
  "counselor-class": () => import("./pages/counselor/class.js"),
  "admin-colleges": () => import("./pages/admin/colleges.js"),
  "admin-majors": () => import("./pages/admin/majors.js"),
  "admin-classes": () => import("./pages/admin/classes.js"),
  "admin-persons": () => import("./pages/admin/persons.js"),
  "admin-students": () => import("./pages/admin/students.js"),
  "admin-student-detail": () => import("./pages/admin/student-detail.js"),
  "admin-teachers": () => import("./pages/admin/teachers.js"),
  "admin-counselors": () => import("./pages/admin/counselors.js"),
  "admin-courses": () => import("./pages/admin/courses.js"),
  "admin-classrooms": () => import("./pages/admin/classrooms.js"),
  "admin-classroom-reservations": () => import("./pages/admin/classroom-reservations.js"),
  "admin-offerings": () => import("./pages/admin/offerings.js"),
  "admin-offering-detail": () => import("./pages/admin/offering-detail.js"),
  "admin-schedules": () => import("./pages/admin/schedules.js"),
  "admin-offering-teachers": () => import("./pages/admin/offering-teachers.js"),
  "admin-class-course-assignments": () => import("./pages/admin/class-course-assignments.js"),
  "admin-semesters": () => import("./pages/admin/semesters.js"),
  "admin-grade-release": () => import("./pages/admin/grade-release.js"),
  "admin-registrations": () => import("./pages/admin/registrations.js"),
  "admin-role-requests": () => import("./pages/admin/role-requests.js"),
  "admin-accounts": () => import("./pages/admin/accounts.js"),
  "admin-roles": () => import("./pages/admin/roles.js"),
  "admin-grade-changes": () => import("./pages/admin/grade-changes.js"),
  "admin-audit": () => import("./pages/admin/audit.js"),
  "admin-csv-transfer": () => import("./pages/admin/csv-transfer.js"),
  "reporting-overview": () => import("./pages/reporting/overview.js"),
  "reporting-enrollment": () => import("./pages/reporting/enrollment.js"),
  "reporting-saturation": () => import("./pages/reporting/saturation.js"),
  "reporting-teaching": () => import("./pages/reporting/teaching.js"),
  "reporting-workload": () => import("./pages/reporting/workload.js"),
  "reporting-rooms": () => import("./pages/reporting/rooms.js"),
  "reporting-top-courses": () => import("./pages/reporting/top-courses.js"),
  "reporting-exports": () => import("./pages/reporting/export-tasks.js"),
  "admin-report-enrollment": () => import("./pages/reporting/enrollment.js"),
  "admin-report-saturation": () => import("./pages/reporting/saturation.js"),
  "admin-report-teaching": () => import("./pages/reporting/teaching.js"),
  "admin-report-workload": () => import("./pages/reporting/workload.js"),
  "admin-report-rooms": () => import("./pages/reporting/rooms.js"),
  "admin-report-top": () => import("./pages/reporting/top-courses.js"),
  "admin-report-exports": () => import("./pages/reporting/export-tasks.js"),
  "system-status": () => import("./pages/system/status.js"),
  "system-configs": () => import("./pages/system/configs.js"),
  "system-ai-service": () => import("./pages/system/ai-service.js"),
  "system-thresholds": () => import("./pages/system/thresholds.js"),
  "system-backups": () => import("./pages/system/backups.js"),
  "system-cleanup": () => import("./pages/system/cleanup.js"),
  "system-exports": () => import("./pages/reporting/export-tasks.js"),
  "system-cleanup-batches": () => import("./pages/system/cleanup-batches.js"),
  "full-forbidden": () => import("./pages/system/full-states.js"),
  "full-not-found": () => import("./pages/system/full-states.js"),
  "full-service": () => import("./pages/system/full-states.js"),
};

const exportByComponent = {
  "full-forbidden": "renderForbidden",
  "full-not-found": "renderNotFound",
  "full-service": "renderServiceUnavailable",
  "admin-report-enrollment": "renderAdmin",
  "admin-report-saturation": "renderAdmin",
  "admin-report-teaching": "renderAdmin",
  "admin-report-workload": "renderAdmin",
  "admin-report-rooms": "renderAdmin",
  "admin-report-top": "renderAdmin",
};

export async function loadPage(route) {
  const loader = loaders[route.component];
  if (!loader) {
    throw new Error(`页面组件尚未实现: ${route.component}`);
  }
  const module = await loader();
  const exportName = exportByComponent[route.component] || "render";
  const render = module[exportName];
  if (typeof render !== "function") {
    throw new Error(`页面组件缺少渲染函数: ${route.component}.${exportName}`);
  }
  return render;
}
