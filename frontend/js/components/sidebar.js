import { html, renderHtml } from "../core/dom.js";
import { getMenu } from "../menu.js";
import { icon } from "./icon.js";

const GROUPS_KEY = "academic.nav.groups.v1";

function readOpenGroups() {
  try {
    return new Set(JSON.parse(localStorage.getItem(GROUPS_KEY) || "[]"));
  } catch {
    return new Set();
  }
}

function writeOpenGroups(groups) {
  try {
    localStorage.setItem(GROUPS_KEY, JSON.stringify([...groups]));
  } catch {
    // Navigation state is cosmetic; ignore disabled storage.
  }
}

function isItemActive(item, currentRoute) {
  if (item.activeFor) return item.activeFor.includes(currentRoute);
  return item.route === currentRoute;
}

function itemMarkup(item, currentRoute) {
  return html`
    <button class="nav-link ${isItemActive(item, currentRoute) ? "active" : ""}" type="button" data-nav-route="${item.route}" aria-current="${isItemActive(item, currentRoute) ? "page" : "false"}">
      ${icon(item.icon || "chevron-right", 18)}<span>${item.label}</span>
    </button>
  `;
}

function renderNavigation(app) {
  const menu = getMenu(app.session);
  if (!menu.length) {
    return html`<div class="nav-empty">当前账号暂无可访问的菜单。</div>`;
  }
  const openGroups = readOpenGroups();
  return html`
    ${menu.map(
      (section) => html`
        <div class="nav-section">
          ${section.title ? html`<div class="nav-section-title">${section.title}</div>` : ""}
          ${(section.items ?? []).map((item) => itemMarkup(item, app.currentRouteName))}
          ${(section.groups ?? []).map((group) => {
            const active = (group.items ?? []).some((item) => isItemActive(item, app.currentRouteName));
            if (active) openGroups.add(group.key);
            const open = openGroups.has(group.key);
            return html`
              <div class="nav-group ${open ? "open" : ""}" data-nav-group="${group.key}">
                <button class="nav-group-toggle" type="button" aria-expanded="${open}">
                  ${icon(group.icon || "layers", 17)}<span>${group.label}</span>${icon("chevron-right", 14, "nav-chevron")}
                </button>
                <div class="nav-sublist">
                  ${(group.items ?? []).map((item) => itemMarkup(item, app.currentRouteName))}
                </div>
              </div>
            `;
          })}
        </div>
      `,
    )}
  `;
}

function refreshSidebar(element, app) {
  const scroll = element.querySelector("[data-sidebar-scroll]");
  if (!scroll) return;
  const top = scroll.scrollTop;
  scroll.innerHTML = renderHtml(renderNavigation(app));
  scroll.scrollTop = top;
}

export function createSidebar(app) {
  const element = document.createElement("aside");
  element.className = "sidebar";
  element.setAttribute("aria-label", "主导航");
    const version = String(app?.config?.version || "1.2.0").replace(/^v/i, "");
  element.innerHTML = renderHtml(html`
    <div class="sidebar-brand">
      <span class="brand-mark">${icon("school", 20)}</span>
      <div>
        <div class="sidebar-brand-name">学业管理系统</div>
        <div class="sidebar-brand-sub">Academic Suite</div>
      </div>
    </div>
    <div class="sidebar-scroll" data-sidebar-scroll></div>
    <div class="sidebar-foot">
      <div class="sidebar-foot-row">
        <span>本地离线资源</span>
        <span>v${version}</span>
      </div>
    </div>
  `);
  refreshSidebar(element, app);
  element.addEventListener("click", (event) => {
    const navButton = event.target.closest("[data-nav-route]");
    if (navButton) {
      const routeName = navButton.dataset.navRoute;
      app.closeSidebar();
      if (routeName === app.currentRouteName) return;
      app.navigate(routeName);
      return;
    }
    const toggle = event.target.closest(".nav-group-toggle");
    if (toggle) {
      const group = toggle.closest(".nav-group");
      group.classList.toggle("open");
      const open = group.classList.contains("open");
      toggle.setAttribute("aria-expanded", String(open));
      const opened = readOpenGroups();
      if (open) opened.add(group.dataset.navGroup);
      else opened.delete(group.dataset.navGroup);
      writeOpenGroups(opened);
    }
  });
  element.refresh = () => refreshSidebar(element, app);
  return element;
}
