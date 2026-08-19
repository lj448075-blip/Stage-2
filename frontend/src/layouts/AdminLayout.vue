<script setup lang="ts">
import { useAuthStore } from "@/stores/auth";
import { useRouter, useRoute } from "vue-router";
import AppLogo from "@/components/common/AppLogo.vue";
import ThemeToggle from "@/components/common/ThemeToggle.vue";

const auth = useAuthStore();
const router = useRouter();
const route = useRoute();

const isActive = (path: string) => route.path === path;

const navItems = [
  { to: "/admin", icon: "overview", label: "概览", exact: true },
  { to: "/admin/users", icon: "users", label: "用户管理" },
  { to: "/admin/contracts", icon: "docs", label: "合同管理" },
  { to: "/admin/templates", icon: "library", label: "模板管理" },
  { to: "/admin/orders", icon: "orders", label: "订单管理" },
];

function handleLogout() {
  auth.logout();
  router.push("/login");
}
</script>

<template>
  <div class="admin-layout">
    <aside class="admin-sidebar">
      <div class="sidebar__brand" @click="router.push('/')">
        <AppLogo :size="32" :show-text="true" />
      </div>

      <nav class="sidebar__nav">
        <router-link
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          class="nav-item"
          :class="{ active: item.exact ? route.path === item.to : isActive(item.to) }"
        >
          <svg class="nav-icon" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <!-- 概览 -->
            <template v-if="item.icon === 'overview'">
              <rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/>
              <rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>
            </template>
            <!-- 用户 -->
            <template v-if="item.icon === 'users'">
              <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>
              <path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>
            </template>
            <!-- 文档 -->
            <template v-if="item.icon === 'docs'">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
              <polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>
            </template>
            <!-- 模板 -->
            <template v-if="item.icon === 'library'">
              <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>
            </template>
            <!-- 订单 -->
            <template v-if="item.icon === 'orders'">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
              <polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>
            </template>
          </svg>
          <span class="nav-label">{{ item.label }}</span>
        </router-link>
      </nav>

      <div class="sidebar__footer">
        <div class="admin-badge">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
          </svg>
          管理员模式
        </div>
        <ThemeToggle />
        <router-link to="/" class="back-link">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <line x1="19" y1="12" x2="5" y2="12"/><polyline points="12 19 5 12 12 5"/>
          </svg>
          返回主站
        </router-link>
        <div class="user-block" @click="router.push('/profile')">
          <div class="user-avatar">{{ (auth.user?.nickname || auth.user?.username || '?')[0].toUpperCase() }}</div>
          <div class="user-meta">
            <div class="user-name">{{ auth.user?.nickname || auth.user?.username }}</div>
            <div class="user-role">管理员</div>
          </div>
          <button class="logout-icon" @click.stop="handleLogout" title="退出登录">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/>
            </svg>
          </button>
        </div>
      </div>
    </aside>

    <main class="admin-main">
      <router-view v-slot="{ Component }">
        <transition name="page-fade" mode="out-in">
          <component :is="Component" />
        </transition>
      </router-view>
    </main>
  </div>
</template>

<style scoped>
.admin-layout {
  display: flex;
  height: 100vh;
  overflow: hidden;
}

/* ═══ 侧边栏 ═══ */
.admin-sidebar {
  width: var(--sidebar-width);
  background: var(--color-bg-sidebar);
  color: var(--color-text-sidebar);
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  border-right: 1px solid var(--color-sidebar-border);
  transition: background-color 0.3s, border-color 0.3s;
}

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

.admin-badge {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-accent);
  background: var(--color-accent-light);
  border-radius: var(--radius-sm);
}

.back-link {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  color: var(--color-text-sidebar);
  text-decoration: none;
  font-size: 13px;
  border-radius: var(--radius-sm);
  transition: all 0.2s;
}

.back-link:hover {
  background: var(--color-bg-sidebar-hover);
  color: var(--color-text-sidebar-active);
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

.user-role {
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

/* ═══ 主内容 ═══ */
.admin-main {
  flex: 1;
  min-width: 0;
  overflow-x: auto;
  overflow-y: auto;
  background: var(--color-bg-page);
  transition: background-color 0.3s;
}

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
