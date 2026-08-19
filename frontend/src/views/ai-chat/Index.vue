<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, nextTick, watch } from "vue";
import { useRoute } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import request from "@/api/request";
import { Delete, Plus, ChatDotRound, User, Document, Suitcase, House, Star, MagicStick } from "@element-plus/icons-vue";

interface Session { id: string; title: string; created_at: string; }
interface Msg { id: string; role: string; content: string; rating: string | null; }

const route = useRoute();
const sessions = ref<Session[]>([]);
const messages = ref<Msg[]>([]);
const currentSessionId = ref<string | null>(null);
const input = ref("");
const loading = ref(false);
const chatting = ref(false);
const chatBox = ref<HTMLElement | any>(null);
const abortCtrl = ref<AbortController | null>(null);

const quickQuestions = [
  { icon: House, text: "租房合同有哪些注意事项？" },
  { icon: Suitcase, text: "劳动合同纠纷怎么处理？" },
  { icon: Document, text: "借款协议怎么写才有效？" },
  { icon: Star, text: "交通事故责任如何划分？" },
];

function formatDate(dateStr: string): string {
  const date = new Date(dateStr);
  const now = new Date();
  const diff = now.getTime() - date.getTime();
  const days = Math.floor(diff / (1000 * 60 * 60 * 24));
  if (days === 0) return "今天";
  if (days === 1) return "昨天";
  if (days < 7) return `${days}天前`;
  return date.toLocaleDateString("zh-CN");
}

function useQuickQuestion(q: string) {
  input.value = q;
}

onBeforeUnmount(() => { abortCtrl.value?.abort(); });

async function tryRefreshToken(): Promise<string | null> {
  const refreshToken = localStorage.getItem("refresh_token");
  if (!refreshToken) return null;
  try {
    const resp = await fetch("/api/v1/auth/refresh", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
    if (!resp.ok) return null;
    const envelope = await resp.json();
    const tokenData = envelope.data || envelope;
    localStorage.setItem("access_token", tokenData.access_token);
    localStorage.setItem("refresh_token", tokenData.refresh_token);
    return tokenData.access_token;
  } catch {
    return null;
  }
}

async function sseFetchWithRetry(url: string, body: any, signal: AbortSignal): Promise<Response> {
  let token = localStorage.getItem("access_token");
  const doFetch = (tk: string) =>
    fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "Authorization": `Bearer ${tk}` },
      body: JSON.stringify(body),
      signal,
    });

  let resp = await doFetch(token || "");
  if (resp.status === 401) {
    const newToken = await tryRefreshToken();
    if (newToken) {
      token = newToken;
      resp = await doFetch(token);
    }
  }
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp;
}

async function fetchSessions() {
  const { data } = await request.get("/ai-chat/sessions");
  sessions.value = data as any;
}

function processSSEBuffer(buf: string, append: (t: string) => void) {
  for (const line of buf.split("\n")) {
    if (line.startsWith("data: ")) {
      const text = line.slice(6);
      if (text !== "[DONE]") append(text);
    }
  }
}

async function createSession() {
  const { data } = await request.post("/ai-chat/sessions", { title: "新对话" });
  const s = data as any;
  sessions.value.unshift(s);
  selectSession(s.id);
}

async function selectSession(id: string) {
  currentSessionId.value = id;
  const { data } = await request.get(`/ai-chat/sessions/${id}/messages`);
  messages.value = data as any;
  nextTick(() => { const el = chatBox.value?.$el || chatBox.value; if (el) el.scrollTop = el.scrollHeight; });
}

