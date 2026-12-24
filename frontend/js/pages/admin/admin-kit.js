import { html, renderHtml } from "../../core/dom.js";
import { icon } from "../../components/icon.js";
import { createFilterBar } from "../../components/filter-bar.js";
import { renderDataTable } from "../../components/data-table.js";
import { renderTableFooter } from "../../components/pagination.js";
import { renderErrorPanel } from "../../components/error-state.js";
import { openFormDialog } from "../../components/form-panel.js";
import { tableSkeleton } from "../../components/skeleton.js";
import { toast } from "../../components/toast.js";

/**
 * Load every page of an admin list for select options. This is intentionally
 * separate from large-table rendering: only compact reference lists use it.
 */
export async function fetchAllAdmin(ctx, method, payload = {}, { pageSize = 200, maxPages = 10 } = {}) {
  const items = [];
  for (let pageNo = 1; pageNo <= maxPages; pageNo += 1) {
    const result = await ctx.app.api.read("admin", method, { ...payload, page: { page: pageNo, page_size: pageSize } });
    if (Array.isArray(result)) {
      items.push(...result);
      break;
    }
    const pageItems = result?.items ?? [];
    items.push(...pageItems);
    const total = Number(result?.total ?? items.length);
    if (items.length >= total || !pageItems.length) break;
  }
  return items;
}

const OPTION_SOURCES = {
  colleges: { method: "list_colleges", value: "college_id", label: (row) => `${row.college_name}（${row.college_code}）` },
  majors: { method: "list_majors", value: "major_id", label: (row) => `${row.major_name}（${row.major_code}）` },
  classes: { method: "list_classes", value: "class_id", label: (row) => `${row.class_name}（${row.class_code}）` },
  persons: { method: "list_persons", value: "person_id", label: (row) => `${row.full_name}（#${row.person_id}）` },
  teachers: { method: "list_teachers", value: "teacher_id", label: (row) => `${row.full_name || "未命名"}（${row.employee_no}）` },
  counselors: { method: "list_counselors", value: "counselor_id", label: (row) => `${row.full_name || "未命名"}（${row.employee_no}）` },
  students: { method: "list_students", value: "student_id", label: (row) => `${row.full_name} · ${row.student_no}（#${row.student_id}）` },
  courses: { method: "list_courses", value: "course_id", label: (row) => `${row.course_name}（${row.course_code}）` },
  classrooms: { method: "list_classrooms", value: "classroom_id", label: (row) => `${row.building} ${row.room_number}（${row.capacity} 人）` },
  offerings: { method: "list_offerings", value: "offering_id", label: (row) => `${row.semester_code || "当前学期"} · ${row.course_name} · ${row.section_no} 班（#${row.offering_id}）` },
  semesters: { method: "list_semesters", value: "semester_id", label: (row) => `${row.academic_year} 第${row.term}学期 · ${row.semester_code}` },
  accounts: { method: "list_accounts", value: "account_id", label: (row) => `${row.username}（#${row.account_id}）` },
  roles: { method: "list_roles", list: true, value: "role_code", label: (row) => `${row.role_name}（${row.role_code}）` },
  permissions: { method: "list_permissions", list: true, value: "permission_code", label: (row) => `${row.permission_name}（${row.permission_code}）` },
};

export async function fetchAdminOptions(ctx, kind, { includeEmpty = false } = {}) {
  const source = OPTION_SOURCES[kind];
  if (!source) throw new Error(`未知管理员选项来源: ${kind}`);
  let items;
  if (source.list) {
    items = await ctx.app.api.read("admin", source.method, {});
  } else {
    items = await fetchAllAdmin(ctx, source.method);
  }
  const keywordFields = [
    "college_code", "college_name", "major_code", "major_name", "class_code", "class_name",
    "full_name", "employee_no", "student_no", "course_code", "course_name", "building",
    "room_number", "room_type", "semester_code", "academic_year", "term", "section_no",
    "username", "role_code", "role_name", "permission_code", "permission_name", "department",
  ];
  const options = items.map((row) => ({
    value: String(row[source.value]),
    label: source.label(row),
    keywords: keywordFields.map((field) => row[field]).filter((value) => value !== null && value !== undefined && value !== "").join(" "),
  }));
  return { items, options };
}

