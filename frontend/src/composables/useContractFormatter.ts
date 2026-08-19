/**
 * 合同文本格式化工具
 * 将纯文本或简单 HTML 的合同内容转换为规范的结构化 HTML，
 * 并提供统一的合同文本样式 class 约定。
 */

export function useContractFormatter() {
  function stripHtml(html: string): string {
    const tmp = document.createElement("div");
    tmp.innerHTML = html;
    return tmp.textContent || tmp.innerText || "";
  }

  function escapeRegExp(str: string): string {
    return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  /**
   * 将合同文本格式化为规范的 HTML 结构
   * 自动识别：标题、章节、子条款、当事人信息、结尾签署、普通段落
   */
  function formatContractText(rawText: string): string {
    const text = stripHtml(rawText).trim();
    if (!text) return "";

    const lines = text.split(/\r?\n/).map((l) => l.trim()).filter((l) => l.length > 0);
    if (lines.length === 0) return "";

    const result: string[] = [];
    let foundTitle = false;

    const isSectionTitle = (line: string): boolean => {
      if (/^第[一二三四五六七八九十百千0-9]+[章节条编篇]/.test(line)) return true;
      if (/^[一二三四五六七八九十]+、/.test(line)) return true;
      if (/^[0-9]+[.、\s]/.test(line) && line.length < 40) return true;
      if (/^[（(][一二三四五六七八九十0-9]+[）)]/.test(line) && line.length < 40) return true;
      return false;
    };

    const isSubClause = (line: string): boolean => {
      return /^[0-9]+\.[0-9]+/.test(line);
    };

    const isContractTitle = (line: string, index: number): boolean => {
      if (index > 3) return false;
      if (line.length < 4 || line.length > 40) return false;
      if (/(合同|协议|承诺书|保证书|意向书|备忘录|章程|约定书)$/.test(line)) return true;
      if (/^[\u4e00-\u9fa5]+（[^）]+）$/.test(line) && line.length < 30) return true;
      return false;
    };

    const isPartyInfo = (line: string): boolean => {
      if (/^(出租方|承租方|甲方|乙方|丙方|买方|卖方|发包方|承包方|出借方|借款方)/.test(line)) return true;
      if (/^甲方[（(]以下简称/.test(line)) return true;
      if (/^(姓名|名称|身份证|统一社会信用代码|联系电话|联系地址|地址|法定代表人)/.test(line)) return true;
      return false;
    };

    const isEnding = (line: string): boolean => {
      if (/^(以下空白|无正文|签章|签字|盖章|签署|签订日期|签订地点)/.test(line)) return true;
      if (/^[甲乙丙丁]方（盖章|签字|签章）/.test(line)) return true;
      if (/^法定代表人/.test(line)) return true;
      if (/^日期：?\s*$/.test(line)) return true;
      return false;
    };

    let inPartySection = false;
    let partyBuffer: string[] = [];

    const flushPartySection = () => {
      if (partyBuffer.length > 0) {
        result.push(`<div class="contract-party-section">`);
        result.push(`<p>${partyBuffer.join("")}</p>`);
        result.push(`</div>`);
        partyBuffer = [];
      }
    };

    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];

      if (!foundTitle && isContractTitle(line, i)) {
        flushPartySection();
        result.push(`<h1 class="contract-title">${line}</h1>`);
        foundTitle = true;
        continue;
      }

      if (isSectionTitle(line)) {
        flushPartySection();
        inPartySection = false;
        result.push(`<h2 class="contract-section">${line}</h2>`);
        continue;
      }

      if (isSubClause(line)) {
        flushPartySection();
        inPartySection = false;
        result.push(`<h3 class="contract-clause">${line}</h3>`);
        continue;
      }

      if (isEnding(line)) {
        flushPartySection();
        inPartySection = false;
        result.push(`<p class="contract-ending">${line}</p>`);
        continue;
      }

      if (isPartyInfo(line) && !inPartySection && result.length < 20) {
        inPartySection = true;
        partyBuffer.push(line);
        continue;
      }

      if (inPartySection) {
        partyBuffer.push(line);
        continue;
      }

      flushPartySection();
      result.push(`<p class="contract-paragraph">${line}</p>`);
    }

    flushPartySection();

    if (!foundTitle && result.length > 0) {
      const firstLine = lines[0];
      if (firstLine && firstLine.length < 50) {
        result.shift();
        result.unshift(`<h1 class="contract-title">${firstLine}</h1>`);
      }
    }

    return result.join("\n");
  }

  /**
   * 在 HTML 中高亮指定文本片段
   */
  function highlightTextInHtml(html: string, text: string, className: string): string {
    if (!text || !html) return html;
    const plain = stripHtml(text).trim();
    if (!plain || plain.length < 2) return html;

    const escaped = escapeRegExp(plain);
    const re = new RegExp(escaped, "g");

    const allMatches: Array<{ start: number; end: number }> = [];
    let match: RegExpExecArray | null;
    let current = html;

    while ((match = re.exec(current)) !== null) {
      const start = match.index;
      const end = start + match[0].length;
      let insideTag = false;
      for (let i = start; i < end; i++) {
        if (current[i] === "<") insideTag = true;
        if (current[i] === ">") insideTag = false;
      }
      if (!insideTag) {
        allMatches.push({ start, end });
      }
      if (match.index === re.lastIndex) re.lastIndex++;
    }

    if (allMatches.length === 0) return html;

    let offset = 0;
    let output = current;
    for (const m of allMatches) {
      const before = output.slice(0, m.start + offset);
      const matched = output.slice(m.start + offset, m.end + offset);
      const after = output.slice(m.end + offset);
      const replacement = `<span class="${className}">${matched}</span>`;
      output = before + replacement + after;
      offset += replacement.length - matched.length;
    }

    return output;
  }

  return {
    stripHtml,
    formatContractText,
    highlightTextInHtml,
  };
}
