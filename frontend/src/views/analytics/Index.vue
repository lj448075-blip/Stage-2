<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { ElMessage } from "element-plus";
import { getMyAnalytics } from "@/api/analytics";
import type { AnalyticsResponse } from "@/api/analytics";
import VChart from "vue-echarts";
import { use } from "echarts/core";
import { PieChart, LineChart, BarChart } from "echarts/charts";
import {
  TitleComponent,
  TooltipComponent,
  LegendComponent,
  GridComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { EChartsOption } from "echarts";
import { useThemeColors } from "@/composables/useThemeColors";

use([
  PieChart,
  LineChart,
  BarChart,
  TitleComponent,
  TooltipComponent,
  LegendComponent,
  GridComponent,
  CanvasRenderer,
]);

const { colors, onThemeChange, refreshColors } = useThemeColors();
const dashboard = ref<AnalyticsResponse | null>(null);
const loading = ref(true);
const chartKey = ref(0);

function hexToRgba(hex: string, alpha: number): string {
  const result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
  if (!result) return `rgba(200, 169, 110, ${alpha})`;
  const r = parseInt(result[1], 16);
  const g = parseInt(result[2], 16);
  const b = parseInt(result[3], 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

const totalRisks = computed(() => {
  if (!dashboard.value?.risk_distribution) return 0;
  const { high, medium, low } = dashboard.value.risk_distribution;
  return high + medium + low;
});

const riskPieOption = computed<EChartsOption>(() => {
  const dist = dashboard.value?.risk_distribution || { high: 0, medium: 0, low: 0 };
  const total = dist.high + dist.medium + dist.low;
  return {
    tooltip: {
      trigger: "item",
      formatter: "{b}: {c} 条 ({d}%)",
      backgroundColor: colors.value.bgCard,
      borderColor: colors.value.border,
      textStyle: { color: colors.value.textPrimary },
    },
    legend: {
      bottom: 0,
      left: "center",
      textStyle: { color: colors.value.textSecondary, fontSize: 12 },
      itemWidth: 10,
      itemHeight: 10,
      icon: "circle",
    },
    graphic: total === 0 ? [
      {
        type: "text",
        left: "center",
        top: "42%",
        style: {
          text: "暂无数据",
          fill: colors.value.textMuted,
          fontSize: 13,
        },
      },
    ] : [],
    series: [
      {
        name: "风险分布",
        type: "pie",
        radius: ["52%", "75%"],
        center: ["50%", "42%"],
        avoidLabelOverlap: false,
        itemStyle: {
          borderRadius: 8,
          borderColor: colors.value.bgCard,
          borderWidth: 3,
        },
        label: { show: false },
        emphasis: {
          label: { show: true, fontSize: 14, fontWeight: "bold", color: colors.value.textPrimary },
          scale: true,
          scaleSize: 6,
        },
        data: [
          { value: dist.high, name: "高风险", itemStyle: { color: "#ef4444" } },
          { value: dist.medium, name: "中风险", itemStyle: { color: "#f59e0b" } },
          { value: dist.low, name: "低风险", itemStyle: { color: "#10b981" } },
        ],
      },
    ],
  };
});

const uploadTrendOption = computed<EChartsOption>(() => {
  const trend = dashboard.value?.upload_trend || [];
  const dates = trend.map((t) => t.date.slice(5));
  const counts = trend.map((t) => t.count);
  return {
    tooltip: {
      trigger: "axis",
      formatter: "{b}<br/>上传: {c} 份",
      backgroundColor: colors.value.bgCard,
      borderColor: colors.value.border,
      textStyle: { color: colors.value.textPrimary },
    },
    grid: {
      left: "3%",
      right: "4%",
      bottom: "3%",
      top: "8%",
      containLabel: true,
    },
    xAxis: {
      type: "category",
      boundaryGap: false,
      data: dates,
      axisLine: { lineStyle: { color: colors.value.border } },
      axisLabel: { color: colors.value.textMuted, fontSize: 11 },
      axisTick: { show: false },
    },
    yAxis: {
      type: "value",
      minInterval: 1,
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: colors.value.borderLight, type: "dashed" } },
      axisLabel: { color: colors.value.textMuted, fontSize: 11 },
    },
    series: [
      {
        name: "上传数量",
        type: "line",
        smooth: 0.4,
        symbol: "circle",
        symbolSize: 7,
        lineStyle: { color: colors.value.accent, width: 2.5 },
        itemStyle: { color: colors.value.accent, borderWidth: 2, borderColor: colors.value.bgCard },
        areaStyle: {
          color: {
            type: "linear",
            x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [
              { offset: 0, color: hexToRgba(colors.value.accent, 0.25) },
              { offset: 1, color: hexToRgba(colors.value.accent, 0.02) },
            ],
          },
        },
        data: counts,
      },
    ],
  };
});

const riskTypeBarOption = computed<EChartsOption>(() => {
  const types = dashboard.value?.top_risk_types || [];
  const names = types.map((t) => t.risk_type);
  const counts = types.map((t) => t.count);
  const hasData = names.length > 0;
  return {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      formatter: "{b}: {c} 条",
      backgroundColor: colors.value.bgCard,
      borderColor: colors.value.border,
      textStyle: { color: colors.value.textPrimary },
    },
    grid: {
      left: "3%",
      right: "4%",
      bottom: "3%",
      top: "6%",
      containLabel: true,
    },
    graphic: !hasData ? [
      {
        type: "text",
        left: "center",
        top: "45%",
        style: {
          text: "暂无数据",
          fill: colors.value.textMuted,
          fontSize: 13,
        },
      },
    ] : [],
    xAxis: {
      type: "category",
      data: names,
      axisLine: { lineStyle: { color: colors.value.border } },
      axisLabel: {
        color: colors.value.textMuted,
        fontSize: 11,
        interval: 0,
        rotate: names.length > 3 ? 25 : 0,
      },
      axisTick: { show: false },
    },
    yAxis: {
      type: "value",
      minInterval: 1,
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: colors.value.borderLight, type: "dashed" } },
      axisLabel: { color: colors.value.textMuted, fontSize: 11 },
    },
    series: [
      {
        name: "风险数量",
        type: "bar",
        barWidth: "45%",
        itemStyle: {
          borderRadius: [6, 6, 0, 0],
          color: {
            type: "linear",
            x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [
              { offset: 0, color: colors.value.primary },
              { offset: 1, color: colors.value.primaryLight },
            ],
          },
        },
        data: counts,
      },
    ],
  };
});

