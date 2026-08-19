import request from "./request";

export interface ChatSessionResponse {
  id: string;
  user_id: string;
  contract_id: string | null;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessageResponse {
  id: string;
  session_id: string;
  role: string;
  content: string;
  rating: string | null;
  created_at: string;
}

/** 创建新对话 */
export function createSession(contractId?: string, title: string = "新对话") {
  return request.post<ChatSessionResponse>("/ai-chat/sessions", {
    contract_id: contractId,
    title,
  });
}

/** 获取对话列表 */
export function listSessions() {
  return request.get<ChatSessionResponse[]>("/ai-chat/sessions");
}

/** 获取对话的消息列表 */
export function getMessages(sessionId: string) {
  return request.get<ChatMessageResponse[]>(
    `/ai-chat/sessions/${sessionId}/messages`,
  );
}

/** 对消息评分（有用/没用） */
export function rateMessage(messageId: string, rating: "useful" | "useless") {
  return request.post(`/ai-chat/messages/${messageId}/rate`, { rating });
}
