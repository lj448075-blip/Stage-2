import request from "./request";
import type { SubscriptionResponse } from "@/types/subscription";

/** 获取当前用户订阅及额度信息 */
export function getMySubscription() {
  return request.get<SubscriptionResponse>("/subscriptions/me");
}