export function filterPayload(fields, query) {
  const payload = {};
  for (const field of fields) {
    const value = query[field.name];
    if (value === undefined || value === null || value === "") continue;
    const numeric = field.type === "number" || field.valueType === "number";
    const parsed = numeric ? Number(value) : value;
    if (numeric && !Number.isFinite(parsed)) continue;
    payload[field.name] = parsed;
  }
  return payload;
}

export function textField(label, name, extra = {}) {
  return { label, name, type: "text", required: true, ...extra };
}

export function selectField(label, name, options, extra = {}) {
  return { label, name, type: "select", required: true, placeholder: false, options, ...extra };
}

export function numberField(label, name, extra = {}) {
  return { label, name, type: "number", required: true, ...extra };
}

export function actionButton(action, index) {
  const tone = action.tone || "ghost";
  return html`
    <button class="btn btn-${tone} btn-sm" type="button" data-admin-action="${action.key}" title="${action.title || action.label}">
      ${action.icon ? icon(action.icon, 14) : ""}${action.label}
    </button>
  `;
}

/**
 * Metadata-driven list page used by the administration center. It owns filter,
 * pagination and create dialog plumbing, while callers describe columns and
 * optional row/header actions. Each write goes through ApiClient, not fetch.
 */
export async function renderAdminList(ctx, config) {
  const { app } = ctx;
  const facade = config.facade || "admin";
  const pageSize = config.pageSize || 10;
  const wantFilters = config.filters ?? [];
  const resolvedFilters = await Promise.all(
    wantFilters.map(async (field) => ({
      ...field,
      options: typeof field.options === "function" ? await field.options(ctx) : field.options,
    })),
  );
  const columns = typeof config.columns === "function" ? await config.columns(ctx) : config.columns;
  const headerActions =
    typeof config.headerActions === "function" ? await config.headerActions(ctx) : config.headerActions ?? [];
  const rowActions = config.rowActions ?? [];
  let query = { ...ctx.query };
  let data = null;
  let loading = false;

  const root = document.createElement("div");
  root.className = "stack";
  root.innerHTML = renderHtml(html`
    <div class="page-head">
      <div class="page-head-main">
        <span class="eyebrow">${config.eyebrow || "Administration"}</span>
        <h1 class="page-title">${config.title}</h1>
        <p class="page-desc">${config.description || ""}</p>
      </div>
      <div class="page-actions" data-list-actions></div>
    </div>
    <div data-list-filter></div>
    <div data-list-body></div>
  `);
  const actionsHost = root.querySelector("[data-list-actions]");
  const actionItems = [
    ...headerActions,
    { key: "__refresh", label: "刷新", icon: "refresh", tone: "secondary", handler: async () => reload(true) },
  ];
  actionsHost.innerHTML = renderHtml(html`
    ${actionItems.map((action, index) => html`<button class="btn btn-${action.tone || "secondary"}" type="button" data-header-action="${index}">${icon(action.icon || "arrow-right", 15)}${action.label}</button>`)}
    ${config.create
      ? html`<button class="btn btn-primary" type="button" data-admin-create>${icon(config.create.icon || "plus", 15)}${config.create.label || "新建"}</button>`
      : ""}
  `);
  const body = root.querySelector("[data-list-body]");
  const filterHost = root.querySelector("[data-list-filter]");

  let filterControl = null;
  if (resolvedFilters.length) {
    const filterFields = resolvedFilters.map((field) => ({ ...field, options: field.options }));
    filterControl = createFilterBar({
      fields: filterFields,
      values: query,
      onSubmit: (values) => {
        query = { ...values, page: "1" };
        ctx.setQuery(query);
        load(false);
      },
      onReset: () => {
        query = { page: "1" };
        ctx.setQuery(query);
        load(false);
      },
    });
    filterHost.replaceWith(filterControl.element);
  } else {
    filterHost.remove();
  }

  function resolvedActions(row) {
    return rowActions.filter((action) => (typeof action.visible === "function" ? action.visible(row, ctx) : true));
  }

  function allColumns() {
    if (!rowActions.length) return columns;
    return [
      ...columns,
      {
        label: "操作",
        className: "actions-cell",
        render: (row) => html`
          <div class="row-actions">
            ${resolvedActions(row).map((action) => actionButton(action))}
          </div>
        `,
      },
    ];
  }

  function draw() {
    if (!data) return;
    const card = document.createElement("section");
    card.className = "card";
    card.innerHTML = renderHtml(html`
      <div class="card-header">
        <div><div class="card-title">${config.listTitle || config.title}</div><div class="card-subtitle">当前条件共 ${data.total} 条记录</div></div>
      </div>
      <div class="card-body" data-admin-table></div>
    `);
    const host = card.querySelector("[data-admin-table]");
    host.appendChild(
      renderDataTable({
        columns: allColumns(),
        rows: data.items ?? [],
        rowKey: config.rowKey || ((row) => row[config.idKey || "id"] ?? JSON.stringify(row)),
        onRowClick: config.rowClick
          ? (row, event) => config.rowClick(row, ctx, { reload, getData: () => data, event })
          : null,
        emptyTitle: config.emptyTitle || "暂无记录",
        emptyDescription: config.emptyDescription || "当前条件下没有可展示的数据。",
      }),
    );
    host.appendChild(
      renderTableFooter({
        page: data.page,
        pageSize: data.page_size,
        total: data.total,
        onChange: (next) => {
          query = { ...query, page: String(next) };
          ctx.setQuery(query);
          app.shell?.pageScroll.scrollTo({ top: 0, behavior: "smooth" });
          load(false);
        },
      }),
    );
    body.replaceChildren(card);
  }

  async function load(force = false) {
    if (loading) return;
    loading = true;
    let reloadRequested = false;
    if (!data) {
      const card = document.createElement("section");
      card.className = "card";
      const inner = document.createElement("div");
      inner.className = "card-body";
      inner.appendChild(tableSkeleton(Math.max(columns.length, 5), 6));
      card.appendChild(inner);
      body.replaceChildren(card);
    }
    try {
      const page = Math.max(1, Number(query.page) || 1);
      const request = { ...filterPayload(resolvedFilters, query), page: { page, page_size: pageSize } };
      if (config.extraListPayload) Object.assign(request, config.extraListPayload(query, ctx));
      const result = await app.api.read(facade, config.listMethod, request, { force });
      const totalPages = Math.max(1, Math.ceil((result.total ?? 0) / (result.page_size ?? pageSize)));
      if (page > totalPages) {
        query = { ...query, page: String(totalPages) };
        ctx.setQuery(query);
        reloadRequested = true;
        return;
      }
      data = result;
      draw();
      config.onLoaded?.(result, ctx);
    } catch (error) {
      body.replaceChildren(renderErrorPanel(error, { onRetry: () => load(true) }));
    } finally {
      loading = false;
      if (reloadRequested) load(force);
    }
  }

  const reload = (force = false) => load(force);

  actionsHost.addEventListener("click", async (event) => {
    const createButton = event.target.closest("[data-admin-create]");
    if (createButton) {
      if (!config.create) return;
      const fields = typeof config.create.fields === "function" ? await config.create.fields(ctx) : config.create.fields;
      const result = await openFormDialog({
        title: config.create.title || config.create.label || "新建",
        subtitle: config.create.subtitle || "",
        fields,
        initial: config.create.initial || {},
        size: config.create.size || "",
        intro: config.create.intro || "",
        submitText: config.create.submitText || "保存",
        submitIcon: config.create.submitIcon || "check",
        onSubmit: async (values) => {
          const payload = config.create.buildPayload ? config.create.buildPayload(values, ctx) : values;
          return app.api.call(facade, config.create.method, payload);
        },
      });
      if (result) {
        toast.operation(result, config.create.successText || `${config.create.label || "新建"}成功`);
        await ctx.refresh();
      }
      return;
    }
    const button = event.target.closest("[data-header-action]");
    if (!button) return;
    const action = actionItems[Number(button.dataset.headerAction)];
    if (!action) return;
    button.disabled = true;
    try {
      await action.handler({ ctx, reload, getData: () => data });
    } catch (error) {
      toast.error(error);
    } finally {
      if (button.isConnected) button.disabled = false;
    }
  });

  body.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-admin-action]");
    if (!button) return;
    const tr = button.closest("tr[data-row-index]");
    const row = data?.items?.[Number(tr?.dataset.rowIndex)];
    if (!row) return;
    const action = resolvedActions(row).find((item) => item.key === button.dataset.adminAction);
    if (!action) return;
    button.disabled = true;
    try {
      await action.handler(row, { ctx, reload, getData: () => data, button });
    } catch (error) {
      toast.error(error);
    } finally {
      if (button.isConnected) button.disabled = false;
    }
  });

  load(false);
  return root;
}
