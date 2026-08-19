<template>
  <div class="detail-page">
    <!-- 加载中 -->
    <el-skeleton v-if="loading" :rows="8" animated />

    <template v-else-if="contract">
      <!-- 头部 -->
      <div class="detail-page__header">
        <div>
          <h2>{{ contract.name }}</h2>
          <el-tag
            :type="statusColor"
            size="large"
            style="margin-left: 12px"
          >
            {{ statusLabel }}
          </el-tag>
        </div>
        <div class="detail-page__actions">
          <el-button
            v-if="contract.status === 'pending_review'"
            type="primary"
            :loading="startingReview"
            @click="handleStartReview"
          >
            开始 AI 审核
          </el-button>
          <el-button
            v-if="contract.status === 'reviewing'"
            type="warning"
            @click="router.push(`/contracts/${contractId}/review`)"
          >
            查看审核进度
          </el-button>
          <el-button
            v-if="contract.status === 'review_done'"
            type="success"
            @click="router.push(`/contracts/${contractId}/review`)"
          >
            查看审核结果
          </el-button>
          <el-button @click="handleExport('docx')">导出 Word</el-button>
          <el-button @click="handleExport('txt')">导出 TXT</el-button>
          <el-button @click="handleExport('pdf')">导出 PDF</el-button>
          <el-button type="danger" plain @click="handleDelete">删除</el-button>
        </div>
      </div>

      <!-- 元数据卡片 -->
      <el-card class="detail-card" shadow="hover">
        <template #header>
          <div class="card-header">
            <span>合同信息</span>
            <el-button size="small" @click="toggleEdit">
              {{ editing ? "取消" : "编辑" }}
            </el-button>
          </div>
        </template>

        <!-- 查看模式 -->
        <el-descriptions v-if="!editing" :column="2" border>
          <el-descriptions-item label="合同类型">{{ contract.type }}</el-descriptions-item>
          <el-descriptions-item label="对方名称">{{ contract.counterparty || "—" }}</el-descriptions-item>
          <el-descriptions-item label="合同金额">
            {{ formatAmount(contract.amount) }}
          </el-descriptions-item>
          <el-descriptions-item label="签署日期">
            {{ contract.signed_date ? new Date(contract.signed_date).toLocaleDateString("zh-CN") : "—" }}
          </el-descriptions-item>
          <el-descriptions-item label="备注" :span="2">
            {{ contract.note || "—" }}
          </el-descriptions-item>
          <el-descriptions-item label="创建时间">
            {{ new Date(contract.created_at).toLocaleString("zh-CN") }}
          </el-descriptions-item>
          <el-descriptions-item label="更新时间">
            {{ new Date(contract.updated_at).toLocaleString("zh-CN") }}
          </el-descriptions-item>
        </el-descriptions>

        <!-- 编辑模式 -->
        <el-form
          v-else
          ref="editFormRef"
          :model="editForm"
          label-width="90px"
        >
          <el-form-item label="合同名称">
            <el-input v-model="editForm.name" maxlength="255" />
          </el-form-item>
          <el-form-item label="合同类型">
            <el-select v-model="editForm.type" style="width: 100%">
              <el-option
                v-for="t in CONTRACT_TYPE_OPTIONS"
                :key="t"
                :label="t"
                :value="t"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="对方名称">
            <el-input v-model="editForm.counterparty" maxlength="255" />
          </el-form-item>
          <el-form-item label="合同金额">
            <el-input-number
              v-model="editForm.amount"
              :min="0"
              :precision="2"
              style="width: 100%"
            />
          </el-form-item>
          <el-form-item label="签署日期">
            <el-date-picker
              v-model="editForm.signed_date"
              type="date"
              value-format="YYYY-MM-DD"
              style="width: 100%"
            />
          </el-form-item>
          <el-form-item label="备注">
            <el-input
              v-model="editForm.note"
              type="textarea"
              :rows="2"
              maxlength="1000"
            />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="handleSave" :loading="saving">保存</el-button>
            <el-button @click="editing = false">取消</el-button>
          </el-form-item>
        </el-form>
      </el-card>

      <!-- 合同原文（可编辑） -->
      <el-card class="detail-card editor-card" shadow="hover">
        <template #header>
          <div class="editor-card__header">
            <span class="editor-card__title">📝 合同原文</span>
            <div class="editor-card__header-actions">
              <span class="editor-card__mode-tag">✏️ 编辑模式</span>
              <button
                class="editor-header-btn"
                @click="editor?.chain().focus().undo().run()"
                :disabled="!editor?.can().undo()"
                title="撤销"
              >↩ 撤销</button>
              <button
                class="editor-header-btn"
                @click="editor?.chain().focus().redo().run()"
                :disabled="!editor?.can().redo()"
                title="重做"
              >↪ 重做</button>
              <span class="editor-header-sep">|</span>
              <el-button size="small" :icon="DocumentCopy" @click="copyText">复制</el-button>
              <el-button size="small" type="primary" @click="handleSaveContent" :loading="savingContent">
                💾 保存修改
              </el-button>
            </div>
          </div>
        </template>
        <div v-if="contract.parsed_text" class="detail-page__editor">
          <!-- 格式工具栏 -->
          <div v-if="editor" class="editor-toolbar" :key="toolbarKey">
            <select
              class="editor-toolbar__select"
              :value="currentHeadingLevel"
              @change="setHeading(($event.target as HTMLSelectElement).value)"
            >
              <option value="">正文</option>
              <option value="1">标题 1</option>
              <option value="2">标题 2</option>
              <option value="3">标题 3</option>
            </select>
            <span class="editor-toolbar__sep">|</span>
            <button
              class="editor-toolbar__btn"
              @click="editor.chain().focus().toggleBold().run()"
              :class="{ 'is-active': editor.isActive('bold') }"
              title="加粗"
            ><b>B</b></button>
            <button
              class="editor-toolbar__btn"
              @click="editor.chain().focus().toggleItalic().run()"
              :class="{ 'is-active': editor.isActive('italic') }"
              title="斜体"
            ><i>I</i></button>
            <button
              class="editor-toolbar__btn"
              @click="editor.chain().focus().toggleUnderline().run()"
              :class="{ 'is-active': editor.isActive('underline') }"
              title="下划线"
            ><u>U</u></button>
            <button
              class="editor-toolbar__btn"
              @click="editor.chain().focus().toggleStrike().run()"
              :class="{ 'is-active': editor.isActive('strike') }"
              title="删除线"
            ><s>S</s></button>
            <span class="editor-toolbar__sep">|</span>
            <button
              class="editor-toolbar__btn"
              @click="editor.chain().focus().toggleBulletList().run()"
              :class="{ 'is-active': editor.isActive('bulletList') }"
              title="无序列表"
            >• 无序</button>
            <button
              class="editor-toolbar__btn"
              @click="editor.chain().focus().toggleOrderedList().run()"
              :class="{ 'is-active': editor.isActive('orderedList') }"
              title="有序列表"
            >1. 有序</button>
            <button
              class="editor-toolbar__btn"
              @click="toggleLink"
              :class="{ 'is-active': editor.isActive('link') }"
              title="插入链接"
            >🔗 链接</button>
            <span class="editor-toolbar__sep">|</span>
            <button
              class="editor-toolbar__btn"
              @click="editor.chain().focus().toggleHighlight().run()"
              :class="{ 'is-active': editor.isActive('highlight') }"
              title="高亮条款"
            >⟨⟩ 高亮条款</button>
          </div>
          <editor-content :editor="editor" class="contract-editor" />
        </div>
        <el-empty v-else :description="emptyText" />
      </el-card>
    </template>

    <!-- 删除确认 -->
    <el-dialog v-model="showDeleteDialog" title="确认删除" width="400px">
      <p>确定要删除这份合同吗？删除后无法恢复。</p>
      <template #footer>
        <el-button @click="showDeleteDialog = false">取消</el-button>
        <el-button type="danger" @click="confirmDelete" :loading="deleting">确认删除</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, reactive, watch } from "vue";
