/** 订阅及额度信息 */
export interface SubscriptionResponse {
  plan_id: string;
  status: string;
  monthly_quota: number;
  monthly_used: number;
  quota_refresh_at: string | null;
  started_at: string | null;
  expires_at: string | null;
}
