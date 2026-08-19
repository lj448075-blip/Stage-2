/** 文件下载工具 */

/**
 * 解析 Content-Disposition 响应头中的文件名。
 * 支持 RFC 5987 filename*=UTF-8''encoded 和普通 filename="..." 两种格式。
 */
export function parseContentDisposition(disposition: string | undefined, fallback: string): string {
  if (!disposition) return fallback;
  const match = disposition.match(/filename\*?=(?:UTF-8['"]?([^"']+?)['"]?\s*$|["']?([^"']+?)["']?\s*$)/);
  if (match) {
    return decodeURIComponent(match[1] || match[2] || fallback);
  }
  return fallback;
}

/** 触发浏览器下载指定 Blob */
export function triggerDownload(blob: Blob, filename: string): void {
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  window.URL.revokeObjectURL(url);
}
