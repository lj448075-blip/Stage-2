"""Dify AI 工作流集成 — 发送合同文本到 Dify 工作流，获取审核结果。

Dify Workflow API:
    POST /v1/workflows/run
    Body: { inputs: {...}, response_mode: "blocking"|"streaming", user: "..." }
    Response: { workflow_run_id, data: { status, outputs: {...}, error, elapsed_time } }

参考：https://docs.dify.ai/api-reference/workflows/run-workflow-by-id
"""

import json
import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

# 模拟审核结果 — 当 DIFY_API_KEY 未配置时降级使用
_MOCK_REVIEW_OUTPUT: dict[str, Any] = {
    "overall_assessment": "该合同整体风险可控，共发现 2 项中高风险和 2 项低风险条款。建议重点关注违约金比例和单方变更权条款，协商修改后再行签署。",
    "risk_items": [
        {
            "risk_level": "high",
            "risk_type": "违约金风险",
            "description": "违约金约定为合同总额的 50%，超过法定标准（30%），属于过高违约金，法院可能不予支持",
            "original_text": "若一方违反合同约定，需向对方支付合同总额 50% 的违约金。",
            "legal_basis": "《中华人民共和国民法典》第 585 条：约定的违约金过分高于造成的损失的，当事人可以请求人民法院或者仲裁机构予以适当减少。违约金超过造成损失的 30% 的，一般可以认定为民法典第 585 条规定的'过分高于造成的损失'。",
            "suggestion": "建议将违约金比例调整为不超过合同总额的 30%，以符合司法实践的认定标准",
            "suggested_clause": "若一方违反合同约定，违约方应向守约方支付违约金，违约金不得超过实际损失的 130%。因违约造成的损失难以计算的，违约金上限为合同总额的 30%。",
        },
        {
            "risk_level": "high",
            "risk_type": "权责划分风险",
            "description": "合同赋予甲方单方面变更服务内容的权利，乙方仅有'被告知'的权利，存在权利义务不对等的风险",
            "original_text": "甲方有权根据业务需要随时调整服务范围，乙方应予以配合。甲方调整服务范围时，应提前 3 日通知乙方。",
            "legal_basis": "《中华人民共和国民法典》第 497 条：提供格式条款一方不合理地免除或者减轻其责任、加重对方责任、限制对方主要权利的，该格式条款无效。",
            "suggestion": "建议增加双方协商机制，重大变更需经乙方书面同意，防止甲方单方变更权被滥用",
            "suggested_clause": "服务范围的调整应由甲、乙双方协商一致。甲方如需调整服务范围，应提前 15 个工作日书面通知乙方，经乙方书面确认后方可生效。如变更导致服务费用或工作量发生重大变化，双方应另行签订补充协议。",
        },
        {
            "risk_level": "medium",
            "risk_type": "期限风险",
            "description": "合同约定了'到期自动续期一年'条款，可能导致乙方在不知情的情况下被长期绑定，缺乏主动选择权",
            "original_text": "本合同有效期一年，到期自动续期一年，除非任何一方在到期前 30 日书面通知对方不再续约。",
            "legal_basis": "《中华人民共和国民法典》第 470 条：合同的内容由当事人约定。续约条款应确保双方在续约前有充分的时间了解合同履行情况并作出真实意思表示。",
            "suggestion": "建议将自动续期改为协商续期，或延长不续约通知期限至 60 日，给双方充分的决策时间",
            "suggested_clause": "本合同有效期一年。合同到期前 60 日，任何一方可书面通知对方不再续约。双方均未提出不续约的，合同自动续期一年。续约前 30 日，双方应就合同履行情况进行评估，并协商续约条款是否需要调整。",
        },
        {
            "risk_level": "low",
            "risk_type": "争议解决风险",
            "description": "争议管辖法院约定在甲方所在地，增加了乙方的维权成本和诉讼负担",
            "original_text": "因履行本合同发生争议，双方协商不成的，应向甲方所在地人民法院提起诉讼。",
            "legal_basis": "《中华人民共和国民事诉讼法》第 35 条：合同或者其他财产权益纠纷的当事人可以书面协议选择与争议有实际联系的地点的人民法院管辖。",
            "suggestion": "建议改为合同履行地或被告所在地法院管辖，更为公平合理",
            "suggested_clause": "因履行本合同发生争议，双方应友好协商解决；协商不成的，任何一方均有权向被告所在地或合同履行地人民法院提起诉讼。",
        },
    ],
}


