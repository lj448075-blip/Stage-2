import { defineStore } from "pinia";
import { ref } from "vue";
import * as reviewApi from "@/api/review";
import type {
  ReviewResponse,
  ReviewSummaryResponse,
  ReviewStatusResponse,
  RiskItemResponse,
  RiskItemStatusUpdate,
} from "@/types/review";

export const useReviewStore = defineStore("review", () => {
  const currentReview = ref<ReviewResponse | null>(null);
  const reviewList = ref<ReviewSummaryResponse[]>([]);
  const polling = ref(false);

  /** 发起审核 */
  async function startReview(contractId: string): Promise<ReviewResponse> {
    const { data } = await reviewApi.startReview(contractId);
    currentReview.value = data;
    return data;
  }

  /** 轮询审核进度 */
  async function pollStatus(contractId: string): Promise<ReviewStatusResponse> {
    const { data } = await reviewApi.getReviewStatus(contractId);
    return data;
  }

  /** 获取审核详情 */
  async function fetchReview(reviewId: string) {
    const { data } = await reviewApi.getReview(reviewId);
    currentReview.value = data;
    return data;
  }

  /** 获取合同的所有审核记录 */
  async function fetchReviews(contractId: string) {
    const { data } = await reviewApi.listReviews(contractId);
    reviewList.value = data;
    return data;
  }

  /** 更新风险条目状态 */
  async function updateRiskItem(
    riskItemId: string,
    payload: RiskItemStatusUpdate,
  ): Promise<RiskItemResponse> {
    const { data } = await reviewApi.updateRiskItemStatus(riskItemId, payload);
    // 同步更新 currentReview 中的对应条目
    if (currentReview.value) {
      const idx = currentReview.value.risk_items.findIndex(
        (r) => r.id === riskItemId,
      );
      if (idx !== -1) {
        currentReview.value.risk_items[idx] = data;
      }
    }
    return data;
  }

  function reset() {
    currentReview.value = null;
    reviewList.value = [];
    polling.value = false;
  }

  return {
    currentReview,
    reviewList,
    polling,
    startReview,
    pollStatus,
    fetchReview,
    fetchReviews,
    updateRiskItem,
    reset,
  };
});
