import request from "./request";

export interface AnalyticsOverview {
  total_users: number;
  today_new_users: number;
  month_reviews: number;
  month_revenue: string;
}

export interface UploadTrendItem {
  date: string;
  count: number;
}

export interface RiskDistribution {
  high: number;
  medium: number;
  low: number;
}

export interface RiskTypeItem {
  risk_type: string;
  count: number;
}

export interface QuotaUsage {
  used: number;
  total: number;
  plan_id: string;
}

export interface AnalyticsResponse {
  overview: AnalyticsOverview;
  upload_trend: UploadTrendItem[];
  risk_distribution: RiskDistribution;
  top_risk_types: RiskTypeItem[];
  quota_usage: QuotaUsage;
  avg_review_duration: number;
}

/** 获取当前用户的数据分析看板 */
export function getMyAnalytics() {
  return request.get<AnalyticsResponse>("/analytics/dashboard");
}

/** 管理员：获取全平台数据分析 */
export function getAdminAnalytics() {
  return request.get<AnalyticsResponse>("/analytics/admin/dashboard");
}
