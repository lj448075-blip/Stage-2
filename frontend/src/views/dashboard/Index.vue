<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useAuthStore } from "@/stores/auth";
import { getMyAnalytics } from "@/api/analytics";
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

const auth = useAuthStore();
const router = useRouter();
const { colors, onThemeChange, refreshColors } = useThemeColors();

const analytics = ref<any>(null);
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

const isAdmin = computed(() => {
  return analytics.value?.quota_usage?.plan_id === "admin";
});

const remaining = computed(() => {
  if (!analytics.value?.quota_usage) return 0;
  const { used, total } = analytics.value.quota_usage;
  return Math.max(0, total - used);
});

const quotaPercent = computed(() => {
  if (!analytics.value?.quota_usage) return 0;
  if (isAdmin.value) return 0;
  const { used, total } = analytics.value.quota_usage;
  if (total === 0) return 0;
  return Math.round((used / total) * 100);
});

const quotaColor = computed(() => {
  if (isAdmin.value) return colors.value.accent;
  if (quotaPercent.value >= 90) return colors.value.danger;
  if (quotaPercent.value >= 70) return colors.value.warning;
  return colors.value.accent;
});

const quickActions = [
  {
    to: "/contracts/upload",
    label: "上传合同",
    desc: "上传文档，AI 智能审核风险",
    gradientFrom: "#1B2838",
    gradientTo: "#3D5570",
    icon: "upload",
  },
  {
    to: "/templates",
    label: "合同模板",
    desc: "10 个预置专业合同模板",
    gradientFrom: "#C8A96E",
    gradientTo: "#E8D5A3",
    icon: "template",
  },
  {
    to: "/ai-chat",
    label: "AI 法律咨询",
    desc: "实时对话，解答法律疑问",
    gradientFrom: "#6C8EBF",
    gradientTo: "#9BB8DD",
    icon: "chat",
  },
];