import { useRoute, useRouter, onBeforeRouteLeave } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import type { FormInstance } from "element-plus";
import { DocumentCopy } from "@element-plus/icons-vue";
import { useEditor, EditorContent } from "@tiptap/vue-3";
import StarterKit from "@tiptap/starter-kit";
import Underline from "@tiptap/extension-underline";
import LinkExtension from "@tiptap/extension-link";
import Highlight from "@tiptap/extension-highlight";
import { TextStyle } from "@tiptap/extension-text-style";
import { useContractStore } from "@/stores/contract";
import { useReviewStore } from "@/stores/review";
import { useContractFormatter } from "@/composables/useContractFormatter";
import {
  CONTRACT_STATUS_LABELS,
  CONTRACT_STATUS_COLORS,
  CONTRACT_TYPE_OPTIONS,
} from "@/types/contract";
import type { ContractStatus, ContractUpdatePayload } from "@/types/contract";
import { exportContract } from "@/api/contract";

const route = useRoute();
const router = useRouter();
const store = useContractStore();
const reviewStore = useReviewStore();
const { formatContractText } = useContractFormatter();

const startingReview = ref(false);

/** 安全地从路由参数中提取合同 ID */
function getContractId(): string {
  const id = route.params.id;
  return Array.isArray(id) ? id[0] : id;
}

