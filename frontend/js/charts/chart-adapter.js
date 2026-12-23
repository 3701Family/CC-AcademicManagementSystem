const ECHARTS_URL = new URL("../../assets/vendor/echarts/echarts.min.js", import.meta.url).href;
let loadingPromise = null;

export function ensureEcharts() {
  if (globalThis.echarts?.init) return Promise.resolve(globalThis.echarts);
  if (loadingPromise) return loadingPromise;
  loadingPromise = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = ECHARTS_URL;
    script.async = true;
    script.dataset.localVendor = "echarts";
    script.onload = () => {
      if (globalThis.echarts?.init) resolve(globalThis.echarts);
      else reject(new Error("本地 ECharts 资源加载后不可用"));
    };
    script.onerror = () => reject(new Error("无法加载本地 ECharts 资源"));
    document.head.appendChild(script);
  }).catch((error) => {
    loadingPromise = null;
    throw error;
  });
  return loadingPromise;
}

export function chartPalette() {
  const styles = getComputedStyle(document.documentElement);
  const variable = (name, fallback) => styles.getPropertyValue(name).trim() || fallback;
  return [
    variable("--primary", "#3559d9"),
    variable("--accent", "#118679"),
    variable("--warning", "#c1781a"),
    variable("--purple", "#6d4cc9"),
    variable("--danger", "#c64b55"),
    variable("--info", "#2364bf"),
    "#7f9f3a",
    "#b56b9e",
  ];
}

export function chartTextColor() {
  const dark = document.documentElement.dataset.theme === "dark";
  return {
    main: dark ? "#dbe4f7" : "#2a3650",
    muted: dark ? "#8798b7" : "#75839b",
    grid: dark ? "rgba(155, 174, 211, 0.13)" : "rgba(92, 111, 147, 0.13)",
    tooltipBg: dark ? "#1d2a43" : "#ffffff",
    tooltipBorder: dark ? "#354966" : "#dbe2ee",
  };
}

export function downloadChartPng(echartsInstance, filename = "chart.png") {
  if (!echartsInstance) return false;
  const dark = document.documentElement.dataset.theme === "dark";
  const url = echartsInstance.getDataURL({
    type: "png",
    pixelRatio: 2,
    backgroundColor: dark ? "#141d31" : "#ffffff",
  });
  const link = document.createElement("a");
  link.href = url;
  link.download = filename.endsWith(".png") ? filename : `${filename}.png`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  return true;
}

export function disposeChart(instance) {
  try {
    instance?.dispose?.();
  } catch {
    // Ignore already disposed instances during navigation/theme refresh.
  }
}
