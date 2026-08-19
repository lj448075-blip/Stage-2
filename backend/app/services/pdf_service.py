"""WeasyPrint HTML → PDF 审核报告生成服务。"""

import logging
from datetime import datetime, timezone
from pathlib import Path
from string import Template
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)

_REPORT_TEMPLATE = Template("""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<style>
  @page { size: A4; margin: 2.5cm 2cm; }
  body { font-family: "WenQuanYi Micro Hei", "PingFang SC", "Microsoft YaHei", "Noto Sans SC", sans-serif; font-size: 13px; line-height: 1.8; color: #333; }
  .cover { text-align: center; padding: 80px 0 40px; page-break-after: always; }
  .cover h1 { font-size: 28px; margin-bottom: 12px; }
  .cover .report-id { font-size: 14px; color: #666; margin-bottom: 40px; }
  .cover .meta { font-size: 14px; color: #555; }
  .cover .meta p { margin: 8px 0; }
  h2 { font-size: 20px; border-bottom: 2px solid #409EFF; padding-bottom: 6px; margin-top: 28px; }
  .summary { display: flex; gap: 24px; margin: 20px 0; }
  .summary .stat { flex: 1; text-align: center; padding: 16px; border-radius: 8px; }
  .stat.total { background: #ecf5ff; } .stat.high { background: #fef0f0; } .stat.medium { background: #fdf6ec; } .stat.low { background: #f4f4f5; }
  .stat .num { font-size: 36px; font-weight: 700; display: block; }
  .stat.high .num { color: #f56c6c; } .stat.medium .num { color: #e6a23c; } .stat.low .num { color: #909399; }
  .stat .label { font-size: 12px; color: #888; }
  .assessment { background: #f5f7fa; padding: 16px; border-radius: 8px; margin: 16px 0; }
  .risk-item { margin: 20px 0; padding: 16px; border-left: 4px solid #ccc; background: #fafafa; border-radius: 4px; }
  .risk-item.high { border-left-color: #f56c6c; } .risk-item.medium { border-left-color: #e6a23c; } .risk-item.low { border-left-color: #909399; }
  .risk-item .ri-header { margin-bottom: 10px; }
  .risk-item .ri-tag { display: inline-block; padding: 2px 10px; border-radius: 4px; font-size: 12px; color: #fff; margin-right: 8px; }
  .ri-tag.high { background: #f56c6c; } .ri-tag.medium { background: #e6a23c; } .ri-tag.low { background: #909399; }
  .ri-block { margin: 10px 0; padding: 10px; background: #fff; border-radius: 4px; }
  .ri-label { font-weight: 600; font-size: 12px; color: #666; margin-bottom: 6px; }
  blockquote { margin: 0; padding-left: 12px; border-left: 3px solid #dcdfe6; color: #666; font-style: italic; }
  blockquote.suggested { border-left-color: #67c23a; color: #333; font-style: normal; }
  .disclaimer { margin-top: 40px; padding: 16px; background: #fff3cd; border-radius: 8px; font-size: 12px; color: #856404; page-break-before: always; }
  .user-mark { margin-top: 8px; font-size: 12px; color: #888; }
</style>
</head>
<body>

<div class="cover">
  <h1>合同审核报告</h1>
  <div class="report-id">报告编号：$report_id</div>
  <div class="meta">
    <p><strong>合同名称：</strong>$contract_name</p>
    <p><strong>合同类型：</strong>$contract_type</p>
    <p><strong>审核日期：</strong>$review_date</p>
    <p><strong>审核耗时：</strong>$duration</p>
  </div>
</div>

<h2>一、审核总览</h2>
<div class="summary">
  <div class="stat total"><span class="num">$total_risks</span><span class="label">风险总数</span></div>
  <div class="stat high"><span class="num">$high_count</span><span class="label">高风险</span></div>
  <div class="stat medium"><span class="num">$medium_count</span><span class="label">中风险</span></div>
  <div class="stat low"><span class="num">$low_count</span><span class="label">低风险</span></div>
</div>

<div class="assessment">
  <strong>总体评价：</strong>$overall_assessment
</div>

<h2>二、风险条款详细分析</h2>
$risk_items_html

<h2>三、审核建议</h2>
<p>以上风险分析基于 AI 算法生成，建议用户重点关注高风险和中风险条款。对于高风险条款，建议在签署前与对方协商修改；对于中风险条款，建议根据实际业务情况评估是否接受；低风险条款可酌情处理。</p>
<p>每条风险均附有法律依据和修改建议，用户可参考建议条款示例与对方进行磋商。</p>

<div class="disclaimer">
  <strong>免责声明</strong>
  <p>本报告由文契风控 AI 系统自动生成，仅供用户参考，不构成正式法律意见。合同涉及重大利益或复杂法律问题的，请咨询具有执业资格的律师。</p>
  <p>报告生成时间：$generated_at</p>
</div>

</body>
</html>""")


