import { chartPalette, chartTextColor } from "./chart-adapter.js";

function withAlpha(hex, alpha) {
  if (!/^#[0-9a-f]{6}$/i.test(hex)) return hex;
  return `${hex}${Math.round(alpha * 255)
    .toString(16)
    .padStart(2, "0")}`;
}

function baseTooltip() {
  const text = chartTextColor();
  return {
    backgroundColor: text.tooltipBg,
    borderColor: text.tooltipBorder,
    borderWidth: 1,
    textStyle: { color: text.main, fontSize: 12 },
    extraCssText: "box-shadow:0 8px 24px rgba(15,28,60,.14);border-radius:9px;",
  };
}

export function buildBarOption({
  categories = [],
  values = [],
  name = "数量",
  horizontal = false,
  color = null,
  axisFormatter = null,
  showValue = false,
  max = null,
} = {}) {
  const palette = chartPalette();
  const text = chartTextColor();
  const mainColor = color || palette[0];
  const categoryAxis = {
    type: "category",
    data: categories,
    axisTick: { show: false },
    axisLine: { lineStyle: { color: text.grid } },
    axisLabel: {
      color: text.muted,
      fontSize: 11,
      interval: 0,
      hideOverlap: true,
      width: 88,
      overflow: "truncate",
    },
  };
  const valueAxis = {
    type: "value",
    min: 0,
    max,
    splitNumber: 5,
    axisLabel: { color: text.muted, fontSize: 11, formatter: axisFormatter || undefined },
    splitLine: { lineStyle: { color: text.grid, type: "dashed" } },
    axisLine: { show: false },
    axisTick: { show: false },
  };
  return {
    animationDuration: 520,
    color: [mainColor],
    grid: { left: horizontal ? 24 : 46, right: horizontal ? 52 : 22, top: 26, bottom: 34, containLabel: true },
    tooltip: {
      ...baseTooltip(),
      trigger: "axis",
      axisPointer: { type: "shadow", shadowStyle: { color: withAlpha(mainColor, 0.06) } },
      valueFormatter: axisFormatter || undefined,
    },
    xAxis: horizontal ? valueAxis : categoryAxis,
    yAxis: horizontal ? categoryAxis : valueAxis,
    series: [
      {
        name,
        type: "bar",
        data: values,
        barMaxWidth: horizontal ? 22 : 40,
        itemStyle: {
          color: (params) => {
            const current = chartPalette();
            return params.dataIndex % 2 === 0 ? current[0] : withAlpha(current[0], 0.74);
          },
          borderRadius: horizontal ? [0, 6, 6, 0] : [6, 6, 0, 0],
        },
        emphasis: { itemStyle: { color: chartPalette()[1] } },
        label: showValue
          ? {
              show: true,
              position: horizontal ? "right" : "top",
              color: text.muted,
              fontSize: 11,
              formatter: axisFormatter ? ({ value }) => axisFormatter(value) : "{c}",
            }
          : { show: false },
      },
    ],
  };
}

export function buildPieOption({ items = [], donut = false, name = "占比" } = {}) {
  const palette = chartPalette();
  const text = chartTextColor();
  return {
    animationDuration: 520,
    color: palette,
    tooltip: {
      ...baseTooltip(),
      trigger: "item",
      formatter: "{b}<br/>{c} · {d}%",
    },
    legend: {
      type: "scroll",
      bottom: 0,
      icon: "circle",
      itemWidth: 8,
      itemHeight: 8,
      itemGap: 12,
      textStyle: { color: text.muted, fontSize: 11 },
    },
    series: [
      {
        name,
        type: "pie",
        radius: donut ? ["44%", "67%"] : ["0%", "66%"],
        center: ["50%", "44%"],
        avoidLabelOverlap: true,
        minAngle: 2,
        itemStyle: { borderColor: text.tooltipBg, borderWidth: 2, borderRadius: 5 },
        label: { color: text.main, fontSize: 11, formatter: "{b}\n{c} · {d}%" },
        labelLine: { length: 9, length2: 8, lineStyle: { color: text.grid } },
        data: items.map((item) => ({ name: item.name, value: item.value })),
        emphasis: { scale: true, scaleSize: 5 },
      },
    ],
  };
}

export function buildLineOption({ categories = [], series = [], axisFormatter = null } = {}) {
  const palette = chartPalette();
  const text = chartTextColor();
  return {
    animationDuration: 520,
    color: palette,
    tooltip: { ...baseTooltip(), trigger: "axis", valueFormatter: axisFormatter || undefined },
    legend: { top: 0, right: 6, icon: "circle", itemWidth: 8, itemHeight: 8, textStyle: { color: text.muted, fontSize: 11 } },
    grid: { left: 18, right: 20, top: 38, bottom: 30, containLabel: true },
    xAxis: {
      type: "category",
      boundaryGap: false,
      data: categories,
      axisLine: { lineStyle: { color: text.grid } },
      axisTick: { show: false },
      axisLabel: { color: text.muted, fontSize: 11 },
    },
    yAxis: {
      type: "value",
      axisLabel: { color: text.muted, fontSize: 11, formatter: axisFormatter || undefined },
      splitLine: { lineStyle: { color: text.grid, type: "dashed" } },
    },
    series: series.map((item, index) => ({
      type: "line",
      name: item.name,
      data: item.values,
      smooth: 0.35,
      symbol: "circle",
      symbolSize: 6,
      lineStyle: { width: 2.2, color: item.color || palette[index % palette.length] },
      itemStyle: { color: item.color || palette[index % palette.length] },
      areaStyle: { color: withAlpha(item.color || palette[index % palette.length], 0.1) },
    })),
  };
}

export function buildHeatmapOption({ xLabels = [], yLabels = [], values = [], max = null } = {}) {
  const palette = chartPalette();
  const text = chartTextColor();
  const numeric = values.flat();
  const computedMax = max ?? Math.max(1, ...numeric);
  return {
    animationDuration: 420,
    tooltip: { ...baseTooltip(), position: "top" },
    grid: { left: 28, right: 16, top: 16, bottom: 56, containLabel: true },
    xAxis: {
      type: "category",
      data: xLabels,
      splitArea: { show: true },
      axisLabel: { color: text.muted, fontSize: 11 },
      axisLine: { lineStyle: { color: text.grid } },
    },
    yAxis: {
      type: "category",
      data: yLabels,
      splitArea: { show: true },
      axisLabel: { color: text.muted, fontSize: 11 },
      axisLine: { lineStyle: { color: text.grid } },
    },
    visualMap: {
      min: 0,
      max: computedMax,
      calculable: false,
      orient: "horizontal",
      left: "center",
      bottom: 0,
      itemWidth: 10,
      itemHeight: 110,
      textStyle: { color: text.muted, fontSize: 11 },
      inRange: { color: [withAlpha(palette[0], 0.08), withAlpha(palette[0], 0.72), palette[1]] },
    },
    series: [
      {
        type: "heatmap",
        data: values,
        label: { show: true, color: text.main, fontSize: 10 },
        itemStyle: { borderColor: text.tooltipBg, borderWidth: 2, borderRadius: 5 },
        emphasis: { itemStyle: { shadowBlur: 8, shadowColor: "rgba(0,0,0,.25)" } },
      },
    ],
  };
}
