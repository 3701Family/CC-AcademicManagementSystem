const statusLabels = {
  active: "正常",
  inactive: "停用",
  disabled: "禁用",
  enabled: "启用",
  pending: "待审核",
  approved: "已通过",
  rejected: "已驳回",
  draft: "草稿",
  open: "开放中",
  closed: "已关闭",
  finished: "已结束",
  cancelled: "已取消",
  planned: "计划中",
  archived: "已归档",
  enrolled: "在读",
  dropped: "已退课",
  withdrawn: "已退学",
  completed: "已完成",
  submitted: "已提交",
  locked: "已锁定",
  published: "已发布",
  running: "执行中",
  failed: "失败",
  success: "成功",
  created: "已创建",
  updated: "已更新",
  deleted: "已删除",
  verified: "校验通过",
  degraded: "降级",
  ok: "正常",
  suspended: "休学",
  leave: "请假",
  graduated: "已毕业",
  clean: "正常",
  recovered: "已恢复",
  serious: "严重预警",
  warning: "预警",
  normal: "正常",
  lecture: "讲授",
  assistant: "助教",
  coordinator: "协调",
  lecturer: "主讲",
};

const statusTones = {
  active: "success",
  approved: "success",
  completed: "success",
  published: "success",
  success: "success",
  ok: "success",
  clean: "success",
  verified: "success",
  recovered: "info",
  pending: "warning",
  draft: "neutral",
  planned: "info",
  submitted: "info",
  open: "info",
  running: "info",
  enrolled: "info",
  locked: "warning",
  serious: "danger",
  warning: "warning",
  warning_student: "warning",
  rejected: "danger",
  failed: "danger",
  cancelled: "danger",
  disabled: "danger",
  suspended: "warning",
  leave: "warning",
  inactive: "neutral",
  closed: "neutral",
  finished: "neutral",
  archived: "neutral",
  dropped: "neutral",
  withdrawn: "danger",
  graduated: "success",
  degraded: "warning",
};

const roleNames = {
  admin: "系统管理员",
  student: "学生",
  teacher: "教师",
  counselor: "辅导员",
};

export function safeText(value, fallback = "—") {
  if (value === null || value === undefined || value === "") return fallback;
  return String(value);
}

export function formatDate(value, fallback = "—") {
  if (!value) return fallback;
  const text = String(value);
  if (/^\d{4}-\d{2}-\d{2}/.test(text)) return text.slice(0, 10);
  const date = new Date(text);
  if (Number.isNaN(date.getTime())) return text;
  return new Intl.DateTimeFormat("zh-CN", { year: "numeric", month: "2-digit", day: "2-digit" }).format(date);
}

export function formatDateTime(value, fallback = "—") {
  if (!value) return fallback;
  const text = String(value);
  const match = text.match(/^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})/);
  if (match) return `${match[1]} ${match[2]}`;
  const date = new Date(text);
  if (Number.isNaN(date.getTime())) return text;
  return new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(date);
}

export function formatScore(value, digits = 2, fallback = "—") {
  if (value === null || value === undefined || value === "") return fallback;
  const number = Number(value);
  if (!Number.isFinite(number)) return String(value);
  return number.toFixed(digits);
}

export function formatNumber(value, fallback = "0") {
  if (value === null || value === undefined || value === "") return fallback;
  const number = Number(value);
  if (!Number.isFinite(number)) return String(value);
  return new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 2 }).format(number);
}

/** Backend rates are decimal fractions in [0, 1]. */
export function formatPercent(value, digits = 1, fallback = "—") {
  if (value === null || value === undefined || value === "") return fallback;
  const number = Number(value);
  if (!Number.isFinite(number)) return String(value);
  return `${(number * 100).toFixed(digits)}%`;
}

export function formatBytes(value) {
  const number = Number(value);
  if (!Number.isFinite(number) || number < 0) return "—";
  if (number < 1024) return `${number} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let size = number / 1024;
  let index = 0;
  while (size >= 1024 && index < units.length - 1) {
    size /= 1024;
    index += 1;
  }
  return `${size.toFixed(size >= 10 ? 1 : 2)} ${units[index]}`;
}

export function statusLabel(value) {
  if (value === null || value === undefined || value === "") return "—";
  return statusLabels[String(value)] ?? String(value);
}

export function statusTone(value) {
  return statusTones[String(value)] ?? "neutral";
}

export function roleLabel(role) {
  return roleNames[role] ?? String(role ?? "—");
}

export function genderLabel(value) {
  const labels = { male: "男", female: "女", M: "男", F: "女", 1: "男", 2: "女" };
  return labels[value] ?? safeText(value);
}

export function semesterLabel(semester) {
  if (!semester) return "未设置当前学期";
  if (typeof semester === "string") return semester;
  if (semester.semester_code && semester.academic_year) {
    return `${semester.academic_year} 第${semester.term}学期`;
  }
  return semester.semester_code ?? semester.semester_name ?? "未设置当前学期";
}

export function weekdayLabel(day) {
  const labels = ["", "周一", "周二", "周三", "周四", "周五", "周六", "周日"];
  return labels[Number(day)] ?? `周${day}`;
}

export function periodLabel(start, end) {
  if (start === null || start === undefined) return "—";
  return start === end ? `第 ${start} 节` : `第 ${start}–${end} 节`;
}

export function optionLabel(value, options, fallback = "—") {
  if (value === null || value === undefined || value === "") return fallback;
  return options.find((option) => String(option.value) === String(value))?.label ?? String(value);
}

export function truncate(value, length = 40) {
  const text = String(value ?? "");
  return text.length > length ? `${text.slice(0, length - 1)}…` : text;
}
