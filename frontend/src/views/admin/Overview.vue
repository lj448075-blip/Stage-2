<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { ElMessage } from "element-plus";
import * as adminApi from "@/api/admin";
import { useRouter } from "vue-router";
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
import { ArrowRight } from "@element-plus/icons-vue";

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

const router = useRouter();
const { colors, onThemeChange, refreshColors } = useThemeColors();
const loading = ref(true);
const data = ref<any>(null);
const chartKey = ref(0);

function hexToRgba(hex: string, alpha: number): string {
  const result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
  if (!result) return `rgba(200, 169, 110, ${alpha})`;
  const r = parseInt(result[1], 16);
  const g = parseInt(result[2], 16);
  const b = parseInt(result[3], 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

const statCards = computed(() => [
  {
    label: "用户总数",
    value: data.value?.overview?.total_users || 0,
    suffix: "",
    icon: "users",
    gradientFrom: "#667eea",
    gradientTo: "#764ba2",
  },
  {
    label: "今日新增",
    value: data.value?.overview?.today_new_users || 0,
    suffix: "人",
    icon: "user-plus",
    gradientFrom: "#f093fb",
    gradientTo: "#f5576c",
  },
  {
    label: "本月审核",
    value: data.value?.overview?.month_reviews || 0,
    suffix: "份",
    icon: "document",
    gradientFrom: "#4facfe",
    gradientTo: "#00f2fe",
  },
  {
    label: "本月收入",
    value: `¥${data.value?.overview?.month_revenue || 0}`,
    suffix: "",
    icon: "money",
    gradientFrom: "#43e97b",
    gradientTo: "#38f9d7",
  },
]);

const riskPieOption = computed<EChartsOption>(() => {
  const dist = data.value?.risk_distribution || { high: 0, medium: 0, low: 0 };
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
        top: "40%",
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
        radius: ["50%", "72%"],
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
  const trend = data.value?.upload_trend || [];
  const dates = trend.map((t: any) => t.date.slice(5));
  const counts = trend.map((t: any) => t.count);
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
      top: "12%",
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
  const types = data.value?.top_risk_types || [];
  const names = types.map((t: any) => t.risk_type);
  const counts = types.map((t: any) => t.count);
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
      top: "8%",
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

function handleError(err: unknown, fallback: string) {
  const msg = (err as any)?.response?.data?.message || fallback;
  ElMessage.error(msg);
}

onMounted(async () => {
  refreshColors();
  try {
    const res = await adminApi.getOverview();
    data.value = res.data;
  } catch (err) { handleError(err, "加载概览失败"); }
  finally { loading.value = false; }
});
</script>

<template>
  <div class="page">
    <div class="page-header">
      <div>
        <h2>数据概览</h2>
        <p class="page-subtitle">平台运营数据一览</p>
      </div>
    </div>

    <!-- 统计卡片 -->
    <div class="stat-grid" v-loading="loading">
      <div
        v-for="(card, index) in statCards"
        :key="index"
        class="stat-card"
        :style="{
          '--gradient-from': card.gradientFrom,
          '--gradient-to': card.gradientTo,
        }"
      >
        <div class="stat-card-bg"></div>
        <div class="stat-card-glow"></div>
        <div class="stat-card-content">
          <div class="stat-icon">
            <svg v-if="card.icon === 'users'" width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/>
              <circle cx="9" cy="7" r="4"/>
              <path d="M23 21v-2a4 4 0 0 0-3-3.87"/>
              <path d="M16 3.13a4 4 0 0 1 0 7.75"/>
            </svg>
            <svg v-else-if="card.icon === 'user-plus'" width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/>
              <circle cx="8.5" cy="7" r="4"/>
              <line x1="20" y1="8" x2="20" y2="14"/>
              <line x1="23" y1="11" x2="17" y2="11"/>
            </svg>
            <svg v-else-if="card.icon === 'document'" width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
              <polyline points="14 2 14 8 20 8"/>
              <line x1="16" y1="13" x2="8" y2="13"/>
              <line x1="16" y1="17" x2="8" y2="17"/>
            </svg>
            <svg v-else width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <line x1="12" y1="1" x2="12" y2="23"/>
              <path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>
            </svg>
          </div>
          <div class="stat-text">
            <span class="stat-value">{{ card.value }}{{ card.suffix }}</span>
            <span class="stat-label">{{ card.label }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 图表区 -->
    <div class="charts-section" v-loading="loading">
      <div class="chart-card chart-card--line">
        <div class="card-header">
          <div class="card-title-wrap">
            <span class="card-dot" style="background: linear-gradient(135deg, #C8A96E, #E8D5A3)"></span>
            <span class="card-title">合同上传趋势</span>
          </div>
          <span class="card-subtitle">近30天</span>
        </div>
        <div class="chart-body">
          <v-chart :key="'line-' + chartKey" :option="uploadTrendOption" autoresize style="height: 280px; width: 100%" />
        </div>
      </div>

      <div class="chart-card">
        <div class="card-header">
          <div class="card-title-wrap">
            <span class="card-dot" style="background: linear-gradient(135deg, #ef4444, #f59e0b)"></span>
            <span class="card-title">风险等级分布</span>
          </div>
          <span class="card-subtitle">本月</span>
        </div>
        <div class="chart-body">
          <v-chart :key="'pie-' + chartKey" :option="riskPieOption" autoresize style="height: 280px; width: 100%" />
        </div>
      </div>
    </div>

    <div class="charts-section" v-loading="loading">
      <div class="chart-card chart-card--wide">
        <div class="card-header">
          <div class="card-title-wrap">
            <span class="card-dot" style="background: linear-gradient(135deg, #1B2838, #3D5570)"></span>
            <span class="card-title">高频风险类型</span>
          </div>
          <span class="card-subtitle">Top 5</span>
        </div>
        <div class="chart-body">
          <v-chart :key="'bar-' + chartKey" :option="riskTypeBarOption" autoresize style="height: 260px; width: 100%" />
        </div>
      </div>
    </div>

    <!-- 快捷入口 -->
    <div class="quick-links">
      <div class="quick-link-card" @click="router.push('/admin/users')">
        <div class="ql-icon" style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%)">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/>
            <circle cx="9" cy="7" r="4"/>
          </svg>
        </div>
        <div class="ql-text">
          <span class="ql-title">用户管理</span>
          <span class="ql-desc">查看和管理平台用户</span>
        </div>
        <el-icon class="ql-arrow"><ArrowRight /></el-icon>
      </div>

      <div class="quick-link-card" @click="router.push('/admin/contracts')">
        <div class="ql-icon" style="background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%)">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
            <polyline points="14 2 14 8 20 8"/>
          </svg>
        </div>
        <div class="ql-text">
          <span class="ql-title">合同管理</span>
          <span class="ql-desc">查看所有合同记录</span>
        </div>
        <el-icon class="ql-arrow"><ArrowRight /></el-icon>
      </div>

      <div class="quick-link-card" @click="router.push('/admin/orders')">
        <div class="ql-icon" style="background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%)">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="1" y="4" width="22" height="16" rx="2" ry="2"/>
            <line x1="1" y1="10" x2="23" y2="10"/>
          </svg>
        </div>
        <div class="ql-text">
          <span class="ql-title">订单管理</span>
          <span class="ql-desc">查看支付订单信息</span>
        </div>
        <el-icon class="ql-arrow"><ArrowRight /></el-icon>
      </div>

      <div class="quick-link-card" @click="router.push('/admin/templates')">
        <div class="ql-icon" style="background: linear-gradient(135deg, #fa709a 0%, #fee140 100%)">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="3" y="3" width="18" height="18" rx="2"/>
            <line x1="3" y1="9" x2="21" y2="9"/>
            <line x1="9" y1="21" x2="9" y2="9"/>
          </svg>
        </div>
        <div class="ql-text">
          <span class="ql-title">模板管理</span>
          <span class="ql-desc">管理合同模板库</span>
        </div>
        <el-icon class="ql-arrow"><ArrowRight /></el-icon>
      </div>
    </div>
  </div>
</template>

<style scoped>
.page {
  max-width: 1200px;
  margin: 0 auto;
  padding: 28px 32px 32px;
}

.page-header {
  margin-bottom: 24px;
}

.page-header h2 {
  margin: 0 0 4px;
  font-family: 'Noto Serif SC', serif;
  font-size: 26px;
  color: var(--color-text-primary);
}

.page-subtitle {
  margin: 0;
  font-size: 14px;
  color: var(--color-text-muted);
}

/* ═══ 统计卡片 ═══ */
.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 24px;
}

.stat-card {
  position: relative;
  border-radius: var(--radius-lg);
  padding: 22px;
  overflow: hidden;
  color: #fff;
  cursor: default;
  transition: transform 0.25s ease, box-shadow 0.25s ease;
}

.stat-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 12px 32px var(--color-shadow-lg);
}

.stat-card-bg {
  position: absolute;
  inset: 0;
  background: linear-gradient(135deg, var(--gradient-from) 0%, var(--gradient-to) 100%);
  opacity: 0.95;
}

.stat-card-glow {
  position: absolute;
  top: -40%;
  right: -15%;
  width: 100px;
  height: 100px;
  background: rgba(255, 255, 255, 0.15);
  border-radius: 50%;
  filter: blur(20px);
}

.stat-card-content {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 16px;
}

.stat-icon {
  width: 52px;
  height: 52px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.2);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  backdrop-filter: blur(4px);
}

