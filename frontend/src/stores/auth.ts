import { defineStore } from "pinia";
import { ref, computed } from "vue";
import * as authApi from "@/api/auth";
import type { UserProfile } from "@/api/auth";
import request, { type ExtendedAxiosRequestConfig } from "@/api/request";

export const useAuthStore = defineStore("auth", () => {
  const user = ref<UserProfile | null>(null);
  const initialized = ref(false);

  const isAuthenticated = computed(() => !!user.value);
  const isAdmin = computed(() => user.value?.role === "admin");

  function setTokens(access: string, refresh: string) {
    localStorage.setItem("access_token", access);
    localStorage.setItem("refresh_token", refresh);
  }

  function clearTokens() {
    localStorage.removeItem("access_token");
    localStorage.removeItem("refresh_token");
  }

  let loadingPromise: Promise<void> | null = null;
  let retryTimer: ReturnType<typeof setTimeout> | null = null;
  let retryCount = 0;
  const MAX_RETRY = 3;

  async function loadProfile() {
    // 防止并发重复调用（App.vue 与 router guard 竞态）
    if (loadingPromise) return loadingPromise;

    loadingPromise = (async () => {
      try {
        // 使用 _skipAuthRedirect 标记，让 Axios 拦截器不对此请求做全页面重定向
        // loadProfile 自行处理 401（清除 token、置空 user）
        const config: ExtendedAxiosRequestConfig = { _skipAuthRedirect: true };
        const { data } = await request.get<UserProfile>("/users/me", config);
        user.value = data;
        // 成功加载后重置重试计数器
        retryCount = 0;
      } catch (err: any) {
        const status = err?.response?.status;
        // 401（认证失败）→ 清除 token 并登出，不触发页面重载（_skipAuthRedirect 已阻止）
        if (status === 401) {
          user.value = null;
          clearTokens();
          retryCount = 0;
        } else if (localStorage.getItem("access_token")) {
          // 429 / 5xx / 网络错误等临时故障，但有 token → 保留登录态
          // 创建最小存根用户，避免路由守卫误判为"未登录"而重定向到登录页
          if (!user.value) {
            user.value = {
              id: "",
              phone: null,
              username: null,
              nickname: "加载中…",
              avatar: null,
              bio: null,
              role: "user",
              is_active: true,
              created_at: "",
              updated_at: "",
            };
          }
          // 429 限流时，指数退避重试，最多 MAX_RETRY 次
          if (status === 429 && !retryTimer && retryCount < MAX_RETRY) {
            retryCount++;
            // 尝试读取 Retry-After 头；读不到则按指数退避: 2s, 4s, 8s（上限 30s）
            const retryAfterHeader = err.response?.headers?.["retry-after"];
            const retryAfter = retryAfterHeader ? parseInt(retryAfterHeader, 10) : NaN;
            const baseDelay = retryAfter > 0 ? retryAfter * 1000 : Math.min(2000 * Math.pow(2, retryCount - 1), 30_000);
            const delay = Math.min(Math.max(baseDelay, 2000), 30_000);
            retryTimer = setTimeout(() => {
              retryTimer = null;
              loadingPromise = null;
              loadProfile();
            }, delay);
          }
        }
        // 无 token：无法判定登录态，清空
      } finally {
        initialized.value = true;
        // 429 自动重试时不重置 loadingPromise（已在 setTimeout 中管理）
        if (!retryTimer) {
          loadingPromise = null;
        }
      }
    })();

    return loadingPromise;
  }

  async function login(identifier: string, password: string) {
    const { data } = await authApi.login({ identifier, password });
    setTokens(data.access_token, data.refresh_token);
    await loadProfile();
  }

  async function loginBySms(phoneNumber: string, verifyCode: string) {
    const { data } = await authApi.loginBySms({ phone_number: phoneNumber, verify_code: verifyCode });
    setTokens(data.access_token, data.refresh_token);
    await loadProfile();
  }

  async function register(
    username: string,
    password: string,
    phone: string,
    verifyCode: string,
    nickname?: string
  ) {
    const { data } = await authApi.register({ username, phone, verify_code: verifyCode, password, nickname });
    setTokens(data.access_token, data.refresh_token);
    await loadProfile();
  }

  function logout() {
    user.value = null;
    clearTokens();
  }

  async function updateProfile(payload: authApi.ProfileUpdatePayload) {
    const { data } = await authApi.updateProfile(payload);
    user.value = data;
  }

  async function bindPhone(phoneNumber: string, verifyCode: string) {
    const { data } = await authApi.bindPhone({ phone_number: phoneNumber, verify_code: verifyCode });
    user.value = data;
  }

  async function changePassword(oldPassword: string, newPassword: string) {
    await authApi.changePassword({ old_password: oldPassword, new_password: newPassword });
  }

  async function uploadAvatar(file: File) {
    const { data } = await authApi.uploadAvatar(file);
    if (user.value) {
      user.value.avatar = data.avatar_url;
    }
  }

  async function deactivate() {
    await authApi.deactivateAccount();
    user.value = null;
    clearTokens();
  }

  return {
    user,
    initialized,
    isAuthenticated,
    isAdmin,
    loadProfile,
    login,
    loginBySms,
    register,
    logout,
    updateProfile,
    bindPhone,
    changePassword,
    uploadAvatar,
    deactivate,
  };
});