class DifyService:
    """Dify AI 审核工作流封装。

    审核工作流期望的 inputs:
        - contract_text: str     # 合同全文
        - contract_type: str     # 合同类型
        - contract_name: str     # 合同名称（可选）

    工作流 outputs（JSON 字符串）:
        - overall_assessment: str          # 总体评价
        - risk_items: list[RiskItemDict]   # 风险条目列表
    """

    _TIMEOUT = 600  # 工作流最长等待 10 分钟（后台任务中运行）

    @staticmethod
    async def run_review(
        contract_text: str,
        contract_type: str,
        contract_name: str = "",
    ) -> dict[str, Any]:
        """调用 Dify 工作流对合同文本进行审核。

        Returns:
            {"overall_assessment": str, "risk_items": list[dict]}

        Raises:
            RuntimeError: Dify 调用失败或返回异常
        """
        if not settings.DIFY_API_KEY:
            logger.info("DIFY_API_KEY 未配置，使用模拟审核结果")
            return _MOCK_REVIEW_OUTPUT

        try:
            result = await DifyService._call_workflow(contract_text, contract_type, contract_name)
            return DifyService._parse_workflow_output(result)
        except Exception:
            logger.exception("Dify 工作流调用失败")
            raise RuntimeError("AI 审核服务暂时不可用，请稍后重试") from None

    @staticmethod
    async def _call_workflow(
        contract_text: str,
        contract_type: str,
        contract_name: str,
    ) -> dict[str, Any]:
        """调用 Dify Workflow API 或 OpenAI 兼容 API（blocking 模式）。"""
        api_mode = settings.DIFY_API_MODE.lower()

        if api_mode == "openai":
            # OpenAI 兼容模式：构造结构化 prompt 请求 AI 返回 JSON
            review_prompt = f"""你是一位资深的中国法律合同审核专家。请仔细审核以下合同并返回结构化的 JSON 结果。

合同名称：{contract_name or '（未指定）'}
合同类型：{contract_type or '（未指定）'}

合同全文：
{contract_text}

请严格按照以下 JSON 格式返回审核结果（不要添加任何 markdown 标记或解释性文本，只返回纯 JSON）：

{{
  "overall_assessment": "对合同整体的 2-3 句话的总体评价",
  "risk_items": [
    {{
      "risk_level": "high|medium|low",
      "risk_type": "风险类别名称（如违约金风险、权责划分风险等）",
      "description": "对该风险条款的详细分析",
      "original_text": "从合同中引用的原始条款文本",
      "legal_basis": "引用相关法律条文（如《中华人民共和国民法典》第 XXX 条）",
      "suggestion": "修改建议",
      "suggested_clause": "建议替换的条款文本（如不适用可留空）"
    }}
  ]
}}

要求：
1. 至少识别 3 个风险项（如合同过短或明显合法可减少）
2. high 风险项应标注真正严重的法律问题
3. legal_basis 必须引用具体的中国法律条文
4. 返回必须是合法的 JSON 格式，不要包含任何其他文本"""

            url = f"{settings.DIFY_API_BASE_URL}/chat/completions"
            headers = {
                "Authorization": f"Bearer {settings.DIFY_API_KEY}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": settings.DIFY_MODEL,
                "messages": [
                    {
                        "role": "system",
                        "content": "你是一位严谨的中国法律合同审核专家。你的所有输出必须是合法的 JSON 格式，不能包含任何解释性文本。"
                    },
                    {"role": "user", "content": review_prompt}
                ],
                "temperature": 0.3,
                "max_tokens": 4000,
            }

            async with httpx.AsyncClient(timeout=DifyService._TIMEOUT) as client:
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                # 清理可能的 markdown 标记
                content = content.strip()
                if content.startswith("```"):
                    content = content[3:]
                    if content.startswith("json"):
                        content = content[4:]
                    content = content.rstrip("`").strip()
                if content.endswith("```"):
                    content = content[:-3].strip()
                # 包装成 Dify 兼容的格式
                try:
                    parsed = json.loads(content)
                    return {"data": {"status": "succeeded", "outputs": {"result": parsed}}}
                except json.JSONDecodeError:
                    logger.warning("AI 返回内容无法解析为 JSON，返回原始文本: %s", content[:200])
                    return {"data": {"status": "succeeded", "outputs": {"text": content}}}

        # 默认 Dify Workflow API
        url = f"{settings.DIFY_API_BASE_URL}/workflows/run"
        headers = {
            "Authorization": f"Bearer {settings.DIFY_API_KEY}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "inputs": {
                "contract_text": contract_text,
                "contract_type": contract_type,
                "contract_name": contract_name,
            },
            "response_mode": "blocking",
            "user": "wenqi-system",
        }

        async with httpx.AsyncClient(timeout=DifyService._TIMEOUT) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            return resp.json()

    @staticmethod
    def _parse_workflow_output(raw: dict[str, Any]) -> dict[str, Any]:
        """从 Dify 工作流原始响应中提取审核结果。

        Dify blocking 响应格式:
            {"workflow_run_id": "...", "data": {"status": "succeeded", "outputs": {...}}}

        outputs 中包含 "result" 或 "output" 字段，值为 JSON 字符串。
        """
        data = raw.get("data", raw)
        status = data.get("status", "")
        if status and status not in ("succeeded", "partial-succeeded"):
            error = data.get("error", "未知错误")
            raise RuntimeError(f"Dify 工作流执行失败: {error}")

        outputs = data.get("outputs", {})

        # 常见字段名兼容：result / output / text / review_result
        raw_output = (
            outputs.get("result")
            or outputs.get("output")
            or outputs.get("text")
            or outputs.get("review_result")
            or ""
        )
        if isinstance(raw_output, str):
            if raw_output.strip():
                try:
                    return json.loads(raw_output)
                except json.JSONDecodeError:
                    # 不是 JSON，作为纯文本总体评价返回
                    return {"overall_assessment": raw_output, "risk_items": []}
            raise RuntimeError("Dify 工作流未返回有效审核结果")

        if isinstance(raw_output, dict):
            return raw_output

        raise RuntimeError(f"无法解析 Dify 工作流输出: {type(raw_output)}")

    @staticmethod
    async def revise_contract(
        contract_text: str,
        risk_items: list[dict],
        contract_type: str = "",
        contract_name: str = "",
    ) -> dict[str, Any]:
        """根据审核风险，AI 智能修改合同文本。

        Args:
            contract_text: 原始合同文本（HTML 格式）
            risk_items: 风险条目列表
            contract_type: 合同类型
            contract_name: 合同名称

        Returns:
            {"revised_text": str, "revision_summary": str, "changed_items": list[dict]}
        """
        if not settings.DIFY_API_KEY:
            logger.info("DIFY_API_KEY 未配置，使用模拟修改结果")
            return _MOCK_REVISE_OUTPUT

        # 构造风险摘要
        risk_summary_parts = []
        for i, item in enumerate(risk_items, 1):
            level = item.get("risk_level", "low")
            risk_type = item.get("risk_type", "")
            original = item.get("original_text", "")
            suggestion = item.get("suggestion", "")
            suggested_clause = item.get("suggested_clause", "")
            risk_summary_parts.append(
                f"{i}. [{level}] {risk_type}\n"
                f"   原文：{original}\n"
                f"   建议：{suggestion}\n"
                f"   建议条款：{suggested_clause}"
            )
        risk_summary = "\n\n".join(risk_summary_parts)

        revise_prompt = f"""你是一位资深的中国法律合同审核与修改专家。请根据以下风险分析，对合同文本进行针对性修改。

【合同信息】
合同名称：{contract_name or '（未指定）'}
合同类型：{contract_type or '（未指定）'}

【风险分析】
{risk_summary}

【原始合同文本（HTML 格式）】
{contract_text}

请严格按照以下要求修改合同：
1. 仅修改存在风险的条款，保持其他内容不变
2. 修改后的条款应符合中国法律法规，同时保持商业合理性
3. 保持原文的 HTML 格式和结构
4. 修改要精准，不能引入新的法律风险

请返回 JSON 格式的结果（不要包含任何 markdown 标记，只返回纯 JSON）：
{{
  "revised_text": "修改后的完整合同 HTML 文本",
  "revision_summary": "修改说明（简要概述修改了哪些条款，为什么修改）",
  "changed_items": [
    {{
      "original": "原文条款",
      "revised": "修改后条款",
      "reason": "修改原因",
      "risk_level": "high/medium/low"
    }}
  ]
}}"""

        try:
            api_mode = settings.DIFY_API_MODE.lower()

            if api_mode == "openai":
                # OpenAI 兼容模式
                url = f"{settings.DIFY_API_BASE_URL}/chat/completions"
                headers = {
                    "Authorization": f"Bearer {settings.DIFY_API_KEY}",
                    "Content-Type": "application/json",
                }
                payload = {
                    "model": settings.DIFY_MODEL,
                    "messages": [
                        {
                            "role": "system",
                            "content": "你是一位严谨的中国法律合同修改专家。你的所有输出必须是合法的 JSON 格式，不能包含任何解释性文本。"
                        },
                        {"role": "user", "content": revise_prompt}
                    ],
                    "temperature": 0.3,
                    "max_tokens": 8000,
                }

                async with httpx.AsyncClient(timeout=600) as client:
                    resp = await client.post(url, headers=headers, json=payload)
                    resp.raise_for_status()
                    data = resp.json()
                    content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                    content = content.strip()
                    if content.startswith("```"):
                        content = content[3:]
                        if content.startswith("json"):
                            content = content[4:]
                        content = content.rstrip("`").strip()
                    if content.endswith("```"):
                        content = content[:-3].strip()
                    try:
                        parsed = json.loads(content)
                        return parsed
                    except json.JSONDecodeError:
                        logger.warning("AI 修改结果无法解析为 JSON，返回原始文本: %s", content[:200])
                        return {
                            "revised_text": contract_text,
                            "revision_summary": "AI 修改结果解析失败，请重试",
                            "changed_items": [],
                        }
            else:
                # Dify Workflow 模式 — 将修改请求作为工作流调用
                url = f"{settings.DIFY_API_BASE_URL}/workflows/run"
                headers = {
                    "Authorization": f"Bearer {settings.DIFY_API_KEY}",
                    "Content-Type": "application/json",
                }
                payload: dict[str, Any] = {
                    "inputs": {
                        "contract_text": contract_text,
                        "risk_items": json.dumps(risk_items, ensure_ascii=False),
                        "contract_type": contract_type,
                        "contract_name": contract_name,
                        "task_type": "revise",
                    },
                    "response_mode": "blocking",
                    "user": "wenqi-system",
                }

                async with httpx.AsyncClient(timeout=600) as client:
                    resp = await client.post(url, headers=headers, json=payload)
                    resp.raise_for_status()
                    raw = resp.json()

                # 解析工作流输出
                data = raw.get("data", raw)
                status = data.get("status", "")
                if status and status not in ("succeeded", "partial-succeeded"):
                    error = data.get("error", "未知错误")
                    raise RuntimeError(f"Dify 工作流执行失败: {error}")

                outputs = data.get("outputs", {})
                raw_output = (
                    outputs.get("result")
                    or outputs.get("output")
                    or outputs.get("text")
                    or outputs.get("revise_result")
                    or ""
                )
                if isinstance(raw_output, str):
                    if raw_output.strip():
                        try:
                            return json.loads(raw_output)
                        except json.JSONDecodeError:
                            logger.warning("Dify 工作流输出无法解析为 JSON: %s", raw_output[:200])
                            return {
                                "revised_text": contract_text,
                                "revision_summary": raw_output or "AI 修改结果解析失败，请重试",
                                "changed_items": [],
                            }
                elif isinstance(raw_output, dict):
                    return raw_output

                raise RuntimeError("Dify 工作流未返回有效修改结果")

        except Exception:
            logger.exception("AI 合同修改调用失败")
            raise RuntimeError("AI 合同修改服务暂时不可用，请稍后重试") from None


