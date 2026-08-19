<script setup lang="ts">
import { ref, onMounted } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import * as adminApi from "@/api/admin";
import type { AdminOrderItem } from "@/api/admin";
import { formatDateTime } from "@/utils/date";

const orders = ref<AdminOrderItem[]>([]);
const ordersTotal = ref(0);
const deleting = ref<string | null>(null);
const selectedOrders = ref<AdminOrderItem[]>([]);
const batchDeleting = ref(false);

function handleError(err: unknown, fallback: string) {
  const msg = (err as any)?.response?.data?.message || fallback;
  ElMessage.error(msg);
}

async function fetchOrders() {
  try {
    const { data } = await adminApi.listOrders();
    orders.value = data.items;
    ordersTotal.value = data.total;
  } catch (err) { handleError(err, "加载订单列表失败"); }
}

async function handleDelete(row: AdminOrderItem) {
  try {
    await ElMessageBox.confirm(
      `确定要删除订单「${row.order_no}」吗？此操作不可恢复。`,
      "确认删除",
      { confirmButtonText: "确认删除", cancelButtonText: "取消", type: "warning" }
    );
  } catch { return; }

  deleting.value = row.id;
  try {
    await adminApi.deleteOrder(row.id);
    ElMessage.success("已删除");
    await fetchOrders();
  } catch (err) { handleError(err, "删除失败"); }
  deleting.value = null;
}

function handleSelectionChange(rows: AdminOrderItem[]) {
  selectedOrders.value = rows;
}

async function batchDelete() {
  if (selectedOrders.value.length === 0) return;
  try {
    await ElMessageBox.confirm(
      `确定要删除选中的 ${selectedOrders.value.length} 个订单吗？此操作不可恢复。`,
      "确认批量删除",
      { confirmButtonText: "确认删除", cancelButtonText: "取消", type: "warning" },
    );
    batchDeleting.value = true;
    const ids = selectedOrders.value.map((o) => o.id);
    await adminApi.batchDeleteOrders(ids);
    ElMessage.success(`已删除 ${ids.length} 个订单`);
    selectedOrders.value = [];
    await fetchOrders();
  } catch (err: any) {
    if (err !== "cancel") {
      handleError(err, "批量删除失败");
    }
  } finally {
    batchDeleting.value = false;
  }
}

onMounted(() => { fetchOrders(); });
</script>

<template>
  <div class="page">
    <h2>订单管理</h2>

    <div style="display:flex;gap:12px;margin:16px 0;align-items:center">
      <el-button
        type="danger"
        :disabled="selectedOrders.length === 0"
        :loading="batchDeleting"
        style="margin-left:auto"
        @click="batchDelete"
      >
        批量删除 ({{ selectedOrders.length }})
      </el-button>
    </div>

    <el-table :data="orders" stripe @selection-change="handleSelectionChange">
      <el-table-column type="selection" width="50" />
      <el-table-column prop="order_no" label="订单号" min-width="200" />
      <el-table-column prop="plan_name" label="套餐" width="100" />
      <el-table-column label="金额" width="80">
        <template #default="{ row }">¥{{ row.amount }}</template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.status === 'paid' ? 'success' : 'info'" size="small">{{ row.status }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="创建时间" width="170">
        <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <el-button size="small" text type="danger" :loading="deleting === row.id" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<style scoped>
.page {
  max-width: 1200px;
  margin: 0 auto;
  padding: 32px;
}
.page h2 {
  margin-bottom: 16px;
  font-family: 'Noto Serif SC', serif;
  font-size: 24px;
  color: var(--color-text-primary);
}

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
