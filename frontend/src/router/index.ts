import { createRouter, createWebHistory } from "vue-router";
import { useAuthStore } from "@/stores/auth";

const router = createRouter({
  history: createWebHistory(),
  routes: [
    // ── Auth（无侧边栏布局）──
    {
      path: "/login",
      name: "Login",
      component: () => import("@/views/auth/Login.vue"),
      meta: { guest: true },
    },
    {
      path: "/register",
      name: "Register",
      component: () => import("@/views/auth/Register.vue"),
      meta: { guest: true },
    },
    {
      path: "/forgot-password",
      name: "ForgotPassword",
      component: () => import("@/views/auth/ForgotPassword.vue"),
      meta: { guest: true },
    },
    {
      path: "/reset-password",
      name: "ResetPassword",
      component: () => import("@/views/auth/ResetPassword.vue"),
      meta: { guest: true },
    },

    // ── 管理后台（独立布局，无用户侧边栏）──
    {
      path: "/admin",
      component: () => import("@/layouts/AdminLayout.vue"),
      meta: { requiresAuth: true, requiresAdmin: true },
      children: [
        { path: "", name: "AdminOverview", component: () => import("@/views/admin/Overview.vue") },
        { path: "users", name: "AdminUsers", component: () => import("@/views/admin/Users.vue") },
        { path: "contracts", name: "AdminContracts", component: () => import("@/views/admin/Contracts.vue") },
        { path: "templates", name: "AdminTemplates", component: () => import("@/views/admin/Templates.vue") },
        { path: "orders", name: "AdminOrders", component: () => import("@/views/admin/Orders.vue") },
      ],
    },

    // ── 主应用（带用户侧边栏布局）──
    {
      path: "/",
      component: () => import("@/layouts/DefaultLayout.vue"),
      meta: { requiresAuth: true },
      children: [
        { path: "", name: "Dashboard", component: () => import("@/views/dashboard/Index.vue") },
        { path: "profile", name: "Profile", component: () => import("@/views/profile/Index.vue") },
        { path: "contracts", name: "ContractList", component: () => import("@/views/contracts/List.vue") },
        { path: "contracts/upload", name: "ContractUpload", component: () => import("@/views/contracts/Upload.vue") },
        { path: "contracts/:id", name: "ContractDetail", component: () => import("@/views/contracts/Detail.vue") },
        { path: "contracts/:id/review", name: "ReviewResult", component: () => import("@/views/contracts/Review.vue") },
        { path: "contracts/:id/revise", name: "ContractRevise", component: () => import("@/views/contracts/Revise.vue") },
        { path: "templates", name: "Templates", component: () => import("@/views/template/Index.vue") },
        { path: "pricing", name: "Pricing", component: () => import("@/views/pricing/Index.vue") },
        { path: "orders", name: "Orders", component: () => import("@/views/orders/Index.vue") },
        { path: "payment/result", name: "PaymentResult", component: () => import("@/views/payment/Result.vue") },
        { path: "ai-chat", name: "AiChat", component: () => import("@/views/ai-chat/Index.vue") },
        { path: "ai-chat/:sessionId", name: "AiChatSession", component: () => import("@/views/ai-chat/Index.vue") },
        { path: "analytics", name: "Analytics", component: () => import("@/views/analytics/Index.vue") },
      ],
    },

    // ── Fallback ──
    { path: "/:pathMatch(.*)*", redirect: "/" },
  ],
});

// v2 — 已修复 next() 弃用警告（2026-06-21）
router.beforeEach(async (to, _from) => {
  const auth = useAuthStore();

  // First load: try to restore session
  if (!auth.initialized) {
    await auth.loadProfile();
  }

  // Check auth requirements on the matched route (including parent)
  const requiresAuth = to.matched.some((r) => r.meta.requiresAuth);
  const requiresAdmin = to.matched.some((r) => r.meta.requiresAdmin);

  if (requiresAuth && !auth.isAuthenticated) {
    return { name: "Login", query: { redirect: to.fullPath } };
  }
  if (requiresAdmin && !auth.isAdmin) {
    return { name: "Dashboard" };
  }
  if (to.meta.guest && auth.isAuthenticated) {
    return { name: "Dashboard" };
  }
  // 允许导航 — 返回 true 或 undefined 均可
});

export default router;
