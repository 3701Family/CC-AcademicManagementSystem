export class ApiError extends Error {
  constructor({
    message,
    status = 0,
    code = "UNKNOWN_ERROR",
    details = {},
    kind = "unknown",
    operation = "",
    cause = null,
  }) {
    super(message || "请求失败");
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details ?? {};
    this.kind = kind;
    this.operation = operation;
    this.cause = cause;
  }

  get isValidation() {
    return this.kind === "validation";
  }

  get retryable() {
    return ["network", "timeout", "server", "unavailable"].includes(this.kind);
  }
}

export function kindForStatus(status, code = "") {
  if (code === "IDEMPOTENCY_CONFLICT") return "idempotency_conflict";
  if (status === 400) return "validation";
  if (status === 401) return "auth";
  if (status === 403) return "permission";
  if (status === 404) return "not_found";
  if (status === 405) return "method";
  if (status === 409) return "conflict";
  if (status === 413) return "too_large";
  if (status === 415) return "media";
  if (status === 422) return "business";
  if (status === 503) return "unavailable";
  if (status >= 500) return "server";
  return "unknown";
}

const copyByKind = {
  validation: ["参数需要调整", "请检查填写内容后重试。"],
  auth: ["登录状态已失效", "请重新登录后继续。"],
  permission: ["没有访问权限", "当前账号缺少所需权限，入口已隐藏并不代表后端授权。"],
  not_found: ["内容不存在", "资源可能已删除，或当前路径不存在。"],
  conflict: ["操作发生冲突", "数据状态已变化，请刷新后重试。"],
  idempotency_conflict: ["重复提交冲突", "相同幂等键对应了不同请求，请返回后重新发起操作。"],
  business: ["业务规则未通过", "后端拒绝了本次操作，页面会保留并显示原因。"],
  too_large: ["请求内容过大", "请减少输入内容或分批处理。"],
  media: ["请求格式不受支持", "请使用 UTF-8 JSON 与当前网关通讯。"],
  method: ["调用方式错误", "该接口不接受当前 HTTP 方法。"],
  server: ["系统暂时无法完成", "后端处理失败，请稍后重试或联系管理员。"],
  unavailable: ["服务暂不可用", "后端或数据库正在恢复，请稍后重试。"],
  network: ["无法连接服务", "请检查后端网关是否运行，或稍后重试。"],
  timeout: ["请求超时", "服务响应时间过长，请稍后重试。"],
  invalid_response: ["响应格式异常", "网关返回了无法识别的数据。"],
  unknown: ["请求没有完成", "请稍后重试。"],
};

export function mapError(error) {
  if (error instanceof ApiError) {
    const [fallbackTitle, fallbackMessage] = copyByKind[error.kind] ?? copyByKind.unknown;
    return {
      kind: error.kind,
      title: fallbackTitle,
      message: error.message || fallbackMessage,
      hint: error.message ? fallbackMessage : "",
      detail: error.details,
      code: error.code,
      status: error.status,
      retryable: error.retryable,
    };
  }
  return {
    kind: "unknown",
    title: "页面发生异常",
    message: error?.message || "未知错误",
    hint: "可以重试，或返回工作台。",
    detail: {},
    code: "UNKNOWN_ERROR",
    status: 0,
    retryable: true,
  };
}

export function detailEntries(details) {
  if (details === null || details === undefined || details === "") return [];
  if (typeof details !== "object") return [["详情", String(details)]];
  if (Array.isArray(details)) return details.map((value, index) => [`#${index + 1}`, describeValue(value)]);
  return Object.entries(details).map(([key, value]) => [key, describeValue(value)]);
}

function describeValue(value) {
  if (value === null || value === undefined) return "—";
  if (typeof value === "object") return JSON.stringify(value, null, 2);
  return String(value);
}
