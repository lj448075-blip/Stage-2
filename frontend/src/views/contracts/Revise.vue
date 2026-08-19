<template>
  <div class="revise-page">
    <!-- 顶部导航栏 -->
    <div class="revise-header">
      <div class="header-left">
        <el-button text @click="router.back()">
          ← 返回
        </el-button>
        <h2 class="page-title">AI 智能修改</h2>
      </div>
      <div class="header-right">
        <el-button
          v-if="reviseResult"
          @click="handleExport('docx')"
        >
          导出 Word
        </el-button>
        <el-button
          v-if="reviseResult"
          @click="handleExport('txt')"
        >
          导出 TXT
        </el-button>
        <el-button
          v-if="reviseResult"
          @click="handleExport('pdf')"
        >
          导出 PDF
        </el-button>
        <el-button
          type="primary"
          v-if="reviseResult"
          @click="handleApply"
          :loading="applying"
        >
          应用修改（创建新版本）
        </el-button>
      </div>
    </div>

    <!-- 修改摘要 -->
    <div v-if="reviseResult" class="revision-summary-card">
      <div class="summary-icon">
        <el-icon :size="24" color="#C8A96E"><MagicStick /></el-icon>
      </div>
      <div class="summary-content">
        <h3>修改摘要</h3>
        <p>{{ reviseResult.revision_summary }}</p>
        <div class="summary-stats">
          <span class="stat-item">
            <el-tag type="danger">{{ highRiskCount }} 处高风险修改</el-tag>
          </span>
          <span class="stat-item">
            <el-tag type="warning">{{ mediumRiskCount }} 处中风险修改</el-tag>
          </span>
          <span class="stat-item">
            <el-tag type="info">{{ lowRiskCount }} 处低风险修改</el-tag>
          </span>
        </div>
      </div>
    </div>

    <!-- 加载状态 - 精美进度条 -->
    <div v-if="isLoading" class="loading-container">
      <div class="progress-card">
        <div class="progress-header">
          <div class="progress-icon">
            <div class="icon-ring"></div>
            <div class="icon-inner">
              <el-icon :size="28"><MagicStick /></el-icon>
            </div>
          </div>
          <div class="progress-title">AI 智能修改进行中</div>
          <div class="progress-subtitle">{{ currentStageText }}</div>
        </div>

        <div class="progress-bar-wrapper">
          <div class="progress-bar-bg">
            <div
              class="progress-bar-fill"
              :style="{ width: progressPercent + '%' }"
            >
              <div class="progress-bar-shine"></div>
            </div>
          </div>
          <div class="progress-percent">{{ displayPercent }}%</div>
        </div>

        <div class="progress-steps">
          <div
            v-for="(step, index) in stages"
            :key="step.key"
            class="step-item"
            :class="{
              'step-active': currentStageIndex >= index,
              'step-current': currentStageIndex === index && isLoading,
            }"
          >
            <div class="step-dot">
              <el-icon v-if="currentStageIndex > index" class="step-check"><Check /></el-icon>
              <span v-else>{{ index + 1 }}</span>
            </div>
            <div class="step-label">{{ step.label }}</div>
          </div>
          <div class="step-connector" :style="{ width: connectorWidth + '%' }"></div>
        </div>

        <div class="progress-tip">
          <el-icon class="tip-icon"><InfoFilled /></el-icon>
          <span>AI 正在仔细分析并优化合同条款，请耐心等待，修改完成后会自动展示结果</span>
        </div>
      </div>
    </div>

    <!-- 错误状态 -->
    <div v-else-if="error" class="error-container">
      <div class="error-card">
        <div class="error-icon">
          <el-icon :size="48"><CircleCloseFilled /></el-icon>
        </div>
        <div class="error-title">修改失败</div>
        <div class="error-message">{{ error }}</div>
        <el-button type="primary" class="retry-btn" @click="startRevise">
          <el-icon><RefreshRight /></el-icon>
          重新生成
        </el-button>
      </div>
    </div>

    <!-- 左右对比区域 -->
    <div v-else-if="reviseResult" class="compare-container">
      <!-- 左侧：原文 -->
      <div class="compare-panel">
        <div class="panel-header original-header">
          <span class="panel-title">原始合同</span>
          <el-tag size="small">原版本</el-tag>
        </div>
        <div class="panel-content" v-html="highlightedOriginalText"></div>
      </div>

      <!-- 中间分隔线 -->
      <div class="compare-divider">
        <div class="divider-icon">
          <el-icon :size="20"><Right /></el-icon>
        </div>
      </div>

      <!-- 右侧：修改后 -->
      <div class="compare-panel">
        <div class="panel-header revised-header">
          <span class="panel-title">AI 修改后</span>
          <el-tag type="success" size="small">优化版</el-tag>
        </div>
        <div class="panel-content" v-html="highlightedRevisedText"></div>
      </div>
    </div>

    <!-- 修改详情列表 -->
    <div v-if="reviseResult && reviseResult.changed_items.length > 0" class="changes-section">
      <h3 class="section-title">修改详情</h3>
      <div class="changes-list">
        <div
          v-for="(item, index) in reviseResult.changed_items"
          :key="index"
          class="change-item"
        >
          <div class="change-header">
            <el-tag
              :type="getRiskTagType(item.risk_level)"
              size="small"
            >
              {{ getRiskLevelText(item.risk_level) }}
            </el-tag>
            <span class="change-index">第 {{ index + 1 }} 处修改</span>
          </div>
          <div class="change-content">
            <div class="change-block">
              <div class="change-label">原文</div>
              <div class="change-text original">{{ item.original }}</div>
            </div>
            <div class="change-arrow">
              <el-icon><ArrowDown /></el-icon>
            </div>
            <div class="change-block">
              <div class="change-label">修改后</div>
              <div class="change-text revised">{{ item.revised }}</div>
            </div>
          </div>
          <div class="change-reason">
            <el-icon><InfoFilled /></el-icon>
            <span>{{ item.reason }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import {
  MagicStick,
  Right,
  ArrowDown,
  InfoFilled,
  Check,
  CircleCloseFilled,
  RefreshRight,
} from "@element-plus/icons-vue";
import { startRevise as apiStartRevise, getReviseStatus, applyRevision, type ReviseResult } from "@/api/review";
import { exportContract } from "@/api/contract";
import { useContractFormatter } from "@/composables/useContractFormatter";

const route = useRoute();
const router = useRouter();
const contractId = computed(() => route.params.id as string);
const { formatContractText, highlightTextInHtml } = useContractFormatter();

const error = ref("");
const applying = ref(false);
const reviseResult = ref<ReviseResult | null>(null);
const currentStatus = ref<string>("idle");
const currentStageText = ref("");
const progressPercent = ref(0);

let pollTimer: ReturnType<typeof setInterval> | null = null;
let progressTimer: ReturnType<typeof setInterval> | null = null;

const stages = [
  { key: "pending", label: "准备中" },
  { key: "analyzing", label: "分析风险" },
  { key: "revising", label: "智能修改" },
  { key: "comparing", label: "生成对比" },
  { key: "done", label: "修改完成" },
];

const stageProgressMap: Record<string, number> = {
  pending: 5,
  analyzing: 25,
  revising: 65,
  comparing: 85,
  done: 100,
};

const isLoading = computed(() =>
  ["pending", "analyzing", "revising", "comparing"].includes(currentStatus.value),
);

const currentStageIndex = computed(() => {
  const idx = stages.findIndex((s) => s.key === currentStatus.value);
  return idx >= 0 ? idx : 0;
});

const connectorWidth = computed(() => {
  if (currentStageIndex.value <= 0) return 0;
  return ((currentStageIndex.value) / (stages.length - 1)) * 100;
});

const displayPercent = computed(() => {
  return progressPercent.value.toFixed(2);
});

const originalText = computed(() => reviseResult.value?.original_text || "");
const revisedText = computed(() => reviseResult.value?.revised_text || "");

const highlightedOriginalText = computed(() => {
  if (!reviseResult.value) return "";
  let html = formatContractText(reviseResult.value.original_text);
  const items = reviseResult.value.changed_items || [];
  for (const item of items) {
    if (item.original) {
      html = highlightTextInHtml(html, item.original, "revise-highlight-original");
    }
  }
  return html;
});

const highlightedRevisedText = computed(() => {
  if (!reviseResult.value) return "";
  let html = formatContractText(reviseResult.value.revised_text);
  const items = reviseResult.value.changed_items || [];
  for (const item of items) {
    if (item.revised) {
      html = highlightTextInHtml(html, item.revised, "revise-highlight-revised");
    }
  }
  return html;
});

const highRiskCount = computed(() =>
  reviseResult.value?.changed_items.filter((i) => i.risk_level === "high").length || 0,
);
const mediumRiskCount = computed(() =>
  reviseResult.value?.changed_items.filter((i) => i.risk_level === "medium").length || 0,
);
const lowRiskCount = computed(() =>
  reviseResult.value?.changed_items.filter((i) => i.risk_level === "low").length || 0,
);

function getRiskTagType(level: string) {
  const map: Record<string, "danger" | "warning" | "info" | "success"> = {
    high: "danger",
    medium: "warning",
    low: "info",
  };
  return map[level] || "info";
}

function getRiskLevelText(level: string) {
  const map: Record<string, string> = {
    high: "高风险",
    medium: "中风险",
    low: "低风险",
  };
  return map[level] || level;
}

function startProgressAnimation() {
  stopProgressAnimation();
  progressTimer = setInterval(() => {
    const target = stageProgressMap[currentStatus.value] || 5;
    const current = progressPercent.value;
    if (current < target) {
      const diff = target - current;
      const step = Math.max(0.3, diff * 0.05);
      progressPercent.value = Math.min(current + step, target);
    } else if (current > target) {
      progressPercent.value = target;
    }
  }, 100);
}

function stopProgressAnimation() {
  if (progressTimer) {
    clearInterval(progressTimer);
    progressTimer = null;
  }
}

async function pollStatus() {
  try {
    const res = await getReviseStatus(contractId.value);
    const status = res.data.status;
    currentStatus.value = status;
    currentStageText.value = res.data.stage || "";

    if (status === "done") {
      stopPolling();
      stopProgressAnimation();
      progressPercent.value = 100;
      if (res.data.result) {
        reviseResult.value = res.data.result;
      }
    } else if (status === "failed") {
      stopPolling();
      stopProgressAnimation();
      error.value = res.data.error_message || "AI 修改失败，请稍后重试";
    }
  } catch (e: any) {
    console.warn("轮询修改状态失败:", e?.message);
  }
}

function startPolling() {
  stopPolling();
  pollTimer = setInterval(pollStatus, 3000);
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
}

async function loadStatusAndDecide() {
  try {
    const res = await getReviseStatus(contractId.value);
    const status = res.data.status;
    currentStatus.value = status;
    currentStageText.value = res.data.stage || "";

    if (status === "done") {
      progressPercent.value = 100;
      if (res.data.result) {
        reviseResult.value = res.data.result;
      }
    } else if (status === "failed") {
      error.value = res.data.error_message || "AI 修改失败，请稍后重试";
    } else if (["pending", "analyzing", "revising", "comparing"].includes(status)) {
      progressPercent.value = stageProgressMap[status] || 5;
      startProgressAnimation();
      startPolling();
    } else {
      startRevise();
    }
  } catch {
    startRevise();
  }
}

async function startRevise() {
  error.value = "";
  reviseResult.value = null;
  currentStatus.value = "pending";
  currentStageText.value = "准备中...";
  progressPercent.value = 0;

  startProgressAnimation();

  try {
    await apiStartRevise(contractId.value);
    currentStatus.value = "pending";
    startPolling();
  } catch (e: any) {
    stopProgressAnimation();
    if (e?.message?.includes("409") || e?.message?.includes("正在修改中")) {
      startPolling();
      return;
    }
    error.value = e?.message || "AI 修改失败，请稍后重试";
  }
}

async function handleExport(format: "docx" | "txt" | "pdf") {
  if (!reviseResult.value) return;
  try {
    ElMessage.info("请先应用修改，然后在合同详情页进行导出");
    router.push(`/contracts/${contractId.value}`);
  } catch {
    ElMessage.error("导出失败");
  }
}

async function handleApply() {
  if (!reviseResult.value) return;
  try {
    await ElMessageBox.confirm(
      "应用修改后将创建新的合同版本，原版本将保留。是否继续？",
      "确认应用",
      {
        confirmButtonText: "确认应用",
        cancelButtonText: "取消",
        type: "warning",
      },
    );
  } catch {
    return;
  }

  applying.value = true;
  try {
    await applyRevision(contractId.value, reviseResult.value.revised_text);
    ElMessage.success("修改已应用，已创建新版本");
    router.push(`/contracts/${contractId.value}`);
  } catch (e: any) {
    ElMessage.error(e?.message || "应用修改失败");
  } finally {
    applying.value = false;
  }
}

onMounted(() => {
  loadStatusAndDecide();
});

onUnmounted(() => {
  stopPolling();
  stopProgressAnimation();
});
</script>

<style scoped>
.revise-page {
  min-height: 100vh;
  padding: 20px;
  background: var(--color-bg-page);
}

.revise-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 24px;
  background: var(--color-bg-card);
  border-radius: 12px;
  margin-bottom: 20px;
  border: 1px solid var(--color-border-light);
}

