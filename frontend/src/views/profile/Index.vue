<script setup lang="ts">
import { ref, computed } from "vue";
import { useRouter } from "vue-router";
import { useAuthStore } from "@/stores/auth";
import * as authApi from "@/api/auth";
import { ElMessage, ElMessageBox } from "element-plus";
import type { FormInstance } from "element-plus";

const auth = useAuthStore();
const router = useRouter();

// ─── Edit Profile ────────────────────────────────────────────────
const editing = ref(false);
const nickname = ref("");
const bio = ref("");
const savingProfile = ref(false);
const profileFormRef = ref<FormInstance | null>(null);

function startEdit() {
  nickname.value = auth.user?.nickname || "";
  bio.value = auth.user?.bio || "";
  editing.value = true;
}

function cancelEdit() {
  editing.value = false;
}

async function saveProfile(formRef: FormInstance | null) {
  if (!formRef) return;
  await formRef.validate();
  savingProfile.value = true;
  try {
    await auth.updateProfile({ nickname: nickname.value || undefined, bio: bio.value || undefined });
    ElMessage.success("资料已更新");
    editing.value = false;
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || "更新失败");
  } finally {
    savingProfile.value = false;
  }
}

// ─── Bind Phone ────────────────────────────────────────────────────
const phoneDialogVisible = ref(false);
const newPhone = ref("");
const phoneVerifyCode = ref("");
const sendingPhoneCode = ref(false);
const phoneCountdown = ref(0);
let phoneTimer: ReturnType<typeof setInterval> | null = null;
const savingPhone = ref(false);
const phoneFormRef = ref<FormInstance | null>(null);

const canSendPhoneCode = computed(() => newPhone.value.trim().length >= 11 && phoneCountdown.value === 0);

const phoneRules = {
  newPhone: [
    { required: true, message: "请输入手机号", trigger: "blur" },
    { pattern: /^\d{11}$/, message: "请输入正确的11位手机号", trigger: "blur" },
  ],
  phoneVerifyCode: [{ required: true, message: "请输入验证码", trigger: "blur" }],
};

function openPhoneDialog() {
  newPhone.value = "";
  phoneVerifyCode.value = "";
  phoneDialogVisible.value = true;
}

async function handleSendPhoneCode() {
  if (!canSendPhoneCode.value) return;
  sendingPhoneCode.value = true;
  try {
    await authApi.sendSmsCode(newPhone.value.trim());
    ElMessage.success("验证码已发送");
    phoneCountdown.value = 60;
    phoneTimer = setInterval(() => {
      phoneCountdown.value--;
      if (phoneCountdown.value <= 0) {
        if (phoneTimer) clearInterval(phoneTimer);
        phoneTimer = null;
      }
    }, 1000);
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.message || "发送失败");
  } finally {
    sendingPhoneCode.value = false;
  }
}

async function handleSavePhone() {
  if (!phoneFormRef.value) return;
  await phoneFormRef.value.validate();
  savingPhone.value = true;
  try {
    await auth.bindPhone(newPhone.value.trim(), phoneVerifyCode.value.trim());
    ElMessage.success("手机号已绑定");
    phoneDialogVisible.value = false;
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.message || "绑定失败");
  } finally {
    savingPhone.value = false;
  }
}

// ─── Change Password ─────────────────────────────────────────────
const passwordDialogVisible = ref(false);
const oldPassword = ref("");
const newPassword = ref("");
const confirmNewPassword = ref("");
const changingPassword = ref(false);
const passwordFormRef = ref<FormInstance | null>(null);

const validateNewConfirm = (_rule: any, value: string, callback: any) => {
  if (value !== newPassword.value) {
    callback(new Error("两次输入的密码不一致"));
  } else {
    callback();
  }
};

