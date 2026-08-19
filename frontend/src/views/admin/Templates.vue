<script setup lang="ts">
import { ref, reactive, onMounted } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import * as adminApi from "@/api/admin";
import type { AdminTemplateItem } from "@/api/admin";

const CATEGORIES = [
  "劳动合同", "租赁合同", "采购合同", "服务合同",
  "合作协议", "保密协议", "借款合同", "其他",
];

const templates = ref<AdminTemplateItem[]>([]);
const selectedTemplates = ref<AdminTemplateItem[]>([]);
const batchDeleting = ref(false);

// 编辑对话框
const editVisible = ref(false);
const editLoading = ref(false);
const editForm = reactive({ id: "", name: "", category: "" });

// 删除
const deleting = ref<string | null>(null);

function handleError(err: unknown, fallback: string) {
  const msg = (err as any)?.response?.data?.message || fallback;
  ElMessage.error(msg);
}

async function fetchTemplates() {
  try {
    const { data } = await adminApi.listTemplates();
    templates.value = Array.isArray(data) ? data : [];
  } catch (err) { handleError(err, "加载模板列表失败"); }
}

async function toggleTemplate(tid: string) {
  try {
    await adminApi.toggleTemplateActive(tid);
    await fetchTemplates();
  } catch (err) { handleError(err, "操作失败"); }
}

function openEdit(row: AdminTemplateItem) {
  editForm.id = row.id;
  editForm.name = row.name;
  editForm.category = row.category;
  editVisible.value = true;
}

async function handleEdit() {
  editLoading.value = true;
  try {
    await adminApi.updateTemplate(editForm.id, {
      name: editForm.name,
      category: editForm.category,
    });
    ElMessage.success("模板已更新");
    editVisible.value = false;
    await fetchTemplates();
  } catch (err) { handleError(err, "更新模板失败"); }
  editLoading.value = false;
}

async function handleDelete(row: AdminTemplateItem) {
  try {
    await ElMessageBox.confirm(
      `确定要删除模板「${row.name}」吗？此操作不可恢复。`,
      "确认删除",
      { confirmButtonText: "确认删除", cancelButtonText: "取消", type: "warning" }
    );
  } catch { return; }

  deleting.value = row.id;
  try {
    await adminApi.deleteTemplate(row.id);
    ElMessage.success("已删除");
    await fetchTemplates();
  } catch (err) { handleError(err, "删除失败"); }
  deleting.value = null;
}

function handleSelectionChange(rows: AdminTemplateItem[]) {
  selectedTemplates.value = rows;
}

async function batchDelete() {
  if (selectedTemplates.value.length === 0) return;
  try {
    await ElMessageBox.confirm(
      `确定要删除选中的 ${selectedTemplates.value.length} 个模板吗？此操作不可恢复。`,
      "确认批量删除",
      { confirmButtonText: "确认删除", cancelButtonText: "取消", type: "warning" },
    );
    batchDeleting.value = true;
    const ids = selectedTemplates.value.map((t) => t.id);
    await adminApi.batchDeleteTemplates(ids);
    ElMessage.success(`已删除 ${ids.length} 个模板`);
    selectedTemplates.value = [];
    await fetchTemplates();
  } catch (err: any) {
    if (err !== "cancel") {
      handleError(err, "批量删除失败");
    }
  } finally {
    batchDeleting.value = false;
  }
}

onMounted(() => { fetchTemplates(); });
</script>

<template>
  <div class="page">
    <h2>模板管理</h2>

    <div style="display:flex;gap:12px;margin:16px 0;align-items:center">
      <el-button
        type="danger"
        :disabled="selectedTemplates.length === 0"
        :loading="batchDeleting"
        style="margin-left:auto"
        @click="batchDelete"
      >
        批量删除 ({{ selectedTemplates.length }})
      </el-button>
    </div>

    <el-table :data="templates" stripe @selection-change="handleSelectionChange">
      <el-table-column type="selection" width="50" />
      <el-table-column prop="name" label="模板名称" min-width="180" />
      <el-table-column prop="category" label="分类" width="100" />
      <el-table-column prop="usage_count" label="使用次数" width="100" />
      <el-table-column label="状态" width="80">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'info'" size="small">{{ row.is_active ? '启用' : '停用' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="220" fixed="right">
        <template #default="{ row }">
          <el-button size="small" text type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button size="small" :type="row.is_active ? 'warning' : 'success'" @click="toggleTemplate(row.id)">
            {{ row.is_active ? '停用' : '启用' }}
          </el-button>
          <el-button size="small" text type="danger" :loading="deleting === row.id" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 编辑对话框 -->
    <el-dialog v-model="editVisible" title="编辑模板" width="480px">
      <el-form :model="editForm" label-width="80px">
        <el-form-item label="模板名称">
          <el-input v-model="editForm.name" />
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="editForm.category" style="width:100%">
            <el-option v-for="c in CATEGORIES" :key="c" :label="c" :value="c" />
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
