import { events, EVENTS } from "./events.js";

/**
 * Optional capability catalogue from GET /api/routes. It is diagnostic metadata
 * only and never replaces role/permission guards in the UI or backend.
 */
export class CatalogStore {
  constructor(api, session) {
    this.api = api;
    this.session = session;
    this.facades = null;
    this.loadedAt = null;
    this.error = null;
  }

  async load({ force = false } = {}) {
    if (this.facades && !force) return this.facades;
    try {
      const catalog = await this.api.routes();
      this.facades = catalog?.facades ?? null;
      this.loadedAt = new Date();
      this.error = null;
      this.session.setCatalog(catalog);
      events.emit(EVENTS.PERMISSION_CHANGED, this.session.permissions);
      return this.facades;
    } catch (error) {
      this.error = error;
      return null;
    }
  }

  supports(facade, method) {
    return Boolean(this.facades?.[facade]?.[method]);
  }

  count() {
    if (!this.facades) return 0;
    return Object.values(this.facades).reduce((total, methods) => total + Object.keys(methods).length, 0);
  }

  facadeCounts() {
    if (!this.facades) return {};
    return Object.fromEntries(Object.entries(this.facades).map(([name, methods]) => [name, Object.keys(methods).length]));
  }

  listOperations() {
    if (!this.facades) return [];
    return Object.entries(this.facades).flatMap(([facade, methods]) =>
      Object.entries(methods).map(([method, meta]) => ({ facade, method, ...meta })),
    );
  }
}