const passwordRules = {
  oldPassword: [{ required: true, message: "请输入原密码", trigger: "blur" }],
  newPassword: [
    { required: true, message: "请输入新密码", trigger: "blur" },
    { min: 8, max: 20, message: "密码长度为 8-20 位", trigger: "blur" },
    { pattern: /(?=.*[A-Za-z])(?=.*\d)/, message: "密码需包含字母和数字", trigger: "blur" },
  ],
  confirmNewPassword: [
    { required: true, message: "请再次输入密码", trigger: "blur" },
    { validator: validateNewConfirm, trigger: "blur" },
  ],
};

async function handleChangePassword() {
  if (!passwordFormRef.value) return;
  await passwordFormRef.value.validate();
  changingPassword.value = true;
  try {
    await auth.changePassword(oldPassword.value, newPassword.value);
    ElMessage.success("密码修改成功");
    passwordDialogVisible.value = false;
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || "密码修改失败");
  } finally {
    changingPassword.value = false;
  }
}

// ─── Avatar Upload ───────────────────────────────────────────────
const uploadingAvatar = ref(false);

function handleBeforeAvatarUpload(file: File) {
  const isImage = file.type === "image/jpeg" || file.type === "image/png";
  if (!isImage) {
    ElMessage.error("仅支持 JPG/PNG 格式");
    return false;
  }
  const isLt2M = file.size / 1024 / 1024 < 2;
  if (!isLt2M) {
    ElMessage.error("头像文件不超过 2MB");
    return false;
  }
  handleAvatarUpload(file);
  return false;
}

async function handleAvatarUpload(file: File) {
  uploadingAvatar.value = true;
  try {
    await auth.uploadAvatar(file);
    ElMessage.success("头像已更新");
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || err?.message || "上传失败");
  } finally {
    uploadingAvatar.value = false;
  }
}

// ─── Deactivate ──────────────────────────────────────────────────
async function handleDeactivate() {
  try {
    await ElMessageBox.confirm(
      "确认注销后，您的账号将进入7天冷静期，期间无法登录。是否继续？",
      "确认注销",
      { confirmButtonText: "确认注销", cancelButtonText: "取消", type: "warning" },
    );
    await auth.deactivate();
    ElMessage.success("账号已注销");
    router.push("/login");
  } catch {
    // cancelled
  }
}

const avatarUrl = computed(() => auth.user?.avatar || "");

function goBack() {
  router.push("/");
}
</script>

