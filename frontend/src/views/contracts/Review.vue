<template>
  <div class="review-page">
    <!-- 返回 + 标题 -->
    <div class="review-page__header">
      <el-button text @click="router.push(`/contracts/${contractId}`)">
        ← 返回合同详情
      </el-button>
    </div>

    <!-- 审核进行中 -->
    <template v-if="isInProgress">
      <div class="loading-container">
        <div class="progress-card">
          <div class="progress-header">
            <div class="progress-icon">
              <div class="icon-ring"></div>
              <div class="icon-inner">
                <el-icon :size="28"><Search /></el-icon>
              </div>
            </div>
            <div class="progress-title">AI 智能审核进行中</div>
            <div class="progress-subtitle">{{ currentStage }}</div>
          </div>

          <div class="progress-bar-wrapper">
            <div class="progress-bar-bg">
              <div
                class="progress-bar-fill"
                :style="{ width: displayPercent + '%' }"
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
                'step-current': currentStageIndex === index && isInProgress,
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
            <span>AI 正在逐段审查合同条款，识别风险并匹配法律依据，请耐心等待</span>
          </div>
        </div>
      </div>
    </template>

    <!-- 审核失败 -->
    <template v-else-if="isFailed">
      <div class="error-container">
        <div class="error-card">
          <div class="error-icon">
            <el-icon :size="48"><CircleCloseFilled /></el-icon>
          </div>
          <div class="error-title">审核失败</div>
          <div class="error-message">{{ errorMessage }}</div>
          <div class="error-buttons">
            <el-button class="retry-btn" @click="handleRetry">
              <el-icon><RefreshRight /></el-icon>
              重新审核
            </el-button>
            <el-button @click="router.push(`/contracts/${contractId}`)">
              返回合同详情
            </el-button>
          </div>
        </div>
      </div>
    </template>

    <!-- 审核完成 — 风险结果展示 -->
    <template v-else-if="review">
      <!-- 风险总览卡片 -->
      <el-card class="summary-card">
        <div class="summary-card__header">
          <h3>审核结果</h3>
          <span class="hint">
            耗时 {{ review.duration_seconds }} 秒 · {{ formatDate(review.created_at) }}
          </span>
        </div>

        <div class="summary-card__counts">
          <div class="count-item count-item--total">
            <span class="count-num">{{ review.risk_items.length }}</span>
            <span class="count-label">风险总数</span>
          </div>
          <div class="count-item count-item--high">
            <span class="count-num">{{ riskCounts.high }}</span>
            <span class="count-label">高风险</span>
          </div>
          <div class="count-item count-item--medium">
            <span class="count-num">{{ riskCounts.medium }}</span>
            <span class="count-label">中风险</span>
          </div>
          <div class="count-item count-item--low">
            <span class="count-num">{{ riskCounts.low }}</span>
            <span class="count-label">低风险</span>
          </div>
        </div>

        <!-- 总体评价 -->
        <div v-if="review.overall_assessment" class="summary-card__assessment">
          <h4>总体评价</h4>
          <p>{{ review.overall_assessment }}</p>
        </div>

        <!-- 操作按钮 -->
        <div v-if="review.status === 'done'" class="action-buttons">
          <el-button type="primary" size="large" :loading="downloading" @click="handleDownload">
            下载 PDF 审核报告
          </el-button>
          <el-button size="large" type="success" @click="handleRevise">
            <el-icon style="margin-right:6px"><MagicStick /></el-icon>
            AI 智能修改合同
          </el-button>
        </div>
      </el-card>

      <!-- 风险列表 -->
      <div class="risk-list">
        <h3>风险详情（{{ review.risk_items.length }} 条）</h3>

        <el-card
          v-for="item in review.risk_items"
          :key="item.id"
          class="risk-item"
          :class="`risk-item--${item.risk_level}`"
        >
          <!-- 标题行 -->
          <div class="risk-item__header">
            <div class="risk-item__title">
              <el-tag
                :type="getRiskColor(item.risk_level)"
                size="small"
                effect="dark"
              >
                {{ getRiskLabel(item.risk_level) }}
              </el-tag>
              <el-tag type="info" size="small" effect="plain" style="margin-left: 8px">
                {{ item.risk_type }}
              </el-tag>
            </div>
            <el-dropdown trigger="click" @command="(status: unknown) => handleMark(item.id, status as string)">
              <el-button size="small">
                {{ getUserStatusLabel(item.user_status) }} <el-icon><ArrowDown /></el-icon>
              </el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item
                    v-for="s in USER_STATUS_OPTIONS"
                    :key="s.value"
                    :command="s.value"
                    :class="{ 'is-active': item.user_status === s.value }"
                  >
                    {{ s.label }}
                  </el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>

          <!-- 风险描述 -->
          <div class="risk-item__desc">
            <strong>风险描述：</strong>{{ item.description }}
          </div>

          <!-- 原文 -->
          <div class="risk-item__block">
            <div class="risk-item__label">📄 原文引用</div>
            <blockquote>{{ item.original_text }}</blockquote>
          </div>

          <!-- 法律依据 -->
          <div v-if="item.legal_basis" class="risk-item__block">
            <div class="risk-item__label">⚖️ 法律依据</div>
            <p>{{ item.legal_basis }}</p>
          </div>

          <!-- 修改建议 -->
          <div v-if="item.suggestion" class="risk-item__block">
            <div class="risk-item__label">✏️ 修改建议</div>
            <p>{{ item.suggestion }}</p>
          </div>

          <!-- 建议条款 -->
          <div v-if="item.suggested_clause" class="risk-item__block">
            <div class="risk-item__label">📝 建议条款示例</div>
            <blockquote class="suggested">{{ item.suggested_clause }}</blockquote>
          </div>

          <!-- 用户备注 -->
          <div class="risk-item__note">
            <el-input
              v-model="notes[item.id]"
              placeholder="添加个人备注（200字以内）"
              maxlength="200"
              show-word-limit
              size="small"
              @blur="handleNoteSave(item.id)"
            />
          </div>
        </el-card>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, onUnmounted, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { Loading, ArrowDown, MagicStick, Search, Check, CircleCloseFilled, RefreshRight, InfoFilled } from "@element-plus/icons-vue";
