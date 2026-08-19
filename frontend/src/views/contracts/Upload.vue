<template>
  <div class="upload-page">
    <div class="upload-page__header">
      <h2>上传合同</h2>
      <el-tag v-if="subscription && !isAdmin" type="success" size="large">
        本月审核剩余：{{ remainingQuota }} / {{ subscription.monthly_quota }} 份
      </el-tag>
      <el-tag v-if="isAdmin" type="warning" size="large">
        管理员模式 · 不受额度限制
      </el-tag>
    </div>

    <!-- 订阅信息加载失败 -->
    <el-alert
      v-if="subscriptionLoadError"
      title="无法获取订阅信息"
      description="请检查网络连接后刷新页面重试。如问题持续，请联系客服。"
      type="warning"
      show-icon
      :closable="false"
      style="margin-bottom: 24px"
    />

    <!-- 拖拽上传区（文件未选择时） -->
    <div v-if="!selectedFile && !uploadError" class="upload-zone">
      <el-upload
        ref="uploadRef"
        class="upload-zone__drag"
        drag
        :auto-upload="false"
        :show-file-list="false"
        :on-change="handleFileChange"
        :accept="'.docx,.pdf,.jpg,.jpeg,.png'"
      >
        <el-icon :size="48"><UploadFilled /></el-icon>
        <div class="el-upload__text">
          将合同文件拖到此处，或 <em>点击选择文件</em>
        </div>
        <template #tip>
          <div class="el-upload__tip">
            支持 PDF / Word (.docx) / 图片 (.jpg, .png)，单文件 ≤ 50 MB
          </div>
        </template>
      </el-upload>
    </div>

    <!-- 文件卡片 + 元数据表单 -->
    <template v-if="selectedFile && !uploadError">
      <el-card class="file-card">
        <div class="file-card__info">
          <el-icon :size="24"><Document /></el-icon>
          <div class="file-card__detail">
            <span class="file-card__name">{{ selectedFile.name }}</span>
            <span class="file-card__size">{{ formatSize(selectedFile.size) }}</span>
          </div>
          <el-button
            type="danger"
            size="small"
            :icon="Delete"
            circle
            @click="resetFile"
          />
        </div>
      </el-card>

      <el-card style="margin-top: 16px">
        <template #header>合同信息</template>
        <MetadataForm
          ref="metadataFormRef"
          v-model="metadata"
          :filename="selectedFile.name"
          :submitting="isUploading"
          @submit="startUpload"
          @cancel="resetFile"
        />
      </el-card>
    </template>

    <!-- 上传进度 -->
    <UploadProgress
      v-if="isUploading"
      :percentage="uploadProgress"
      :speed="uploadSpeed"
      :status="progressStatus"
      :visible="true"
    />

    <!-- 解析中提示 -->
    <div v-if="isPolling && !uploadError" class="parsing-indicator">
      <el-loading class="parsing-loading" text="AI 正在解析合同，请稍候..." />
    </div>

    <!-- 解析失败提示 -->
    <el-result
      v-if="uploadError"
      status="error"
      title="合同解析失败"
      :sub-title="uploadError"
    >
      <template #extra>
        <el-button type="primary" @click="resetAll">重新上传</el-button>
        <el-button @click="router.push('/contracts')">返回列表</el-button>
      </template>
    </el-result>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, onUnmounted, computed } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { UploadFilled, Document, Delete } from "@element-plus/icons-vue";
import type { UploadFile } from "element-plus";
import { useContractStore } from "@/stores/contract";
import { useContractUpload } from "@/composables/useContractUpload";
import { useAuthStore } from "@/stores/auth";
import MetadataForm from "@/components/contract/MetadataForm.vue";
import UploadProgress from "@/components/contract/UploadProgress.vue";
import * as contractApi from "@/api/contract";
import type { ContractCreatePayload } from "@/types/contract";

const router = useRouter();
const store = useContractStore();
const authStore = useAuthStore();

const {
  uploadProgress,
  uploadSpeed,
  isUploading,
  handleProgress,
  startUpload: beginUpload,
  finishUpload,
  reset: resetProgress,
} = useContractUpload();

const selectedFile = ref<File | null>(null);
const isPolling = ref(false);
const parseSuccess = ref(false);
const uploadError = ref<string | null>(null);
const subscriptionLoaded = ref(false);
const subscriptionLoadError = ref(false);

const isAdmin = computed(() => authStore.isAdmin);
const remainingQuota = computed(() => store.remainingQuota);
const subscription = computed(() => store.subscription);

const progressStatus = computed(() => {
  if (uploadError.value) return "error";
  if (parseSuccess.value) return "success";
  if (isPolling.value) return "parsing";
  if (isUploading.value) return "uploading";
  return "success";
});

const metadata = reactive<ContractCreatePayload>({
  name: "",
  type: "其他",
  counterparty: undefined,
  amount: undefined,
  signed_date: undefined,
  note: undefined,
});

// ── 初始化 ──

onMounted(async () => {
  await store.fetchSubscription();
  subscriptionLoaded.value = store.subscription !== null;
  subscriptionLoadError.value = store.subscription === null;
});

onUnmounted(() => {
  stopPolling();
});

// ── 文件选择 ──