async function sendMessage() {
  const content = input.value.trim();
  if (!content || !currentSessionId.value || chatting.value) return;
  chatting.value = true;
  messages.value.push({ id: "temp-user", role: "user", content, rating: null });
  messages.value.push({ id: "temp-ai", role: "assistant", content: "", rating: null });
  input.value = "";
  nextTick(() => { const el = chatBox.value?.$el || chatBox.value; if (el) el.scrollTop = el.scrollHeight; });

  abortCtrl.value?.abort();
  abortCtrl.value = new AbortController();
  try {
    const resp = await sseFetchWithRetry(
      `/api/v1/ai-chat/sessions/${currentSessionId.value}/messages`,
      { content },
      abortCtrl.value.signal,
    );
    const reader = resp.body!.getReader();
    const decoder = new TextDecoder();
    let aiContent = "";
    let buffer = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) {
        if (buffer) processSSEBuffer(buffer, (t) => { aiContent += t; });
        break;
      }
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";
      for (const line of lines) {
        if (line.startsWith("data: ")) {
          const text = line.slice(6);
          if (text === "[DONE]") continue;
          aiContent += text;
          const lastMsg = messages.value[messages.value.length - 1];
          if (lastMsg?.role === "assistant") lastMsg.content = aiContent;
        }
      }
    }
  } catch (e: any) {
    if (e.name === "AbortError") return;
    const lastMsg = messages.value[messages.value.length - 1];
    if (lastMsg?.role === "assistant" && !lastMsg.content) lastMsg.content = "[AI 服务暂不可用]";
  }
  chatting.value = false;
  fetchSessions();
}

async function rate(msg: Msg, rating: string) {
  await request.post(`/ai-chat/messages/${msg.id}/rate`, { rating });
  ElMessage.success(rating === "useful" ? "感谢反馈！" : "已记录");
}

async function deleteSession(sessionId: string, event: Event) {
  event.stopPropagation();
  try {
    await ElMessageBox.confirm("确定要删除这个对话吗？删除后无法恢复。", "确认删除", {
      type: "warning",
      confirmButtonText: "删除",
      cancelButtonText: "取消",
    });
  } catch {
    return;
  }
  try {
    await request.delete(`/ai-chat/sessions/${sessionId}`);
    ElMessage.success("删除成功");
    if (currentSessionId.value === sessionId) {
      currentSessionId.value = null;
      messages.value = [];
    }
    await fetchSessions();
  } catch {
    ElMessage.error("删除失败");
  }
}

watch(() => route.params.sessionId, (id) => { if (id && typeof id === "string") selectSession(id); });

onMounted(fetchSessions);
</script>

