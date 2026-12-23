const KEYED_OPERATIONS = new Set([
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

function freshKey(scope) {
  const random =
    globalThis.crypto?.randomUUID?.() ?? `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
  return `${scope || "op"}:${random}`;
}

/**
 * Keeps one key per in-flight operation. Retrying after a failure (including a
 * network timeout) reuses that key; success clears it. This mirrors the
 * backend's idempotency contract instead of hiding conflicts behind a retry.
 */
export class IdempotencyVault {
  #keys = new Map();

  supported(facade, method) {
    return KEYED_OPERATIONS.has(`${facade}.${method}`);
  }

  keyFor(facade, method, scope = "") {
    const operation = `${facade}.${method}`;
    if (!KEYED_OPERATIONS.has(operation)) return undefined;
    const identity = `${operation}:${scope ?? ""}`;
    if (!this.#keys.has(identity)) {
      this.#keys.set(identity, freshKey(`${facade}.${method}`));
    }
    return this.#keys.get(identity);
  }

  clear(facade, method, scope = "") {
    this.#keys.delete(`${facade}.${method}:${scope ?? ""}`);
  }

  clearAll() {
    this.#keys.clear();
  }
}

export const KEYED = KEYED_OPERATIONS;
export { freshKey as createIdempotencyKey };
