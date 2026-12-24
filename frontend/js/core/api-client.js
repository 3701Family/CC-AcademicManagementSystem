import { cache as defaultCache } from "./cache.js";
import { ApiError, kindForStatus } from "./error-mapper.js";
import { events, EVENTS } from "./events.js";
import { session as defaultSession } from "./session.js";

const PUBLIC_METHODS = new Set(["auth.login", "auth.submit_registration"]);
const IDEMPOTENT_METHODS = new Set([
  "student.enroll",
  "student.drop",
  "teacher.enter_grades",
  "teacher.submit_grades",
  "teacher.request_grade_change",
  "admin.lock_grades",
  "admin.publish_grades",
  "admin.review_registration",
  "admin.review_role_request",
  "admin.review_grade_change",
]);

export class ApiClient {
  constructor({ baseUrl, session = defaultSession, cache = defaultCache, timeoutMs = 20000 }) {
    this.baseUrl = String(baseUrl || "http://127.0.0.1:8080").replace(/\/+$/, "");
    this.session = session;
    this.cache = cache;
    this.timeoutMs = timeoutMs;
    this.onUnauthorized = null;
    this.onHealthUnavailable = null;
  }

  isPublic(facade, method) {
    return PUBLIC_METHODS.has(`${facade}.${method}`);
  }

  supportsIdempotency(facade, method) {
    return IDEMPOTENT_METHODS.has(`${facade}.${method}`);
  }

