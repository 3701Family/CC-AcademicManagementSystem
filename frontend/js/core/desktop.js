export function desktopApi() {
  return globalThis.pywebview?.api ?? null;
}

export function isCombinedDesktop() {
  return window.__ACADEMIC_CONFIG__?.mode === "combined" && Boolean(desktopApi());
}

/**
 * Save text through the pywebview native save dialog when available. In a plain
 * browser this falls back to an anchor download. `content` should already carry
 * any desired BOM (CSV exports pass UTF-8 BOM).
 */
export async function saveTextFile({
  filename,
  content,
  mime = "text/csv;charset=utf-8",
  fileTypes = ["CSV (*.csv)"],
} = {}) {
  const api = desktopApi();
  if (api?.save_text_file) {
    try {
      const result = await api.save_text_file(filename, content, fileTypes);
      return result ?? { ok: false, message: "桌面保存接口未返回结果" };
    } catch (error) {
      return { ok: false, message: error?.message || "保存文件失败" };
    }
  }
  try {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
    return { ok: true, path: null, browser: true };
  } catch (error) {
    return { ok: false, message: error?.message || "浏览器下载失败" };
  }
}

export async function revealLocalFile(path) {
  const api = desktopApi();
  if (!api?.reveal_file) return { ok: false, message: "当前环境不支持打开文件所在位置" };
  try {
    return (await api.reveal_file(path)) ?? { ok: false, message: "桌面桥未返回结果" };
  } catch (error) {
    return { ok: false, message: error?.message || "无法打开文件所在位置" };
  }
}
