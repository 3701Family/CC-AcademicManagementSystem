import { html, renderHtml } from "../../core/dom.js";
import { mapError } from "../../core/error-mapper.js";
import { icon } from "../../components/icon.js";
import { authBrand } from "./brand.js";

export async function render(ctx) {
  const { app } = ctx;
  const root = document.createElement("div");
  root.className = "auth-layout";
  root.innerHTML = renderHtml(html`
    ${authBrand({
      kicker: "JOIN THE CAMPUS",
      title: "从这里开始你的学业旅程。",
      description: "提交注册申请后，由教务管理员审核并分配相应角色。申请通过后，即可使用你设置的用户名和密码登录。",
      features: [
        ["user", "实名注册申请"],
        ["shield", "管理员审核"],
        ["book", "学生学业服务"],
        ["activity", "进度实时可见"],
      ],
    })}
    <main class="auth-panel">
      <section class="auth-card auth-card-wide" aria-labelledby="register-title">
        <div class="auth-card-head" style="margin-bottom:20px">
          <span class="eyebrow">Registration</span>
          <h2 id="register-title">提交注册申请</h2>
          <p>请填写真实信息。带 <span style="color:var(--danger)">*</span> 的项目为必填。</p>
        </div>
        <form class="auth-form" id="register-form" novalidate autocomplete="off">
          <div class="form-error-banner hidden" data-register-error role="alert"></div>
          <div class="form-grid">
            <div class="field">
              <label for="reg-name">姓名<span class="required">*</span></label>
              <input class="input" id="reg-name" name="applicant_name" type="text" placeholder="请输入真实姓名" />
            </div>
            <div class="field">
              <label for="reg-username">申请用户名<span class="required">*</span></label>
              <input class="input" id="reg-username" name="desired_username" type="text" placeholder="字母、数字或下划线" autocomplete="username" />
            </div>
            <div class="field">
              <label for="reg-password">登录密码<span class="required">*</span></label>
              <input class="input" id="reg-password" name="password" type="password" placeholder="设置登录密码" autocomplete="new-password" />
            </div>
            <div class="field">
              <label for="reg-confirm">确认密码<span class="required">*</span></label>
              <input class="input" id="reg-confirm" name="confirm_password" type="password" placeholder="再次输入密码" autocomplete="new-password" />
            </div>
            <div class="field">
              <label for="reg-contact">联系电话</label>
              <input class="input" id="reg-contact" name="contact" type="tel" placeholder="选填" />
            </div>
            <div class="field">
              <label for="reg-email">电子邮箱</label>
              <input class="input" id="reg-email" name="email" type="email" placeholder="选填" />
            </div>
            <div class="field span-2">
              <label for="reg-id">证件号码</label>
              <input class="input" id="reg-id" name="id_number" type="text" placeholder="选填，用于身份核验" />
            </div>
            <div class="field span-2">
              <label for="reg-reason">申请说明</label>
              <textarea class="textarea" id="reg-reason" name="reason" rows="3" placeholder="可说明所在院系、专业或申请原因"></textarea>
            </div>
          </div>
          <button class="btn btn-primary btn-block btn-lg" type="submit" data-register-submit>
            ${icon("send", 16)}<span>提交申请</span>
          </button>
        </form>
        <div class="auth-footnote">
          已有账号？<button class="btn btn-link" type="button" data-go-login>返回登录</button>
        </div>
      </section>
    </main>
  `);
  const form = root.querySelector("#register-form");
  const errorBox = root.querySelector("[data-register-error]");
  const submit = root.querySelector("[data-register-submit]");
  root.querySelector("[data-go-login]").addEventListener("click", () => app.navigate("login", {}, {}, { mode: "replace" }));
  const showError = (message) => {
    errorBox.innerHTML = renderHtml(html`${icon("error-circle", 17)}<div>${message}</div>`);
    errorBox.classList.remove("hidden");
  };
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submit.disabled) return;
    errorBox.classList.add("hidden");
    const data = Object.fromEntries(new FormData(form).entries());
    for (const key of Object.keys(data)) data[key] = String(data[key] ?? "").trim();
    if (!data.applicant_name || !data.desired_username || !form.password.value) {
      showError("请完整填写姓名、用户名和密码");
      return;
    }
    if (form.password.value !== form.confirm_password.value) {
      showError("两次输入的密码不一致");
      form.confirm_password.focus();
      return;
    }
    const payload = {
      applicant_name: data.applicant_name,
      desired_username: data.desired_username,
      password: form.password.value,
      reason: data.reason,
    };
    for (const key of ["contact", "email", "id_number"]) {
      if (data[key]) payload[key] = data[key];
    }
    submit.disabled = true;
    submit.classList.add("is-loading");
    try {
      const result = await app.api.call("auth", "submit_registration", payload);
      const card = root.querySelector(".auth-card");
      card.innerHTML = renderHtml(html`
        <div class="auth-success" role="status">
          <div class="auth-success-icon">${icon("check-circle", 26)}</div>
          <h3>申请已提交</h3>
          <p>${result?.message || "注册申请已提交，请等待管理员审核。"}</p>
          <p class="text-small muted" style="margin-top:8px">申请编号 #${result?.resource_id ?? "—"}</p>
        </div>
        <div class="callout" style="margin-top:18px">
          ${icon("info", 16)}
          <div>审核结果由管理员在注册申请列表中处理。审核通过后，请使用申请时设置的用户名和密码登录。</div>
        </div>
        <div class="form-actions" style="justify-content:center">
          <button class="btn btn-primary" type="button" data-back-login>${icon("arrow-left", 16)}返回登录</button>
        </div>
      `);
      card.querySelector("[data-back-login]").addEventListener("click", () => app.navigate("login", {}, {}, { mode: "replace" }));
    } catch (error) {
      const mapped = mapError(error);
      showError(`${mapped.title}：${mapped.message}`);
    } finally {
      submit.disabled = false;
      submit.classList.remove("is-loading");
    }
  });
  return root;
}