<template>
  <div class="chat-layout">
    <aside class="chat-sidebar">
      <div class="sidebar-header">
        <div class="sidebar-logo">
          <div class="logo-icon">
            <el-icon :size="20"><MagicStick /></el-icon>
          </div>
          <div class="logo-text">
            <h3>法律 AI 助手</h3>
            <span>智能法律咨询</span>
          </div>
        </div>
      </div>

      <button class="new-chat-btn" @click="createSession">
        <el-icon><Plus /></el-icon>
        <span>新建对话</span>
      </button>

      <div class="session-list-wrapper">
        <div class="session-group-label">最近对话</div>
        <div class="session-list">
          <div
            v-for="s in sessions" :key="s.id"
            class="session-item"
            :class="{ active: s.id === currentSessionId }"
            @click="selectSession(s.id)"
          >
            <div class="session-icon">
              <el-icon :size="16"><ChatDotRound /></el-icon>
            </div>
            <div class="session-info">
              <span class="session-title">{{ s.title }}</span>
              <span class="session-date">{{ formatDate(s.created_at) }}</span>
            </div>
            <button
              class="session-delete"
              @click="deleteSession(s.id, $event)"
              title="删除对话"
            >
              <el-icon :size="14"><Delete /></el-icon>
            </button>
          </div>
          <div v-if="sessions.length === 0" class="session-empty">
            <p>暂无对话记录</p>
            <p class="hint">点击上方按钮开始咨询</p>
          </div>
        </div>
      </div>
    </aside>

    <main class="chat-main">
      <div class="chat-messages" ref="chatBox">
        <div v-if="!currentSessionId" class="chat-empty">
          <div class="empty-illustration">
            <div class="empty-icon-wrapper">
              <el-icon :size="48"><MagicStick /></el-icon>
            </div>
          </div>
          <h2 class="empty-title">AI 法律咨询助手</h2>
          <p class="empty-desc">专业的法律问题解答，为您提供可靠的法律建议</p>

          <div class="quick-questions">
            <div class="quick-title">
              <el-icon :size="14"><Star /></el-icon>
              <span>常见问题</span>
            </div>
            <div class="quick-grid">
              <button
                v-for="(q, idx) in quickQuestions"
                :key="idx"
                class="quick-card"
                @click="createSession().then(() => useQuickQuestion(q.text))"
              >
                <div class="quick-icon">
                  <el-icon :size="20"><component :is="q.icon" /></el-icon>
                </div>
                <span>{{ q.text }}</span>
              </button>
            </div>
          </div>

          <p class="disclaimer">
            <el-icon :size="12"><Star /></el-icon>
            AI 生成内容仅供参考，不构成法律意见
          </p>
        </div>

        <div v-else class="messages-container">
          <div v-for="m in messages" :key="m.id" :class="['message', `message--${m.role}`]">
            <div class="message-avatar">
              <template v-if="m.role === 'user'">
                <el-icon :size="18"><User /></el-icon>
              </template>
              <template v-else>
                <el-icon :size="18"><MagicStick /></el-icon>
              </template>
            </div>
            <div class="message-body">
              <div class="message-label" v-if="m.role === 'assistant'">法律 AI 助手</div>
              <div class="message-content">{{ m.content || (m.id === 'temp-ai' ? '正在思考中...' : '...') }}</div>
              <div v-if="m.role === 'assistant' && m.id !== 'temp-ai' && m.content" class="message-actions">
                <button class="action-btn" :class="{ active: m.rating === 'useful' }" @click="rate(m, 'useful')">
                  <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M7 10v12M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H7V10l4.34-8.68a1.5 1.5 0 0 1 2.66.56Z"/>
                  </svg>
                  <span>有帮助</span>
                </button>
                <button class="action-btn" :class="{ active: m.rating === 'useless' }" @click="rate(m, 'useless')">
                  <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M17 14V2M9 18.12 10 14H4.17a2 2 0 0 1-1.92-2.56l2.33-8A2 2 0 0 1 6.5 2H17v12l-4.34 8.68a1.5 1.5 0 0 1-2.66-.56Z"/>
                  </svg>
                  <span>没帮助</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="chat-input-wrapper" v-if="currentSessionId">
        <div class="chat-input-container">
          <div class="input-area">
            <el-input
              v-model="input"
              type="textarea"
              :rows="1"
              :autosize="{ minRows: 1, maxRows: 4 }"
              placeholder="输入您的法律问题..."
              @keyup.enter.exact.prevent="sendMessage"
              :disabled="chatting"
              class="chat-textarea"
            />
          </div>
          <div class="input-actions">
            <span class="input-hint">按 Enter 发送，Shift + Enter 换行</span>
            <button class="send-btn" :class="{ loading: chatting }" :disabled="chatting || !input.trim()" @click="sendMessage">
              <template v-if="chatting">
                <el-icon class="loading-icon"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg></el-icon>
              </template>
              <template v-else>
                <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M22 2 11 13M22 2l-7 20-4-9-9-4 20-7z"/>
                </svg>
              </template>
              <span>{{ chatting ? '发送中' : '发送' }}</span>
            </button>
          </div>
        </div>
      </div>
    </main>
  </div>
</template>

<style scoped>
.chat-layout {
  display: flex;
  height: calc(100vh - 64px);
  background: var(--color-bg-page);
}

/* ═══ 侧边栏 ═══ */
.chat-sidebar {
  width: 280px;
  display: flex;
  flex-direction: column;
  border-right: 1px solid var(--color-border);
  background: var(--color-bg-card);
  flex-shrink: 0;
}

.sidebar-header {
  padding: 20px 20px 16px;
  border-bottom: 1px solid var(--color-border-light);
}

.sidebar-logo {
  display: flex;
  align-items: center;
  gap: 12px;
}

.logo-icon {
  width: 40px;
  height: 40px;
  border-radius: var(--radius-md);
  background: var(--gradient-accent);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  box-shadow: 0 4px 12px var(--color-shadow);
}

.logo-text h3 {
  margin: 0;
  font-family: 'Noto Serif SC', serif;
  font-size: 16px;
  font-weight: 600;
  color: var(--color-text-primary);
  line-height: 1.3;
}

.logo-text span {
  font-size: 12px;
  color: var(--color-text-muted);
}

.new-chat-btn {
  margin: 16px;
  padding: 12px 16px;
  border: none;
  border-radius: var(--radius-md);
  background: var(--gradient-accent);
  color: #fff;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  transition: all 0.2s ease;
  box-shadow: 0 2px 8px var(--color-shadow);
}

.new-chat-btn:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px var(--color-shadow-lg);
}

.new-chat-btn:active {
  transform: translateY(0);
}

