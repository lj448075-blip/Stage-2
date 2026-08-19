/** 日期格式化工具 */

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString("zh-CN");
}

export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString("zh-CN");
}
