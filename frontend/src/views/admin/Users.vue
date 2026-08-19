<script setup lang="ts">
import { ref, onMounted } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import * as adminApi from "@/api/admin";
import type { AdminUserItem } from "@/api/admin";
import { formatDateTime } from "@/utils/date";

const users = ref<AdminUserItem[]>([]);
const usersTotal = ref(0);
const userSearch = ref("");
const selectedUsers = ref<AdminUserItem[]>([]);
const batchDeleting = ref(false);

function handleError(err: unknown, fallback: string) {
  const msg = (err as any)?.response?.data?.message || fallback;
  ElMessage.error(msg);
}

async function fetchUsers() {
  try {
    const { data } = await adminApi.listUsers(userSearch.value || undefined);
    users.value = data.items;
    usersTotal.value = data.total;
  } catch (err) { handleError(err, "加载用户列表失败"); }
}

async function toggleUser(userId: string) {
  try {
    await adminApi.toggleUserActive(userId);
    await fetchUsers();
  } catch (err) { handleError(err, "操作失败"); }
}

async function deleteUser(row: AdminUserItem) {
  try {
    await ElMessageBox.confirm(
      `确定要删除用户「${row.nickname || row.username || row.phone}」吗？此操作不可恢复。`,
      "确认删除用户",
      { confirmButtonText: "确认删除", cancelButtonText: "取消", type: "warning" },
    );
    await adminApi.deleteUser(row.id);
    ElMessage.success("用户已删除");
    await fetchUsers();
  } catch (err: any) {
    if (err !== "cancel") {
      handleError(err, "删除失败");
    }
  }
}

function handleSelectionChange(rows: AdminUserItem[]) {
  selectedUsers.value = rows;
}

async function batchDelete() {
  if (selectedUsers.value.length === 0) return;
  try {
    await ElMessageBox.confirm(
      `确定要删除选中的 ${selectedUsers.value.length} 个用户吗？此操作不可恢复。`,
      "确认批量删除",
      { confirmButtonText: "确认删除", cancelButtonText: "取消", type: "warning" },
    );
    batchDeleting.value = true;
    const ids = selectedUsers.value.map((u) => u.id);
    await adminApi.batchDeleteUsers(ids);
    ElMessage.success(`已删除 ${ids.length} 个用户`);
    selectedUsers.value = [];
    await fetchUsers();
  } catch (err: any) {
    if (err !== "cancel") {
      handleError(err, "批量删除失败");
    }
  } finally {
    batchDeleting.value = false;
  }
}

function getPlanTagType(status: string) {
  switch (status) {
    case "active": return "success";
    case "expired": return "info";
    case "cancelled": return "warning";
    default: return "info";
  }
}

function getPlanStatusText(status: string) {
  switch (status) {
    case "active": return "正常";
    case "expired": return "已过期";
    case "cancelled": return "已取消";
    default: return status;
  }
}

onMounted(() => { fetchUsers(); });
</script>

<template>
  <div class="page">
    <h2>用户管理</h2>

    <div style="display:flex;gap:12px;margin:16px 0;align-items:center">
      <el-input v-model="userSearch" placeholder="搜索用户名/手机号/昵称" clearable style="width:260px" @clear="fetchUsers" @keyup.enter="fetchUsers" />
      <el-button @click="fetchUsers">搜索</el-button>
      <el-button
        type="danger"
        :disabled="selectedUsers.length === 0"
        :loading="batchDeleting"
        style="margin-left:auto"
        @click="batchDelete"
      >
        批量删除 ({{ selectedUsers.length }})
      </el-button>
    </div>

    <el-table :data="users" stripe @selection-change="handleSelectionChange">
      <el-table-column type="selection" width="50" />
      <el-table-column prop="username" label="用户名" width="140" />
      <el-table-column prop="phone" label="手机号" width="130" />
      <el-table-column prop="nickname" label="昵称" width="120" />
      <el-table-column prop="role" label="角色" width="80">
        <template #default="{ row }">
          <el-tag :type="row.role === 'admin' ? 'danger' : 'primary'" size="small">
            {{ row.role === 'admin' ? '管理员' : '用户' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="套餐" width="160">
        <template #default="{ row }">
          <div v-if="row.subscription" class="plan-info">
            <div class="plan-name">{{ row.subscription.plan_name || row.subscription.plan_id }}</div>
            <el-tag :type="getPlanTagType(row.subscription.status)" size="small">
              {{ getPlanStatusText(row.subscription.status) }}
            </el-tag>
          </div>
          <span v-else class="muted">无</span>
        </template>
      </el-table-column>
      <el-table-column label="额度使用" width="120">
        <template #default="{ row }">
          <span v-if="row.subscription">
            {{ row.subscription.monthly_used }} / {{ row.subscription.monthly_quota }}
          </span>
          <span v-else class="muted">-</span>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="80">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'danger'" size="small">{{ row.is_active ? '正常' : '禁用' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="注册时间" width="170">
        <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="160" fixed="right">
        <template #default="{ row }">
          <el-button size="small" :type="row.is_active ? 'warning' : 'success'" @click="toggleUser(row.id)">
            {{ row.is_active ? '禁用' : '启用' }}
          </el-button>
          <el-button size="small" type="danger" @click="deleteUser(row)">
            删除
          </el-button>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<style scoped>
.page {
  width: 100%;
  min-width: 100%;
  margin: 0;
  padding: 32px;
  box-sizing: border-box;
}
.page h2 {
  margin-bottom: 16px;
  font-family: 'Noto Serif SC', serif;
  font-size: 24px;
  color: var(--color-text-primary);
}

.plan-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.plan-name {
  font-size: 13px;
  font-weight: 500;
  color: var(--color-text-primary);
}
.muted {
  color: var(--color-text-muted);
  font-size: 13px;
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
  width: 100% !important;
}
:deep(.el-table__header),
:deep(.el-table__body) {
  width: 100% !important;
}
:deep(.el-table__header-wrapper),
:deep(.el-table__body-wrapper) {
  width: 100% !important;
}
</style>