.stat-text {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.stat-value {
  font-size: 26px;
  font-weight: 700;
  line-height: 1.1;
}

.stat-label {
  font-size: 13px;
  opacity: 0.9;
}

/* ═══ 图表区 ═══ */
.charts-section {
  display: grid;
  grid-template-columns: 2fr 1fr;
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

.chart-card--wide {
  grid-column: 1 / -1;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.card-title-wrap {
  display: flex;
  align-items: center;
  gap: 10px;
}

.card-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  box-shadow: 0 0 0 3px rgba(200, 169, 110, 0.15);
}

.card-title {
  font-family: 'Noto Serif SC', serif;
  font-size: 15px;
  font-weight: 600;
  color: var(--color-text-primary);
}

.card-subtitle {
  font-size: 12px;
  color: var(--color-text-muted);
  padding: 3px 10px;
  background: var(--color-bg-page);
  border-radius: 12px;
}

.chart-body {
  width: 100%;
}

/* ═══ 快捷入口 ═══ */
.quick-links {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
}

.quick-link-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 18px;
  background: var(--color-bg-card);
  border-radius: var(--radius-lg);
  border: 1px solid var(--color-border);
  cursor: pointer;
  transition: all 0.25s ease;
  box-shadow: 0 2px 8px var(--color-shadow);
}

.quick-link-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 8px 24px var(--color-shadow-lg);
  border-color: var(--color-accent);
}

.ql-icon {
  width: 42px;
  height: 42px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  flex-shrink: 0;
}

.ql-text {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.ql-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-text-primary);
}

.ql-desc {
  font-size: 12px;
  color: var(--color-text-muted);
}

.ql-arrow {
  color: var(--color-text-muted);
  font-size: 16px;
  transition: all 0.2s ease;
  flex-shrink: 0;
}

.quick-link-card:hover .ql-arrow {
  color: var(--color-accent);
  transform: translateX(3px);
}

/* ═══ 响应式 ═══ */
@media (max-width: 1024px) {
  .stat-grid { grid-template-columns: repeat(2, 1fr); }
  .charts-section { grid-template-columns: 1fr; }
  .quick-links { grid-template-columns: repeat(2, 1fr); }
}

@media (max-width: 640px) {
  .page { padding: 16px; }
  .stat-grid { grid-template-columns: 1fr; }
  .quick-links { grid-template-columns: 1fr; }
}
</style>