.header-left {
  display: flex;
  align-items: center;
  gap: 16px;
}

.page-title {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  color: var(--color-text-primary);
}

.header-right {
  display: flex;
  gap: 12px;
}

/* 修改摘要卡片 */
.revision-summary-card {
  display: flex;
  gap: 20px;
  padding: 24px;
  background: linear-gradient(135deg, rgba(200, 169, 110, 0.08) 0%, rgba(200, 169, 110, 0.02) 100%);
  border: 1px solid rgba(200, 169, 110, 0.2);
  border-radius: 12px;
  margin-bottom: 20px;
}

.summary-icon {
  width: 48px;
  height: 48px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(200, 169, 110, 0.15);
  border-radius: 12px;
  flex-shrink: 0;
}

.summary-content {
  flex: 1;
}

.summary-content h3 {
  margin: 0 0 8px 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--color-text-primary);
}

.summary-content p {
  margin: 0 0 12px 0;
  color: var(--color-text-secondary);
  line-height: 1.6;
}

.summary-stats {
  display: flex;
  gap: 12px;
}

/* 加载状态 - 精美进度卡片 */
.loading-container {
  padding: 60px 0;
  display: flex;
  justify-content: center;
  align-items: center;
}

.progress-card {
  width: 100%;
  max-width: 560px;
  background: var(--color-bg-card);
  border: 1px solid var(--color-border-light);
  border-radius: 20px;
  padding: 48px 40px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.12);
}

