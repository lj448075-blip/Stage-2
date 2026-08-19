import request from "./request";
import type {
  ContractResponse,
  ContractStatusResponse,
  ContractListResponse,
  ContractCreatePayload,
  ContractUpdatePayload,
  ContentUpdateResponse,
} from "@/types/contract";
import { parseContentDisposition, triggerDownload } from "@/utils/download";

/** 上传合同文件 */
export function uploadContract(
  file: File,
  metadata: ContractCreatePayload,
  onProgress?: (percent: number) => void,
  onRawProgress?: (event: { loaded: number; total?: number }) => void,
) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("metadata", JSON.stringify(metadata));

  return request.post<ContractResponse>("/contracts/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
    timeout: 120000, // 2 分钟超时（大文件上传）
    onUploadProgress: (progressEvent) => {
      if (onProgress && progressEvent.total) {
        onProgress(Math.round((progressEvent.loaded * 100) / progressEvent.total));
      }
      if (onRawProgress) {
        onRawProgress({ loaded: progressEvent.loaded, total: progressEvent.total });
      }
    },
  });
}

/** 获取合同列表 */
export function listContracts(skip = 0, limit = 20) {
  return request.get<ContractListResponse>("/contracts/", {
    params: { skip, limit },
  });
}

/** 获取合同详情 */
export function getContract(id: string) {
  return request.get<ContractResponse>(`/contracts/${id}`);
}

/** 轮询合同状态 */
export function getContractStatus(id: string) {
  return request.get<ContractStatusResponse>(`/contracts/${id}/status`);
}

/** 更新合同元数据 */
export function updateContract(id: string, payload: ContractUpdatePayload) {
  return request.patch<ContractResponse>(`/contracts/${id}`, payload);
}

/** 软删除合同 */
export function deleteContract(id: string) {
  return request.delete(`/contracts/${id}`);
}

/** 保存合同原文（HTML 富文本） */
export function updateContractContent(contractId: string, content: string) {
  return request.patch<ContentUpdateResponse>(`/contracts/${contractId}/content`, { content });
}

/** 导出合同文本（基于最新编辑内容） */
export async function exportContract(contractId: string, format: "txt" | "html" | "docx" | "pdf" = "txt") {
  const response = await request.get(`/contracts/${contractId}/export`, {
    params: { format },
    responseType: "blob",
  });
  const disposition = response.headers["content-disposition"] as string | undefined;
  const extMap: Record<string, string> = {
    txt: "txt",
    html: "html",
    docx: "docx",
    pdf: "pdf",
  };
  const ext = extMap[format] || "txt";
  const filename = parseContentDisposition(disposition, `contract.${ext}`);
  triggerDownload(new Blob([response.data as BlobPart]), filename);
}