.session-list-wrapper {
  flex: 1;
  overflow-y: auto;
  padding: 0 12px 16px;
}

.session-group-label {
  padding: 8px 8px 8px;
  font-size: 12px;
  font-weight: 500;
  color: var(--color-text-muted);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.session-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.session-item {
  padding: 10px 12px;
  cursor: pointer;
  border-radius: var(--radius-sm);
  transition: all 0.15s ease;
  display: flex;
  align-items: center;
  gap: 10px;
  position: relative;
}

.session-item:hover {
  background: var(--color-bg-page);
}

.session-item.active {
  background: var(--color-accent-light);
}

.session-item.active .session-icon {
  color: var(--color-accent);
}

.session-icon {
  width: 28px;
  height: 28px;
  border-radius: var(--radius-sm);
  background: var(--color-bg-page);
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--color-text-secondary);
  flex-shrink: 0;
  transition: all 0.15s ease;
}

.session-item.active .session-icon {
  background: rgba(200, 169, 110, 0.15);
}

.session-info {
  flex: 1;
  min-width: 0;
}

.session-title {
  font-size: 13px;
  font-weight: 500;
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--color-text-primary);
  line-height: 1.4;
}

.session-date {
  font-size: 11px;
  color: var(--color-text-muted);
  margin-top: 2px;
}

.session-delete {
  width: 24px;
  height: 24px;
  border: none;
  background: transparent;
  color: var(--color-text-muted);
  cursor: pointer;
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  opacity: 0;
  transition: all 0.15s ease;
  flex-shrink: 0;
}

.session-item:hover .session-delete {
  opacity: 1;
}

.session-delete:hover {
  background: var(--color-danger);
  color: #fff;
}

.session-empty {
  padding: 40px 20px;
  text-align: center;
}

.session-empty p {
  margin: 0;
  font-size: 13px;
  color: var(--color-text-secondary);
}

.session-empty .hint {
  font-size: 12px;
  color: var(--color-text-muted);
  margin-top: 4px;
}

/* ═══ 主聊天区域 ═══ */
.chat-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 0;
}

/* ═══ 空状态 ═══ */
.chat-empty {
  max-width: 720px;
  margin: 0 auto;
  padding: 80px 40px 40px;
  text-align: center;
}

.empty-illustration {
  margin-bottom: 24px;
}

.empty-icon-wrapper {
  width: 88px;
  height: 88px;
  margin: 0 auto;
  border-radius: 50%;
  background: var(--gradient-accent);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  box-shadow: 0 8px 32px var(--color-shadow-lg);
  position: relative;
}

.empty-icon-wrapper::before {
  content: '';
  position: absolute;
  inset: -4px;
  border-radius: 50%;
  border: 2px solid var(--color-accent-light);
}

.empty-title {
  font-family: 'Noto Serif SC', serif;
  font-size: 28px;
  font-weight: 600;
  color: var(--color-text-primary);
  margin: 0 0 8px;
}

.empty-desc {
  font-size: 15px;
  color: var(--color-text-secondary);
  margin: 0 0 40px;
}

.quick-questions {
  text-align: left;
  margin-bottom: 40px;
}

.quick-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 500;
  color: var(--color-text-secondary);
  margin-bottom: 12px;
  justify-content: center;
}

.quick-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
}

.quick-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-bg-card);
  cursor: pointer;
  transition: all 0.2s ease;
  text-align: left;
}

.quick-card:hover {
  border-color: var(--color-accent);
  transform: translateY(-2px);
  box-shadow: 0 4px 12px var(--color-shadow);
}

.quick-icon {
  width: 40px;
  height: 40px;
  border-radius: var(--radius-sm);
  background: var(--color-accent-light);
  color: var(--color-accent);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.quick-card span {
  font-size: 13px;
  color: var(--color-text-primary);
  font-weight: 400;
  line-height: 1.5;
}

.disclaimer {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--color-text-muted);
  padding: 8px 16px;
  background: var(--color-bg-card);
  border-radius: 20px;
  border: 1px solid var(--color-border);
}

/* ═══ 消息列表 ═══ */
.messages-container {
  max-width: 880px;
  margin: 0 auto;
  padding: 32px 40px;
}

.message {
  display: flex;
  gap: 14px;
  margin-bottom: 28px;
}