.progress-header {
  text-align: center;
  margin-bottom: 36px;
}

.progress-icon {
  position: relative;
  width: 80px;
  height: 80px;
  margin: 0 auto 20px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.icon-ring {
  position: absolute;
  inset: -4px;
  border-radius: 50%;
  border: 3px solid transparent;
  border-top-color: var(--color-accent);
  border-right-color: var(--color-accent);
  animation: spin 1.2s linear infinite;
  opacity: 0.8;
}

.icon-ring::before {
  content: "";
  position: absolute;
  inset: 4px;
  border-radius: 50%;
  border: 3px solid transparent;
  border-top-color: rgba(200, 169, 110, 0.4);
  border-right-color: rgba(200, 169, 110, 0.4);
  animation: spin 0.8s linear infinite reverse;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.icon-inner {
  width: 64px;
  height: 64px;
  border-radius: 50%;
  background: linear-gradient(135deg, rgba(200, 169, 110, 0.15) 0%, rgba(200, 169, 110, 0.05) 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--color-accent);
  z-index: 1;
}

.progress-title {
  font-size: 20px;
  font-weight: 600;
  color: var(--color-text-primary);
  margin-bottom: 8px;
}

.progress-subtitle {
  font-size: 14px;
  color: var(--color-text-secondary);
}

/* 进度条 */
.progress-bar-wrapper {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 32px;
}

.progress-bar-bg {
  flex: 1;
  height: 10px;
  background: var(--color-bg-page);
  border-radius: 999px;
  overflow: hidden;
  position: relative;
}

.progress-bar-fill {
  height: 100%;
  background: linear-gradient(90deg, #C8A96E 0%, #E8D5A8 50%, #C8A96E 100%);
  border-radius: 999px;
  position: relative;
  transition: width 0.3s ease-out;
  overflow: hidden;
}

.progress-bar-shine {
  position: absolute;
  top: 0;
  left: -60%;
  width: 60%;
  height: 100%;
  background: linear-gradient(
    90deg,
    transparent 0%,
    rgba(255, 255, 255, 0.4) 50%,
    transparent 100%
  );
  animation: shine 2s ease-in-out infinite;
}

@keyframes shine {
  to {
    left: 120%;
  }
}

.progress-percent {
  font-size: 16px;
  font-weight: 600;
  color: var(--color-accent);
  min-width: 52px;
  text-align: right;
  font-variant-numeric: tabular-nums;
}

/* 步骤指示器 */
.progress-steps {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  position: relative;
  margin-bottom: 28px;
  padding: 0 8px;
}

.step-connector {
  position: absolute;
  top: 15px;
  left: 8px;
  height: 2px;
  background: linear-gradient(90deg, var(--color-accent) 0%, var(--color-accent) 100%);
  transition: width 0.4s ease;
  z-index: 0;
}

.progress-steps::before {
  content: "";
  position: absolute;
  top: 15px;
  left: 8px;
  right: 8px;
  height: 2px;
  background: var(--color-border-light);
  z-index: 0;
}

.step-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  position: relative;
  z-index: 1;
}

.step-dot {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--color-bg-page);
  border: 2px solid var(--color-border-light);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 600;
  color: var(--color-text-secondary);
  transition: all 0.3s ease;
}

.step-item.step-active .step-dot {
  background: linear-gradient(135deg, #C8A96E 0%, #B8956A 100%);
  border-color: #C8A96E;
  color: #fff;
  box-shadow: 0 4px 12px rgba(200, 169, 110, 0.4);
}

.step-item.step-current .step-dot {
  animation: pulse 1.5s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% {
    box-shadow: 0 4px 12px rgba(200, 169, 110, 0.4);
  }
  50% {
    box-shadow: 0 4px 20px rgba(200, 169, 110, 0.7);
  }
}

.step-check {
  font-size: 16px;
}

.step-label {
  font-size: 12px;
  color: var(--color-text-secondary);
  white-space: nowrap;
  transition: color 0.3s ease;
}

.step-item.step-active .step-label {
  color: var(--color-text-primary);
  font-weight: 500;
}

.step-item.step-current .step-label {
  color: var(--color-accent);
  font-weight: 600;
}

/* 提示文字 */
.progress-tip {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 14px 16px;
  background: rgba(200, 169, 110, 0.08);
  border: 1px solid rgba(200, 169, 110, 0.15);
  border-radius: 10px;
  font-size: 13px;
  color: var(--color-text-secondary);
  line-height: 1.6;
}

.tip-icon {
  color: var(--color-accent);
  flex-shrink: 0;
  margin-top: 1px;
}

/* 错误状态卡片 */
.error-container {
  padding: 60px 0;
  display: flex;
  justify-content: center;
  align-items: center;
}

.error-card {
  width: 100%;
  max-width: 420px;
  background: var(--color-bg-card);
  border: 1px solid var(--color-border-light);
  border-radius: 20px;
  padding: 48px 40px;
  text-align: center;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.12);
}

.error-icon {
  width: 80px;
  height: 80px;
  margin: 0 auto 20px;
  border-radius: 50%;
  background: rgba(239, 68, 68, 0.1);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #ef4444;
}

.error-title {
  font-size: 20px;
  font-weight: 600;
  color: var(--color-text-primary);
  margin-bottom: 10px;
}

.error-message {
  font-size: 14px;
  color: var(--color-text-secondary);
  margin-bottom: 28px;
  line-height: 1.6;
}

.retry-btn {
  display: inline-flex !important;
  align-items: center;
  gap: 6px;
  padding: 10px 24px !important;
  border-radius: 10px !important;
}

/* 对比容器 */
.compare-container {
  display: flex;
  gap: 0;
  background: var(--color-bg-card);
  border-radius: 12px;
  border: 1px solid var(--color-border-light);
  overflow: hidden;
  margin-bottom: 24px;
}

.compare-panel {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  border-bottom: 1px solid var(--color-border-light);
  font-weight: 600;
}

.original-header {
  background: var(--color-bg-page);
  color: var(--color-text-secondary);
}

.revised-header {
  background: rgba(16, 185, 129, 0.05);
  color: var(--color-text-primary);
}

.panel-title {
  font-size: 14px;
}

.panel-content {
  flex: 1;
  padding: 32px 36px;
  overflow-y: auto;
  max-height: calc(100vh - 320px);
  color: #1a1a2e;
  font-family: 'Noto Serif SC', 'Source Han Serif SC', 'SimSun', '宋体', serif;
  font-size: 15px;
  line-height: 2;
  letter-spacing: 0.3px;
  background: #fffdf8;
  background-image:
    linear-gradient(to bottom, #fffdf8, #fdfaf0);
  box-shadow: inset 0 0 40px rgba(200, 169, 110, 0.05);
}

.panel-content :deep(.contract-title) {
  font-size: 26px !important;
  font-weight: 700 !important;
  text-align: center !important;
  margin: 0 0 28px !important;
  color: #1a1a2e !important;
  letter-spacing: 6px !important;
  line-height: 1.4 !important;
  padding-bottom: 16px !important;
  border-bottom: 2px solid #C8A96E !important;
  font-family: 'Noto Serif SC', 'SimSun', serif !important;
}

.panel-content :deep(.contract-section) {
  font-size: 17px !important;
  font-weight: 700 !important;
  margin: 28px 0 14px !important;
  color: #1a1a2e !important;
  line-height: 1.6 !important;
  padding: 6px 0 6px 12px !important;
  border-left: 4px solid #C8A96E !important;
  background: linear-gradient(to right, rgba(200, 169, 110, 0.08), transparent) !important;
  font-family: 'Noto Serif SC', 'SimSun', serif !important;
}

.panel-content :deep(.contract-clause) {
  font-size: 15px !important;
  font-weight: 600 !important;
  margin: 18px 0 8px !important;
  color: #2a2a4e !important;
  line-height: 1.7 !important;
  font-family: 'Noto Serif SC', 'SimSun', serif !important;
}

.panel-content :deep(.contract-paragraph) {
  margin: 0 0 10px !important;
  text-indent: 2em !important;
  text-align: justify !important;
  text-justify: inter-ideograph !important;
  color: #2a2a3e !important;
}

.panel-content :deep(.contract-party-section) {
  margin: 16px 0 24px !important;
  padding: 16px 20px !important;
  background: rgba(200, 169, 110, 0.06) !important;
  border: 1px solid rgba(200, 169, 110, 0.15) !important;
  border-radius: 6px !important;
}

.panel-content :deep(.contract-party-section p) {
  margin: 4px 0 !important;
  text-indent: 0 !important;
  line-height: 2 !important;
  color: #2a2a3e !important;
}

.panel-content :deep(.contract-ending) {
  margin: 24px 0 8px !important;
  text-indent: 0 !important;
  font-weight: 500 !important;
  color: #1a1a2e !important;
}

.panel-content :deep(h1),
.panel-content :deep(h2),
.panel-content :deep(h3),
.panel-content :deep(h4) {
  color: #1a1a2e !important;
  font-family: 'Noto Serif SC', 'SimSun', serif !important;
  font-weight: 700 !important;
}

.panel-content :deep(h1) {
  font-size: 26px !important;
  text-align: center !important;
  margin: 0 0 28px !important;
  letter-spacing: 6px !important;
  line-height: 1.4 !important;
  padding-bottom: 16px !important;
  border-bottom: 2px solid #C8A96E !important;
}

.panel-content :deep(h2) {
  font-size: 17px !important;
  margin: 28px 0 14px !important;
  line-height: 1.6 !important;
  padding: 6px 0 6px 12px !important;
  border-left: 4px solid #C8A96E !important;
  background: linear-gradient(to right, rgba(200, 169, 110, 0.08), transparent) !important;
}

.panel-content :deep(h3) {
  font-size: 15px !important;
  margin: 18px 0 8px !important;
  line-height: 1.7 !important;
}

.panel-content :deep(p) {
  margin: 0 0 10px !important;
  text-indent: 2em !important;
  text-align: justify !important;
  text-justify: inter-ideograph !important;
  color: #2a2a3e !important;
}

.panel-content :deep(strong) {
  color: #1a1a2e !important;
  font-weight: 600 !important;
}

.panel-content :deep(ul),
.panel-content :deep(ol) {
  padding-left: 28px !important;
  margin: 0 0 10px !important;
}

.panel-content :deep(li) {
  margin: 6px 0 !important;
  line-height: 2 !important;
  color: #2a2a3e !important;
}

.panel-content :deep(hr) {
  border: none !important;
  border-top: 1px solid rgba(200, 169, 110, 0.3) !important;
  margin: 24px 0 !important;
}

.panel-content :deep(blockquote) {
  margin: 14px 0 !important;
  padding: 12px 18px !important;
  background: rgba(200, 169, 110, 0.08) !important;
  border-left: 4px solid #C8A96E !important;
  color: #3a3a5e !important;
  line-height: 2 !important;
  border-radius: 0 6px 6px 0 !important;
}

.panel-content :deep(table) {
  width: 100% !important;
  border-collapse: collapse !important;
  margin: 14px 0 !important;
  font-size: 14px !important;
}

.panel-content :deep(th),
.panel-content :deep(td) {
  border: 1px solid rgba(200, 169, 110, 0.3) !important;
  padding: 10px 14px !important;
  text-align: left !important;
}

.panel-content :deep(th) {
  background: rgba(200, 169, 110, 0.1) !important;
  font-weight: 600 !important;
  color: #1a1a2e !important;
}

.panel-content :deep(.revise-highlight-original) {
  background: rgba(239, 68, 68, 0.18) !important;
  text-decoration: line-through !important;
  text-decoration-color: rgba(239, 68, 68, 0.7) !important;
  border-radius: 3px !important;
  padding: 1px 4px !important;
  transition: background 0.2s ease !important;
}

.panel-content :deep(.revise-highlight-original:hover) {
  background: rgba(239, 68, 68, 0.3) !important;
}

.panel-content :deep(.revise-highlight-revised) {
  background: rgba(16, 185, 129, 0.25) !important;
  border-radius: 3px !important;
  padding: 1px 4px !important;
  transition: background 0.2s ease !important;
  box-shadow: 0 0 0 1px rgba(16, 185, 129, 0.4) !important;
}

.panel-content :deep(.revise-highlight-revised:hover) {
  background: rgba(16, 185, 129, 0.4) !important;
}

/* 中间分隔线 */
.compare-divider {
  width: 1px;
  background: var(--color-border-light);
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
}

.divider-icon {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: var(--color-bg-card);
  border: 1px solid var(--color-border-light);
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--color-accent);
  position: absolute;
  z-index: 1;
}

/* 修改详情区域 */
.changes-section {
  background: var(--color-bg-card);
  border-radius: 12px;
  border: 1px solid var(--color-border-light);
  padding: 24px;
}

.section-title {
  margin: 0 0 20px 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--color-text-primary);
}

