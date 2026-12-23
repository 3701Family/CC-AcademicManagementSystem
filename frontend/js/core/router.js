function normalizePath(path) {
  const value = String(path || "/").split("?")[0];
  if (!value.startsWith("/")) return `/${value}`;
  return value.length > 1 ? value.replace(/\/+$/, "") : value;
}

function parseQueryString(text) {
  const query = {};
  if (!text) return query;
  const params = new URLSearchParams(text);
  for (const [key, value] of params.entries()) {
    if (value !== "") query[key] = value;
  }
  return query;
}

function appendQuery(query) {
  const params = new URLSearchParams();
  for (const key of Object.keys(query ?? {}).sort()) {
    const value = query[key];
    if (value === null || value === undefined || value === "") continue;
    if (Array.isArray(value)) {
      if (value.length) params.set(key, value.join(","));
    } else {
      params.set(key, String(value));
    }
  }
  const text = params.toString();
  return text ? `?${text}` : "";
}

export class Router {
  constructor(routes) {
    this.routes = [...routes];
    this.byName = new Map(routes.map((route) => [route.name, route]));
    this.listeners = new Set();
    this._lastHref = "";
    this._onLocationChange = this._handleLocationChange.bind(this);
  }

  match(hash = window.location.hash) {
    const raw = String(hash || "").replace(/^#/, "") || "/";
    const [pathPart, queryPart = ""] = raw.split("?");
    const path = normalizePath(pathPart);
    const segments = path.split("/").filter(Boolean);
    let best = null;
    for (const route of this.routes) {
      const routeSegments = normalizePath(route.path).split("/").filter(Boolean);
      if (routeSegments.length !== segments.length) continue;
      const params = {};
      let matched = true;
      let staticCount = 0;
      for (let index = 0; index < routeSegments.length; index += 1) {
        const expected = routeSegments[index];
        const actual = segments[index];
        if (expected.startsWith(":")) {
          params[expected.slice(1)] = decodeURIComponent(actual);
        } else if (expected === actual) {
          staticCount += 1;
        } else {
          matched = false;
          break;
        }
      }
      if (matched && (!best || staticCount > best.score)) {
        best = {
          route,
          name: route.name,
          path,
          params,
          query: parseQueryString(queryPart),
          hash: `#${path}${appendQuery(parseQueryString(queryPart))}`,
          score: staticCount,
        };
      }
    }
    return best;
  }

  build(name, params = {}, query = {}) {
    const route = this.byName.get(name);
    if (!route) throw new Error(`未知路由: ${name}`);
    const path = normalizePath(route.path).replace(/:([A-Za-z0-9_]+)/g, (_, key) => {
      const value = params?.[key];
      if (value === null || value === undefined || value === "") {
        throw new Error(`路由 ${name} 缺少参数 ${key}`);
      }
      return encodeURIComponent(String(value));
    });
    return `#${path}${appendQuery(query)}`;
  }

  push(name, params = {}, query = {}) {
    const hash = this.build(name, params, query);
    history.pushState({ academic: true, route: name }, "", hash);
    this._lastHref = window.location.href;
    return hash;
  }

  replace(name, params = {}, query = {}) {
    const hash = this.build(name, params, query);
    history.replaceState({ academic: true, route: name }, "", hash);
    this._lastHref = window.location.href;
    return hash;
  }

  replaceHash(hash) {
    history.replaceState(history.state, "", hash || "#/");
    this._lastHref = window.location.href;
  }

  back() {
    history.back();
  }

  onChange(listener) {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  start() {
    window.addEventListener("popstate", this._onLocationChange);
    window.addEventListener("hashchange", this._onLocationChange);
    this._lastHref = window.location.href;
  }

  stop() {
    window.removeEventListener("popstate", this._onLocationChange);
    window.removeEventListener("hashchange", this._onLocationChange);
  }

  _handleLocationChange() {
    // Browsers can emit popstate and hashchange for one navigation. Notify once
    // for the resulting URL so App can rebuild the stack predictably.
    if (window.location.href === this._lastHref) return;
    this._lastHref = window.location.href;
    const matched = this.match();
    for (const listener of this.listeners) listener(matched);
  }
}

export { normalizePath };
