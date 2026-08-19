<script setup lang="ts">
import { useAuthStore } from "@/stores/auth";
import { useRouter, useRoute } from "vue-router";
import { computed } from "vue";
import AppLogo from "@/components/common/AppLogo.vue";
import ThemeToggle from "@/components/common/ThemeToggle.vue";

const auth = useAuthStore();
const router = useRouter();
const route = useRoute();

const isActive = (path: string) => route.path.startsWith(path);

const navItems = computed(() => {
  const items = [
    { to: "/", icon: "home", label: "首页", exact: true },
    { to: "/contracts", icon: "docs", label: "我的合同" },
    { to: "/contracts/upload", icon: "upload", label: "上传合同", exact: true },
    { to: "/templates", icon: "library", label: "模板库" },
    { to: "/ai-chat", icon: "chat", label: "AI 法律咨询" },
    { to: "/pricing", icon: "card", label: "套餐购买" },
    { to: "/orders", icon: "orders", label: "订单管理" },
    { to: "/analytics", icon: "chart", label: "数据看板" },
  ];
  if (auth.isAdmin) {
    items.push({ to: "/admin", icon: "admin", label: "管理后台" });
  }
  return items;
});

function handleLogout() {
  auth.logout();
  router.push("/login");
}
</script>

<template>
  <div class="app-layout">
    <!-- 侧边导航 -->
    <aside class="sidebar">
      <!-- Logo 区域 -->
      <div class="sidebar__brand" @click="router.push('/')">
        <AppLogo :size="36" :show-text="true" />
      </div>

      <!-- 导航菜单 -->
      <nav class="sidebar__nav">
        <router-link
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          class="nav-item"
          :class="{
            active: item.exact ? route.path === item.to : isActive(item.to) && (item.label !== '我的合同' || route.path !== '/contracts/upload'),
          }"
        >
          <svg class="nav-icon" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <!-- 首页 -->
            <template v-if="item.icon === 'home'">
              <path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>
              <polyline points="9 22 9 12 15 12 15 22"/>
            </template>
            <!-- 合同列表 -->
            <template v-if="item.icon === 'docs'">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
              <polyline points="14 2 14 8 20 8"/>
              <line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><polyline points="10 9 9 9 8 9"/>
            </template>
            <!-- 上传 -->
            <template v-if="item.icon === 'upload'">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
              <polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/>
            </template>
            <!-- 模板库 -->
            <template v-if="item.icon === 'library'">
              <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/>
              <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>
            </template>
            <!-- AI 对话 -->
            <template v-if="item.icon === 'chat'">
              <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
            </template>
            <!-- 套餐 -->
            <template v-if="item.icon === 'card'">
              <rect x="1" y="4" width="22" height="16" rx="2" ry="2"/>
              <line x1="1" y1="10" x2="23" y2="10"/>
            </template>
            <!-- 订单 -->
            <template v-if="item.icon === 'orders'">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
              <polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>
            </template>
            <!-- 数据看板 -->
            <template v-if="item.icon === 'chart'">
              <line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>
            </template>
            <!-- 管理后台 -->
            <template v-if="item.icon === 'admin'">
              <circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>
            </template>
          </svg>
          <span class="nav-label">{{ item.label }}</span>
        </router-link>
      </nav>

      <!-- 底部：主题切换 + 用户信息 -->
      <div class="sidebar__footer">
        <ThemeToggle />
        <div class="user-block" @click="router.push('/profile')">
          <div class="user-avatar">{{ (auth.user?.nickname || auth.user?.username || '?')[0].toUpperCase() }}</div>
          <div class="user-meta">
            <div class="user-name">{{ auth.user?.nickname || auth.user?.username }}</div>
            <div class="user-plan">{{ auth.user?.role === 'admin' ? '管理员' : '普通用户' }}</div>
          </div>
          <button class="logout-icon" @click.stop="handleLogout" title="退出登录">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/>
            </svg>
          </button>
        </div>
      </div>
    </aside>

    <!-- 主内容区 -->
    <main class="main-content">
      <router-view v-slot="{ Component }">
        <transition name="page-fade" mode="out-in">
          <component :is="Component" />
        </transition>
      </router-view>
    </main>
  </div>
</template>

<style scoped>
/* ═══ 布局 ═══ */
.app-layout {
  display: flex;
  height: 100vh;
  overflow: hidden;
}

/* ═══ 侧边栏 ═══ */
.sidebar {
  width: var(--sidebar-width);
  background: var(--color-bg-sidebar);
  color: var(--color-text-sidebar);
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  border-right: 1px solid var(--color-sidebar-border);
  transition: background-color 0.3s, border-color 0.3s;
}

/* ── Logo ── */
.sidebar__brand {
  padding: 22px 24px;
  cursor: pointer;
  border-bottom: 1px solid var(--color-sidebar-border);
  transition: border-color 0.3s;
}

/* ── 导航 ── */
.sidebar__nav {
  flex: 1;
  padding: 8px 0;
  overflow-y: auto;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 24px;
  margin: 2px 12px;
  color: var(--color-text-sidebar);
  text-decoration: none;
  font-size: 14px;
  font-weight: 500;
  border-radius: var(--radius-md);
  transition: all 0.2s;
  position: relative;
}

.nav-item:hover {
  background: var(--color-bg-sidebar-hover);
  color: var(--color-text-sidebar-active);
}

.nav-item.active {
  background: var(--color-bg-sidebar-active);
  color: var(--color-accent);
  font-weight: 600;
  box-shadow: 0 1px 3px var(--color-shadow);
}

.nav-item.active::before {
  content: '';
  position: absolute;
  left: 0;
  top: 50%;
  transform: translateY(-50%);
  width: 3px;
  height: 20px;
  background: var(--color-accent);
  border-radius: 0 3px 3px 0;
}

.nav-icon {
  flex-shrink: 0;
  opacity: 0.7;
  transition: opacity 0.2s;
}

.nav-item.active .nav-icon {
  opacity: 1;
}

.nav-label {
  white-space: nowrap;
}

/* ── 底部 ── */
.sidebar__footer {
  padding: 12px;
  border-top: 1px solid var(--color-sidebar-border);
  display: flex;
  flex-direction: column;
  gap: 8px;
  transition: border-color 0.3s;
}

.user-block {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: background 0.2s;
}

.user-block:hover {
  background: var(--color-bg-sidebar-hover);
}

.user-avatar {
  width: 34px;
  height: 34px;
  border-radius: var(--radius-sm);
  background: linear-gradient(135deg, var(--color-accent), var(--color-accent-hover));
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 15px;
  flex-shrink: 0;
}

.user-meta {
  flex: 1;
  min-width: 0;
}

.user-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-text-sidebar-active);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-plan {
  font-size: 11px;
  opacity: 0.6;
}

.logout-icon {
  width: 30px;
  height: 30px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  background: transparent;
  color: var(--color-text-sidebar);
  cursor: pointer;
  border-radius: var(--radius-sm);
  transition: all 0.2s;
  flex-shrink: 0;
}

.logout-icon:hover {
  background: var(--color-bg-sidebar-hover);
  color: var(--color-danger);
}

/* ═══ 主内容区 ═══ */
.main-content {
  flex: 1;
  min-width: 0;
  overflow-x: auto;
  overflow-y: auto;
  background: var(--color-bg-page);
  transition: background-color 0.3s;
}

/* ── 页面切换动画 ── */
.page-fade-enter-active,
.page-fade-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.page-fade-enter-from {
  opacity: 0;
  transform: translateY(8px);
}

.page-fade-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}
</style>