const riskPieOption = computed<EChartsOption>(() => {
  const dist = analytics.value?.risk_distribution || { high: 0, medium: 0, low: 0 };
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
  const trend = analytics.value?.upload_trend || [];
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
  const types = analytics.value?.top_risk_types || [];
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

onMounted(async () => {
  refreshColors();
  try {
    const res = await getMyAnalytics();
    analytics.value = res.data;
  } catch { /* 非关键路径 */ }
  loading.value = false;
});
</script>

<template>
  <div class="dashboard">
    <!-- 欢迎区 -->
    <section class="welcome-section">
      <div class="welcome-left">
        <div class="welcome-badge">
          <span class="badge-dot"></span>
          <span>欢迎回来</span>
        </div>
        <h1 class="heading-font">你好，{{ auth.user?.nickname || auth.user?.username }}</h1>
        <p class="welcome-desc">上传合同文件，让 AI 为您识别风险、匹配法规、给出整改建议</p>
      </div>
      <div class="welcome-stats">
        <div class="welcome-stat">
          <span class="stat-label">本月审核</span>
          <span class="stat-num">{{ analytics?.overview?.month_reviews || 0 }}</span>
          <span class="stat-unit">份</span>
        </div>
        <div class="stat-divider"></div>
        <div class="welcome-stat">
          <span class="stat-label">平均耗时</span>
          <span class="stat-num">{{ analytics?.avg_review_duration || 0 }}</span>
          <span class="stat-unit">秒</span>
        </div>
      </div>
    </section>

    <!-- 快捷操作卡片 -->
    <section class="actions-section">
      <div
        v-for="act in quickActions"
        :key="act.to"
        class="action-card"
        @click="router.push(act.to)"
        :style="{
          '--gradient-from': act.gradientFrom,
          '--gradient-to': act.gradientTo,
        }"
      >
        <div class="action-bg"></div>
        <div class="action-glow"></div>
        <div class="action-content">
          <div class="action-icon-wrap">
            <svg v-if="act.icon === 'upload'" width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
              <polyline points="17 8 12 3 7 8"/>
              <line x1="12" y1="3" x2="12" y2="15"/>
            </svg>
            <svg v-else-if="act.icon === 'template'" width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <rect x="3" y="3" width="18" height="18" rx="2"/>
              <line x1="3" y1="9" x2="21" y2="9"/>
              <line x1="9" y1="21" x2="9" y2="9"/>
            </svg>
            <svg v-else width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
            </svg>
          </div>
          <div class="action-text">
            <h3>{{ act.label }}</h3>
            <p>{{ act.desc }}</p>
          </div>
        </div>
        <div class="action-arrow">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
            <line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/>
          </svg>
        </div>
      </div>
    </section>

    <!-- 图表区 -->
    <section class="charts-section" v-loading="loading">
      <div class="chart-card">
        <div class="card-header">
          <div class="card-title-wrap">
            <span class="card-dot" style="background: linear-gradient(135deg, #ef4444, #f59e0b)"></span>
            <span class="card-title">风险等级分布</span>
          </div>
          <span class="card-subtitle">本月审核</span>
        </div>
        <div class="chart-body">
          <v-chart :key="'pie-' + chartKey" :option="riskPieOption" autoresize style="height: 260px; width: 100%" />
        </div>
      </div>

      <div class="chart-card chart-card--wide">
        <div class="card-header">
          <div class="card-title-wrap">
            <span class="card-dot" style="background: linear-gradient(135deg, #C8A96E, #E8D5A3)"></span>
            <span class="card-title">上传趋势</span>
          </div>
          <span class="card-subtitle">近30天</span>
        </div>
        <div class="chart-body">
          <v-chart :key="'line-' + chartKey" :option="uploadTrendOption" autoresize style="height: 260px; width: 100%" />
        </div>
      </div>
    </section>

    <!-- 底部面板 -->
    <section class="info-section">
      <!-- 额度卡片 -->
      <div class="quota-card" v-loading="loading">
        <div class="card-header">
          <div class="card-title-wrap">
            <span class="card-dot" style="background: linear-gradient(135deg, #10b981, #34d399)"></span>
            <span class="card-title">本月审核额度</span>
          </div>
          <el-button v-if="!isAdmin" text size="small" @click="router.push('/pricing')">升级套餐 →</el-button>
        </div>
        <div v-if="analytics?.quota_usage" class="quota-body">
          <div class="quota-ring">
            <svg viewBox="0 0 120 120">
              <circle cx="60" cy="60" r="50" fill="none" :stroke="colors.borderLight" stroke-width="10"/>
              <circle
                v-if="!isAdmin"
                cx="60" cy="60" r="50"
                fill="none"
                :stroke="quotaColor"
                stroke-width="10"
                stroke-linecap="round"
                :stroke-dasharray="2 * Math.PI * 50"
                :stroke-dashoffset="2 * Math.PI * 50 * (1 - quotaPercent / 100)"
                transform="rotate(-90 60 60)"
                style="transition: stroke-dashoffset 0.8s ease"
              />
              <circle
                v-else
                cx="60" cy="60" r="50"
                fill="none"
                :stroke="quotaColor"
                stroke-width="10"
                stroke-linecap="round"
                stroke-dasharray="20 10"
                transform="rotate(-90 60 60)"
              />
            </svg>
            <div class="quota-ring-text">
              <span class="ring-value">{{ isAdmin ? "∞" : remaining }}</span>
              <span class="ring-label">剩余</span>
            </div>
          </div>
          <div class="quota-stats">
            <div class="stat-item">
              <span class="stat-value" :style="{ color: colors.textPrimary }">{{ isAdmin ? "不限" : analytics.quota_usage.used }}</span>
              <span class="stat-label">已使用</span>
            </div>
            <div class="stat-divider"></div>
            <div class="stat-item">
              <span class="stat-value" :style="{ color: colors.textPrimary }">{{ isAdmin ? "无限" : analytics.quota_usage.total }}</span>
              <span class="stat-label">总量</span>
            </div>
            <div class="stat-divider"></div>
            <div class="stat-item">
              <el-tag size="small" effect="plain" round>{{ isAdmin ? "管理员" : analytics.quota_usage.plan_id }}</el-tag>
            </div>
          </div>
        </div>
      </div>

      <!-- 高频风险类型 -->
      <div class="risk-type-card" v-loading="loading">
        <div class="card-header">
          <div class="card-title-wrap">
            <span class="card-dot" style="background: linear-gradient(135deg, #1B2838, #3D5570)"></span>
            <span class="card-title">高频风险类型</span>
          </div>
          <span class="card-subtitle">Top 5</span>
        </div>
        <div class="chart-body">
          <v-chart :key="'bar-' + chartKey" :option="riskTypeBarOption" autoresize style="height: 240px; width: 100%" />
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.dashboard {
  padding: 28px 32px 32px;
  max-width: 1200px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

/* ═══ 欢迎区 ═══ */
.welcome-section {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 28px 32px;
  background: var(--color-bg-card);
  border-radius: var(--radius-xl);
  border: 1px solid var(--color-border);
  box-shadow: 0 2px 12px var(--color-shadow);
  position: relative;
  overflow: hidden;
}

.welcome-section::before {
  content: "";
  position: absolute;
  top: -50%;
  right: -10%;
  width: 300px;
  height: 300px;
  background: var(--color-accent-light);
  border-radius: 50%;
  filter: blur(60px);
  opacity: 0.5;
}

.welcome-left {
  position: relative;
  z-index: 1;
}

.welcome-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 12px;
  background: var(--color-accent-light);
  border-radius: 20px;
  font-size: 12px;
  color: var(--color-accent);
  font-weight: 500;
  margin-bottom: 12px;
}

.badge-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--color-accent);
  animation: pulse 2s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.4; }
}