import { useReviewStore } from "@/stores/review";
import { useContractStore } from "@/stores/contract";
import { downloadReport } from "@/api/review";
import {
  RISK_LEVEL_LABELS,
  RISK_LEVEL_COLORS,
  USER_STATUS_LABELS,
  REVIEW_STAGE_LABELS,
} from "@/types/review";
import type { RiskLevel, UserStatus, RiskItemResponse } from "@/types/review";

const route = useRoute();
const router = useRouter();
const store = useReviewStore();
const contractStore = useContractStore();

/** 安全提取 contract id */
const contractId = computed(() => {
  const id = route.params.id;
  return Array.isArray(id) ? id[0] : id;
});

const review = computed(() => store.currentReview);

const riskCounts = computed(() => {
  if (!review.value) return { high: 0, medium: 0, low: 0 };
  const counts = { high: 0, medium: 0, low: 0 };
  for (const item of review.value.risk_items) {
    if (item.risk_level in counts) {
      counts[item.risk_level as keyof typeof counts]++;
    }
  }
  return counts;
});

// ── 轮询状态 ──
const status = ref<string>("pending");
const currentStage = ref("等待审核");
const errorMessage = ref<string | null>(null);
const progressPercent = ref(0);
let pollTimer: ReturnType<typeof setInterval> | null = null;
let progressAnimTimer: ReturnType<typeof setInterval> | null = null;

const stages = [
  { key: "pending", label: "等待审核" },
  { key: "segmenting", label: "分析结构" },
  { key: "identifying", label: "识别风险" },
  { key: "matching_law", label: "匹配法律" },
  { key: "generating", label: "生成建议" },
  { key: "done", label: "审核完成" },
];

const stageProgressMap: Record<string, number> = {
  pending: 5,
  segmenting: 20,
  identifying: 40,
  matching_law: 65,
  generating: 85,
  done: 100,
};

const displayPercent = computed(() => {
  return progressPercent.value.toFixed(2);
});

const currentStageIndex = computed(() => {
  const idx = stages.findIndex((s) => s.key === status.value);
  return idx >= 0 ? idx : 0;
});

const connectorWidth = computed(() => {
  if (currentStageIndex.value <= 0) return 0;
  return ((currentStageIndex.value) / (stages.length - 1)) * 100;
});

