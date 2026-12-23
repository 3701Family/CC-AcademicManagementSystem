class EventBus {
  #listeners = new Map();

  on(eventName, handler) {
    if (!this.#listeners.has(eventName)) {
      this.#listeners.set(eventName, new Set());
    }
    this.#listeners.get(eventName).add(handler);
    return () => this.off(eventName, handler);
  }

  once(eventName, handler) {
    const unsubscribe = this.on(eventName, (payload) => {
      unsubscribe();
      handler(payload);
    });
    return unsubscribe;
  }

  off(eventName, handler) {
    this.#listeners.get(eventName)?.delete(handler);
  }

  emit(eventName, payload) {
    for (const handler of [...(this.#listeners.get(eventName) ?? [])]) {
      try {
        handler(payload);
      } catch (error) {
        console.error(`[events] ${eventName} listener failed`, error);
      }
    }
  }
}

export const events = new EventBus();

export const EVENTS = Object.freeze({
  SESSION_CHANGED: "session-changed",
  PERMISSION_CHANGED: "permission-changed",
  SEMESTER_CHANGED: "semester-changed",
  HEALTH_CHANGED: "health-changed",
  DATA_INVALIDATED: "data-invalidated",
  TASK_UPDATED: "task-updated",
  THEME_CHANGED: "theme-changed",
});
