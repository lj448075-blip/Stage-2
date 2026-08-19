<script setup lang="ts">
import { ref, computed } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useAuthStore } from "@/stores/auth";
import * as authApi from "@/api/auth";
import { ElMessage, ElMessageBox } from "element-plus";
import { Warning } from "@element-plus/icons-vue";
import ParticleBackground from "@/components/common/ParticleBackground.vue";

const router = useRouter();
const route = useRoute();
const auth = useAuthStore();

// ─── Shared state ──────────────────────────────────────────────
const activeTab = ref<"password" | "sms">("password");
const loading = ref(false);

function showLoginError(title: string, message: string) {
  ElMessageBox({
    title: title,
    message: message,
    confirmButtonText: "我知道了",
    showCancelButton: false,
    type: "error",
    customClass: "login-error-dialog",
    icon: Warning,
  }).catch(() => {});
}

// ─── Password login ────────────────────────────────────────────
const identifier = ref("");
const password = ref("");

function validatorIdentifier(rule: any, value: string, callback: (e?: Error) => void) {
  if (!value || !value.trim()) {
    return callback(new Error("请输入用户名或手机号"));
  }
  const v = value.trim();
  if (/^\d{11}$/.test(v)) {
    callback();
  } else {
    const usernameReg = /^[a-zA-Z0-9_]{3,20}$/;
    if (!usernameReg.test(v)) return callback(new Error("用户名需3-20位字母/数字/下划线"));
    callback();
  }
}

const passwordRules = {
  identifier: [{ required: true, validator: validatorIdentifier, trigger: "blur" }],
  password: [{ required: true, message: "请输入密码", trigger: "blur" }],
};

async function handlePasswordLogin() {
  loading.value = true;
  try {
    await auth.login(identifier.value.trim(), password.value);
    ElMessage.success("登录成功");
    const redirect = (route.query.redirect as string) || "/";
    if (redirect.startsWith("/") && !redirect.startsWith("//")) {
      router.push(redirect);
    } else {
      router.push("/");
    }
  } catch (err: any) {
    const msg = err?.response?.data?.message || err?.response?.data?.detail || "登录失败，请重试";
    showLoginError("登录失败", msg);
  } finally {
    loading.value = false;
  }
}

// ─── SMS login ─────────────────────────────────────────────────
const phoneNumber = ref("");
const verifyCode = ref("");
const sendingCode = ref(false);
const countdown = ref(0);
let countdownTimer: ReturnType<typeof setInterval> | null = null;

function validatePhone(_rule: any, value: string, callback: (e?: Error) => void) {
  if (!value || !value.trim()) return callback(new Error("请输入手机号"));
  if (!/^\d{11}$/.test(value.trim())) return callback(new Error("请输入正确的11位手机号"));
  callback();
}

const smsRules = {
  phoneNumber: [{ required: true, validator: validatePhone, trigger: "blur" }],
  verifyCode: [{ required: true, message: "请输入验证码", trigger: "blur" }],
};

const canSendCode = computed(() => phoneNumber.value.trim().length === 11 && countdown.value === 0);

async function handleSendCode() {
  if (!canSendCode.value) return;
  sendingCode.value = true;
  try {
    await authApi.sendSmsCode(phoneNumber.value.trim());
    ElMessage.success("验证码已发送");
    countdown.value = 60;
    countdownTimer = setInterval(() => {
      countdown.value--;
      if (countdown.value <= 0) {
        if (countdownTimer) clearInterval(countdownTimer);
        countdownTimer = null;
      }
    }, 1000);
  } catch (err: any) {
    const msg = err?.response?.data?.message || "发送失败";
    showLoginError("发送失败", msg);
  } finally {
    sendingCode.value = false;
  }
}

