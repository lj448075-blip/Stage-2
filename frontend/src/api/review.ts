import request from "./request";
import type {
  ReviewResponse,
  ReviewSummaryResponse,
  ReviewStatusResponse,
  RiskItemResponse,
  RiskItemStatusUpdate,
} from "@/types/review";

/** 发起 AI 审核 */
export function startReview(contractId: string) {
  return request.post<ReviewResponse>(`/reviews/contracts/${contractId}/review`);
}

/** 轮询审核进度 */
export function getReviewStatus(contractId: string) {
  return request.get<ReviewStatusResponse>(
    `/reviews/contracts/${contractId}/review/status`,
  );
}

/** 获取合同的所有审核记录 */
export function listReviews(contractId: string) {
  return request.get<ReviewSummaryResponse[]>(
    `/reviews/contracts/${contractId}/reviews`,
  );
}

/** 获取单次审核详情（含风险条目） */
export function getReview(reviewId: string) {
  return request.get<ReviewResponse>(`/reviews/reviews/${reviewId}`);
}

/** 更新风险条目状态 + 备注 */
export function updateRiskItemStatus(
  riskItemId: string,
  payload: RiskItemStatusUpdate,
) {
  return request.patch<RiskItemResponse>(
    `/reviews/reviews/risk-items/${riskItemId}`,
    payload,
  );
}

/** 下载 PDF 审核报告 */
export async function downloadReport(contractId: string) {
  const response = await request.get(`/reviews/contracts/${contractId}/report`, {
    responseType: "blob",
  });
  // 从 Content-Disposition 中提取文件名，或使用默认文件名
  const disposition = response.headers["content-disposition"];
  let filename = "审核报告.pdf";
  if (disposition) {
    const match = disposition.match(/filename\*?=(?:UTF-8''(.+)|"?(.+?)"?)$/);
    if (match) {
      filename = decodeURIComponent(match[1] || match[2] || filename);
    }
  }
  // 触发浏览器下载
  const url = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  window.URL.revokeObjectURL(url);
}

/** AI 智能修改合同结果 */
export interface ReviseResult {
  contract_id: string;
  original_text: string;
  revised_text: string;
  revision_summary: string;
  changed_items: Array<{
    original: string;
    revised: string;
    reason: string;
    risk_level: string;
  }>;
  duration_seconds?: number;
}

/** AI 修改状态响应 */
export interface ReviseStatusResponse {
  contract_id: string;
  status: "idle" | "pending" | "analyzing" | "revising" | "comparing" | "done" | "failed";
  stage: string;
  error_message?: string;
  result?: ReviseResult;
}

/** 触发 AI 智能修改合同（异步模式，返回 202） */
export function startRevise(contractId: string) {
  return request.post<ReviseStatusResponse>(`/reviews/contracts/${contractId}/revise`);
}

/** 轮询 AI 修改进度 */
export function getReviseStatus(contractId: string) {
  return request.get<ReviseStatusResponse>(
    `/reviews/contracts/${contractId}/revise/status`,
  );
}

/** 应用 AI 修改（创建新版本） */
export function applyRevision(contractId: string, revisedText: string) {
  return request.post(`/reviews/contracts/${contractId}/apply-revision`, {
    revised_text: revisedText,
  });
}
