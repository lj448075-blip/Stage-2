import axios from "axios";
import type { AxiosError, InternalAxiosRequestConfig, AxiosRequestConfig } from "axios";

/** 扩展 Axios 请求配置，支持自定义元数据字段 */
export interface ExtendedAxiosRequestConfig extends AxiosRequestConfig {
  /** 由响应拦截器内部使用，标记已重试 */
  _retry?: boolean;
  /** 标记后，401 响应不触发全页重定向，仅 reject（loadProfile 等自行处理） */
  _skipAuthRedirect?: boolean;
}

const request = axios.create({
  baseURL: "/api/v1",
  timeout: 30000,
});

let isRefreshing = false;
let pendingQueue: Array<{
  resolve: (token: string) => void;
  reject: (err: unknown) => void;
}> = [];

function enqueuePending(cb: { resolve: (token: string) => void; reject: (err: unknown) => void }) {
  pendingQueue.push(cb);
}

function resolvePending(token: string) {
  pendingQueue.forEach((cb) => cb.resolve(token));
  pendingQueue = [];
}

function rejectPending(err: unknown) {
  pendingQueue.forEach((cb) => cb.reject(err));
  pendingQueue = [];
}

// Attach access token to every request
request.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = localStorage.getItem("access_token");
  if (token && config.headers) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Auto-refresh on 401
request.interceptors.response.use(
  (response) => {
    // Unwrap unified response envelope: { code, message, data } → data
    if (response.data && typeof response.data === "object" && "code" in response.data) {
      if (response.data.code !== 0) {
        return Promise.reject(new Error(response.data.message || "请求失败"));
      }
      response.data = response.data.data;
    }
    return response;
  },
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & ExtendedAxiosRequestConfig;

    if (error.response?.status !== 401 || originalRequest._retry) {
      return Promise.reject(error);
    }

    const refreshToken = localStorage.getItem("refresh_token");
    if (!refreshToken) {
      // No refresh token — clear tokens
      localStorage.removeItem("access_token");
      localStorage.removeItem("refresh_token");
      // 若调用方标记了 _skipAuthRedirect，仅 reject，由调用方自行处理（如 loadProfile）
      if (originalRequest._skipAuthRedirect) {
        return Promise.reject(error);
      }
      window.location.href = "/login";
      return Promise.reject(error);
    }

    if (isRefreshing) {
      // Queue this request until refresh completes
      return new Promise<string>((resolve, reject) => {
        enqueuePending({
          resolve: (token: string) => {
            originalRequest.headers!.Authorization = `Bearer ${token}`;
            resolve(request(originalRequest));
          },
          reject,
        });
      });
    }

    isRefreshing = true;
    originalRequest._retry = true;

    try {
      const { data: envelope } = await axios.post("/api/v1/auth/refresh", {
        refresh_token: refreshToken,
      });
      const tokenData = envelope.data;
      localStorage.setItem("access_token", tokenData.access_token);
      localStorage.setItem("refresh_token", tokenData.refresh_token);
      resolvePending(tokenData.access_token);
      originalRequest.headers!.Authorization = `Bearer ${tokenData.access_token}`;
      return request(originalRequest);
    } catch (refreshError) {
      rejectPending(refreshError);
      localStorage.removeItem("access_token");
      localStorage.removeItem("refresh_token");
      // 若调用方标记了 _skipAuthRedirect，仅 reject，由调用方自行处理
      if (originalRequest._skipAuthRedirect) {
        return Promise.reject(refreshError);
      }
      window.location.href = "/login";
      return Promise.reject(refreshError);
    } finally {
      isRefreshing = false;
    }
  },
);

export default request;
