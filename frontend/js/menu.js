import { routeByName } from "./routes.js";

function available(item, session) {
  const route = routeByName.get(item.route);
  return Boolean(route && session.canAccess(route));
}

function section(title, items = [], groups = [], session = null) {
  const cleanItems = session ? items.filter((item) => available(item, session)) : items;
  const cleanGroups = groups
    .map((group) => ({ ...group, items: session ? group.items.filter((item) => available(item, session)) : group.items }))
    .filter((group) => group.items.length);
  return { title, items: cleanItems, groups: cleanGroups };
}

/**
 * Sidebar is generated from session roles/permissions. This is a usability
 * boundary only; the backend remains the authoritative authorization check.
 * Admin functions are organized into collapsible groups instead of a flat list.
 */
export function getMenu(session) {
  const sections = [];
  const isAdmin = session.hasRole("admin") || session.hasPermission("admin.all");
  const role = (name) => session.hasRole(name);

  sections.push(section("工作台", [{ label: "工作台", route: "dashboard", icon: "dashboard" }], [], session));

  if (role("student")) {
    sections.push(
      section("学生服务", [
        { label: "可选课程", route: "student.available-courses", icon: "book" },
        { label: "已选课程", route: "student.selected-courses", icon: "clipboard" },
        { label: "我的课表", route: "student.timetable", icon: "calendar" },
        { label: "我的成绩", route: "student.grades", icon: "chart" },
        { label: "课程评价", route: "student.evaluation", icon: "edit" },
        { label: "教室预约", route: "student.classroom-reservations", icon: "calendar" },
      ], [], session),
    );
  }

  if (role("teacher")) {
    sections.push(
      section("教师服务", [
        { label: "我的教学班", route: "teacher.offerings", icon: "layers", activeFor: ["teacher.offerings", "teacher.offering"] },
        { label: "我的课表", route: "teacher.timetable", icon: "calendar" },
        { label: "教室预约", route: "teacher.classroom-reservations", icon: "calendar" },
      ], [], session),
    );
  }

  if (role("counselor")) {
    sections.push(
      section("辅导员服务", [
        { label: "负责班级", route: "counselor.classes", icon: "users", activeFor: ["counselor.classes", "counselor.class"] },
        { label: "教室预约", route: "counselor.classroom-reservations", icon: "calendar" },
      ], [], session),
    );
  }

  {
    sections.push(
      section(
        "管理中心",
        [],
        [
          {
            key: "admin-organization",
            label: "组织与人员",
            icon: "users",
            items: [
              { label: "学院管理", route: "admin.colleges", icon: "school" },
              { label: "专业管理", route: "admin.majors", icon: "layers" },
              { label: "班级管理", route: "admin.classes", icon: "users" },
              { label: "人员档案", route: "admin.persons", icon: "user" },
              { label: "学生管理", route: "admin.students", icon: "users", activeFor: ["admin.students", "admin.student-detail"] },
              { label: "教师管理", route: "admin.teachers", icon: "user" },
              { label: "辅导员管理", route: "admin.counselors", icon: "user-plus" },
            ],
          },
          {
            key: "admin-curriculum",
            label: "教学资源",
            icon: "book",
            items: [
              { label: "课程与先修", route: "admin.courses", icon: "book" },
              { label: "教室管理", route: "admin.classrooms", icon: "school" },
              { label: "教室预约审核", route: "admin.classroom-reservations", icon: "calendar" },
              { label: "开课教学班", route: "admin.offerings", icon: "layers", activeFor: ["admin.offerings", "admin.offering-detail"] },
              { label: "排课管理", route: "admin.schedules", icon: "calendar" },
              { label: "教学班聘任", route: "admin.offering-teachers", icon: "user-plus" },
              { label: "行政班课程分配", route: "admin.class-course-assignments", icon: "user-plus" },
            ],
          },
          {
            key: "admin-academic-flow",
            label: "学期与流程",
            icon: "calendar",
            items: [
              { label: "学期管理", route: "admin.semesters", icon: "calendar" },
              { label: "成绩发布", route: "admin.grade-release", icon: "lock" },
            ],
          },
          {
            key: "admin-governance",
            label: "审批与权限",
            icon: "shield",
            items: [
              { label: "注册申请", route: "admin.registrations", icon: "clipboard" },
              { label: "角色申请", route: "admin.role-requests", icon: "user-plus" },
              { label: "账号管理", route: "admin.accounts", icon: "user" },
              { label: "角色权限", route: "admin.roles", icon: "key" },
            ],
          },
          {
            key: "admin-academic-audit",
            label: "学业与审计",
            icon: "clipboard",
            items: [
              { label: "成绩修改", route: "admin.grade-changes", icon: "edit" },
              { label: "操作审计", route: "admin.audit", icon: "list" },
            ],
          },
          {
            key: "admin-reports",
            label: "报表与导出",
            icon: "chart",
            items: [
              { label: "选课报表", route: "admin.reports.enrollment", icon: "chart" },
              { label: "课程饱和度", route: "admin.reports.saturation", icon: "trend-up" },
              { label: "教师授课", route: "admin.reports.teaching", icon: "users" },
              { label: "教师工作量", route: "admin.reports.workload", icon: "activity" },
              { label: "教室占用", route: "admin.reports.rooms", icon: "school" },
              { label: "Top N 课程", route: "admin.reports.top", icon: "trend-up" },
              { label: "报表导出", route: "admin.reports.exports", icon: "download" },
            ],
          },
          {
            key: "admin-data-exchange",
            label: "数据交换",
            icon: "database",
            items: [
              { label: "CSV 导入导出", route: "admin.csv-transfer", icon: "file" },
            ],
          },
        ],
        session,
      ),
    );
  }

  if (session.hasPermission("reporting.view")) {
    sections.push(
      section("报表中心", [
        { label: "报表总览", route: "reporting.overview", icon: "dashboard" },
        { label: "选课报表", route: "reporting.enrollment", icon: "chart" },
        { label: "课程饱和度", route: "reporting.saturation", icon: "trend-up" },
        { label: "教师授课报表", route: "reporting.teaching", icon: "users" },
        { label: "教师工作量", route: "reporting.workload", icon: "activity" },
        { label: "教室占用统计", route: "reporting.rooms", icon: "school" },
        { label: "Top N 课程", route: "reporting.top", icon: "trend-up" },
        { label: "导出任务", route: "reporting.exports", icon: "download" },
      ], [], session),
    );
  }

  if (
    isAdmin ||
    session.hasAnyPermission([
      "system.health.view",
      "system.config.manage",
      "system.backup.manage",
      "system.cleanup.manage",
      "system.export.manage",
    ])
  ) {
    sections.push(
      section("系统运维", [
        { label: "系统状态", route: "system.status", icon: "activity" },
        { label: "配置字典", route: "system.configs", icon: "sliders" },
        { label: "AI 服务配置", route: "system.ai-service", icon: "activity" },
        { label: "规则阈值", route: "system.thresholds", icon: "sliders" },
        { label: "备份管理", route: "system.backups", icon: "database" },
        { label: "数据清理", route: "system.cleanup", icon: "sliders" },
        { label: "导出任务", route: "system.exports", icon: "download" },
        { label: "清理批次", route: "system.cleanup-batches", icon: "list" },
      ], [], session),
    );
  }

  const personal = [{ label: "个人中心", route: "profile", icon: "user" }];
  if (
    isAdmin ||
    session.hasAnyPermission(["system.export.manage", "system.backup.manage", "system.cleanup.manage", "system.health.view"])
  ) {
    personal.push({ label: "任务中心", route: "tasks", icon: "inbox" });
  }
  sections.push(section("我的", personal, [], session));

  return sections.filter((item) => item.items.length || item.groups.length);
}
