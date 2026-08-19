/** 风险等级 */
export type RiskLevel = "high" | "medium" | "low";

/** 风险类型 */
export type RiskType =
  | "违约金风险"
  | "权责划分风险"
  | "期限风险"
  | "合规缺失风险"
  | "终止条件风险"
  | "数据安全风险"
  | "争议解决风险";

/** 用户标记状态 */
export type UserStatus = "unmarked" | "need_modify" | "negotiated" | "accepted" | "ignored";

/** 风险等级标签映射 */
export const RISK_LEVEL_LABELS: Record<RiskLevel, string> = {
  high: "高风险",
  medium: "中风险",
  low: "低风险",
};

/** 风险等级颜色映射 (Element Plus tag type) */
export const RISK_LEVEL_COLORS: Record<RiskLevel, "danger" | "warning" | "info"> = {
  high: "danger",
  medium: "warning",
  low: "info",
};

/** 用户状态标签 */
export const USER_STATUS_LABELS: Record<UserStatus, string> = {
  unmarked: "未标记",
  need_modify: "需修改",
  negotiated: "已协商",
  accepted: "接受此风险",
  ignored: "已忽略",
};

/** 用户状态颜色 */
export const USER_STATUS_COLORS: Record<UserStatus, string> = {
  unmarked: "info",
  need_modify: "warning",
  negotiated: "success",
  accepted: "danger",
  ignored: "info",
};

/** 审核状态 */
export type ReviewStatus =
  | "pending"
  | "segmenting"
  | "identifying"
  | "matching_law"
  | "generating"
  | "done"
  | "failed";

/** 审核阶段中英文映射 */
export const REVIEW_STAGE_LABELS: Record<ReviewStatus, string> = {
  pending: "等待审核",
  segmenting: "正在分析合同结构...",
  identifying: "AI 正在识别风险条款...",
  matching_law: "正在匹配法律依据...",
  generating: "正在生成整改建议...",
  done: "审核完成",
  failed: "审核失败",
};

/** 单条风险条目 */
export interface RiskItemResponse {
  id: string;
  review_result_id: string;
  risk_level: RiskLevel;
  risk_type: RiskType;
  description: string;
  original_text: string;
  position_start: number | null;
  position_end: number | null;
  legal_basis: string | null;
  suggestion: string | null;
  suggested_clause: string | null;
  user_status: UserStatus;
  user_note: string | null;
}

/** 审核详情 */
export interface ReviewResponse {
  id: string;
  contract_id: string;
  status: ReviewStatus;
  duration_seconds: number | null;
  overall_assessment: string | null;
  risk_items: RiskItemResponse[];
  created_at: string;
}

/** 审核摘要（列表用） */
export interface ReviewSummaryResponse {
  id: string;
  contract_id: string;
  status: ReviewStatus;
  duration_seconds: number | null;
  overall_assessment: string | null;
  risk_count_high: number;
  risk_count_medium: number;
  risk_count_low: number;
  created_at: string;
}

/** 审核进度状态（轮询用） */
export interface ReviewStatusResponse {
  contract_id: string;
  review_id: string | null;
  status: ReviewStatus;
  stage: string | null;
  error_message: string | null;
}

/** 更新风险条目状态请求 */
export interface RiskItemStatusUpdate {
  user_status?: UserStatus;
  user_note?: string;
}
