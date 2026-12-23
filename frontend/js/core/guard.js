const PUBLIC_ONLY = new Set(["login", "register", "service", "forbidden", "not-found", "setup"]);

export class Guard {
  constructor(routes) {
    this.routes = new Map(routes.map((route) => [route.name, route]));
  }

  defaultRouteName(session) {
    return session.isAuthenticated ? "dashboard" : "login";
  }

  isPublicRouteName(name) {
    return PUBLIC_ONLY.has(name);
  }

  check(route, session) {
    if (!route) {
      return { allowed: false, redirect: "not-found", reason: "not_found" };
    }
    const name = route.name;
    if (name === "service" || name === "not-found" || name === "forbidden" || name === "setup") {
      return { allowed: true };
    }
    if (name === "login" || name === "register") {
      if (session.isAuthenticated) {
        return { allowed: false, redirect: "dashboard", reason: "authenticated" };
      }
      return { allowed: true };
    }
    if (!session.isAuthenticated) {
      return { allowed: false, redirect: "login", reason: "unauthenticated" };
    }
    if (!session.canAccess(route)) {
      return {
        allowed: false,
        redirect: "forbidden",
        reason: "forbidden",
        missing: this.#missing(route, session),
      };
    }
    return { allowed: true };
  }

  #missing(route, session) {
    if (route.roles?.length && !session.hasAnyRole(route.roles)) return { roles: route.roles };
    const missingPermissions = (route.permissions ?? []).filter((code) => !session.hasPermission(code));
    if (missingPermissions.length) return { permissions: missingPermissions };
    if (route.anyPermissions?.length && !session.hasAnyPermission(route.anyPermissions)) {
      return { anyPermissions: route.anyPermissions };
    }
    return {};
  }

  canWrite(healthState) {
    if (!healthState) return true;
    if (healthState.maintenance) return false;
    return healthState.overall === "ok";
  }
}