.changes-list {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.change-item {
  padding: 20px;
  background: var(--color-bg-page);
  border-radius: 8px;
  border: 1px solid var(--color-border-light);
}

.change-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.change-index {
  font-size: 14px;
  font-weight: 500;
  color: var(--color-text-primary);
}

.change-content {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 12px;
}

.change-block {
  padding: 12px 16px;
  border-radius: 6px;
}

.change-label {
  font-size: 12px;
  color: var(--color-text-secondary);
  margin-bottom: 6px;
  font-weight: 500;
}

.change-text {
  font-size: 13px;
  line-height: 1.6;
}

.change-text.original {
  color: var(--color-text-secondary);
  text-decoration: line-through;
  text-decoration-color: rgba(239, 68, 68, 0.5);
}

.change-text.revised {
  color: var(--color-text-primary);
  background: rgba(16, 185, 129, 0.08);
  padding: 8px 12px;
  border-radius: 4px;
}

.change-arrow {
  display: flex;
  justify-content: center;
  color: var(--color-accent);
}

.change-reason {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 12px;
  background: rgba(200, 169, 110, 0.08);
  border-radius: 6px;
  font-size: 13px;
  color: var(--color-text-secondary);
  line-height: 1.6;
}

.change-reason .el-icon {
  margin-top: 2px;
  color: var(--color-accent);
  flex-shrink: 0;
}

/* 响应式 */
@media (max-width: 1024px) {
  .compare-container {
    flex-direction: column;
  }

  .compare-divider {
    width: 100%;
    height: 1px;
    padding: 20px 0;
  }

  .divider-icon {
    transform: rotate(90deg);
  }

  .panel-content {
    max-height: 400px;
  }
}
</style>
