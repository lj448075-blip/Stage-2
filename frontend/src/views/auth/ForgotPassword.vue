<script setup lang="ts">
import { ref, computed } from "vue";
import * as authApi from "@/api/auth";
import { ElMessage } from "element-plus";
import ParticleBackground from "@/components/common/ParticleBackground.vue";

const phoneNumber = ref("");
const verifyCode = ref("");
const newPassword = ref("");
const confirmPassword = ref("");
const loading = ref(false);
const done = ref(false);

// ─── SMS send ────────────────────────────────────────────────
const sendingCode = ref(false);
const countdown = ref(0);
let countdownTimer: ReturnType<typeof setInterval> | null = null;

const canSendCode = computed(() => /^\d{11}$/.test(phoneNumber.value.trim()) && countdown.value === 0);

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
    ElMessage.error(err?.response?.data?.message || "发送失败");
  } finally {
    sendingCode.value = false;
  }
}

// ─── Validators ──────────────────────────────────────────────
const validateConfirm = (_rule: any, value: string, callback: any) => {
  if (value !== newPassword.value) {
    callback(new Error("两次输入的密码不一致"));
  } else {
    callback();
  }
};

const rules = {
  phoneNumber: [{ required: true, message: "请输入手机号", trigger: "blur" }],
  verifyCode: [{ required: true, message: "请输入验证码", trigger: "blur" }],
  newPassword: [
    { required: true, message: "请输入新密码", trigger: "blur" },
    { min: 8, max: 20, message: "密码长度为 8-20 位", trigger: "blur" },
    { pattern: /(?=.*[A-Za-z])(?=.*\d)/, message: "密码需包含字母和数字", trigger: "blur" },
  ],
  confirmPassword: [
    { required: true, message: "请再次输入新密码", trigger: "blur" },
    { validator: validateConfirm, trigger: "blur" },
  ],
};

async function handleSubmit() {
  loading.value = true;
  try {
    await authApi.forgotPassword({
      phone_number: phoneNumber.value.trim(),
      verify_code: verifyCode.value.trim(),
      new_password: newPassword.value,
    });
    done.value = true;
    ElMessage.success("密码重置成功");
  } catch (err: any) {
    const msg = err?.response?.data?.message || err?.response?.data?.detail || "重置失败，请重试";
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
      <p class="auth-subtitle">重置密码</p>

      <template v-if="!done">
        <p class="hint">通过绑定的手机号接收验证码来重置密码。</p>
        <el-form @submit.prevent="handleSubmit" label-position="top">
          <el-form-item label="手机号" prop="phoneNumber">
            <div class="sms-code-row">
              <el-input v-model="phoneNumber" placeholder="请输入已绑定的手机号" size="large" maxlength="11" class="phone-input" />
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

          <el-form-item label="验证码" prop="verifyCode">
            <el-input v-model="verifyCode" placeholder="短信验证码" size="large" maxlength="6" />
          </el-form-item>

          <el-form-item label="新密码" prop="newPassword">
            <el-input v-model="newPassword" type="password" placeholder="8-20位，需包含字母和数字" size="large" show-password />
          </el-form-item>

          <el-form-item label="确认新密码" prop="confirmPassword">
            <el-input v-model="confirmPassword" type="password" placeholder="请再次输入新密码" size="large" show-password />
          </el-form-item>

          <el-button type="primary" native-type="submit" :loading="loading" size="large" class="auth-btn">
            重置密码
          </el-button>
        </el-form>
      </template>

      <template v-else>
        <el-result icon="success" title="密码重置成功" sub-title="请使用新密码登录" />
      </template>

      <div class="auth-links">
        <router-link to="/login">返回登录</router-link>
      </div>
    </div>
  </div>
</template>

<style scoped>
.auth-subtitle {
  margin-bottom: 24px;
}

.hint {
  color: #606266;
  font-size: 14px;
  margin-bottom: 20px;
  text-align: center;
}

.sms-code-row {
  display: flex;
  gap: 8px;
  width: 100%;
}

.phone-input {
  flex: 1;
}

.send-btn {
  min-width: 110px;
  flex-shrink: 0;
}
</style>
