<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { listTemplates, oneClickReview } from "@/api/templates";
import request from "@/api/request";
import type { TemplateResponse } from "@/api/templates";

const router = useRouter();
const templates = ref<TemplateResponse[]>([]);
const loading = ref(true);
const categories = ref<string[]>([]);
const activeCategory = ref("");
const search = ref("");
const previewVisible = ref(false);
const previewItem = ref<TemplateResponse | null>(null);

async function fetchTemplates() {
  loading.value = true;
  try {
    const params: Record<string, string> = {};
    if (activeCategory.value) params.category = activeCategory.value;
    if (search.value) params.search = search.value;
    const { data } = await listTemplates(activeCategory.value || undefined, search.value || undefined);
    templates.value = data.items;
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.message || "加载模板失败");
  }
  loading.value = false;
}

async function fetchCategories() {
  try {
    const { data } = await request.get("/templates/categories");
    categories.value = (data as any).map((c: any) => c.value);
  } catch { /* 非关键 */ }
}

function openPreview(t: TemplateResponse) { previewItem.value = t; previewVisible.value = true; }

async function handleOneClickReview(t: TemplateResponse) {
  try {
    const data = await oneClickReview(t.id);
    router.push(`/contracts/${(data as any).id}`);
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.message || "操作失败");
  }
}

onMounted(() => { fetchCategories(); fetchTemplates(); });
</script>

<template>
  <div class="page">
    <h2>合同模板库</h2>
    <p class="hint">选择模板，一键生成合同并上传审核（模板使用不占用额度）</p>

    <div class="filters">
      <el-radio-group v-model="activeCategory" @change="fetchTemplates">
        <el-radio-button value="">全部</el-radio-button>
        <el-radio-button v-for="c in categories" :key="c" :value="c">{{ c }}</el-radio-button>
      </el-radio-group>
      <el-input v-model="search" placeholder="搜索模板名称" clearable style="width:220px;margin-left:16px"
        @clear="fetchTemplates" @keyup.enter="fetchTemplates" />
    </div>

    <el-row :gutter="20" v-loading="loading" style="margin-top:20px">
      <el-col :span="8" v-for="t in templates" :key="t.id" style="margin-bottom:20px">
        <el-card shadow="hover">
          <template #header>
            <div style="display:flex;justify-content:space-between;align-items:center">
              <span style="font-weight:600">{{ t.name }}</span>
              <el-tag size="small">{{ t.category }}</el-tag>
            </div>
          </template>
          <p style="color:#606266;font-size:13px;min-height:40px">{{ t.description || '暂无描述' }}</p>
          <div v-if="t.tips?.length" style="margin:12px 0;font-size:12px;color:#909399">
            <p v-for="(tip,i) in t.tips" :key="i" style="margin:4px 0">💡 {{ tip }}</p>
          </div>
          <div style="display:flex;gap:8px;margin-top:12px">
            <el-button size="small" @click="openPreview(t)">预览</el-button>
            <el-button type="primary" size="small" @click="handleOneClickReview(t)">一键审核</el-button>
          </div>
          <p style="font-size:11px;color:#c0c4cc;margin-top:8px">已使用 {{ t.usage_count }} 次</p>
        </el-card>
      </el-col>
    </el-row>

    <el-dialog v-model="previewVisible" :title="previewItem?.name" width="700px">
      <p style="color:#909399;font-size:13px;margin-bottom:12px">
        <el-tag size="small">{{ previewItem?.category }}</el-tag>
        已使用 {{ previewItem?.usage_count }} 次
      </p>
      <p style="color:#303133;line-height:1.8;margin-bottom:20px">{{ previewItem?.description }}</p>
      <div v-if="previewItem?.tips?.length" style="margin-top:16px;margin-bottom:20px">
        <h4>关键条款提示</h4>
        <p v-for="(tip,i) in previewItem!.tips" :key="i" style="margin:8px 0">💡 {{ tip }}</p>
      </div>
      <div v-if="previewItem?.content" style="margin-top:16px">
        <h4>合同正文范文</h4>
        <div class="content-preview">
          <pre>{{ previewItem.content }}</pre>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<style scoped>
.page { max-width: 1100px; margin: 0 auto; padding: 32px; }
.page h2 {
  margin-bottom: 8px;
  font-family: 'Noto Serif SC', serif;
  font-size: 24px;
  color: var(--color-text-primary);
}
.hint { color: var(--color-text-secondary); margin-bottom: 20px; }
.filters { display: flex; align-items: center; }
.content-preview {
  max-height: 360px;
  overflow-y: auto;
  background: var(--color-bg-page);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  padding: 16px;
}
.content-preview pre {
  white-space: pre-wrap;
  word-break: break-word;
  font-family: inherit;
  font-size: 13px;
  line-height: 1.8;
  margin: 0;
  color: var(--color-text-primary);
}
</style>
