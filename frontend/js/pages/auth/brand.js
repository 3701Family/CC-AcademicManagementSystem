import { html } from "../../core/dom.js";
import { icon } from "../../components/icon.js";

export function authBrand({
  kicker = "ACADEMIC OPERATIONS",
  title = "让学业管理，清晰有序。",
  description = "面向学生、教师、辅导员与教务管理人员的统一工作台。从选课到成绩，从学业预警到系统运维，都在同一条清晰的工作流里。",
  features = [
    ["book", "全流程学业服务"],
    ["chart", "统计图表联动下钻"],
    ["shield", "角色权限与审计"],
    ["database", "本地部署，离线可用"],
  ],
} = {}) {
  return html`
    <aside class="auth-brand">
      <div class="brand-lockup">
        <span class="brand-mark">${icon("school", 23)}</span>
        <span>学业管理系统</span>
      </div>
      <div class="auth-hero">
        <div class="auth-kicker">${icon("activity", 14)}${kicker}</div>
        <h1>${title}</h1>
        <p>${description}</p>
        <div class="auth-features">
          ${features.map(
            ([iconName, label]) => html`<div class="auth-feature">${icon(iconName, 18)}<span>${label}</span></div>`,
          )}
        </div>
      </div>
      <div class="auth-brand-foot">
        <span>Academic Management System</span>
        <span>本地资源 · 安全会话</span>
      </div>
    </aside>
  `;
}
