import { html } from "../../core/dom.js";
import { formatNumber } from "../../core/formatter.js";
import { statusBadge } from "../../components/status-badge.js";
import { numberField, renderAdminList, textField } from "./admin-kit.js";

const ROOM_TYPES = [
  { value: "normal", label: "普通教室" },
  { value: "lab", label: "实验室" },
  { value: "multimedia", label: "多媒体教室" },
  { value: "seminar", label: "研讨室" },
];

export async function render(ctx) {
  return renderAdminList(ctx, {
    eyebrow: "Teaching resources",
    title: "教室管理",
    description: "维护可用于排课的教室、容量与类型。排课和教室占用统计会引用这里的教室与容量数据。",
    listMethod: "list_classrooms",
    idKey: "classroom_id",
    filters: [
      { name: "keyword", label: "教学楼 / 房间号", type: "search", placeholder: "输入教学楼或房间号" },
      { name: "status", label: "状态", type: "select", placeholder: "全部状态", options: [{ value: "active", label: "正常" }, { value: "inactive", label: "停用" }] },
    ],
    columns: [
      { label: "教室", render: (row) => html`<span class="cell-main">${row.building} ${row.room_number}</span><span class="cell-sub mono">教室 #${row.classroom_id}</span>` },
      { label: "类型", render: (row) => ROOM_TYPES.find((item) => item.value === row.room_type)?.label || row.room_type || "—" },
      { label: "容量", className: "numeric", render: (row) => `${formatNumber(row.capacity)} 人` },
      { label: "状态", render: (row) => statusBadge(row.status) },
    ],
    create: {
      label: "新建教室",
      title: "新建教室",
      subtitle: "教学楼与房间号共同标识一间教室，请确保易于辨认。",
      fields: [
        textField("教学楼", "building", { placeholder: "例如 明德楼" }),
        textField("房间号", "room_number", { placeholder: "例如 A101" }),
        numberField("容量（人）", "capacity", { min: 1, max: 5000, default: 40 }),
        { name: "room_type", label: "教室类型", type: "select", required: false, placeholder: "未指定", options: ROOM_TYPES },
      ],
      method: "create_classroom",
      successText: "教室创建成功",
    },
    emptyTitle: "暂无教室数据",
    emptyDescription: "创建教室后，才能在排课管理中选择教室并查看占用情况。",
  });
}