onThemeChange(() => {
  chartKey.value++;
});

onMounted(async () => {
  refreshColors();
  try {
    const { data } = await getMyAnalytics();
    dashboard.value = data;
  } catch {
    ElMessage.error("数据加载失败，请稍后重试");
  }
  loading.value = false;
});
</script>

<template>
  <div class="analytics-page">
    <!-- 标题区 -->
    <div class="page-header">
      <div class="header-left">
        <h1>数据看板</h1>
        <p class="header-subtitle">您的合同审核数据一览</p>
      </div>
      <div class="header-badge">
        <span class="badge-dot"></span>
        <span>实时数据</span>
      </div>
    </div>

    <!-- 统计卡片 -->
    <div class="stats-row" v-loading="loading">
      <div class="stat-card stat-card--blue">
        <div class="stat-card-bg"></div>
        <div class="stat-icon-wrap">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
            <polyline points="14 2 14 8 20 8"/>
          </svg>
        </div>
        <div class="stat-info">
          <span class="stat-value">{{ dashboard?.overview?.month_reviews || 0 }}</span>
          <span class="stat-label">本月审核数</span>
        </div>
      </div>

      <div class="stat-card stat-card--orange">
        <div class="stat-card-bg"></div>
        <div class="stat-icon-wrap">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
            <line x1="12" y1="9" x2="12" y2="13"/>
            <line x1="12" y1="17" x2="12.01" y2="17"/>
          </svg>
        </div>
        <div class="stat-info">
          <span class="stat-value">{{ totalRisks }}</span>
          <span class="stat-label">发现风险总数</span>
        </div>
      </div>

      <div class="stat-card stat-card--green">
        <div class="stat-card-bg"></div>
        <div class="stat-icon-wrap">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>
            <polyline points="22 4 12 14.01 9 11.01"/>
          </svg>
        </div>
        <div class="stat-info">
          <span class="stat-value">{{ dashboard?.quota_usage?.used || 0 }}/{{ dashboard?.quota_usage?.total || 0 }}</span>
          <span class="stat-label">本月额度 · {{ dashboard?.quota_usage?.plan_id || '—' }}</span>
        </div>
      </div>
    </div>

    <!-- 图表区 - 第一行 -->
    <div class="charts-row" v-loading="loading">
      <div class="chart-card">
        <div class="chart-header">
          <div class="chart-title-wrap">
            <span class="chart-dot" style="background: linear-gradient(135deg, #ef4444, #f59e0b)"></span>
            <span class="chart-title">风险等级分布</span>
          </div>
          <span class="chart-tag">本月</span>
        </div>
        <div class="chart-body">
          <v-chart :key="'pie-' + chartKey" :option="riskPieOption" autoresize style="height: 280px; width: 100%" />
        </div>
      </div>

      <div class="chart-card">
        <div class="chart-header">
          <div class="chart-title-wrap">
            <span class="chart-dot" style="background: linear-gradient(135deg, #1B2838, #3D5570)"></span>
            <span class="chart-title">高频风险类型</span>
          </div>
          <span class="chart-tag">Top 5</span>
        </div>
        <div class="chart-body">
          <v-chart :key="'bar-' + chartKey" :option="riskTypeBarOption" autoresize style="height: 280px; width: 100%" />
        </div>
      </div>
    </div>

    <!-- 图表区 - 第二行（趋势图） -->
    <div class="chart-card chart-card--full" v-loading="loading">
      <div class="chart-header">
        <div class="chart-title-wrap">
          <span class="chart-dot" style="background: linear-gradient(135deg, #C8A96E, #E8D5A3)"></span>
          <span class="chart-title">近30天上传趋势</span>
        </div>
        <span class="chart-tag">趋势</span>
      </div>
      <div class="chart-body">
        <v-chart :key="'line-' + chartKey" :option="uploadTrendOption" autoresize style="height: 300px; width: 100%" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.analytics-page {
  max-width: 1100px;
  margin: 0 auto;
  padding: 28px 32px 40px;
}

