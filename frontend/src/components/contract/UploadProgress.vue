<template>
  <div v-if="visible" class="upload-progress">
    <template v-if="status === 'parsing'">
      <div class="parsing-progress">
        <div class="parsing-indeterminate">
          <div class="parsing-bar"></div>
        </div>
        <div class="parsing-icon">
          <el-icon :size="20" class="spin-icon"><Loading /></el-icon>
        </div>
      </div>
    </template>
    <template v-else>
      <el-progress
        :percentage="displayPercentage"
        :status="progressStatus"
        :stroke-width="16"
        :text-inside="true"
      />
    </template>
    <div class="upload-progress__info">
      <span>{{ statusText }}</span>
      <span v-if="speed && status === 'uploading'">{{ speed }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { Loading } from "@element-plus/icons-vue";

const props = defineProps<{
  percentage: number;
  speed: string;
  status: "uploading" | "parsing" | "success" | "error";
  visible: boolean;
}>();

const displayPercentage = computed(() => {
  if (props.status === "success") return 100;
  if (props.status === "error") return props.percentage;
  return Math.min(props.percentage, 99);
});

const progressStatus = computed(() => {
  if (props.status === "success") return "success";
  if (props.status === "error") return "exception";
  return undefined;
});

const statusText = computed(() => {
  switch (props.status) {
    case "uploading":
      return `正在上传... ${Math.min(props.percentage, 99)}%`;
    case "parsing":
      return "正在解析合同文本，请稍候...";
    case "success":
      return "解析完成";
    case "error":
      return "解析失败";
    default:
      return "";
  }
});
</script>

<style scoped>
.upload-progress {
  margin: 16px 0;
}

.parsing-progress {
  position: relative;
  height: 16px;
  background: var(--el-progress-bar-bg-color);
  border-radius: 8px;
  overflow: hidden;
}

.parsing-indeterminate {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  overflow: hidden;
}

.parsing-bar {
  position: absolute;
  top: 0;
  left: -30%;
  width: 30%;
  height: 100%;
  background: linear-gradient(
    90deg,
    transparent 0%,
    var(--el-color-primary) 50%,
    transparent 100%
  );
  border-radius: 8px;
  animation: parsingMove 1.8s ease-in-out infinite;
}

@keyframes parsingMove {
  0% {
    left: -30%;
  }
  100% {
    left: 100%;
  }
}

.parsing-icon {
  position: absolute;
  right: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--el-color-primary);
}

.spin-icon {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

.upload-progress__info {
  display: flex;
  justify-content: space-between;
  margin-top: 8px;
  font-size: 13px;
  color: var(--el-text-color-secondary);
}
</style>
