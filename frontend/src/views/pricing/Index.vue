<script setup lang="ts">
import { ref, onMounted, computed } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { listPlans, createOrder } from "@/api/orders";
import type { PlanResponse } from "@/api/orders";
import { useContractStore } from "@/stores/contract";

const router = useRouter();
const store = useContractStore();
const plans = ref<PlanResponse[]>([]);
const loadingId = ref<string | null>(null);

const PLAN_LEVEL: Record<string, number> = {
  free: 0,
  basic: 1,
  pro: 2,
};

const currentPlanId = computed(() => store.subscription?.plan_id || "free");

function getPlanLevel(planId: string): number {
  return PLAN_LEVEL[planId] ?? 0;
}

function isCurrentPlan(planId: string): boolean {
  return planId === currentPlanId.value;
}

function canUpgrade(planId: string): boolean {
  if (planId === "free") return false;
  return getPlanLevel(planId) > getPlanLevel(currentPlanId.value);
}

async function fetchPlans() {
  try {
    const { data } = await listPlans();
    plans.value = data;
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.message || "加载套餐失败");
  }
}

async function purchase(planId: string) {
  loadingId.value = planId;
  try {
    const { data } = await createOrder(planId);
    if (data.pay_html_url) {
      window.location.href = data.pay_html_url;
    } else if (data.pay_url) {
      window.location.href = data.pay_url;
    } else {
      ElMessage.error("获取支付链接失败");
    }
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.message || "下单失败");
  } finally {
    loadingId.value = null;
  }
}

onMounted(async () => {
  await Promise.all([fetchPlans(), store.fetchSubscription().catch(() => {})]);
});
</script>

<template>
  <div class="page">
    <h2>选择套餐</h2>
    <p class="hint">升级套餐，解锁更多审核额度和高级功能</p>

    <div class="plans">
      <el-card v-for="p in plans" :key="p.id" class="plan-card" :class="{ recommended: p.id === 'basic' }">
        <template #header>
          <div class="plan-header">
            <h3>{{ p.name }}</h3>
            <div class="price" v-if="p.id === 'free'">免费</div>
            <div class="price" v-else>
              <span class="amount">¥{{ p.price }}</span>
              <span class="period">/30天</span>
            </div>
          </div>
          <div class="quota">{{ p.monthly_quota }} 份审核/月</div>
          <el-tag v-if="p.id === 'basic'" type="success" size="small" effect="dark" style="margin-top:8px">推荐</el-tag>
        </template>

        <ul class="features">
          <li v-for="(f, i) in p.features" :key="i">{{ f }}</li>
        </ul>

        <el-button
          v-if="canUpgrade(p.id)"
          type="primary" size="large"
          style="width:100%;margin-top:16px"
          :loading="loadingId === p.id"
          @click="purchase(p.id)"
        >
          {{ currentPlanId === 'free' ? '立即购买' : '升级套餐' }}
        </el-button>
        <el-button v-else-if="isCurrentPlan(p.id)" size="large" style="width:100%;margin-top:16px" disabled>
          当前套餐
        </el-button>
      </el-card>
    </div>

    <div style="text-align:center;margin-top:24px">
      <el-button text @click="router.push('/orders')">查看历史订单</el-button>
    </div>
  </div>
</template>

<style scoped>
.page { max-width: 960px; margin: 0 auto; padding: 32px; text-align: center; }
.page h2 {
  margin-bottom: 8px;
  font-family: 'Noto Serif SC', serif;
  font-size: 24px;
  color: var(--color-text-primary);
}
.hint { color: var(--color-text-secondary); margin-bottom: 32px; }
.plans { display: flex; gap: 24px; justify-content: center; flex-wrap: wrap; }
.plan-card { width: 280px; text-align: left; }
.plan-card :deep(.el-card) {
  background: var(--color-bg-card);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  transition: transform 0.2s, box-shadow 0.2s;
}
.plan-card :deep(.el-card):hover {
  transform: translateY(-4px);
  box-shadow: 0 12px 32px var(--color-shadow-lg);
}
.plan-card.recommended :deep(.el-card) {
  border-color: var(--color-success);
  border-width: 2px;
}
.plan-header h3 {
  margin: 0 0 8px;
  font-family: 'Noto Serif SC', serif;
  color: var(--color-text-primary);
}
.price .amount { font-size: 32px; font-weight: 700; color: var(--color-text-primary); }
.price .period { font-size: 14px; color: var(--color-text-secondary); }
.quota { color: var(--color-text-secondary); font-size: 14px; margin-top: 4px; }
.features { padding-left: 16px; margin: 16px 0 0; color: var(--color-text-secondary); font-size: 13px; line-height: 2; }
</style>
