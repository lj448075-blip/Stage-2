import { defineStore } from "pinia";
import { ref, computed } from "vue";
import * as contractApi from "@/api/contract";
import * as subscriptionApi from "@/api/subscription";
import type {
  ContractResponse,
  ContractCreatePayload,
  ContractUpdatePayload,
} from "@/types/contract";
import type { SubscriptionResponse } from "@/types/subscription";

export const useContractStore = defineStore("contract", () => {
  const contracts = ref<ContractResponse[]>([]);
  const total = ref(0);
  const currentContract = ref<ContractResponse | null>(null);
  const subscription = ref<SubscriptionResponse | null>(null);
  const loading = ref(false);

  /** 剩余可用额度 */
  const remainingQuota = computed(() => {
    if (!subscription.value) return 0;
    return Math.max(
      0,
      subscription.value.monthly_quota - subscription.value.monthly_used,
    );
  });

  /** 额度是否已用尽 */
  const isQuotaExceeded = computed(() => remainingQuota.value <= 0);

  // ── 订阅 ──

  async function fetchSubscription() {
    const { data } = await subscriptionApi.getMySubscription();
    subscription.value = data;
  }

  // ── 合同列表 ──

  async function fetchContracts(skip = 0, limit = 20) {
    loading.value = true;
    try {
      const { data } = await contractApi.listContracts(skip, limit);
      contracts.value = data.items;
      total.value = data.total;
    } finally {
      loading.value = false;
    }
  }

  // ── 合同详情 ──

  async function fetchContract(id: string) {
    const { data } = await contractApi.getContract(id);
    currentContract.value = data;
    return data;
  }

  // ── 上传 ──

  async function uploadContract(
    file: File,
    metadata: ContractCreatePayload,
    onProgress?: (percent: number) => void,
    onRawProgress?: (event: { loaded: number; total?: number }) => void,
  ): Promise<ContractResponse> {
    const { data } = await contractApi.uploadContract(file, metadata, onProgress, onRawProgress);
    // 加入列表头部
    contracts.value.unshift(data);
    total.value++;
    // 刷新额度（非关键路径，失败不影响上传成功）
    fetchSubscription().catch(() => {});
    return data;
  }

  // ── 更新 ──

  async function updateContract(
    id: string,
    payload: ContractUpdatePayload,
  ): Promise<ContractResponse> {
    const { data } = await contractApi.updateContract(id, payload);
    // 更新当前详情
    if (currentContract.value?.id === id) {
      currentContract.value = data;
    }
    // 更新列表中对应项
    const idx = contracts.value.findIndex((c) => c.id === id);
    if (idx !== -1) {
      contracts.value[idx] = data;
    }
    return data;
  }

  // ── 更新合同原文 ──

  async function updateContent(id: string, content: string) {
    const { data } = await contractApi.updateContractContent(id, content);
    // 更新当前详情的版本号和文本
    if (currentContract.value?.id === id) {
      currentContract.value = {
        ...currentContract.value!,
        parsed_text: content,
        version: data.version,
        updated_at: data.updated_at,
      };
    }
    // 更新列表中对应项的版本号
    const idx = contracts.value.findIndex((c) => c.id === id);
    if (idx !== -1) {
      contracts.value[idx] = {
        ...contracts.value[idx],
        version: data.version,
        updated_at: data.updated_at,
      };
    }
    return data;
  }

  // ── 删除 ──

  async function deleteContract(id: string) {
    // 先调 API 删除，成功后再更新本地状态
    await contractApi.deleteContract(id);
    contracts.value = contracts.value.filter((c) => c.id !== id);
    total.value = Math.max(0, total.value - 1);
    if (currentContract.value?.id === id) {
      currentContract.value = null;
    }
  }

  return {
    contracts,
    total,
    currentContract,
    subscription,
    loading,
    remainingQuota,
    isQuotaExceeded,
    fetchSubscription,
    fetchContracts,
    fetchContract,
    uploadContract,
    updateContract,
    updateContent,
    deleteContract,
  };
});