_MOCK_REVISE_OUTPUT: dict[str, Any] = {
    "revision_summary": "已根据风险分析对合同进行了以下修改：1. 将违约金比例从每日1%调整为每日万分之五，符合司法实践标准；2. 明确了押金退还条件和流程，避免纠纷；3. 完善了租赁期限和续租条款，保障双方权益。",
    "revised_text": """<h2>房屋租赁合同</h2>
<p><strong>出租方（甲方）：</strong>____________________</p>
<p><strong>承租方（乙方）：</strong>____________________</p>
<p>根据《中华人民共和国民法典》及相关法律法规，甲乙双方在平等、自愿、公平、诚实信用的基础上，就乙方承租甲方房屋事宜，订立本合同。</p>

<h3>第一条 房屋基本情况</h3>
<p>1.1 甲方将坐落于__________市__________区__________路__________号__________室的房屋出租给乙方使用。</p>
<p>1.2 房屋建筑面积：__________平方米；房屋用途：__________。</p>

<h3>第二条 租赁期限</h3>
<p>2.1 租赁期限自______年____月____日起至______年____月____日止，共计______个月。</p>
<p>2.2 租赁期满，甲方有权收回房屋，乙方应如期交还。乙方如要求续租，须在租赁期满前30日书面通知甲方，经甲方同意后，双方重新签订租赁合同。同等条件下，乙方享有优先承租权。</p>

<h3>第三条 租金及支付方式</h3>
<p>3.1 该房屋月租金为人民币__________元（大写：__________元整）。</p>
<p>3.2 租金支付方式：□ 月付 □ 季付 □ 半年付 □ 年付。乙方应在每[周期]开始前5日内支付当期租金。</p>
<p>3.3 支付方式：银行转账。甲方指定收款账户：____________________。</p>

<h3>第四条 押金</h3>
<p>4.1 乙方应于本合同签订之日向甲方支付押金人民币__________元（大写：__________元整）。</p>
<p>4.2 租赁期满或合同解除后，房屋及其附属设施如无损坏，乙方结清各项费用并交还房屋钥匙后15个工作日内，甲方应将押金全额退还乙方，不计利息。如因乙方原因造成房屋损坏或欠费，甲方有权从押金中扣除相应费用，不足部分乙方应补足。</p>

<h3>第五条 房屋维修与保养</h3>
<p>5.1 租赁期间，甲方应保障房屋及其附属设施的正常使用。房屋主体结构及重大维修由甲方负责。</p>
<p>5.2 因乙方使用不当造成房屋或设施损坏的，乙方应负责修复或赔偿。</p>
<p>5.3 乙方应合理使用并爱护该房屋及其附属设施，发现该房屋及其附属设施有损坏或故障时，应及时通知甲方修复。</p>

<h3>第六条 违约责任</h3>
<p>6.1 乙方逾期支付租金的，每逾期一日，应按当期应付租金的<strong>万分之五</strong>向甲方支付违约金。逾期超过15日的，甲方有权单方解除合同，并有权要求乙方支付相当于一个月租金的违约金。</p>
<p>6.2 租赁期内，甲方需提前收回房屋的，应提前30日书面通知乙方，并双倍返还押金；乙方需提前退租的，应提前30日书面通知甲方，并支付相当于一个月租金的违约金。</p>
<p>6.3 因不可抗力导致本合同无法继续履行的，双方均不承担违约责任。</p>

<h3>第七条 争议解决</h3>
<p>7.1 因本合同发生的争议，由双方协商解决；协商不成的，任何一方均有权向<strong>房屋所在地</strong>人民法院提起诉讼。</p>

<h3>第八条 其他约定</h3>
<p>8.1 本合同未尽事宜，双方可另行签订补充协议。补充协议与本合同具有同等法律效力。</p>
<p>8.2 本合同一式两份，甲乙双方各执一份，自双方签字或盖章之日起生效。</p>
<br>
<p><strong>甲方（签字/盖章）：</strong>____________________</p>
<p><strong>日期：</strong>______年____月____日</p>
<br>
<p><strong>乙方（签字/盖章）：</strong>____________________</p>
<p><strong>日期：</strong>______年____月____日</p>""",
    "changed_items": [
        {
            "original": "乙方逾期支付租金的，每逾期一日，应按当期应付租金的1%向甲方支付违约金。",
            "revised": "乙方逾期支付租金的，每逾期一日，应按当期应付租金的万分之五向甲方支付违约金。逾期超过15日的，甲方有权单方解除合同，并有权要求乙方支付相当于一个月租金的违约金。",
            "reason": "原约定违约金比例（每日1%，年化约365%）过高，远超过司法实践中通常支持的范围（日万分之五即年化约18%较为常见）。根据《民法典》第585条，约定的违约金过分高于造成的损失的，当事人可以请求人民法院或者仲裁机构予以适当减少。同时增加了解除权条款，使救济方式更完整。",
            "risk_level": "high"
        },
        {
            "original": "租赁期满，甲方收回房屋，乙方应如期交还。",
            "revised": "租赁期满，甲方有权收回房屋，乙方应如期交还。乙方如要求续租，须在租赁期满前30日书面通知甲方，经甲方同意后，双方重新签订租赁合同。同等条件下，乙方享有优先承租权。",
            "reason": "原条款未约定续租相关事宜，容易导致租赁到期后双方产生纠纷。增加续租通知期和优先承租权条款，符合《民法典》第734条关于租赁期限届满承租人优先承租权的规定，使合同更加完整。",
            "risk_level": "medium"
        },
        {
            "original": "因本合同发生的争议，由双方协商解决；协商不成的，提交甲方所在地人民法院诉讼解决。",
            "revised": "因本合同发生的争议，由双方协商解决；协商不成的，任何一方均有权向房屋所在地人民法院提起诉讼。",
            "reason": "原约定由甲方所在地法院管辖，对于乙方可能造成诉讼成本负担。根据《民事诉讼法》第34条，不动产纠纷由不动产所在地人民法院专属管辖，房屋租赁合同纠纷按不动产纠纷处理，由房屋所在地法院管辖更为公平合理，也符合专属管辖的规定。",
            "risk_level": "low"
        }
    ]
}
