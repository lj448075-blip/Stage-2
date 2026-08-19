<template>
  <div class="list-page">
    <div class="list-page__header">
      <h2>我的合同</h2>
      <el-button type="primary" @click="router.push('/contracts/upload')">
        上传合同
      </el-button>
    </div>

    <!-- 额度提示（仅在订阅加载完成后显示） -->
    <el-alert
      v-if="store.subscription !== null && remainingQuota === 0"
      title="本月审核额度已用完"
      type="warning"
      show-icon
      :closable="false"
      style="margin-bottom: 16px"
    />
    <el-tag v-else-if="store.subscription !== null" type="success" style="margin-bottom: 16px">
      本月剩余审核额度：{{ remainingQuota }} / {{ subscriptionQuota }} 份
    </el-tag>

    <!-- 表格 -->
    <el-table
      :data="store.contracts"
      v-loading="loading"
      stripe
      style="width: 100%"
      empty-text="暂无合同，点击右上角「上传合同」开始使用"
    >
      <el-table-column prop="name" label="合同名称" min-width="200">
        <template #default="{ row }">
          <el-link type="primary" @click="router.push(`/contracts/${row.id}`)">
            {{ row.name }}
          </el-link>
        </template>
      </el-table-column>
      <el-table-column prop="type" label="类型" width="120" />
      <el-table-column label="状态" width="110">
        <template #default="{ row }">
          <el-tag :type="getStatusColor(row.status)" size="small">
            {{ getStatusLabel(row.status) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="对方名称" width="150">
        <template #default="{ row }">
          {{ row.counterparty || "—" }}
        </template>
      </el-table-column>
      <el-table-column label="创建时间" width="170">
        <template #default="{ row }">
          {{ new Date(row.created_at).toLocaleString("zh-CN") }}
        </template>
      </el-table-column>
      <el-table-column label="操作" width="150" fixed="right">
        <template #default="{ row }">
          <el-button
            size="small"
            text
            type="primary"
            @click="router.push(`/contracts/${row.id}`)"
          >
            查看
          </el-button>
          <el-button
            size="small"
            text
            type="danger"
            @click="handleDelete(row)"
          >
            删除
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <div class="list-page__pagination" v-if="store.total > 0">
      <el-pagination
        v-model:current-page="currentPage"
        :page-size="pageSize"
        :total="store.total"
        layout="total, prev, pager, next"
        @current-change="handlePageChange"
      />
    </div>

    <!-- 删除确认 -->
    <el-dialog v-model="showDeleteDialog" title="确认删除" width="400px">
      <p>确定要删除合同「{{ deletingContract?.name }}」吗？删除后无法恢复。</p>
      <template #footer>
        <el-button @click="showDeleteDialog = false">取消</el-button>
        <el-button type="danger" @click="confirmDelete" :loading="deleting">确认删除</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { useContractStore } from "@/stores/contract";
import {
  CONTRACT_STATUS_LABELS,
  CONTRACT_STATUS_COLORS,
} from "@/types/contract";
import type { ContractResponse, ContractStatus } from "@/types/contract";

const router = useRouter();
const store = useContractStore();

const loading = ref(true);
const currentPage = ref(1);
const pageSize = ref(20);
const showDeleteDialog = ref(false);
const deletingContract = ref<ContractResponse | null>(null);
const deleting = ref(false);

const remainingQuota = computed(() => store.remainingQuota);
const subscriptionQuota = computed(() => store.subscription?.monthly_quota ?? 0);

function getStatusLabel(status: string) {
  return CONTRACT_STATUS_LABELS[status as ContractStatus] || status;
}

function getStatusColor(status: string) {
  return CONTRACT_STATUS_COLORS[status as ContractStatus] || "info";
}

onMounted(async () => {
  await Promise.all([
    store.fetchSubscription(),
    store.fetchContracts(0, pageSize.value),
  ]);
  loading.value = false;
});

async function handlePageChange(page: number) {
  currentPage.value = page;
  const skip = (page - 1) * pageSize.value;
  await store.fetchContracts(skip, pageSize.value);
}

function handleDelete(contract: ContractResponse) {
  deletingContract.value = contract;
  showDeleteDialog.value = true;
}

async function confirmDelete() {
  if (!deletingContract.value) return;
  deleting.value = true;
  try {
    await store.deleteContract(deletingContract.value.id);
    ElMessage.success("已删除");
    // 如果当前页删空，回到上一页
    if (store.contracts.length === 0 && currentPage.value > 1) {
      currentPage.value--;
      await store.fetchContracts(
        (currentPage.value - 1) * pageSize.value,
        pageSize.value,
      );
    }
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : "删除失败";
    ElMessage.error(msg);
  } finally {
    deleting.value = false;
    showDeleteDialog.value = false;
    deletingContract.value = null;
  }
}
</script>

<style scoped>
.list-page {
  max-width: 1100px;
  margin: 0 auto;
  padding: 32px;
}

.list-page__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 24px;
}

.list-page__header h2 {
  margin: 0;
  font-family: 'Noto Serif SC', serif;
  font-size: 24px;
  color: var(--color-text-primary);
}

.list-page__pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 20px;
}

/* Element Plus table theme adaptation */
:deep(.el-table) {
  --el-table-bg-color: var(--color-bg-card);
  --el-table-tr-bg-color: var(--color-bg-card);
  --el-table-header-bg-color: var(--color-bg-page);
  --el-table-row-hover-bg-color: var(--color-accent-light);
  --el-table-border-color: var(--color-border-light);
  --el-table-text-color: var(--color-text-primary);
  --el-table-header-text-color: var(--color-text-secondary);
  border-radius: var(--radius-lg);
  overflow: hidden;
  box-shadow: 0 2px 12px var(--color-shadow);
}

:deep(.el-table th.el-table__cell) {
  font-weight: 600;
  font-size: 13px;
}

:deep(.el-pagination) {
  --el-text-color-regular: var(--color-text-secondary);
}
</style>