  async get(path, { timeoutMs = 4000 } = {}) {
    const url = `${this.baseUrl}${path.startsWith("/") ? path : `/${path}`}`;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetch(url, {
        method: "GET",
        headers: { Accept: "application/json" },
        cache: "no-store",
        signal: controller.signal,
      });
      return await this.#parseResponse(response, `GET ${path}`);
    } catch (error) {
      if (error instanceof ApiError) throw error;
      if (error?.name === "AbortError") {
        throw new ApiError({ message: "请求超时", code: "TIMEOUT", kind: "timeout", operation: `GET ${path}` });
      }
      throw new ApiError({
        message: "无法连接后端服务",
        code: "NETWORK_ERROR",
        kind: "network",
        operation: `GET ${path}`,
        cause: error,
      });
    } finally {
      clearTimeout(timer);
    }
  }

  async health() {
    return this.get("/health");
  }

  async routes() {
    return this.get("/api/routes", { timeoutMs: 8000 });
  }

  /**
   * Download a CSV through the direct file endpoint. The response body is raw
   * UTF-8 CSV (with BOM), not the JSON facade envelope.
   */
  async csvDownload(dataset, { template = false, timeoutMs = 30000 } = {}) {
    const operation = `GET /api/csv/export/${dataset}`;
    const token = this.session.token;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetch(
        `${this.baseUrl}/api/csv/export/${encodeURIComponent(dataset)}${template ? "?template=1" : ""}`,
        {
          method: "GET",
          headers: {
            Accept: "text/csv",
            ...(token ? { Authorization: `Bearer ${token}` } : {}),
          },
          cache: "no-store",
          signal: controller.signal,
        },
      );
      const contentType = (response.headers.get("content-type") || "").toLowerCase();
      if (!response.ok) {
        await this.#parseResponse(response, operation);
        throw new ApiError({ message: "CSV 下载失败", status: response.status, code: "INVALID_RESPONSE", kind: "invalid_response", operation });
      }
      if (contentType.includes("json")) {
        await this.#parseResponse(response, operation);
        throw new ApiError({ message: "CSV 接口返回了非 CSV 内容", status: response.status, code: "INVALID_RESPONSE", kind: "invalid_response", operation });
      }
      let content = await response.text();
      if (!content.startsWith("\uFEFF")) content = `\uFEFF${content}`;
      let fileName = `${dataset}.csv`;
      const disposition = response.headers.get("content-disposition") || "";
      const utf8Name = /filename\*\s*=\s*UTF-8''([^;]+)/i.exec(disposition);
      const plainName = /filename\s*=\s*"?([^";]+)"?/i.exec(disposition);
      if (utf8Name) {
        try {
          fileName = decodeURIComponent(utf8Name[1].trim());
        } catch {
          // Keep the safe fallback filename if the header is malformed.
        }
      } else if (plainName) {
        fileName = plainName[1].trim();
      }
      return { content, fileName };
    } catch (error) {
      if (error instanceof ApiError) {
        this.#notifyFailure(error);
        throw error;
      }
      if (error?.name === "AbortError") {
        const timeoutError = new ApiError({ message: "请求超时", code: "TIMEOUT", kind: "timeout", operation });
        this.#notifyFailure(timeoutError);
        throw timeoutError;
      }
      const networkError = new ApiError({
        message: "无法连接后端服务",
        code: "NETWORK_ERROR",
        kind: "network",
        operation,
        cause: error,
      });
      this.#notifyFailure(networkError);
      throw networkError;
    } finally {
      clearTimeout(timer);
    }
  }

  /**
   * Upload raw CSV text through POST /api/csv/import/{dataset}. The gateway
   * returns the same JSON envelope as the admin.import_csv facade method.
   */
  async csvUpload(dataset, content, { mode = "skip_existing", timeoutMs = this.timeoutMs } = {}) {
    const operation = `POST /api/csv/import/${dataset}`;
    const token = this.session.token;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetch(
        `${this.baseUrl}/api/csv/import/${encodeURIComponent(dataset)}?mode=${encodeURIComponent(mode)}`,
        {
          method: "POST",
          headers: {
            Accept: "application/json",
            "Content-Type": "text/csv; charset=utf-8",
            ...(token ? { Authorization: `Bearer ${token}` } : {}),
          },
          body: String(content ?? ""),
          signal: controller.signal,
        },
      );
      const data = await this.#parseResponse(response, operation);
      this.cache.clear();
      events.emit(EVENTS.DATA_INVALIDATED, { facade: "admin", method: "import_csv" });
      return data;
    } catch (error) {
      if (error instanceof ApiError) {
        this.#notifyFailure(error);
        throw error;
      }
      if (error?.name === "AbortError") {
        const timeoutError = new ApiError({ message: "请求超时", code: "TIMEOUT", kind: "timeout", operation });
        this.#notifyFailure(timeoutError);
        throw timeoutError;
      }
      const networkError = new ApiError({
        message: "无法连接后端服务",
        code: "NETWORK_ERROR",
        kind: "network",
        operation,
        cause: error,
      });
      this.#notifyFailure(networkError);
      throw networkError;
    } finally {
      clearTimeout(timer);
    }
  }

  /**
   * Upload a ZIP containing multiple CSV datasets. The gateway resolves file
   * names to datasets and imports in dependency order; the JSON response has
   * one result per file plus archive level totals.
   */
  async csvUploadArchive(archive, { mode = "skip_existing", timeoutMs = 120000 } = {}) {
    const operation = "POST /api/csv/import-archive";
    const token = this.session.token;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetch(
        `${this.baseUrl}/api/csv/import-archive?mode=${encodeURIComponent(mode)}`,
        {
          method: "POST",
          headers: {
            Accept: "application/json",
            "Content-Type": "application/zip",
            ...(token ? { Authorization: `Bearer ${token}` } : {}),
          },
          body: archive,
          signal: controller.signal,
        },
      );
      const data = await this.#parseResponse(response, operation);
      this.cache.clear();
      events.emit(EVENTS.DATA_INVALIDATED, { facade: "admin", method: "import_csv_archive" });
      return data;
    } catch (error) {
      if (error instanceof ApiError) {
        this.#notifyFailure(error);
        throw error;
      }
      if (error?.name === "AbortError") {
        const timeoutError = new ApiError({ message: "请求超时", code: "TIMEOUT", kind: "timeout", operation });
        this.#notifyFailure(timeoutError);
        throw timeoutError;
      }
      const networkError = new ApiError({
        message: "无法连接后端服务",
        code: "NETWORK_ERROR",
        kind: "network",
        operation,
        cause: error,
      });
      this.#notifyFailure(networkError);
      throw networkError;
    } finally {
      clearTimeout(timer);
    }
  }

  /** Execute a query-like POST and reuse a short-lived in-memory result. */
  async read(facade, method, payload = {}, { ttlMs = 15000, force = false } = {}) {
    const key = this.cache.keyOf(facade, method, payload);
    if (!force) {
      const cached = this.cache.get(key);
      if (cached !== undefined) return cached;
    }
    const result = await this.call(facade, method, payload);
    this.cache.set(key, result, ttlMs);
    return result;
  }

  async call(facade, method, payload = {}, { idempotencyKey, timeoutMs = this.timeoutMs, signal } = {}) {
    const operation = `${facade}.${method}`;
    const publicMethod = this.isPublic(facade, method);
    const token = this.session.token;
    const headers = { Accept: "application/json" };
    if (!publicMethod && token) {
      headers.Authorization = `Bearer ${token}`;
    }
    let body = payload ?? {};
    if (idempotencyKey && this.supportsIdempotency(facade, method) && body.idempotency_key === undefined) {
      body = { ...body, idempotency_key: idempotencyKey };
    }
    // Public auth endpoints also read JSON request bodies (login/registration),
    // so every POST needs the documented UTF-8 JSON content type.
    headers["Content-Type"] = "application/json; charset=utf-8";

    const controller = new AbortController();
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, timeoutMs);
    const abortFromCaller = () => controller.abort();
    if (signal) {
      if (signal.aborted) controller.abort();
      else signal.addEventListener("abort", abortFromCaller, { once: true });
    }

    try {
      const response = await fetch(`${this.baseUrl}/api/${encodeURIComponent(facade)}/${encodeURIComponent(method)}`, {
        method: "POST",
        headers,
        body: JSON.stringify(body),
        signal: controller.signal,
      });
      const data = await this.#parseResponse(response, operation);
      if (!this.#isReadOperation(method)) {
        this.cache.clear();
        events.emit(EVENTS.DATA_INVALIDATED, { facade, method });
      }
      return data;
    } catch (error) {
      if (error instanceof ApiError) {
        if (!publicMethod && !signal?.aborted) this.#notifyFailure(error);
        throw error;
      }
      if (error?.name === "AbortError") {
        if (signal?.aborted && !timedOut) {
          throw new ApiError({ message: "请求已取消", code: "ABORTED", kind: "unknown", operation });
        }
        const timeoutError = new ApiError({ message: "请求超时", code: "TIMEOUT", kind: "timeout", operation });
        if (!publicMethod) this.#notifyFailure(timeoutError);
        throw timeoutError;
      }
      const networkError = new ApiError({
        message: "无法连接后端服务",
        code: "NETWORK_ERROR",
        kind: "network",
        operation,
        cause: error,
      });
      if (!publicMethod) this.#notifyFailure(networkError);
      throw networkError;
    } finally {
      clearTimeout(timer);
      signal?.removeEventListener("abort", abortFromCaller);
    }
  }

  #isReadOperation(method) {
    return /^(list_|get_|current_|profile$|affiliation$|timetable$|available_|selected_|grades$|roster$|grade_statistics$|class_grade_statistics$|class_report$|warning_students$|scholarship_candidates$|health$|recovery_state$|export_report$|export_csv$)/.test(
      method,
    );
  }

  async #parseResponse(response, operation) {
    let payload = null;
    const contentType = response.headers.get("content-type") || "";
    if (contentType.toLowerCase().includes("json")) {
      payload = await response.json().catch(() => null);
    } else {
      const text = await response.text().catch(() => "");
      payload = text ? { ok: false, error: { code: "INVALID_RESPONSE", message: text.slice(0, 200), details: {} } } : null;
    }
    if (response.ok && payload?.ok === true) {
      return payload.data;
    }
    const failure = payload?.error;
    const code = failure?.code || (response.ok ? "INVALID_RESPONSE" : `HTTP_${response.status}`);
    const kind = response.ok ? "invalid_response" : kindForStatus(response.status, code);
    const error = new ApiError({
      message: failure?.message || `请求失败（HTTP ${response.status}）`,
      status: response.status,
      code,
      details: failure?.details ?? {},
      kind,
      operation,
    });
    throw error;
  }

  #notifyFailure(error) {
    if (error.kind === "auth") {
      this.onUnauthorized?.(error);
    }
  }
}
