import request from "./request";

export interface AdminOverview {
  total_users: number;
  today_new_users: number;
  month_reviews: number;
  month_revenue: string;
}

export interface AdminOverviewResponse {
  overview: AdminOverview;
  upload_trend: unknown[];
  risk_distribution: unknown;
  top_risk_types: unknown[];
  quota_usage: unknown;
  avg_review_duration: number;
}

export interface AdminUserItem {
  id: string;
  phone: string | null;
  username: string | null;
  nickname: string | null;
  role: string;
  is_active: boolean;
  created_at: string;
  subscription: AdminUserSubscription | null;
}

export interface AdminUserSubscription {
  plan_id: string;
  plan_name: string | null;
  status: string;
  monthly_quota: number;
  monthly_used: number;
  expires_at: string | null;
}

export interface AdminContractItem {
  id: string;
  name: string;
  type: string;
  status: string;
  created_at: string;
}

export interface AdminTemplateItem {
  id: string;
  name: string;
  category: string;
  usage_count: number;
  is_active: boolean;
}

export interface AdminOrderItem {
  id: string;
  order_no: string;
  plan_name: string;
  amount: string;
  status: string;
  created_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
}

export function getOverview() {
  return request.get<AdminOverviewResponse>("/admin/overview");
}

export function listUsers(search?: string, skip = 0, limit = 20) {
  const params: Record<string, unknown> = { skip, limit };
  if (search) params.search = search;
  return request.get<PaginatedResponse<AdminUserItem>>("/admin/users", { params });
}

export function toggleUserActive(userId: string) {
  return request.patch<{ id: string; is_active: boolean }>(`/admin/users/${userId}/toggle-active`);
}

export function deleteUser(userId: string) {
  return request.delete(`/admin/users/${userId}`);
}

export function batchDeleteUsers(userIds: string[]) {
  return request.post<{ deleted_count: number }>("/admin/users/batch-delete", { user_ids: userIds });
}

export function listContracts(search?: string, skip = 0, limit = 20) {
  const params: Record<string, unknown> = { skip, limit };
  if (search) params.search = search;
  return request.get<PaginatedResponse<AdminContractItem>>("/admin/contracts", { params });
}

export function listTemplates() {
  return request.get<AdminTemplateItem[]>("/admin/templates");
}

export function toggleTemplateActive(templateId: string) {
  return request.patch<{ id: string; is_active: boolean }>(`/admin/templates/${templateId}/toggle-active`);
}

export function listOrders(skip = 0, limit = 20) {
  return request.get<PaginatedResponse<AdminOrderItem>>("/admin/orders", { params: { skip, limit } });
}

export function deleteOrder(orderId: string) {
  return request.delete(`/admin/orders/${orderId}`);
}

export function batchDeleteOrders(orderIds: string[]) {
  return request.post<{ deleted_count: number }>("/admin/orders/batch-delete", { order_ids: orderIds });
}

export function updateContract(contractId: string, data: Record<string, unknown>) {
  return request.patch<AdminContractItem>(`/admin/contracts/${contractId}`, data);
}

export function deleteContract(contractId: string) {
  return request.delete(`/admin/contracts/${contractId}`);
}

export function batchDeleteContracts(contractIds: string[]) {
  return request.post<{ deleted_count: number }>("/admin/contracts/batch-delete", { contract_ids: contractIds });
}

export function updateTemplate(templateId: string, data: Record<string, unknown>) {
  return request.patch<AdminTemplateItem>(`/admin/templates/${templateId}`, data);
}

export function deleteTemplate(templateId: string) {
  return request.delete(`/admin/templates/${templateId}`);
}

export function batchDeleteTemplates(templateIds: string[]) {
  return request.post<{ deleted_count: number }>("/admin/templates/batch-delete", { template_ids: templateIds });
}
