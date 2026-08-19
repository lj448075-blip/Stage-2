import request from "./request";
import { parseContentDisposition, triggerDownload } from "@/utils/download";

export interface TemplateResponse {
  id: string;
  name: string;
  category: string;
  description: string | null;
  content: string | null;
  file_path: string;
  tips: string[] | null;
  usage_count: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface TemplateListResponse {
  items: TemplateResponse[];
  total: number;
}

export function listTemplates(category?: string, search?: string, skip = 0, limit = 50) {
  const params: Record<string, any> = { skip, limit };
  if (category) params.category = category;
  if (search) params.search = search;
  return request.get<TemplateListResponse>("/templates/", { params });
}

export async function downloadTemplate(id: string) {
  const response = await request.get(`/templates/${id}/download`, {
    responseType: "blob",
  });
  const filename = parseContentDisposition(
    response.headers["content-disposition"],
    "合同模板.docx",
  );
  triggerDownload(new Blob([(response as any).data]), filename);
}

export async function oneClickReview(id: string) {
  const { data } = await request.post(`/templates/${id}/review`);
  return data as any;
}