.welcome-left h1 {
  margin: 0 0 6px;
  font-size: 26px;
  color: var(--color-text-primary);
}

.welcome-desc {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: 14px;
}

.welcome-stats {
  display: flex;
  align-items: center;
  gap: 28px;
  position: relative;
  z-index: 1;
}

.welcome-stat {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.welcome-stat .stat-label {
  font-size: 12px;
  color: var(--color-text-muted);
  order: 1;
}

.welcome-stat .stat-num {
  font-size: 30px;
  font-weight: 700;
  color: var(--color-text-primary);
  line-height: 1;
  order: 2;
}

.welcome-stat .stat-unit {
  font-size: 12px;
  color: var(--color-text-muted);
  order: 3;
}

.stat-divider {
  width: 1px;
  height: 48px;
  background: var(--color-border);
}

/* ═══ 快捷操作 ═══ */
.actions-section {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
}

.action-card {
  position: relative;
  padding: 22px;
  border-radius: var(--radius-lg);
  cursor: pointer;
  overflow: hidden;
  transition: transform 0.25s ease, box-shadow 0.25s ease;
  color: #fff;
  min-height: 130px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.action-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 16px 40px var(--color-shadow-lg);
}

.action-bg {
  position: absolute;
  inset: 0;
  background: linear-gradient(135deg, var(--gradient-from) 0%, var(--gradient-to) 100%);
  opacity: 0.95;
  transition: opacity 0.2s;
}

.action-glow {
  position: absolute;
  top: -30%;
  right: -20%;
  width: 120px;
  height: 120px;
  background: rgba(255, 255, 255, 0.15);
  border-radius: 50%;
  filter: blur(20px);
}

.action-card:hover .action-bg {
  opacity: 1;
}

.action-content {
  position: relative;
  z-index: 1;
}

.action-icon-wrap {
  width: 48px;
  height: 48px;
  background: rgba(255, 255, 255, 0.2);
  border-radius: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 14px;
  backdrop-filter: blur(4px);
}

.action-text h3 {
  margin: 0 0 4px;
  font-family: 'Noto Serif SC', serif;
  font-size: 17px;
  font-weight: 700;
}

.action-text p {
  margin: 0;
  font-size: 12.5px;
  opacity: 0.85;
}

.action-arrow {
  position: relative;
  z-index: 1;
  align-self: flex-end;
  opacity: 0;
  transform: translateX(-8px);
  transition: all 0.25s ease;
}

.action-card:hover .action-arrow {
  opacity: 1;
  transform: translateX(0);
}

/* ═══ 图表区 ═══ */
.charts-section {
  display: grid;
  grid-template-columns: 1fr 2fr;
  gap: 16px;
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

/* ═══ 信息区 ═══ */
.info-section {
  display: flex;
  gap: 16px;
}

.quota-card, .risk-type-card {
  background: var(--color-bg-card);
  border-radius: var(--radius-lg);
  border: 1px solid var(--color-border);
  padding: 24px;
  box-shadow: 0 2px 12px var(--color-shadow);
  transition: box-shadow 0.2s;
}

.quota-card:hover, .risk-type-card:hover {
  box-shadow: 0 4px 20px var(--color-shadow-lg);
}

.quota-card {
  flex: 1;
  min-width: 280px;
}

.risk-type-card {
  flex: 2;
}

/* ── 额度环 ── */
.quota-body {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
}

.quota-ring {
  position: relative;
  width: 130px;
  height: 130px;
}

.quota-ring svg {
  width: 100%;
  height: 100%;
  filter: drop-shadow(0 2px 8px rgba(0, 0, 0, 0.06));
}

.quota-ring-text {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.ring-value {
  font-size: 30px;
  font-weight: 700;
  color: var(--color-text-primary);
  line-height: 1;
}

.ring-label {
  font-size: 12px;
  color: var(--color-text-secondary);
  margin-top: 2px;
}

.quota-stats {
  display: flex;
  align-items: center;
  gap: 20px;
}

.stat-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
}

.stat-value {
  font-size: 18px;
  font-weight: 600;
}

.stat-label {
  font-size: 11px;
  color: var(--color-text-muted);
}

.stat-divider {
  width: 1px;
  height: 28px;
  background: var(--color-border);
}

/* ── 响应式 ── */
@media (max-width: 960px) {
  .charts-section { grid-template-columns: 1fr; }
  .info-section { flex-direction: column; }
}

@media (max-width: 768px) {
  .dashboard { padding: 16px; }
  .actions-section { grid-template-columns: 1fr; }
  .welcome-section { flex-direction: column; gap: 20px; text-align: left; }
  .welcome-stats { width: 100%; justify-content: space-around; }
}
</style>
