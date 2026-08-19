<script setup lang="ts">
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { resetPassword } from "@/api/auth";
import { ElMessage } from "element-plus";
import ParticleBackground from "@/components/common/ParticleBackground.vue";

const route = useRoute();
const router = useRouter();

const newPassword = ref("");
const confirmPassword = ref("");
const loading = ref(false);

const token = (route.query.token as string) || "";

const validateConfirm = (_rule: any, value: string, callback: any) => {
  if (value !== newPassword.value) {
    callback(new Error("两次输入的密码不一致"));
  } else {
    callback();
  }
};

const rules = {
  newPassword: [
    { required: true, message: "请输入新密码", trigger: "blur" },
    { min: 8, max: 20, message: "密码长度为 8-20 位", trigger: "blur" },
    { pattern: /(?=.*[A-Za-z])(?=.*\d)/, message: "密码需包含字母和数字", trigger: "blur" },
  ],
  confirmPassword: [
    { required: true, message: "请再次输入密码", trigger: "blur" },
    { validator: validateConfirm, trigger: "blur" },
  ],
};

async function handleSubmit() {
  if (!token) {
    ElMessage.error("缺少重置 Token，请通过邮箱链接访问");
    return;
  }
  loading.value = true;
  try {
    await resetPassword(token, newPassword.value);
    ElMessage.success("密码重置成功，请使用新密码登录");
    router.push("/login");
  } catch (err: any) {
    const msg = err?.response?.data?.message || err?.response?.data?.detail || "重置失败，链接可能已过期";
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
      <p class="auth-subtitle">设置新密码</p>

      <div v-if="!token">
        <el-result icon="warning" title="无效链接" sub-title="请通过邮箱中的重置链接访问此页面" />
      </div>

      <el-form v-else :model="{ newPassword, confirmPassword }" :rules="rules" label-position="top" @submit.prevent="handleSubmit">
        <el-form-item label="新密码" prop="newPassword">
          <el-input v-model="newPassword" type="password" placeholder="8-20位，需包含字母和数字" size="large" show-password />
        </el-form-item>
        <el-form-item label="确认密码" prop="confirmPassword">
          <el-input v-model="confirmPassword" type="password" placeholder="请再次输入密码" size="large" show-password />
        </el-form-item>
        <el-button type="primary" native-type="submit" :loading="loading" size="large" class="auth-btn">
          重置密码
        </el-button>
      </el-form>

      <div class="auth-links">
        <router-link to="/login">返回登录</router-link>
      </div>
    </div>
  </div>
</template>

<style scoped>
</style>