function handleFileChange(file: UploadFile) {
  const raw = file.raw;
  if (!raw) return;

  // 前端校验格式
  const allowed = [".docx", ".pdf", ".jpg", ".jpeg", ".png"];
  const ext = raw.name.toLowerCase().slice(raw.name.lastIndexOf("."));
  if (!allowed.includes(ext)) {
    ElMessage.error(`不支持的文件格式: ${ext}，仅支持 PDF / Word / 图片`);
    return;
  }

  // 前端校验大小
  if (raw.size > 50 * 1024 * 1024) {
    ElMessage.error("文件大小不能超过 50 MB");
    return;
  }

  selectedFile.value = raw;
  metadata.name = raw.name.replace(/\.[^.]+$/, "");
}

function resetFile() {
  selectedFile.value = null;
  metadata.name = "";
  uploadError.value = null;
  resetProgress();
  isPolling.value = false;
  parseSuccess.value = false;
}

async function resetAll() {
  resetFile();
  await store.fetchSubscription();
  subscriptionLoaded.value = store.subscription !== null;
  subscriptionLoadError.value = store.subscription === null;
}

// ── 上传流程 ──

let isSubmitting = false;

async function startUpload() {
  if (!selectedFile.value || isSubmitting) return;

  isSubmitting = true;
  beginUpload();
  uploadError.value = null;

  try {
    const contract = await store.uploadContract(
      selectedFile.value,
      { ...metadata },
      (percent: number) => {
        uploadProgress.value = percent;
      },
      handleProgress,
    );
    finishUpload();

    ElMessage.success("合同上传成功，正在解析中...");

    if (contract) {
      startPolling(contract.id);
    }
  } catch (err: unknown) {
    isUploading.value = false;
    const msg = err instanceof Error ? err.message : "上传失败，请重试";
    uploadError.value = msg;
    ElMessage.error(msg);
  } finally {
    isSubmitting = false;
  }
}

// ── 状态轮询 ──

let pollTimer: ReturnType<typeof setInterval> | null = null;

function startPolling(contractId: string) {
  isPolling.value = true;
  parseSuccess.value = false;
  let parseCompleted = false;

  pollTimer = setInterval(async () => {
    try {
      const { data } = await contractApi.getContractStatus(contractId);
      if (data.status === "pending_review" || data.status === "reviewing") {
        if (!parseCompleted) {
          parseCompleted = true;
          stopPolling();
          parseSuccess.value = true;
          ElMessage.success("合同解析完成");
          setTimeout(() => {
            router.push(`/contracts/${contractId}`);
          }, 1500);
        }
      } else if (data.status === "review_failed") {
        stopPolling();
        uploadError.value = data.error_message || "合同解析失败，文件可能已损坏";
        isPolling.value = false;
      }
      // 其他状态（parsing）继续轮询
    } catch {
      // 网络错误不中断轮询
    }
  }, 3000);

  // 安全超时：5 分钟后停止轮询
  setTimeout(() => {
    if (pollTimer) {
      stopPolling();
      if (isPolling.value) {
        uploadError.value = "解析超时，请联系客服";
        isPolling.value = false;
      }
    }
  }, 300000);
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
  isPolling.value = false;
}

// ── 工具函数 ──

function formatSize(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(2)} MB`;
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${bytes} B`;
}
</script>

<style scoped>
.upload-page {
  max-width: 680px;
  margin: 0 auto;
  padding: 32px;
}

.parsing-indicator {
  margin-top: 24px;
  display: flex;
  justify-content: center;
  padding: 32px;
  background: var(--color-bg-card);
  border-radius: var(--radius-lg);
  border: 1px solid var(--color-border);
  box-shadow: 0 2px 12px var(--color-shadow);
}

.parsing-loading {
  font-size: 15px;
  color: var(--color-text-secondary);
}

.upload-page__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 24px;
}

.upload-page__header h2 {
  margin: 0;
  font-family: 'Noto Serif SC', serif;
  font-size: 24px;
  color: var(--color-text-primary);
}

.upload-zone {
  margin-bottom: 16px;
}

.upload-zone__drag {
  width: 100%;
}

/* Upload zone theme adaptation */
:deep(.el-upload-dragger) {
  background: var(--color-bg-card);
  border: 2px dashed var(--color-border);
  border-radius: var(--radius-lg);
  transition: all 0.3s;
}

:deep(.el-upload-dragger:hover) {
  border-color: var(--color-accent);
  background: var(--color-accent-light);
}

:deep(.el-upload__text) {
  color: var(--color-text-secondary);
}

:deep(.el-upload__text em) {
  color: var(--color-accent);
  font-style: normal;
  font-weight: 600;
}

:deep(.el-upload__tip) {
  color: var(--color-text-muted);
}

/* File card */
.file-card {
  margin-bottom: 8px;
}

.file-card :deep(.el-card) {
  background: var(--color-bg-card);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}

.file-card__info {
  display: flex;
  align-items: center;
  gap: 12px;
}

.file-card__detail {
  display: flex;
  flex-direction: column;
  flex: 1;
}

.file-card__name {
  font-weight: 500;
  color: var(--color-text-primary);
  word-break: break-all;
}

.file-card__size {
  font-size: 12px;
  color: var(--color-text-secondary);
}

/* Metadata card */
:deep(.el-card) {
  background: var(--color-bg-card);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}

:deep(.el-card__header) {
  border-bottom: 1px solid var(--color-border-light);
  color: var(--color-text-primary);
  font-weight: 600;
}
</style>