function startProgressAnimation() {
  stopProgressAnimation();
  progressAnimTimer = setInterval(() => {
    const target = stageProgressMap[status.value] || 5;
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
  if (progressAnimTimer) {
    clearInterval(progressAnimTimer);
    progressAnimTimer = null;
  }
}

const isInProgress = computed(
  () => !["done", "failed"].includes(status.value) && !review.value,
);
const isFailed = computed(() => status.value === "failed" && !review.value);

const USER_STATUS_OPTIONS: Array<{ value: UserStatus; label: string }> = [
  { value: "unmarked", label: "未标记" },
  { value: "need_modify", label: "需修改" },
  { value: "negotiated", label: "已协商" },
  { value: "accepted", label: "接受此风险" },
  { value: "ignored", label: "已忽略" },
];

// ── 生命周期 ──
onMounted(async () => {
  store.reset();
  try {
    // 先尝试加载已有的审核详情（可能已经有结果了）
    // 同时加载合同详情
    await contractStore.fetchContract(contractId.value);
    const contract = contractStore.currentContract;

    // 从合同状态判断
    if (contract) {
      if (contract.status === "reviewing") {
        status.value = "segmenting";
        startPolling();
      } else if (contract.status === "review_done") {
        // 获取最新审核结果
        await store.fetchReviews(contractId.value);
        if (store.reviewList.length > 0) {
          await store.fetchReview(store.reviewList[0].id);
        }
      }
    }
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : "加载失败";
    ElMessage.error(msg);
  }
});

onUnmounted(() => {
  stopPolling();
  stopProgressAnimation();
});

// ── 轮询 ──
function startPolling() {
  stopPolling();
  startProgressAnimation();
  pollTimer = setInterval(async () => {
    try {
      const s = await store.pollStatus(contractId.value);
      status.value = s.status;
      currentStage.value = s.stage || s.status;

      if (s.status === "done" && s.review_id) {
        stopPolling();
        stopProgressAnimation();
        progressPercent.value = 100;
        await store.fetchReview(s.review_id);
      } else if (s.status === "failed") {
        stopPolling();
        stopProgressAnimation();
        errorMessage.value = s.error_message || "审核失败";
      }
    } catch {
      // 网络错误不中断轮询
    }
  }, 4000);

  // 安全超时 10 分钟
  setTimeout(() => {
    if (pollTimer) {
      stopPolling();
      stopProgressAnimation();
      errorMessage.value = "审核超时，请重试";
      status.value = "failed";
    }
  }, 600000);
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
}

// ── PDF 下载 ──

const downloading = ref(false);

async function handleDownload() {
  downloading.value = true;
  try {
    await downloadReport(contractId.value);
    ElMessage.success("报告下载已开始");
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : "下载失败";
    ElMessage.error(msg);
  } finally {
    downloading.value = false;
  }
}

function handleRevise() {
  router.push(`/contracts/${contractId.value}/revise`);
}

// ── 交互 ──
function handleRetry() {
  errorMessage.value = null;
  status.value = "pending";
  store.startReview(contractId.value).then(() => {
    status.value = "segmenting";
    startPolling();
  }).catch((err: unknown) => {
    const msg = err instanceof Error ? err.message : "操作失败";
    ElMessage.error(msg);
  });
}

async function handleMark(riskItemId: string, userStatus: string) {
  try {
    await store.updateRiskItem(riskItemId, { user_status: userStatus as UserStatus });
    ElMessage.success("状态已更新");
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : "更新失败";
    ElMessage.error(msg);
  }
}

// ── 备注 ──
const notes = reactive<Record<string, string>>({});

function getInitialNote(item: RiskItemResponse): string {
  return item.user_note || "";
}

function populateNotes() {
  if (review.value) {
    for (const item of review.value.risk_items) {
      if (!(item.id in notes)) {
        notes[item.id] = item.user_note || "";
      }
    }
  }
}

// 填充已有备注 — 使用 watch 而非 onMounted 以处理异步加载
watch(review, (newReview) => {
  if (newReview) {
    for (const item of newReview.risk_items) {
      if (!(item.id in notes)) {
        notes[item.id] = item.user_note || "";
      }
    }
  }
}, { immediate: true });

async function handleNoteSave(riskItemId: string) {
  const note = notes[riskItemId] ?? "";
  await store.updateRiskItem(riskItemId, { user_note: note });
}

// ── 工具 ──
function getRiskLabel(level: string) {
  return RISK_LEVEL_LABELS[level as RiskLevel] || level;
}

function getRiskColor(level: string): "danger" | "warning" | "info" {
  return RISK_LEVEL_COLORS[level as RiskLevel] || "info";
}

function getUserStatusLabel(status: string) {
  return USER_STATUS_LABELS[status as UserStatus] || "未标记";
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleString("zh-CN");
}
</script>

<style scoped>
.review-page {
  max-width: 900px;
  margin: 0 auto;
  padding: 32px;
}

.review-page__header {
  margin-bottom: 24px;
}

.progress-card {
  margin: 40px 0;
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
  margin: 0;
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
  min-width: 60px;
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

.error-buttons {
  display: flex;
  gap: 12px;
  justify-content: center;
}

.retry-btn {
  display: inline-flex !important;
  align-items: center;
  gap: 6px;
  padding: 10px 24px !important;
  border-radius: 10px !important;
}

.progress-card__inner {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 40px;
}

.progress-card__inner h3 {
  margin: 16px 0 0;
  color: var(--color-text-primary);
  font-family: 'Noto Serif SC', serif;
}

.hint {
  color: var(--color-text-secondary);
  font-size: 13px;
  margin-top: 12px;
}

/* 风险总览 */
.summary-card {
  margin-bottom: 24px;
}

.summary-card :deep(.el-card) {
  background: var(--color-bg-card);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: 0 2px 12px var(--color-shadow);
}

.summary-card__header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.summary-card__header h3 {
  margin: 0;
  color: var(--color-text-primary);
  font-family: 'Noto Serif SC', serif;
}

.summary-card__counts {
  display: flex;
  gap: 16px;
  margin: 24px 0;
}

.count-item {
  flex: 1;
  text-align: center;
  padding: 16px;
  border-radius: var(--radius-md);
  background: var(--color-bg-page);
  border: 1px solid var(--color-border-light);
}

.count-item--total {
  background: var(--color-accent-light);
  border-color: transparent;
}

.count-item--high {
  background: rgba(229, 62, 62, 0.06);
  border-color: rgba(229, 62, 62, 0.15);
}

.count-item--medium {
  background: rgba(221, 107, 32, 0.06);
  border-color: rgba(221, 107, 32, 0.15);
}

.count-item--low {
  background: rgba(56, 161, 105, 0.06);
  border-color: rgba(56, 161, 105, 0.15);
}

.count-num {
  font-size: 36px;
  font-weight: 700;
  display: block;
  line-height: 1.2;
  color: var(--color-text-primary);
}

.count-item--high .count-num {
  color: var(--color-danger);
}

.count-item--medium .count-num {
  color: var(--color-warning);
}

.count-item--low .count-num {
  color: var(--color-text-secondary);
}

.count-label {
  font-size: 13px;
  color: var(--color-text-secondary);
  margin-top: 4px;
  display: block;
}

.summary-card__assessment {
  background: var(--color-bg-page);
  padding: 16px;
  border-radius: var(--radius-md);
  border: 1px solid var(--color-border-light);
}

.summary-card__assessment h4 {
  margin: 0 0 8px;
  color: var(--color-text-primary);
  font-family: 'Noto Serif SC', serif;
}

.summary-card__assessment p {
  margin: 0;
  color: var(--color-text-secondary);
  line-height: 1.8;
}

.action-buttons {
  margin-top: 20px;
  text-align: center;
  display: flex;
  gap: 16px;
  justify-content: center;
}

/* 风险列表 */
.risk-list > h3 {
  margin: 0 0 16px;
  font-size: 18px;
  color: var(--color-text-primary);
  font-family: 'Noto Serif SC', serif;
}

.risk-item {
  margin-bottom: 16px;
  border-left: 4px solid var(--color-border);
}

.risk-item :deep(.el-card) {
  background: var(--color-bg-card);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}

.risk-item--high {
  border-left-color: var(--color-danger);
}

.risk-item--medium {
  border-left-color: var(--color-warning);
}

.risk-item--low {
  border-left-color: var(--color-text-muted);
}

.risk-item__header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.risk-item__title {
  display: flex;
  align-items: center;
  gap: 8px;
}

.risk-item__desc {
  color: var(--color-text-primary);
  line-height: 1.8;
  margin-bottom: 12px;
}

.risk-item__block {
  margin-top: 12px;
  padding: 12px;
  background: var(--color-bg-page);
  border-radius: var(--radius-sm);
  border: 1px solid var(--color-border-light);
}

.risk-item__label {
  font-weight: 600;
  font-size: 13px;
  color: var(--color-text-secondary);
  margin-bottom: 8px;
}

.risk-item__block blockquote {
  margin: 0;
  padding-left: 12px;
  border-left: 3px solid var(--color-border);
  color: var(--color-text-secondary);
  line-height: 1.8;
  font-style: italic;
}

.risk-item__block blockquote.suggested {
  border-left-color: var(--color-success);
  color: var(--color-text-primary);
  font-style: normal;
}

.risk-item__note {
  margin-top: 12px;
}

.is-active {
  font-weight: 600;
  color: var(--color-accent);
}
</style>