const contractId = computed(getContractId);
const loading = ref(true);
const editing = ref(false);
const saving = ref(false);
const showDeleteDialog = ref(false);
const deleting = ref(false);
const editFormRef = ref<FormInstance>();

// 合同原文编辑状态
const savingContent = ref(false);
const contentDirty = ref(false);
const toolbarKey = ref(0);

// TipTap 编辑器
const editor = useEditor({
  content: "",
  extensions: [
    StarterKit.configure({
      heading: { levels: [1, 2, 3] },
      link: false,
      underline: false,
    }),
    Underline,
    LinkExtension.configure({
      openOnClick: false,
    }),
    Highlight,
    TextStyle,
  ],
  onUpdate: () => {
    contentDirty.value = true;
    toolbarKey.value++;
  },
  onSelectionUpdate: () => {
    toolbarKey.value++;
  },
});

// 同步编辑器内容的函数
function syncEditorContent(text: string | undefined | null) {
  if (contentDirty.value) return;
  if (text && editor.value) {
    const isHtml = text.trimStart().startsWith("<");
    const content = isHtml ? text : formatContractText(text);
    editor.value.commands.setContent(content, { emitUpdate: false });
    contentDirty.value = false;
  }
}

// 监听 contract 变化，仅在无未保存修改时同步编辑器内容
watch(
  () => store.currentContract?.parsed_text,
  (text) => {
    syncEditorContent(text);
  },
);

// 监听编辑器就绪状态，当编辑器创建完成后同步内容
watch(
  () => editor.value,
  (ed) => {
    if (ed) {
      syncEditorContent(store.currentContract?.parsed_text);
    }
  },
);

const contract = computed(() => store.currentContract);

const statusLabel = computed(() =>
  contract.value
    ? CONTRACT_STATUS_LABELS[contract.value.status as ContractStatus] || contract.value.status
    : "",
);
const statusColor = computed(() =>
  contract.value
    ? (CONTRACT_STATUS_COLORS[contract.value.status as ContractStatus] as
        | "info"
        | "warning"
        | "primary"
        | "success"
        | "danger") || "info"
    : "info",
);

const emptyText = computed(() => {
  if (!contract.value) return "";
  switch (contract.value.status) {
    case "pending_parse":
    case "parsing":
      return "合同正在解析中...";
    case "review_failed":
      return "合同解析失败，请重新上传";
    default:
      return "暂无解析文本";
  }
});

const editForm = reactive<ContractUpdatePayload>({
  name: "",
  type: "其他",
  counterparty: undefined,
  amount: undefined,
  signed_date: undefined,
  note: undefined,
});

