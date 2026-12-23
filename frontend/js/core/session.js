import { events, EVENTS } from "./events.js";

const STORAGE_KEY = "academic.session.v1";

function readStored() {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

class SessionStore {
  #token = "";
  #user = null;
  #semester = null;
  #health = null;
  #catalog = null;

  constructor() {
    const stored = readStored();
    if (stored?.token) {
      this.#token = stored.token;
      this.#user = stored.user ?? null;
    }
  }

  #persist() {
    try {
      if (this.#token) {
        sessionStorage.setItem(STORAGE_KEY, JSON.stringify({ token: this.#token, user: this.#user }));
      } else {
        sessionStorage.removeItem(STORAGE_KEY);
      }
    } catch {
      // Session storage can be disabled; the in-memory session still works.
    }
  }

  get token() {
    return this.#token;
  }

  get user() {
    return this.#user;
  }

  get semester() {
    return this.#semester;
  }

  get health() {
    return this.#health;
  }

  get catalog() {
    return this.#catalog;
  }

  get isAuthenticated() {
    return Boolean(this.#token && this.#user);
  }

  get roles() {
    return this.#user?.roles ?? [];
  }

  get permissions() {
    return this.#user?.permissions ?? [];
  }

  get displayName() {
    return this.#user?.username ?? "未登录";
  }

  get primaryRole() {
    if (this.hasRole("admin")) return "admin";
    if (this.hasRole("teacher")) return "teacher";
    if (this.hasRole("counselor")) return "counselor";
    if (this.hasRole("student")) return "student";
    return this.roles[0] ?? "user";
  }

  setLogin(loginResult) {
    this.#token = loginResult.session_token;
    this.#user = {
      account_id: loginResult.account_id,
      username: loginResult.username,
      person_id: loginResult.person_id,
      roles: [...(loginResult.roles ?? [])],
      permissions: [...(loginResult.permissions ?? [])],
      expires_at: loginResult.expires_at ?? null,
    };
    this.#persist();
    events.emit(EVENTS.SESSION_CHANGED, this.#user);
    events.emit(EVENTS.PERMISSION_CHANGED, this.permissions);
  }

  setUser(sessionInfo) {
    this.#user = {
      ...(this.#user ?? {}),
      ...sessionInfo,
      roles: [...(sessionInfo.roles ?? this.#user?.roles ?? [])],
      permissions: [...(sessionInfo.permissions ?? this.#user?.permissions ?? [])],
    };
    this.#persist();
    events.emit(EVENTS.SESSION_CHANGED, this.#user);
  }

  setPermissions(permissionView) {
    if (!this.#user) return;
    this.#user = {
      ...this.#user,
      roles: [...(permissionView.roles ?? this.#user.roles ?? [])],
      permissions: [...(permissionView.permissions ?? [])],
    };
    this.#persist();
    events.emit(EVENTS.PERMISSION_CHANGED, this.permissions);
  }

  setSemester(semester) {
    this.#semester = semester ?? null;
    events.emit(EVENTS.SEMESTER_CHANGED, this.#semester);
  }

  setHealth(health) {
    this.#health = health ?? null;
    events.emit(EVENTS.HEALTH_CHANGED, this.#health);
  }

  setCatalog(catalog) {
    this.#catalog = catalog ?? null;
  }

  hasRole(role) {
    return this.roles.includes(role);
  }

  hasAnyRole(roles = []) {
    return roles.length === 0 || roles.some((role) => this.hasRole(role));
  }

  hasPermission(code) {
    if (!code) return true;
    return this.hasRole("admin") || this.permissions.includes(code) || this.permissions.includes("admin.all");
  }

  hasAnyPermission(codes = []) {
    return codes.length === 0 || codes.some((code) => this.hasPermission(code));
  }

  canAccess(route) {
    if (!route) return false;
    if (route.roles?.length && !this.hasAnyRole(route.roles)) return false;
    if (route.permissions?.length && !route.permissions.every((code) => this.hasPermission(code))) return false;
    if (route.anyPermissions?.length && !this.hasAnyPermission(route.anyPermissions)) return false;
    return true;
  }

  clear() {
    this.#token = "";
    this.#user = null;
    this.#semester = null;
    this.#catalog = null;
    this.#persist();
    events.emit(EVENTS.SESSION_CHANGED, null);
    events.emit(EVENTS.PERMISSION_CHANGED, []);
  }
}

export const session = new SessionStore();
