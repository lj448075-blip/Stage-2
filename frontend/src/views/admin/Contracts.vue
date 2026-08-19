<script setup lang="ts">
import { ref, reactive, onMounted } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import * as adminApi from "@/api/admin";
import type { AdminContractItem } from "@/api/admin";
import { formatDateTime } from "@/utils/date";

const CONTRACT_TYPES = [
  "劳动合同", "租赁合同", "采购合同", "服务合同",
  "合作协议", "保密协议", "借款合同", "其他",
];

const contracts = ref<AdminContractItem[]>([]);
const contractsTotal = ref(0);
const contractSearch = ref("");
const selectedContracts = ref<AdminContractItem[]>([]);
const batchDeleting = ref(false);

// 编辑对话框
const editVisible = ref(false);
const editLoading = ref(false);
const editForm = reactive({ id: "", name: "", type: "", status: "" });

// 删除
const deleting = ref<string | null>(null);

function handleError(err: unknown, fallback: string) {
  const msg = (err as any)?.response?.data?.message || fallback;
  ElMessage.error(msg);
}

async function fetchContracts() {
  try {
    const { data } = await adminApi.listContracts(contractSearch.value || undefined);
    contracts.value = data.items;
    contractsTotal.value = data.total;
  } catch (err) { handleError(err, "加载合同列表失败"); }
}

function openEdit(row: AdminContractItem) {
  editForm.id = row.id;
  editForm.name = row.name;
  editForm.type = row.type;
  editForm.status = row.status;
  editVisible.value = true;
}

async function handleEdit() {
  editLoading.value = true;
  try {
    await adminApi.updateContract(editForm.id, {
      name: editForm.name,
      type: editForm.type,
    });
    ElMessage.success("合同已更新");
    editVisible.value = false;
    await fetchContracts();
  } catch (err) { handleError(err, "更新合同失败"); }
  editLoading.value = false;
}

async function handleDelete(row: AdminContractItem) {
  try {
    await ElMessageBox.confirm(
      `确定要删除合同「${row.name}」吗？此操作不可恢复。`,
      "确认删除",
      { confirmButtonText: "确认删除", cancelButtonText: "取消", type: "warning" }
    );
  } catch { return; }

  deleting.value = row.id;
  try {
    await adminApi.deleteContract(row.id);
    ElMessage.success("已删除");
    await fetchContracts();
  } catch (err) { handleError(err, "删除失败"); }
  deleting.value = null;
}

function handleSelectionChange(rows: AdminContractItem[]) {
  selectedContracts.value = rows;
}

async function batchDelete() {
  if (selectedContracts.value.length === 0) return;
  try {
    await ElMessageBox.confirm(
      `确定要删除选中的 ${selectedContracts.value.length} 个合同吗？此操作不可恢复。`,
      "确认批量删除",
      { confirmButtonText: "确认删除", cancelButtonText: "取消", type: "warning" },
    );
    batchDeleting.value = true;
    const ids = selectedContracts.value.map((c) => c.id);
    await adminApi.batchDeleteContracts(ids);
    ElMessage.success(`已删除 ${ids.length} 个合同`);
    selectedContracts.value = [];
    await fetchContracts();
  } catch (err: any) {
    if (err !== "cancel") {
      handleError(err, "批量删除失败");
    }
  } finally {
    batchDeleting.value = false;
  }
}

onMounted(() => { fetchContracts(); });
</script>

<template>
  <div class="page">
    <h2>合同管理</h2>

    <div style="display:flex;gap:12px;margin:16px 0;align-items:center">
      <el-input v-model="contractSearch" placeholder="搜索合同名称" clearable style="width:240px" @clear="fetchContracts" @keyup.enter="fetchContracts" />
      <el-button @click="fetchContracts">搜索</el-button>
      <el-button
        type="danger"
        :disabled="selectedContracts.length === 0"
        :loading="batchDeleting"
        style="margin-left:auto"
        @click="batchDelete"
      >
        批量删除 ({{ selectedContracts.length }})
      </el-button>
    </div>

    <el-table :data="contracts" stripe @selection-change="handleSelectionChange">
      <el-table-column type="selection" width="50" />
      <el-table-column prop="name" label="合同名称" min-width="180" />
      <el-table-column prop="type" label="类型" width="100" />
      <el-table-column label="状态" width="110">
        <template #default="{ row }"><el-tag size="small">{{ row.status }}</el-tag></template>
      </el-table-column>
      <el-table-column label="创建时间" width="170">
        <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="160" fixed="right">
        <template #default="{ row }">
          <el-button size="small" text type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button size="small" text type="danger" :loading="deleting === row.id" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 编辑对话框 -->
    <el-dialog v-model="editVisible" title="编辑合同" width="480px">
      <el-form :model="editForm" label-width="80px">
        <el-form-item label="合同名称">
          <el-input v-model="editForm.name" />
        </el-form-item>
        <el-form-item label="合同类型">
          <el-select v-model="editForm.type" style="width:100%">
            <el-option v-for="t in CONTRACT_TYPES" :key="t" :label="t" :value="t" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" :loading="editLoading" @click="handleEdit">保存</el-button>
      </template>
    </el-dialog>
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