/** 格式化金额显示（API 返回字符串，需 parseFloat 后再格式化） */
function formatAmount(amount: string | null): string {
  if (amount == null) return "—";
  const num = parseFloat(amount);
  if (isNaN(num)) return "—";
  return `¥${num.toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

// ── 生命周期 ──

onMounted(async () => {
  try {
    await store.fetchContract(contractId.value);
  } catch {
    ElMessage.error("合同不存在或无权访问");
    router.replace("/contracts");
  } finally {
    loading.value = false;
  }
});

// ── AI 审核 ──

async function handleStartReview() {
  startingReview.value = true;
  try {
    await reviewStore.startReview(contractId.value);
    ElMessage.success("AI 审核已启动");
    router.push(`/contracts/${contractId.value}/review`);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : "操作失败";
    ElMessage.error(msg);
  } finally {
    startingReview.value = false;
  }
}

// ── 编辑 ──

function toggleEdit() {
  if (editing.value) {
    editing.value = false;
    return;
  }
  if (contract.value) {
    editForm.name = contract.value.name;
    editForm.type = contract.value.type;
    editForm.counterparty = contract.value.counterparty ?? undefined;
    // API 返回 amount 为字符串，转为数字供 el-input-number 使用
    editForm.amount =
      contract.value.amount != null ? parseFloat(contract.value.amount) : undefined;
    editForm.signed_date = contract.value.signed_date ?? undefined;
    editForm.note = contract.value.note ?? undefined;
  }
  editing.value = true;
}

async function handleSave() {
  // 表单校验
  const valid = await editFormRef.value?.validate().catch(() => false);
  if (valid === false) return;

  saving.value = true;
  try {
    await store.updateContract(contractId.value, { ...editForm });
    editing.value = false;
    ElMessage.success("保存成功");
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : "保存失败";
    ElMessage.error(msg);
  } finally {
    saving.value = false;
  }
}

// ── 删除 ──

function handleDelete() {
  showDeleteDialog.value = true;
}

async function confirmDelete() {
  deleting.value = true;
  try {
    await store.deleteContract(contractId.value);
    ElMessage.success("已删除");
    router.replace("/contracts");
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : "删除失败";
    ElMessage.error(msg);
  } finally {
    deleting.value = false;
    showDeleteDialog.value = false;
  }
}

// ── 复制 ──

async function copyText() {
  // 优先复制编辑器当前内容，未编辑时回退到 store 的 parsed_text
  const text = editor.value?.getText() || contract.value?.parsed_text;
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
    ElMessage.success("已复制到剪贴板");
  } catch {
    ElMessage.warning("复制失败，请手动选择文本");
  }
}

// ── 编辑器工具栏辅助 ──

/** 当前光标所在的标题级别（用于 select 同步） */
const currentHeadingLevel = computed(() => {
  if (!editor.value) return "";
  if (editor.value.isActive("heading", { level: 1 })) return "1";
  if (editor.value.isActive("heading", { level: 2 })) return "2";
  if (editor.value.isActive("heading", { level: 3 })) return "3";
  return "";
});

function setHeading(level: string) {
  if (!editor.value) return;
  if (level === "") {
    editor.value.chain().focus().setParagraph().run();
  } else {
    const lv = parseInt(level, 10) as 1 | 2 | 3;
    editor.value.chain().focus().toggleHeading({ level: lv }).run();
  }
}

function toggleLink() {
  if (!editor.value) return;
  const previousUrl = editor.value.getAttributes("link").href as string | undefined;
  const url = window.prompt("链接地址", previousUrl || "");
  if (url === null) return;
  if (url === "") {
    editor.value.chain().focus().extendMarkRange("link").unsetLink().run();
  } else {
    // 自动补全协议
    const href = /^https?:\/\//.test(url) ? url : `https://${url}`;
    editor.value.chain().focus().extendMarkRange("link").setLink({ href }).run();
  }
}

// ── 导出 ──

async function handleExport(format: "txt" | "html" | "docx" | "pdf") {
  try {
    await exportContract(contractId.value, format);
    ElMessage.success("导出成功");
  } catch {
    ElMessage.error("导出失败");
  }
}

// ── 保存合同原文 ──

