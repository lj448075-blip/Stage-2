/** 合同状态标签与颜色映射 */

export const CONTRACT_STATUS_LABELS: Record<string, string> = {
  pending_parse: "待解析",
  parsing: "解析中",
  pending_review: "待审核",
  reviewing: "审核中",
  review_done: "已完成",
  review_failed: "失败",
};

export const CONTRACT_STATUS_COLORS: Record<string, string> = {
  pending_parse: "info",
  parsing: "warning",
  pending_review: "primary",
  reviewing: "warning",
  review_done: "success",
  review_failed: "danger",
};
