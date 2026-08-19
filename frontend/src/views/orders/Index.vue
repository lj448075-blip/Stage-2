<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import { listOrders, deleteOrder, batchDeleteOrders } from "@/api/orders";
import { formatDateTime } from "@/utils/date";

interface Order { id: string; order_no: string; plan_name: string; amount: string; status: string; paid_at: string | null; alipay_trade_no: string | null; created_at: string; }

const router = useRouter();
const orders = ref<Order[]>([]);
const total = ref(0);
const loading = ref(true);
const deleting = ref<string | null>(null);
const batchDeleting = ref(false);
const selectedIds = ref<string[]>([]);

const statusLabels: Record<string, string> = {
  pending: "待支付", paying: "支付中", paid: "已支付", failed: "支付失败", expired: "已过期", refunded: "已退款",
};

const deletableOrders = computed(() => orders.value.filter(o => o.status !== "paid"));
const allSelected = computed(() => {
  const deletable = deletableOrders.value;
  return deletable.length > 0 && deletable.every(o => selectedIds.value.includes(o.id));
});
const isIndeterminate = computed(() => {
  const deletable = deletableOrders.value;
  const selected = deletable.filter(o => selectedIds.value.includes(o.id));
  return selected.length > 0 && selected.length < deletable.length;
});

async function fetchOrders() {
  loading.value = true;
  try {
    const { data } = await listOrders();
    orders.value = data.items;
    total.value = data.total;
    selectedIds.value = selectedIds.value.filter(id => data.items.some((o: Order) => o.id === id));
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.message || "加载订单失败");
  }
  loading.value = false;
}

function toggleSelection(row: Order) {
  if (row.status === "paid") return;
  const idx = selectedIds.value.indexOf(row.id);
  if (idx > -1) {
    selectedIds.value.splice(idx, 1);
  } else {
    selectedIds.value.push(row.id);
  }
}

function toggleAll() {
  if (allSelected.value) {
    selectedIds.value = [];
  } else {
    selectedIds.value = deletableOrders.value.map(o => o.id);
  }
}

async function handleDelete(row: Order) {
  try {
    await ElMessageBox.confirm(
      `确定要删除订单「${row.order_no}」吗？已支付的订单不可删除。`,
      "确认删除",
      { confirmButtonText: "确认删除", cancelButtonText: "取消", type: "warning" }
    );
  } catch { return; }

  deleting.value = row.id;
  try {
    await deleteOrder(row.id);
    ElMessage.success("已删除");
    await fetchOrders();
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.message || "删除失败");
  }
  deleting.value = null;
}

async function handleBatchDelete() {
  if (selectedIds.value.length === 0) {
    ElMessage.warning("请先选择要删除的订单");
    return;
  }
  try {
    await ElMessageBox.confirm(
      `确定要删除选中的 ${selectedIds.value.length} 个订单吗？已支付的订单不会被删除。删除后无法恢复。`,
      "确认批量删除",
      { confirmButtonText: "确认删除", cancelButtonText: "取消", type: "warning" }
    );
  } catch { return; }

  batchDeleting.value = true;
  try {
    const { data } = await batchDeleteOrders(selectedIds.value);
    ElMessage.success(`已删除 ${data.deleted} 个订单`);
    selectedIds.value = [];
    await fetchOrders();
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.message || "批量删除失败");
  }
  batchDeleting.value = false;
}

onMounted(fetchOrders);
</script>

<template>
  <div class="page">
    <h2>我的订单</h2>
    <div class="actions">
      <el-button type="primary" @click="router.push('/pricing')">购买套餐</el-button>
      <el-button
        type="danger"
        :disabled="selectedIds.length === 0"
        :loading="batchDeleting"
        @click="handleBatchDelete"
      >
        批量删除
      </el-button>
      <span v-if="selectedIds.length > 0" class="selected-tip">
        已选择 {{ selectedIds.length }} 项
      </span>
    </div>

    <el-table :data="orders" v-loading="loading" stripe style="margin-top:16px" empty-text="暂无订单" @selection-change="() => {}">
      <el-table-column width="50" align="center">
        <template #header>
          <el-checkbox
            :model-value="allSelected"
            :indeterminate="isIndeterminate"
            :disabled="deletableOrders.length === 0"
            @change="toggleAll"
          />
        </template>
        <template #default="{ row }">
          <el-checkbox
            v-if="row.status !== 'paid'"
            :model-value="selectedIds.includes(row.id)"
            @change="toggleSelection(row)"
          />
          <span v-else class="disabled-check">—</span>
        </template>
      </el-table-column>
      <el-table-column prop="order_no" label="订单号" min-width="200" />
      <el-table-column prop="plan_name" label="套餐" width="100" />
      <el-table-column label="金额" width="100">
        <template #default="{ row }">¥{{ row.amount }}</template>
      </el-table-column>
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="row.status === 'paid' ? 'success' : row.status === 'pending' ? 'warning' : 'info'" size="small">
            {{ statusLabels[row.status] || row.status }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="创建时间" width="170">
        <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="支付时间" width="170">
        <template #default="{ row }">{{ row.paid_at ? formatDateTime(row.paid_at) : "—" }}</template>
      </el-table-column>
      <el-table-column label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <el-button
            v-if="row.status !== 'paid'"
            size="small"
            text
            type="danger"
            :loading="deleting === row.id"
            @click="handleDelete(row)"
          >
            删除
          </el-button>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<style scoped>
.page { max-width: 960px; margin: 0 auto; padding: 32px; }
.page h2 {
  margin-bottom: 8px;
  font-family: 'Noto Serif SC', serif;
  font-size: 24px;
  color: var(--color-text-primary);
}
.actions { display: flex; gap: 12px; align-items: center; }
.selected-tip { color: var(--color-text-secondary); font-size: 13px; }
.disabled-check { color: var(--color-text-disabled); }

:deep(.el-table) {
  --el-table-bg-color: var(--color-bg-card);
  --el-table-tr-bg-color: var(--color-bg-card);
  --el-table-header-bg-color: var(--color-bg-page);
  --el-table-row-hover-bg-color: var(--color-accent-light);
  --el-table-border-color: var(--color-border-light);
  border-radius: var(--radius-lg);
  overflow: hidden;
  box-shadow: 0 2px 8px var(--color-shadow);
}
</style>
