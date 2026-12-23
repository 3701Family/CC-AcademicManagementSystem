import { html, renderHtml } from "../../core/dom.js";
import { mapError } from "../../core/error-mapper.js";
import { icon } from "../../components/icon.js";
import { authBrand } from "./brand.js";

export async function render(ctx) {
  const { app } = ctx;
  const root = document.createElement("div");
  root.className = "auth-layout";
  root.innerHTML = renderHtml(html`
    ${authBrand()}
    <main class="auth-panel">
      <section class="auth-card" aria-labelledby="login-title">
        <div class="auth-card-head">
          <span class="eyebrow">Welcome back</span>
          <h2 id="login-title">登录学业管理系统</h2>
          <p>使用学院分配或管理员创建的账号进入你的工作台。</p>
        </div>
        <form class="auth-form" id="login-form" novalidate autocomplete="on">
          <div class="form-error-banner hidden" data-auth-error role="alert"></div>
          <div class="field">
            <label for="login-username">账号</label>
            <input class="input" id="login-username" name="username" type="text" placeholder="请输入用户名" autocomplete="username" autofocus />
          </div>
          <div class="field">
            <label for="login-password">密码</label>
            <input class="input" id="login-password" name="password" type="password" placeholder="请输入登录密码" autocomplete="current-password" />
          </div>
          <button class="btn btn-primary btn-block btn-lg" type="submit" data-login-submit>
            ${icon("arrow-right", 17)}<span>登录</span>
          </button>
        </form>
        <div class="auth-footnote">
          还没有账号？<button class="btn btn-link" type="button" data-go-register>提交注册申请</button>
        </div>
      </section>
    </main>
  `);
  const form = root.querySelector("#login-form");
  const errorBox = root.querySelector("[data-auth-error]");
  const submit = root.querySelector("[data-login-submit]");
  const showError = (message) => {
    errorBox.innerHTML = renderHtml(html`${icon("error-circle", 17)}<div>${message}</div>`);
    errorBox.classList.remove("hidden");
  };
  root.querySelector("[data-go-register]").addEventListener("click", () => {
    app.navigate("register");
  });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submit.disabled) return;
    errorBox.classList.add("hidden");
    const username = form.username.value.trim();
    const password = form.password.value;
    if (!username || !password) {
      showError("请输入账号和密码");
      (!username ? form.username : form.password).focus();
      return;
    }
    submit.disabled = true;
    submit.classList.add("is-loading");
    try {
      const result = await app.api.call("auth", "login", {
        username,
        password,
        client_name: "academic-desktop",
      });
      await app.completeLogin(result);
    } catch (error) {
      const mapped = mapError(error);
      showError(mapped.message || mapped.title);
      form.password.value = "";
      form.password.focus();
    } finally {
      submit.disabled = false;
      submit.classList.remove("is-loading");
    }
  });
  return root;
}