async function handleSaveContent() {
  if (!editor.value) return;
  const html = editor.value.getHTML();
  if (!html || html === "<p></p>") {
    ElMessage.warning("内容不能为空");
    return;
  }
  savingContent.value = true;
  try {
    const result = await store.updateContent(contractId.value, html);
    contentDirty.value = false;
    ElMessage.success(`已保存，版本 v${result.version}`);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : "保存失败";
    ElMessage.error(msg);
  } finally {
    savingContent.value = false;
  }
}

// ── 离开守卫 ──

onBeforeRouteLeave((_to, _from, next) => {
  if (contentDirty.value) {
    ElMessageBox.confirm(
      "合同原文有未保存的修改，确定要离开吗？",
      "提示",
      {
        confirmButtonText: "离开",
        cancelButtonText: "留下",
        type: "warning",
      },
    )
      .then(() => next())
      .catch(() => next(false));
  } else {
    next();
  }
});
</script>

<style scoped>
.detail-page {
  max-width: 900px;
  margin: 0 auto;
  padding: 32px;
}

.detail-page__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 24px;
}

.detail-page__header h2 {
  margin: 0;
  display: inline;
  font-family: 'Noto Serif SC', serif;
  font-size: 24px;
  color: var(--color-text-primary);
}

.detail-page__actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

.detail-card {
  margin-bottom: 16px;
}

.detail-card :deep(.el-card) {
  background: var(--color-bg-card);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  box-shadow: 0 2px 8px var(--color-shadow);
}

.detail-card :deep(.el-card__header) {
  border-bottom: 1px solid var(--color-border-light);
  color: var(--color-text-primary);
  font-weight: 600;
}

.detail-card :deep(.el-descriptions__label) {
  color: var(--color-text-secondary);
}

.detail-card :deep(.el-descriptions__content) {
  color: var(--color-text-primary);
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

/* ── 编辑器卡片头部 ── */
.editor-card :deep(.el-card__header) {
  padding: 0;
  background: var(--color-accent-light);
  border-bottom: 1px solid var(--color-border);
  border-radius: var(--radius-md) var(--radius-md) 0 0;
}

.editor-card__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;
}

.editor-card__title {
  font-weight: 600;
  font-size: 14px;
  color: var(--color-text-primary);
}

.editor-card__header-actions {
  display: flex;
  align-items: center;
  gap: 6px;
}

.editor-card__mode-tag {
  font-size: 11px;
  color: var(--color-success);
  margin-right: 8px;
}

.editor-header-btn {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 3px 8px;
  border: 1px solid var(--color-border);
  border-radius: 3px;
  background: var(--color-bg-card);
  color: var(--color-accent);
  font-size: 12px;
  cursor: pointer;
  transition: all 0.15s;
  white-space: nowrap;
}

.editor-header-btn:hover {
  border-color: var(--color-accent);
  color: var(--color-accent-hover);
}

.editor-header-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.editor-header-sep {
  color: var(--color-text-muted);
  margin: 0 2px;
}

.detail-page__editor {
  border: 1px solid var(--color-border);
  border-radius: 0 0 var(--radius-md) var(--radius-md);
  overflow: hidden;
  background: var(--color-bg-card);
}