/* ═══ 标题区 ═══ */
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 28px;
}

.header-left h1 {
  margin: 0 0 4px;
  font-family: 'Noto Serif SC', serif;
  font-size: 28px;
  color: var(--color-text-primary);
}

.header-subtitle {
  margin: 0;
  font-size: 14px;
  color: var(--color-text-muted);
}

.header-badge {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 14px;
  background: var(--color-accent-light);
  border-radius: 20px;
  font-size: 12px;
  color: var(--color-accent);
  font-weight: 500;
}

.badge-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--color-accent);
  animation: pulse 2s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.4; }
}

/* ═══ 统计卡片 ═══ */
.stats-row {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
  margin-bottom: 24px;
}

.stat-card {
  position: relative;
  padding: 22px 24px;
  border-radius: var(--radius-lg);
  overflow: hidden;
  color: #fff;
  display: flex;
  align-items: center;
  gap: 18px;
  transition: transform 0.25s ease, box-shadow 0.25s ease;
}

.stat-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 12px 32px var(--color-shadow-lg);
}

.stat-card-bg {
  position: absolute;
  inset: 0;
  opacity: 0.95;
}

.stat-card--blue .stat-card-bg {
  background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
}

.stat-card--orange .stat-card-bg {
  background: linear-gradient(135deg, #fa709a 0%, #fee140 100%);
}

.stat-card--green .stat-card-bg {
  background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%);
}

.stat-icon-wrap {
  position: relative;
  z-index: 1;
  width: 52px;
  height: 52px;
  background: rgba(255, 255, 255, 0.22);
  border-radius: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  backdrop-filter: blur(4px);
}

.stat-info {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.stat-value {
  font-size: 30px;
  font-weight: 700;
  line-height: 1.1;
}

.stat-label {
  font-size: 13px;
  opacity: 0.92;
}

/* ═══ 图表卡片 ═══ */
.charts-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  margin-bottom: 24px;
}

.chart-card {
  background: var(--color-bg-card);
  border-radius: var(--radius-lg);
  border: 1px solid var(--color-border);
  padding: 20px 24px;
  box-shadow: 0 2px 12px var(--color-shadow);
  transition: box-shadow 0.2s;
}

.chart-card:hover {
  box-shadow: 0 4px 20px var(--color-shadow-lg);
}

.chart-card--full {
  margin-bottom: 0;
}

.chart-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.chart-title-wrap {
  display: flex;
  align-items: center;
  gap: 10px;
}

.chart-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  box-shadow: 0 0 0 3px rgba(200, 169, 110, 0.15);
}

.chart-title {
  font-family: 'Noto Serif SC', serif;
  font-size: 16px;
  font-weight: 600;
  color: var(--color-text-primary);
}

.chart-tag {
  font-size: 12px;
  color: var(--color-text-muted);
  padding: 3px 12px;
  background: var(--color-bg-page);
  border-radius: 12px;
}

.chart-body {
  width: 100%;
}

/* ═══ 响应式 ═══ */
@media (max-width: 960px) {
  .charts-row { grid-template-columns: 1fr; }
  .stats-row { grid-template-columns: 1fr; }
}

@media (max-width: 640px) {
  .analytics-page { padding: 16px; }
  .page-header { flex-direction: column; align-items: flex-start; gap: 12px; }
  .stat-value { font-size: 24px; }
}
</style>
