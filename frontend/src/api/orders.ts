import request from "./request";

export interface PlanResponse {
  id: string;
  name: string;
  price: string;
  monthly_quota: number;
  features: string[];
}

export interface OrderResponse {
  id: string;
  order_no: string;
  plan_id: string;
  plan_name: string;
  amount: string;
  status: string;
  alipay_trade_no: string | null;
  paid_at: string | null;
  expire_at: string | null;
  created_at: string;
}

export interface OrderListResponse {
  items: OrderResponse[];
  total: number;
}

export interface AlipayPayResponse {
  order_no: string;
  pay_url: string;
  pay_html_url: string | null;
  expire_at: string | null;
}

/** 获取所有套餐 */
export function listPlans() {
  return request.get<PlanResponse[]>("/orders/plans");
}

/** 创建订单（返回支付宝支付链接） */
export function createOrder(planId: string) {
  return request.post<AlipayPayResponse>("/orders/orders", { plan_id: planId });
}

/** 获取订单列表 */
export function listOrders(skip = 0, limit = 20) {
  return request.get<OrderListResponse>("/orders/orders", {
    params: { skip, limit },
  });
}

/** 按订单号查询（支付结果页使用） */
export function getOrderByNo(orderNo: string) {
  return request.get<OrderResponse>(`/orders/orders/by-no/${orderNo}`);
}

/** 删除订单（仅允许删除非 paid 状态） */
export function deleteOrder(orderId: string) {
  return request.delete(`/orders/orders/${orderId}`);
}

/** 批量删除订单（仅删除非 paid 状态的订单） */
export function batchDeleteOrders(orderIds: string[]) {
  return request.post<{ deleted: number }>("/orders/orders/batch-delete", { order_ids: orderIds });
}

