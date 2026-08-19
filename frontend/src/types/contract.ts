/** 合同类型 */
export type ContractType =
  | "劳动合同"
  | "租赁合同"
  | "采购合同"
  | "服务合同"
  | "合作协议"
  | "保密协议"
  | "借款合同"
  | "其他";

/** 合同类型选项列表 */
export const CONTRACT_TYPE_OPTIONS: ContractType[] = [
  "劳动合同",
  "租赁合同",
  "采购合同",
  "服务合同",
  "合作协议",
  "保密协议",
  "借款合同",
  "其他",
];

/** 合同状态 */
export type ContractStatus =
  | "pending_parse"
  | "parsing"
  | "pending_review"
  | "reviewing"
  | "review_done"
  | "review_failed";

/** 合同状态标签映射 */
export const CONTRACT_STATUS_LABELS: Record<ContractStatus, string> = {
  pending_parse: "待解析",
  parsing: "解析中",
  pending_review: "待审核",
  reviewing: "审核中",
  review_done: "审核完成",
  review_failed: "审核失败",
};

/** 合同状态颜色映射 */
export const CONTRACT_STATUS_COLORS: Record<ContractStatus, string> = {
  pending_parse: "info",
  parsing: "warning",
  pending_review: "primary",
  reviewing: "warning",
  review_done: "success",
  review_failed: "danger",
};

/** 上传时携带的元数据 */
export interface ContractCreatePayload {
  name: string;
  type: ContractType;
  counterparty?: string;
  amount?: number;
  signed_date?: string;
  note?: string;
}

/** 更新元数据 */
export interface ContractUpdatePayload {
  name?: string;
  type?: ContractType;
  counterparty?: string;
  amount?: number;
  signed_date?: string;
  note?: string;
}

/** 合同详情 */
export interface ContractResponse {
  id: string;
  user_id: string;
  name: string;
  type: ContractType;
  file_path: string;
  parsed_text: string | null;
  status: ContractStatus;
  version: number;
  counterparty: string | null;
  amount: string | null;  // 后端返回字符串以保持 Decimal 精度
  signed_date: string | null;
  note: string | null;
  is_deleted: boolean;
  created_at: string;
  updated_at: string;
}

/** 状态轮询响应 */
export interface ContractStatusResponse {
  id: string;
  status: ContractStatus;
  parsed_text: string | null;
  error_message: string | null;
}

/** 合同列表 */
export interface ContractListResponse {
  items: ContractResponse[];
  total: number;
}

/** 保存合同原文的响应 */
export interface ContentUpdateResponse {
  id: string;
  version: number;
  updated_at: string;
}
