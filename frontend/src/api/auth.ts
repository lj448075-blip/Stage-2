import request, { type ExtendedAxiosRequestConfig } from "./request";

export interface LoginPayload {
  identifier: string;
  password: string;
}

export interface RegisterPayload {
  username: string;
  phone: string;
  verify_code: string;
  password: string;
  nickname?: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface UserProfile {
  id: string;
  phone: string | null;
  username: string | null;
  nickname: string | null;
  avatar: string | null;
  bio: string | null;
  role: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}


export interface ProfileUpdatePayload {
  nickname?: string;
  bio?: string;
}

export interface ChangePasswordPayload {
  old_password: string;
  new_password: string;
}

/** 注册 */
export function register(payload: RegisterPayload) {
  return request.post<TokenResponse>("/auth/register", payload);
}

/** 密码登录 */
export function login(payload: LoginPayload) {
  const config: ExtendedAxiosRequestConfig = { _skipAuthRedirect: true };
  return request.post<TokenResponse>("/auth/login", payload, config);
}

/** 刷新 Token */
export function refreshToken(refresh_token: string) {
  return request.post<TokenResponse>("/auth/refresh", { refresh_token });
}

/** 短信验证码登录 */
export function loginBySms(payload: { phone_number: string; verify_code: string }) {
  const config: ExtendedAxiosRequestConfig = { _skipAuthRedirect: true };
  return request.post<TokenResponse>("/auth/login/sms", payload, config);
}

/** 发送短信验证码 */
export function sendSmsCode(phone_number: string) {
  return request.post("/auth/send-sms-code", { phone_number });
}

/** 短信验证码重置密码 */
export function forgotPassword(payload: { phone_number: string; verify_code: string; new_password: string }) {
  return request.post("/auth/forgot-password", payload);
}

/** Token 重置密码（兼容旧方式） */
export function resetPassword(token: string, new_password: string) {
  return request.post("/auth/reset-password", { token, new_password });
}

/** 获取当前用户信息 */
export function getProfile() {
  return request.get<UserProfile>("/users/me");
}

/** 更新个人资料 */
export function updateProfile(payload: ProfileUpdatePayload) {
  return request.patch<UserProfile>("/users/me", payload);
}

/** 修改密码 */
export function changePassword(payload: ChangePasswordPayload) {
  return request.post("/users/me/change-password", payload);
}

/** 绑定手机号 */
export function bindPhone(payload: { phone_number: string; verify_code: string }) {
  return request.post<UserProfile>("/users/me/bind-phone", payload);
}

/** 上传头像 */
export function uploadAvatar(file: File) {
  const formData = new FormData();
  formData.append("file", file);
  return request.post<{ avatar_url: string }>("/users/me/avatar", formData);
}

/** 注销账号 */
export function deactivateAccount() {
  return request.post("/users/me/deactivate");
}