.message--user {
  flex-direction: row-reverse;
}

.message-avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.message--assistant .message-avatar {
  background: var(--gradient-accent);
  color: #fff;
  box-shadow: 0 2px 8px var(--color-shadow);
}

.message--user .message-avatar {
  background: var(--color-primary);
  color: #fff;
}

.message-body {
  max-width: calc(100% - 50px);
  min-width: 0;
}

.message-label {
  font-size: 12px;
  font-weight: 500;
  color: var(--color-text-secondary);
  margin-bottom: 6px;
  padding-left: 4px;
}

.message-content {
  padding: 14px 18px;
  line-height: 1.7;
  font-size: 14px;
  white-space: pre-wrap;
  word-break: break-word;
}

.message--assistant .message-content {
  background: var(--color-bg-card);
  border: 1px solid var(--color-border);
  border-radius: 4px 14px 14px 14px;
  color: var(--color-text-primary);
}

.message--user .message-content {
  background: var(--color-accent);
  color: #fff;
  border-radius: 14px 4px 14px 14px;
  box-shadow: 0 2px 8px var(--color-shadow);
}

.message-actions {
  display: flex;
  gap: 4px;
  margin-top: 8px;
  padding-left: 4px;
}

.action-btn {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border: 1px solid var(--color-border);
  background: var(--color-bg-card);
  color: var(--color-text-muted);
  font-size: 12px;
  border-radius: 16px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.action-btn:hover {
  color: var(--color-text-secondary);
  border-color: var(--color-border-light);
}

.action-btn.active {
  color: var(--color-accent);
  border-color: var(--color-accent-light);
  background: var(--color-accent-light);
}

/* ═══ 输入区域 ═══ */
.chat-input-wrapper {
  padding: 16px 24px 24px;
  border-top: 1px solid var(--color-border-light);
  background: var(--color-bg-page);
}

.chat-input-container {
  max-width: 880px;
  margin: 0 auto;
  background: var(--color-bg-card);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: 0 2px 12px var(--color-shadow);
  overflow: hidden;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.chat-input-container:focus-within {
  border-color: var(--color-accent);
  box-shadow: 0 0 0 3px var(--color-accent-light), 0 2px 12px var(--color-shadow);
}

.input-area {
  padding: 12px 16px 4px;
}

.chat-textarea :deep(.el-textarea__inner) {
  border: none !important;
  box-shadow: none !important;
  background: transparent !important;
  font-size: 14px;
  line-height: 1.6;
  resize: none;
  padding: 0;
  max-height: 120px;
}

.chat-textarea :deep(.el-textarea__inner:focus) {
  border: none !important;
  box-shadow: none !important;
}

.input-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 4px 12px 12px;
}

.input-hint {
  font-size: 12px;
  color: var(--color-text-muted);
}

.send-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 18px;
  border: none;
  border-radius: var(--radius-sm);
  background: var(--gradient-accent);
  color: #fff;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}

.send-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px var(--color-shadow);
}

.send-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.send-btn.loading .loading-icon {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

/* ═══ 滚动条美化 ═══ */
.session-list-wrapper::-webkit-scrollbar,
.chat-messages::-webkit-scrollbar {
  width: 6px;
}

.session-list-wrapper::-webkit-scrollbar-track,
.chat-messages::-webkit-scrollbar-track {
  background: transparent;
}

.session-list-wrapper::-webkit-scrollbar-thumb,
.chat-messages::-webkit-scrollbar-thumb {
  background: var(--color-border);
  border-radius: 3px;
}

.session-list-wrapper::-webkit-scrollbar-thumb:hover,
.chat-messages::-webkit-scrollbar-thumb:hover {
  background: var(--color-text-muted);
}

/* ═══ 响应式 ═══ */
@media (max-width: 768px) {
  .chat-sidebar {
    position: fixed;
    left: 0;
    top: 64px;
    bottom: 0;
    z-index: 100;
    transform: translateX(-100%);
    transition: transform 0.3s ease;
  }

  .chat-sidebar.open {
    transform: translateX(0);
  }

  .quick-grid {
    grid-template-columns: 1fr;
  }

  .messages-container {
    padding: 20px 16px;
  }

  .chat-empty {
    padding: 40px 20px 20px;
  }

  .empty-title {
    font-size: 22px;
  }
}
</style>
