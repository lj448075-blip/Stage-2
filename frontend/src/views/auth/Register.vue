<script setup lang="ts">
import { ref, computed } from "vue";
import { useRouter } from "vue-router";
import { useAuthStore } from "@/stores/auth";
import * as authApi from "@/api/auth";
import { ElMessage } from "element-plus";
import ParticleBackground from "@/components/common/ParticleBackground.vue";

const router = useRouter();
const auth = useAuthStore();

const username = ref("");
const phone = ref("");
const verifyCode = ref("");
const password = ref("");
const confirmPassword = ref("");
const nickname = ref("");
const loading = ref(false);

// ─── SMS send ────────────────────────────────────────────────
const sendingCode = ref(false);
const countdown = ref(0);
let countdownTimer: ReturnType<typeof setInterval> | null = null;

const canSendCode = computed(() => /^\d{11}$/.test(phone.value.trim()) && countdown.value === 0);

async function handleSendCode() {
  if (!canSendCode.value) return;
  sendingCode.value = true;
  try {
    await authApi.sendSmsCode(phone.value.trim());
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
    ElMessage.error(err?.response?.data?.message || "发送失败");
  } finally {
    sendingCode.value = false;
  }
}

// ─── Validators ──────────────────────────────────────────────
const validateUsername = (_rule: any, value: string, callback: (e?: Error) => void) => {
  if (!value || !value.trim()) return callback(new Error("请输入用户名"));
  if (!/^[a-zA-Z0-9_]{3,20}$/.test(value.trim())) {
    return callback(new Error("用户名需3-20位字母/数字/下划线"));
  }
  callback();
};

const validateConfirm = (_rule: any, value: string, callback: any) => {
  if (value !== password.value) {
    callback(new Error("两次输入的密码不一致"));
  } else {
    callback();
  }
};

const rules = {
  username: [{ required: true, validator: validateUsername, trigger: "blur" }],
  phone: [{ required: true, message: "请输入手机号", trigger: "blur" }],
  verifyCode: [{ required: true, message: "请输入短信验证码", trigger: "blur" }],
  password: [
    { required: true, message: "请输入密码", trigger: "blur" },
    { min: 8, max: 20, message: "密码长度为 8-20 位", trigger: "blur" },
    { pattern: /(?=.*[A-Za-z])(?=.*\d)/, message: "密码需包含字母和数字", trigger: "blur" },
  ],
  confirmPassword: [
    { required: true, message: "请再次输入密码", trigger: "blur" },
    { validator: validateConfirm, trigger: "blur" },
  ],
};

async function handleRegister() {
  loading.value = true;
  try {
    await auth.register(
      username.value.trim(),
      password.value,
      phone.value.trim(),
      verifyCode.value.trim(),
      nickname.value.trim() || undefined,
    );
    ElMessage.success("注册成功");
    router.push("/");
  } catch (err: any) {
    const msg = err?.response?.data?.message || err?.response?.data?.detail || "注册失败，请重试";
    ElMessage.error(msg);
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
      <p class="auth-subtitle">创建新账号</p>

      <el-form
        :model="{ username, phone, verifyCode, password, confirmPassword, nickname }"
        :rules="rules"
        label-position="top"
        @submit.prevent="handleRegister"
      >
        <el-form-item label="用户名" prop="username">
          <el-input v-model="username" placeholder="3-20位字母/数字/下划线，登录时使用" size="large" maxlength="20" />
        </el-form-item>

        <el-form-item label="手机号" prop="phone">
          <el-input v-model="phone" placeholder="11位手机号，用于验证和登录" size="large" maxlength="11" />
        </el-form-item>

        <el-form-item label="验证码" prop="verifyCode">
          <div class="sms-code-row">
            <el-input v-model="verifyCode" placeholder="短信验证码" size="large" maxlength="6" class="code-input" />
            <el-button
              :loading="sendingCode"
              :disabled="!canSendCode"
              size="large"
              class="send-btn"
              @click="handleSendCode"
            >
              {{ countdown > 0 ? `${countdown}s` : "获取验证码" }}
            </el-button>
          </div>
        </el-form-item>

        <el-form-item label="昵称（选填）" prop="nickname">
          <el-input v-model="nickname" placeholder="2-20个字符" size="large" maxlength="20" />
        </el-form-item>

        <el-form-item label="密码" prop="password">
          <el-input v-model="password" type="password" placeholder="8-20位，需包含字母和数字" size="large" show-password />
        </el-form-item>

        <el-form-item label="确认密码" prop="confirmPassword">
          <el-input v-model="confirmPassword" type="password" placeholder="请再次输入密码" size="large" show-password />
        </el-form-item>

        <el-button type="primary" native-type="submit" :loading="loading" size="large" class="auth-btn">
          注册
        </el-button>
      </el-form>

      <div class="auth-links">
        <router-link to="/login">已有账号？立即登录</router-link>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sms-code-row {
  display: flex;
  gap: 8px;
}

.code-input {
  flex: 1;
}

.send-btn {
  min-width: 110px;
  flex-shrink: 0;
}
</style>