class PdfService:
    """HTML → PDF 审核报告生成。"""

    @staticmethod
    async def generate_review_report(
        contract_name: str,
        contract_type: str,
        review_data: dict[str, Any],
        risk_items: list[dict[str, Any]],
        output_path: str,
    ) -> str:
        review_date = _format_dt(review_data.get("created_at"))
        duration = f"{review_data.get('duration_seconds') or 0} 秒"
        overall = review_data.get("overall_assessment") or "暂无总体评价"

        counts = {"high": 0, "medium": 0, "low": 0}
        for item in risk_items:
            lv = item.get("risk_level", "low")
            if lv in counts:
                counts[lv] += 1

        risk_html_parts: list[str] = []
        for item in risk_items:
            level = item.get("risk_level", "low")
            user_status = item.get("user_status", "")
            user_note = item.get("user_note", "")
            status_text = _USER_STATUS_MAP.get(user_status, "")

            html = f'<div class="risk-item {level}">'
            html += f'<div class="ri-header"><span class="ri-tag {level}">{_LEVEL_MAP.get(level, level)}</span> <strong>{_escape(item.get("risk_type", ""))}</strong></div>'
            html += f'<p>{_escape(item.get("description", ""))}</p>'

            if item.get("original_text"):
                html += f'<div class="ri-block"><div class="ri-label">原文引用</div><blockquote>{_escape(item.get("original_text", ""))}</blockquote></div>'

            if item.get("legal_basis"):
                html += f'<div class="ri-block"><div class="ri-label">法律依据</div><p>{_escape(item.get("legal_basis", ""))}</p></div>'

            if item.get("suggestion"):
                html += f'<div class="ri-block"><div class="ri-label">修改建议</div><p>{_escape(item.get("suggestion", ""))}</p></div>'

            if item.get("suggested_clause"):
                html += f'<div class="ri-block"><div class="ri-label">建议条款示例</div><blockquote class="suggested">{_escape(item.get("suggested_clause", ""))}</blockquote></div>'

            if status_text:
                extra = f"，备注：{_escape(user_note)}" if user_note else ""
                html += f'<div class="user-mark">用户标记：{status_text}{extra}</div>'

            html += "</div>"
            risk_html_parts.append(html)

        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        html_content = _REPORT_TEMPLATE.substitute(
            report_id=_escape(str(review_data.get("id", ""))),
            contract_name=_escape(contract_name),
            contract_type=_escape(contract_type),
            review_date=review_date,
            duration=duration,
            total_risks=str(len(risk_items)),
            high_count=str(counts["high"]),
            medium_count=str(counts["medium"]),
            low_count=str(counts["low"]),
            overall_assessment=_escape(overall),
            risk_items_html="\n".join(risk_html_parts),
            generated_at=now_str,
        )

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        try:
            from weasyprint import HTML
            HTML(string=html_content).write_pdf(output_path)
        except Exception:
            logger.exception("WeasyPrint PDF 生成失败")
            raise RuntimeError("PDF 报告生成失败，请稍后重试")

        return output_path


_LEVEL_MAP = {"high": "高风险", "medium": "中风险", "low": "低风险"}
_USER_STATUS_MAP = {
    "unmarked": "",
    "need_modify": "需修改",
    "negotiated": "已协商",
    "accepted": "接受此风险",
    "ignored": "已忽略",
}


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _format_dt(iso_str: str | None) -> str:
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M")
    except (ValueError, TypeError):
        return iso_str