async function handleSmsLogin() {
  loading.value = true;
  try {
    await auth.loginBySms(phoneNumber.value.trim(), verifyCode.value.trim());
    ElMessage.success("登录成功");
    const redirect = (route.query.redirect as string) || "/";
    router.push(redirect.startsWith("/") && !redirect.startsWith("//") ? redirect : "/");
  } catch (err: any) {
    const msg = err?.response?.data?.message || err?.response?.data?.detail || "登录失败，请重试";
    showLoginError("登录失败", msg);
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="auth-page">
    <ParticleBackground />
    <div class="auth-card">
      <h1 class="auth-title">文契风控</h1>
      <p class="auth-subtitle">登录您的账号</p>

      <el-tabs v-model="activeTab" class="login-tabs">
        <!-- 密码登录 -->
        <el-tab-pane label="密码登录" name="password">
          <el-form
            :model="{ identifier, password }"
            :rules="passwordRules"
            label-position="top"
            @submit.prevent="handlePasswordLogin"
          >
            <el-form-item label="用户名 / 手机号" prop="identifier">
              <el-input v-model="identifier" placeholder="输入用户名或手机号" size="large" />
            </el-form-item>

            <el-form-item label="密码" prop="password">
              <el-input v-model="password" type="password" placeholder="请输入密码" size="large" show-password />
            </el-form-item>

            <el-button type="primary" native-type="submit" :loading="loading" size="large" class="auth-btn">
              登录
            </el-button>
          </el-form>
        </el-tab-pane>

        <!-- 短信登录 -->
        <el-tab-pane label="短信登录" name="sms">
          <el-form
            :model="{ phoneNumber, verifyCode }"
            :rules="smsRules"
            label-position="top"
            @submit.prevent="handleSmsLogin"
          >
            <el-form-item label="手机号" prop="phoneNumber">
              <el-input v-model="phoneNumber" placeholder="请输入手机号" size="large" maxlength="11" />
            </el-form-item>

            <el-form-item label="验证码" prop="verifyCode">
              <div class="sms-code-row">
                <el-input v-model="verifyCode" placeholder="6位数字验证码" size="large" maxlength="6" class="code-input" />
                <el-button
                  :loading="sendingCode"
                  :disabled="!canSendCode"
                  size="large"
                  class="send-btn"
                  @click="handleSendCode"
                >
                  {{ countdown > 0 ? `${countdown}s 后重发` : "获取验证码" }}
                </el-button>
              </div>
            </el-form-item>

            <el-button type="primary" native-type="submit" :loading="loading" size="large" class="auth-btn">
              登录
            </el-button>
          </el-form>
        </el-tab-pane>
      </el-tabs>

      <div class="auth-links">
        <router-link to="/forgot-password">忘记密码？</router-link>
        <router-link to="/register">还没有账号？立即注册</router-link>
      </div>
    </div>
  </div>
</template>

<style scoped>
.login-tabs {
  margin-bottom: 4px;
}

.sms-code-row {
  display: flex;
  gap: 8px;
}

.code-input {
  flex: 1;
}

.send-btn {
  min-width: 130px;
  flex-shrink: 0;
}

.auth-links {
  justify-content: space-between;
}
</style>

<style>
.login-error-dialog .el-message-box {
  border-radius: 20px;
  padding: 0;
  overflow: hidden;
  width: 420px !important;
  box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.25), 0 0 0 1px rgba(0, 0, 0, 0.05);
  border: none;
}

.login-error-dialog .el-message-box__header {
  padding: 0;
  border-bottom: none;
  position: relative;
}

.login-error-dialog .el-message-box__title {
  font-size: 18px;
  font-weight: 600;
  color: #1f2937;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  padding: 32px 24px 8px;
}

.login-error-dialog .el-message-box__title .el-icon {
  width: 64px;
  height: 64px;
  color: #ef4444;
  background: linear-gradient(135deg, #fef2f2 0%, #fee2e2 100%);
  border-radius: 50%;
  padding: 14px;
  animation: errorBounce 0.5s ease-out;
}

@keyframes errorBounce {
  0% { transform: scale(0); opacity: 0; }
  50% { transform: scale(1.1); }
  70% { transform: scale(0.95); }
  100% { transform: scale(1); opacity: 1; }
}

.login-error-dialog .el-message-box__headerbtn {
  top: 16px;
  right: 16px;
  font-size: 18px;
  color: #9ca3af;
}

.login-error-dialog .el-message-box__headerbtn:hover {
  color: #4b5563;
}

.login-error-dialog .el-message-box__content {
  padding: 8px 28px 24px;
  text-align: center;
}

.login-error-dialog .el-message-box__message {
  color: #6b7280;
  font-size: 14px;
  line-height: 1.7;
}

.login-error-dialog .el-message-box__btns {
  padding: 0 28px 28px;
  justify-content: center;
}

.login-error-dialog .el-message-box__btns .el-button {
  border-radius: 12px;
  padding: 12px 40px;
  font-weight: 500;
  font-size: 15px;
  background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%);
  border: none;
  box-shadow: 0 4px 14px rgba(239, 68, 68, 0.4);
  transition: all 0.2s ease;
}

.login-error-dialog .el-message-box__btns .el-button:hover {
  transform: translateY(-1px);
  box-shadow: 0 6px 20px rgba(239, 68, 68, 0.5);
}

.login-error-dialog .el-message-box__btns .el-button:active {
  transform: translateY(0);
}

.login-error-dialog .el-message-box__status {
  display: none;
}
</style>
