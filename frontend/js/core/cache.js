function stableStringify(value) {
  if (value === null || typeof value !== "object") {
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) {
    return `[${value.map(stableStringify).join(",")}]`;
  }
  return `{${Object.keys(value)
    .sort()
    .filter((key) => value[key] !== undefined)
    .map((key) => `${JSON.stringify(key)}:${stableStringify(value[key])}`)
    .join(",")}}`;
}

class QueryCache {
  #store = new Map();

  keyOf(facade, method, payload = {}) {
    return `${facade}.${method}:${stableStringify(payload ?? {})}`;
  }

  get(key) {
    const entry = this.#store.get(key);
    if (!entry) {
      return undefined;
    }
    if (entry.expiresAt <= Date.now()) {
      this.#store.delete(key);
      return undefined;
    }
    return entry.value;
  }

  set(key, value, ttlMs = 20000) {
    this.#store.set(key, { value, expiresAt: Date.now() + ttlMs });
    return value;
  }

  invalidatePrefix(prefix) {
    for (const key of [...this.#store.keys()]) {
      if (key.startsWith(prefix)) {
        this.#store.delete(key);
      }
    }
  }

  invalidateFacade(facade) {
    this.invalidatePrefix(`${facade}.`);
  }

  clear() {
    this.#store.clear();
  }

  get size() {
    return this.#store.size;
  }
}

export const cache = new QueryCache();
export { stableStringify };
