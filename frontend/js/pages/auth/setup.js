import { html, renderHtml } from "../../core/dom.js";
import { mapError } from "../../core/error-mapper.js";
import { icon } from "../../components/icon.js";
import { toast } from "../../components/toast.js";
import { authBrand } from "./brand.js";

export async function render(ctx) {
  const { app } = ctx;
  const root = document.createElement("div");
  root.className = "auth-layout";
  root.innerHTML = renderHtml(html`
    ${authBrand({
      kicker: "FIRST-RUN SETUP",
      title: "欢迎使用，先创建管理员账号。",
      description: "这是首次启动的初始化步骤。业务数据表、内置角色与权限已经由桌面程序准备好，现在只需要创建一个用于登录的系统管理员。",
      features: [
        ["database", "内嵌 WKGDB 已就绪"],
        ["shield", "管理员凭据仅保存为哈希"],
        ["lock", "初始化完成后即可登录"],
        ["check-circle", "后续可在个人中心修改密码"],
      ],
    })}
    <main class="auth-panel">
      <section class="auth-card" aria-labelledby="setup-title">
        <div class="auth-card-head">
          <span class="eyebrow">Initial setup</span>
          <h2 id="setup-title">初始化系统管理员</h2>
          <p>该账号拥有系统全部权限，请妥善保管密码。</p>
        </div>
        <form class="auth-form" id="setup-form" novalidate autocomplete="off">
          <div class="form-error-banner hidden" data-setup-error role="alert"></div>
          <div class="field">
            <label for="setup-username">管理员用户名</label>
            <input class="input" id="setup-username" name="username" type="text" value="admin" placeholder="字母、数字或下划线" autocomplete="username" />
          </div>
          <div class="field">
            <label for="setup-name">姓名</label>
            <input class="input" id="setup-name" name="full_name" type="text" value="系统管理员" placeholder="管理员姓名" />
          </div>
          <div class="field">
            <label for="setup-password">管理员密码</label>
            <input class="input" id="setup-password" name="password" type="password" placeholder="请设置登录密码" autocomplete="new-password" />
          </div>
          <div class="field">
            <label for="setup-confirm">确认密码</label>
            <input class="input" id="setup-confirm" name="confirm_password" type="password" placeholder="再次输入密码" autocomplete="new-password" />
          </div>
          <button class="btn btn-primary btn-block btn-lg" type="submit" data-setup-submit>
            ${icon("check", 17)}<span>完成初始化并进入登录</span>
          </button>
        </form>
      </section>
    </main>
  `);
  const form = root.querySelector("#setup-form");
  const errorBox = root.querySelector("[data-setup-error]");
  const submit = root.querySelector("[data-setup-submit]");
  const showError = (message) => {
    errorBox.innerHTML = renderHtml(html`${icon("error-circle", 17)}<div>${message}</div>`);
    errorBox.classList.remove("hidden");
  };
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submit.disabled) return;
    errorBox.classList.add("hidden");
    const username = form.username.value.trim();
    const fullName = form.full_name.value.trim() || "系统管理员";
    const password = form.password.value;
    if (!username || !password) {
      showError("请填写管理员用户名和密码");
      return;
    }
    if (password !== form.confirm_password.value) {
      showError("两次输入的密码不一致");
      form.confirm_password.focus();
      return;
    }
    const desktop = window.pywebview?.api;
    if (!desktop?.initialize_admin) {
      showError("当前不是桌面初始化环境，请通过打包后的应用完成首次初始化。");
      return;
    }
    submit.disabled = true;
    submit.classList.add("is-loading");
    try {
      const result = await desktop.initialize_admin(username, password, fullName);
      if (!result?.ok) {
        showError(result?.message || "初始化失败");
        return;
      }
      app.config.bootstrapRequired = false;
      toast.success("初始化完成", "管理员账号已创建，现在可以登录系统。");
      app.navigate("login", {}, {}, { mode: "replace" });
    } catch (error) {
      showError(mapError(error).message);
    } finally {
      submit.disabled = false;
      submit.classList.remove("is-loading");
    }
  });
  return root;
}
