<script setup lang="ts">
import { ref, onMounted, onUnmounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { getOrderByNo } from "@/api/orders";
import { useContractStore } from "@/stores/contract";

const route = useRoute();
const router = useRouter();
const store = useContractStore();
const orderNo = ref((route.query.order_no as string) || "");
const status = ref("loading");
const orderInfo = ref<any>(null);
const pollCount = ref(0);
const maxPollCount = 60;
const pollInterval = 3000;
const isRefreshing = ref(false);
let pollTimer: ReturnType<typeof setInterval> | null = null;

async function fetchOrder() {
  if (!orderNo.value) { status.value = "error"; return; }
  try {
    const { data } = await getOrderByNo(orderNo.value);
    orderInfo.value = data as any;
    if (orderInfo.value.status === "paid") {
      status.value = "success";
      stopPolling();
      ElMessage.success("支付成功！");
      await store.fetchSubscription().catch(() => {});
    } else {
      status.value = "pending";
    }
  } catch (e: any) {
    if (e?.response?.status === 401) {
      status.value = "pending";
    } else {
      status.value = "error";
    }
  }
}

function startPolling() {
  pollCount.value = 0;
  pollTimer = setInterval(async () => {
    pollCount.value++;
    await fetchOrder();
    if (pollCount.value >= maxPollCount || status.value === "success") {
      stopPolling();
    }
  }, pollInterval);
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
}

async function manualRefresh() {
  isRefreshing.value = true;
  await fetchOrder();
  isRefreshing.value = false;
  if (status.value === "pending" && !pollTimer) {
    startPolling();
  }
}

function goHome() {
  router.push("/");
}

function goToOrders() {
  router.push("/orders");
}

onMounted(async () => {
  // 如果在 iframe 中加载了此结果页，直接让最外层窗口跳转到结果页
  if (window.self !== window.top) {
    try {
      window.top!.location.href = window.location.href;
      return;
    } catch (e) {
      console.error("跨域跳转失败:", e);
    }
  }
  await fetchOrder();
  if (status.value === "pending") {
    startPolling();
  }
});

onUnmounted(() => {
  stopPolling();
});
</script>

<template>
  <div class="page">
    <el-result
      v-if="status === 'success'"
      icon="success"
      title="支付成功"
      :sub-title="`订单号：${orderNo}${orderInfo ? ' · ' + orderInfo.plan_name : ''}`"
    >
      <template #extra>
        <el-button type="primary" @click="goHome">返回首页</el-button>
        <el-button @click="router.push('/contracts/upload')">立即使用</el-button>
        <el-button @click="goToOrders">查看订单</el-button>
      </template>
    </el-result>

    <el-result
      v-else-if="status === 'pending'"
      icon="warning"
      title="等待支付结果"
      :sub-title="orderInfo ? `订单 ${orderNo}（${orderInfo.plan_name}）支付结果同步中，请稍候` : '支付结果可能有延迟，请耐心等待或手动刷新'"
    >
      <template #extra>
        <el-button type="primary" @click="manualRefresh" :loading="isRefreshing">
          刷新状态
        </el-button>
        <el-button @click="goToOrders">查看订单列表</el-button>
        <el-button @click="goHome">返回首页</el-button>
      </template>
      <div v-if="pollCount > 0" style="margin-top: 16px; color: #909399; font-size: 14px;">
        已自动刷新 {{ pollCount }} 次（共 {{ maxPollCount }} 次）
      </div>
      <div v-if="pollCount >= maxPollCount" style="margin-top: 8px; color: #E6A23C; font-size: 13px;">
        自动刷新已结束，如已支付请稍后手动刷新，或在订单列表中查看
      </div>
    </el-result>

    <el-result v-else-if="status === 'error'" icon="error" title="订单查询失败" sub-title="请确认订单号是否正确">
      <template #extra>
        <el-button type="primary" @click="goToOrders">查看订单列表</el-button>
        <el-button @click="goHome">返回首页</el-button>
      </template>
    </el-result>

    <el-result v-else icon="info" title="加载中..." />
  </div>
</template>

<style scoped>
.page { max-width: 600px; margin: 80px auto; padding: 32px; }
</style>