<template>
  <div class="profile-page">
    <header class="header">
      <span class="logo" style="cursor:pointer" @click="goBack">📄 文契风控</span>
      <span class="page-title">个人中心</span>
    </header>

    <main class="main">
      <!-- Avatar + Basic Info -->
      <el-card class="section">
        <div class="avatar-row">
          <el-avatar :size="80" :src="avatarUrl" />
          <div class="avatar-actions">
            <el-upload :show-file-list="false" :before-upload="handleBeforeAvatarUpload" accept="image/jpeg,image/png">
              <el-button :loading="uploadingAvatar" size="small">更换头像</el-button>
            </el-upload>
            <p class="hint">支持 JPG/PNG，不超过 2MB</p>
          </div>
        </div>
      </el-card>

      <!-- Edit Profile -->
      <el-card class="section">
        <template #header>
          <div class="section-header">
            <span>基本信息</span>
            <el-button v-if="!editing" text type="primary" @click="startEdit">编辑</el-button>
          </div>
        </template>

        <el-form v-if="!editing" label-width="80px">
          <el-form-item label="手机">
            {{ auth.user?.phone || '未绑定' }}
            <el-button text type="primary" size="small" style="margin-left: 8px" @click="openPhoneDialog">
              {{ auth.user?.phone ? '更换' : '绑定' }}
            </el-button>
          </el-form-item>
          <el-form-item label="用户名">{{ auth.user?.username || '未设置' }}</el-form-item>
          <el-form-item label="昵称">{{ auth.user?.nickname || '未设置' }}</el-form-item>
          <el-form-item label="简介">{{ auth.user?.bio || '未设置' }}</el-form-item>
          <el-form-item label="角色">{{ auth.user?.role === 'admin' ? '管理员' : '普通用户' }}</el-form-item>
          <el-form-item label="注册时间">{{ auth.user?.created_at ? new Date(auth.user.created_at).toLocaleDateString() : '-' }}</el-form-item>
        </el-form>

        <el-form v-else ref="profileFormRef" label-width="80px">
          <el-form-item label="昵称">
            <el-input v-model="nickname" maxlength="20" placeholder="2-20个字符" />
          </el-form-item>
          <el-form-item label="简介">
            <el-input v-model="bio" type="textarea" maxlength="200" placeholder="最多200字" show-word-limit :rows="3" />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :loading="savingProfile" @click="saveProfile(profileFormRef)">保存</el-button>
            <el-button @click="cancelEdit">取消</el-button>
          </el-form-item>
        </el-form>
      </el-card>

      <!-- Security -->
      <el-card class="section">
        <template #header><span>安全设置</span></template>
        <el-button @click="passwordDialogVisible = true">修改密码</el-button>
      </el-card>

      <!-- Danger Zone -->
      <el-card class="section danger">
        <template #header><span class="danger-text">危险操作</span></template>
        <p class="hint">注销账号后进入 7 天冷静期，期间无法登录。</p>
        <el-button type="danger" @click="handleDeactivate">注销账号</el-button>
      </el-card>
    </main>

    <!-- Bind Phone Dialog -->
    <el-dialog v-model="phoneDialogVisible" :title="auth.user?.phone ? '更换手机号' : '绑定手机号'" width="420px">
      <el-form ref="phoneFormRef" :model="{ newPhone, phoneVerifyCode }" :rules="phoneRules" label-position="top">
        <el-form-item label="手机号" prop="newPhone">
          <div class="sms-code-row">
            <el-input v-model="newPhone" placeholder="请输入11位手机号" maxlength="11" class="phone-input" />
            <el-button
              :loading="sendingPhoneCode"
              :disabled="!canSendPhoneCode"
              size="default"
              class="send-btn"
              @click="handleSendPhoneCode"
            >
              {{ phoneCountdown > 0 ? `${phoneCountdown}s` : "获取验证码" }}
            </el-button>
          </div>
        </el-form-item>
        <el-form-item label="验证码" prop="phoneVerifyCode">
          <el-input v-model="phoneVerifyCode" placeholder="输入短信验证码" maxlength="6" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="phoneDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingPhone" @click="handleSavePhone">确认绑定</el-button>
      </template>
    </el-dialog>

    <!-- Change Password Dialog -->
    <el-dialog v-model="passwordDialogVisible" title="修改密码" width="420px">
      <el-form ref="passwordFormRef" :model="{ oldPassword, newPassword, confirmNewPassword }" :rules="passwordRules" label-position="top">
        <el-form-item label="原密码" prop="oldPassword">
          <el-input v-model="oldPassword" type="password" show-password />
        </el-form-item>
        <el-form-item label="新密码" prop="newPassword">
          <el-input v-model="newPassword" type="password" show-password placeholder="8-20位，需包含字母和数字" />
        </el-form-item>
        <el-form-item label="确认新密码" prop="confirmNewPassword">
          <el-input v-model="confirmNewPassword" type="password" show-password />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="passwordDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="changingPassword" @click="handleChangePassword">确认修改</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.profile-page {
  min-height: 100%;
  background: var(--color-bg-page);
}

.header {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 0 24px;
  height: 60px;
  background: var(--color-bg-card);
  border-bottom: 1px solid var(--color-border);
}

.logo {
  font-size: 18px;
  font-weight: 700;
  color: var(--color-text-primary);
}

.page-title {
  font-size: 16px;
  color: var(--color-text-secondary);
}

.main {
  max-width: 640px;
  margin: 24px auto;
  padding: 0 24px;
}

.section {
  margin-bottom: 16px;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.avatar-row {
  display: flex;
  align-items: center;
  gap: 20px;
}

.avatar-actions {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.hint {
  color: var(--color-text-muted);
  font-size: 12px;
  margin: 0;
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

.danger-text {
  color: var(--color-danger);
  font-weight: 600;
}

.danger {
  border-color: var(--color-danger);
}
</style>