.detail-page__editor :deep(.tiptap) {
  padding: 28px 32px;
  min-height: 300px;
  outline: none;
  color: #1a1a2e;
  font-family: 'Noto Serif SC', 'Source Han Serif SC', 'SimSun', '宋体', serif;
  font-size: 15px;
  line-height: 2;
  letter-spacing: 0.3px;
  background: #fffdf8;
  background-image: linear-gradient(to bottom, #fffdf8, #fdfaf0);
  box-shadow: inset 0 0 40px rgba(200, 169, 110, 0.05);
}

.detail-page__editor :deep(.tiptap) .contract-title,
.detail-page__editor :deep(.tiptap) h1 {
  font-size: 26px !important;
  font-weight: 700 !important;
  text-align: center !important;
  margin: 0 0 28px !important;
  color: #1a1a2e !important;
  letter-spacing: 6px !important;
  line-height: 1.4 !important;
  padding-bottom: 16px !important;
  border-bottom: 2px solid #C8A96E !important;
  font-family: 'Noto Serif SC', 'SimSun', serif !important;
}

.detail-page__editor :deep(.tiptap) .contract-section,
.detail-page__editor :deep(.tiptap) h2 {
  font-size: 17px !important;
  font-weight: 700 !important;
  margin: 28px 0 14px !important;
  color: #1a1a2e !important;
  line-height: 1.6 !important;
  padding: 6px 0 6px 12px !important;
  border-left: 4px solid #C8A96E !important;
  background: linear-gradient(to right, rgba(200, 169, 110, 0.08), transparent) !important;
  font-family: 'Noto Serif SC', 'SimSun', serif !important;
}

.detail-page__editor :deep(.tiptap) .contract-clause,
.detail-page__editor :deep(.tiptap) h3 {
  font-size: 15px !important;
  font-weight: 600 !important;
  margin: 18px 0 8px !important;
  color: #2a2a4e !important;
  line-height: 1.7 !important;
  font-family: 'Noto Serif SC', 'SimSun', serif !important;
}

.detail-page__editor :deep(.tiptap) .contract-paragraph,
.detail-page__editor :deep(.tiptap) p {
  margin: 0 0 10px !important;
  text-indent: 2em !important;
  text-align: justify !important;
  text-justify: inter-ideograph !important;
  color: #2a2a3e !important;
}

.detail-page__editor :deep(.tiptap) .contract-party-section {
  margin: 16px 0 24px !important;
  padding: 16px 20px !important;
  background: rgba(200, 169, 110, 0.06) !important;
  border: 1px solid rgba(200, 169, 110, 0.15) !important;
  border-radius: 6px !important;
}

.detail-page__editor :deep(.tiptap) .contract-ending {
  margin: 24px 0 8px !important;
  text-indent: 0 !important;
  font-weight: 500 !important;
  color: #1a1a2e !important;
}

.detail-page__editor :deep(.tiptap) ul,
.detail-page__editor :deep(.tiptap) ol {
  padding-left: 28px !important;
  margin: 0 0 10px !important;
}

.detail-page__editor :deep(.tiptap) li {
  margin: 6px 0 !important;
  line-height: 2 !important;
  color: #2a2a3e !important;
}

.detail-page__editor :deep(.tiptap) strong {
  color: #1a1a2e !important;
  font-weight: 600 !important;
}

.detail-page__editor :deep(.tiptap) mark {
  background-color: rgba(200, 169, 110, 0.35);
  padding: 1px 4px;
  border-radius: 3px;
}

.detail-page__editor :deep(.tiptap) a {
  color: #C8A96E;
  cursor: pointer;
  text-decoration: underline;
}

.detail-page__editor:focus-within {
  border-color: var(--color-accent);
}

/* ── 格式工具栏 ── */
.editor-toolbar {
  display: flex;
  align-items: center;
  gap: 3px;
  padding: 6px 12px;
  border-bottom: 1px solid var(--color-border);
  background: var(--color-bg-card);
  flex-wrap: wrap;
}

.editor-toolbar__sep {
  color: var(--color-border);
  margin: 0 2px;
  user-select: none;
}

.editor-toolbar__select {
  padding: 3px 6px;
  border: 1px solid var(--color-border);
  border-radius: 3px;
  font-size: 12px;
  background: var(--color-bg-card);
  color: var(--color-text-primary);
  cursor: pointer;
  outline: none;
}

.editor-toolbar__select:focus {
  border-color: var(--color-accent);
}

.editor-toolbar__btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 3px 8px;
  border: 1px solid var(--color-border);
  border-radius: 3px;
  background: var(--color-bg-card);
  color: var(--color-text-primary);
  font-size: 12px;
  cursor: pointer;
  transition: all 0.15s;
  white-space: nowrap;
}

.editor-toolbar__btn:hover {
  border-color: var(--color-accent);
  color: var(--color-accent);
}

.editor-toolbar__btn.is-active {
  background: var(--color-accent);
  color: #fff;
  border-color: var(--color-accent);
}
</style>
