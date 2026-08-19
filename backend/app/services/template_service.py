"""合同模板业务逻辑。"""

import json
import shutil
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import NotFoundException
from app.models.contract import Contract
from app.models.review import ContractVersion
from app.models.template import Template

# 10 个预置模板的元数据 + 提示 + 合同正文范文
_PRESET_TEMPLATES: list[dict[str, Any]] = [
    {
        "name": "固定期限劳动合同",
        "category": "劳动合同",
        "description": "适用于签订3年固定期限劳动合同的场景，包含法定必备条款。",
        "content": (
            "固定期限劳动合同\n\n"
            "甲方（用人单位）：___________\n"
            "统一社会信用代码：___________\n"
            "法定代表人：___________\n\n"
            "乙方（劳动者）：___________\n"
            "身份证号：___________\n\n"
            "根据《中华人民共和国劳动法》《中华人民共和国劳动合同法》及相关法律法规，甲乙双方经平等协商，自愿签订本合同。\n\n"
            "第一条 合同期限\n"
            "本合同为固定期限劳动合同，自____年____月____日起至____年____月____日止，共3年。试用期自____年____月____日起至____年____月____日止，不超过6个月。\n\n"
            "第二条 工作内容\n"
            "乙方同意在___________岗位工作，工作地点为___________。甲方可根据工作需要和乙方能力调整乙方岗位。\n\n"
            "第三条 工作时间\n"
            "实行标准工时制，每日工作不超过8小时，每周工作不超过40小时。\n\n"
            "第四条 劳动报酬\n"
            "月工资为人民币___________元（税前），每月____日发放。试用期工资为转正工资的80%。\n\n"
            "第五条 社会保险\n"
            "甲方依法为乙方缴纳养老保险、医疗保险、失业保险、工伤保险和生育保险。\n\n"
            "第六条 劳动保护\n"
            "甲方为乙方提供符合国家规定的劳动安全卫生条件和必要的劳动防护用品。\n\n"
            "第七条 保密与竞业限制（可选）\n"
            "乙方在合同期内及离职后____年内，对工作中知悉的甲方商业秘密负有保密义务。\n\n"
            "第八条 合同解除\n"
            "双方解除合同须符合《劳动合同法》规定。乙方提前30日书面通知甲方可解除本合同。\n\n"
            "第九条 争议解决\n"
            "因本合同发生的争议，可向劳动争议仲裁委员会申请仲裁。\n\n"
            "甲方（盖章）：___________    乙方（签字）：___________\n"
            "签订日期：____年____月____日"
        ),
        "tips": [
            "试用期不超过6个月（3年合同）",
            "确保填写准确的薪资和岗位",
            "注意保密和竞业限制条款（可选）",
        ],
    },
    {
        "name": "无固定期限劳动合同",
        "category": "劳动合同",
        "description": "适用于连续工作满10年或连续订立2次固定期限合同的情形。",
        "content": (
            "无固定期限劳动合同\n\n"
            "甲方（用人单位）：___________\n"
            "统一社会信用代码：___________\n\n"
            "乙方（劳动者）：___________\n"
            "身份证号：___________\n\n"
            "根据《中华人民共和国劳动合同法》第十四条，甲乙双方经协商一致，订立无固定期限劳动合同。\n\n"
            "第一条 合同期限\n"
            "本合同为无固定期限劳动合同，自____年____月____日起生效。\n\n"
            "第二条 工作内容\n"
            "乙方担任___________岗位，工作地点为___________。甲方可根据经营需要和乙方能力调整岗位，但需经双方协商一致。\n\n"
            "第三条 工作时间与休息休假\n"
            "实行标准工时制。乙方享有国家法定节假日、年休假、婚丧假等法定假期。\n\n"
            "第四条 劳动报酬\n"
            "月工资为人民币___________元。甲方按月足额支付，不得无故克扣或拖欠。\n\n"
            "第五条 社会保险与福利\n"
            "甲方依法为乙方缴纳五险一金。\n\n"
            "第六条 劳动纪律\n"
            "乙方应遵守甲方依法制定的规章制度，服从甲方的管理。\n\n"
            "第七条 合同解除与终止\n"
            "双方解除合同须符合法定条件。无固定期限合同不等于\"铁饭碗\"，法定解除条件仍然适用。\n\n"
            "第八条 其他约定\n"
            "___________\n\n"
            "甲方（盖章）：___________    乙方（签字）：___________\n"
            "签订日期：____年____月____日"
        ),
        "tips": [
            "无固定期限≠铁饭碗，法定解除条件仍然适用",
            "注意工作岗位和工作内容的明确描述",
        ],
    },
    {
        "name": "个人住房租赁合同",
        "category": "租赁合同",
        "description": "适用于个人出租或承租住房的场景，符合《民法典》租赁合同规定。",
        "content": (
            "个人住房租赁合同\n\n"
            "出租方（甲方）：___________\n"
            "身份证号：___________\n"
            "联系电话：___________\n\n"
            "承租方（乙方）：___________\n"
            "身份证号：___________\n"
            "联系电话：___________\n\n"
            "根据《中华人民共和国民法典》及相关法律法规，甲乙双方经平等协商，就房屋租赁事宜达成以下协议：\n\n"
            "第一条 房屋基本情况\n"
            "房屋坐落于___________，建筑面积___________平方米，房屋用途为居住。\n\n"
            "第二条 租赁期限\n"
            "租赁期限自____年____月____日起至____年____月____日止，共计____个月。\n\n"
            "第三条 租金及押金\n"
            "1. 月租金为人民币___________元（大写：___________），按（月/季/半年/年）支付。\n"
            "2. 首次支付应于签约当日支付___________个月租金及押金共计___________元。\n"
            "3. 押金为___________个月租金，计人民币___________元。合同期满且无违约情况下，甲方应在乙方交还房屋后____个工作日内全额无息退还。\n\n"
            "第四条 房屋交付与验收\n"
            "甲方应于____年____月____日前将房屋交付给乙方使用，双方共同验收确认房屋及设施状况。\n\n"
            "第五条 费用承担\n"
            "1. 水费、电费、燃气费、网络费由乙方承担。\n"
            "2. 物业管理费、供暖费由（甲方/乙方）承担。\n\n"
            "第六条 维修责任\n"
            "1. 房屋主体结构和共用部分的维修由甲方负责。\n"
            "2. 因乙方使用不当导致的损坏由乙方负责修复。\n"
            "3. 日常消耗品的更换由乙方负责。\n\n"
            "第七条 合同解除\n"
            "任何一方提前解约需提前____日书面通知对方，并支付相当于____个月租金的违约金。\n\n"
            "第八条 争议解决\n"
            "由双方协商解决，协商不成的，向房屋所在地人民法院提起诉讼。\n\n"
            "甲方（签字）：___________    乙方（签字）：___________\n"
            "签订日期：____年____月____日"
        ),
        "tips": [
            "明确租期、租金及支付方式",
            "注意押金退还条件",
            "维修责任的划分需明确",
        ],
    },
    {
        "name": "商业门店租赁合同",
        "category": "租赁合同",
        "description": "适用于商铺、办公室等商业用途的房屋租赁。",
        "content": (
            "商业门店租赁合同\n\n"
            "出租方（甲方）：___________\n"
            "统一社会信用代码：___________\n\n"
            "承租方（乙方）：___________\n"
            "统一社会信用代码：___________\n\n"
            "根据《中华人民共和国民法典》，甲乙双方就商业门店租赁事宜达成如下协议：\n\n"
            "第一条 租赁物\n"
            "甲方将位于___________的商业门店出租给乙方使用，建筑面积___________平方米。乙方承诺将租赁物用于___________经营，未经甲方书面同意不得改变用途。\n\n"
            "第二条 租赁期限\n"
            "租赁期限____年，自____年____月____日起至____年____月____日止。\n"
            "免租装修期：自交房之日起____天，免租装修期内免收租金。\n\n"
            "第三条 租金及支付方式\n"
            "1. 月租金为人民币___________元（含税/不含税）。\n"
            "2. 租金按（月/季/半年/年）支付，首期租金应于____年____月____日前支付。\n"
            "3. 租金自第____年起每年递增____%。\n\n"
            "第四条 押金及其他费用\n"
            "1. 押金为____个月租金，计___________元。\n"
            "2. 物业管理费、水电费、空调费由乙方按实际发生额承担。\n\n"
            "第五条 装修与改造\n"
            "乙方装修方案须事先报甲方书面同意。合同期满后，不可移动装修归甲方所有。\n\n"
            "第六条 转让与转租\n"
            "未经甲方书面同意，乙方不得转租、分租或转让租赁权。转让费/入场费约定：___________\n\n"
            "第七条 违约责任\n"
            "1. 乙方逾期支付租金，每逾期一日按应付租金的____%支付违约金。\n"
            "2. 任何一方单方解除合同，应赔偿对方相当于____个月租金的违约金。\n\n"
            "第八条 争议解决\n"
            "协商不成的，提交___________人民法院诉讼解决。\n\n"
            "甲方（盖章）：___________    乙方（盖章）：___________\n"
            "签订日期：____年____月____日"
        ),
        "tips": [
            "注意装修期和免租期的约定",
            "转让费/入场费的约定要明确",
            "经营范围限制需与营业执照一致",
        ],
    },
    {
        "name": "商品采购合同",
        "category": "采购合同",
        "description": "适用于企业向供应商采购商品的标准化合同。",
        "content": (
            "商品采购合同\n\n"
            "甲方（采购方）：___________\n"
            "统一社会信用代码：___________\n\n"
            "乙方（供应方）：___________\n"
            "统一社会信用代码：___________\n\n"
            "甲乙双方本着平等互利的原则，就甲方向乙方采购商品事宜达成如下协议：\n\n"
            "第一条 采购商品\n"
            "商品名称：___________\n"
            "规格型号：___________\n"
            "数量：___________\n"
            "单价：人民币___________元\n"
            "总金额：人民币___________元（大写：___________）\n\n"
            "第二条 质量标准\n"
            "商品应符合___________标准，并提供相应的质量合格证明文件。\n\n"
            "第三条 交付\n"
            "1. 交货时间：____年____月____日前。\n"
            "2. 交货地点：___________\n"
            "3. 运输方式及费用承担：___________\n\n"
            "第四条 验收\n"
            "1. 验收标准：___________\n"
            "2. 验收期限：甲方应在收到商品后____个工作日内完成验收。\n"
            "3. 验收不合格的，甲方有权拒收并要求乙方在____日内更换或退货。\n\n"
            "第五条 付款方式\n"
            "1. 本合同签订后____个工作日内，支付____%预付款，即___________元。\n"
            "2. 验收合格后____个工作日内，支付____%尾款，即___________元。\n\n"
            "第六条 质保期\n"
            "质保期为验收合格之日起____个月。质保期内因质量问题导致的损失由乙方承担。\n\n"
            "第七条 违约责任\n"
            "1. 乙方逾期交货，每逾期一日按未交货物金额的____%支付违约金。\n"
            "2. 甲方逾期付款，每逾期一日按应付金额的____%支付违约金。\n\n"
            "第八条 争议解决\n"
            "协商不成的，提交___________人民法院管辖。\n\n"
            "甲方（盖章）：___________    乙方（盖章）：___________\n"
            "签订日期：____年____月____日"
        ),
        "tips": [
            "明确商品规格、数量、单价",
            "约定验收标准和验收期限",
            "注意付款节点与交付进度的匹配",
        ],
    },
    {
        "name": "服务外包合同",
        "category": "服务合同",
        "description": "适用于将特定业务环节外包给第三方服务商的场景。",
        "content": (
            "服务外包合同\n\n"
            "甲方（委托方）：___________\n"
            "统一社会信用代码：___________\n\n"
            "乙方（服务方）：___________\n"
            "统一社会信用代码：___________\n\n"
            "根据《中华人民共和国民法典》，甲乙双方就服务外包事宜达成如下协议：\n\n"
            "第一条 服务内容\n"
            "乙方为甲方提供以下外包服务：___________\n"
            "服务详细范围及要求见附件一《服务规格说明书》。\n\n"
            "第二条 服务期限\n"
            "自____年____月____日起至____年____月____日止，共____年。\n\n"
            "第三条 服务质量标准（KPI）\n"
            "1. ___________\n"
            "2. ___________\n"
            "3. ___________\n"
            "服务质量不达标的，甲方有权要求乙方限期整改，并根据违约条款处理。\n\n"
            "第四条 服务费用及支付\n"
            "1. 服务费总额：人民币___________元。\n"
            "2. 支付节点：\n"
            "   - 合同签订后____日内，支付____%：___________元\n"
            "   - 服务满____月后____日内，支付____%：___________元\n"
            "   - 终验合格后____日内，支付尾款____%：___________元\n\n"
            "第五条 数据安全与保密\n"
            "乙方须采取不低于行业标准的安全措施保护甲方数据，不得泄露、出售或用于本合同约定之外的用途。\n\n"
            "第六条 知识产权\n"
            "履行合同过程中产生的知识产权归（甲/乙）方所有。\n\n"
            "第七条 违约责任\n"
            "服务中断超过____小时，乙方应减免当月服务费的____%作为赔偿。因乙方原因导致甲方重大损失的，赔偿上限为合同总金额的____%。\n\n"
            "第八条 合同解除\n"
            "任一方提前解约须提前____日书面通知。因乙方严重违约解除的，乙方应退还已收取但未提供服务期间的费用。\n\n"
            "甲方（盖章）：___________    乙方（盖章）：___________\n"
            "签订日期：____年____月____日"
        ),
        "tips": [
            "明确服务范围和质量标准（KPI）",
            "注意数据安全和保密条款",
            "约定违约责任和服务中断的处理",
        ],
    },
    {
        "name": "技术咨询服务合同",
        "category": "服务合同",
        "description": "适用于聘请外部专家或机构提供技术咨询服务的场景。",
        "content": (
            "技术咨询服务合同\n\n"
            "甲方（委托方）：___________\n"
            "统一社会信用代码：___________\n\n"
            "乙方（咨询方）：___________\n"
            "统一社会信用代码：___________\n\n"
            "根据《中华人民共和国民法典》，甲乙双方就技术咨询服务事宜达成如下协议：\n\n"
            "第一条 咨询内容\n"
            "甲方委托乙方就___________提供技术咨询服务。具体咨询范围和目标见附件一。\n\n"
            "第二条 服务期限\n"
            "自____年____月____日至____年____月____日。\n\n"
            "第三条 咨询成果及验收\n"
            "1. 乙方须交付以下成果：\n"
            "   - ___________\n"
            "   - ___________\n"
            "2. 成果验收标准：___________\n"
            "3. 甲方应在收到成果后____个工作日内提出书面验收意见，逾期视为通过。\n\n"
            "第四条 咨询费用\n"
            "总费用为人民币___________元。支付节点：\n"
            "1. 合同签订后____日内支付____%，___________元。\n"
            "2. 中期报告通过后____日内支付____%，___________元。\n"
            "3. 全部成果验收合格后____日内支付尾款。\n\n"
            "第五条 知识产权\n"
            "履行合同过程中产生的技术成果知识产权归属：___________\n"
            "乙方在服务中使用的工作方法和通用知识不在此限。\n\n"
            "第六条 保密条款\n"
            "乙方对服务过程中接触的甲方技术资料、商业秘密负有保密义务，保密期____年。\n\n"
            "第七条 双方义务\n"
            "甲方应按约定提供必要资料和工作条件。乙方应以专业标准提供服务并接受甲方合理监督。\n\n"
            "第八条 违约责任\n"
            "乙方未按期交付符合质量标准的成果，应按逾期天数每日支付合同总额____%的违约金。\n\n"
            "甲方（盖章）：___________    乙方（盖章）：___________\n"
            "签订日期：____年____月____日"
        ),
        "tips": [
            "明确咨询成果的交付形式和验收标准",
            "知识产权归属需明确约定",
            "注意咨询费用的支付节点",
        ],
    },
    {
        "name": "简单合作协议",
        "category": "合作协议",
        "description": "适用于两个主体就特定项目进行合作的通用合作协议。",
        "content": (
            "项目合作协议\n\n"
            "甲方：___________\n"
            "统一社会信用代码：___________\n\n"
            "乙方：___________\n"
            "统一社会信用代码：___________\n\n"
            "甲乙双方本着优势互补、互利共赢的原则，就___________项目合作事宜达成如下协议：\n\n"
            "第一条 合作项目\n"
            "项目名称：___________\n"
            "项目简介：___________\n\n"
            "第二条 合作方式\n"
            "1. 甲方负责：___________\n"
            "2. 乙方负责：___________\n\n"
            "第三条 出资与分配\n"
            "1. 甲方出资人民币___________元，占比____%。\n"
            "2. 乙方出资人民币___________元，占比____%。\n"
            "3. 利润按出资比例分配，亏损按出资比例分担。\n\n"
            "第四条 决策机制\n"
            "1. 日常经营事项由（甲/乙）方决定。\n"
            "2. 重大事项须经双方协商一致决定，包括但不限于：\n"
            "   - 变更合作范围\n"
            "   - 新增投资超过___________元\n"
            "   - 对外担保或借款\n"
            "   - 引入新合伙人\n\n"
            "第五条 财务管理\n"
            "双方共管项目账户，所有收支须经双方确认。每（月/季）出具财务报告。\n\n"
            "第六条 退出机制\n"
            "1. 任一方可在提前____个月书面通知后退出。\n"
            "2. 退出方所持权益由另一方或其指定第三方承接，转让价格参照届时净资产评估。\n"
            "3. 清算时，清偿债务后的剩余资产按出资比例分配。\n\n"
            "第七条 保密与竞业\n"
            "双方对合作中获知的对方商业秘密保密，合作期间不得从事与本项目相竞争的业务。\n\n"
            "第八条 争议解决\n"
            "协商不成的，提交___________仲裁委员会仲裁。\n\n"
            "甲方（盖章）：___________    乙方（盖章）：___________\n"
            "签订日期：____年____月____日"
        ),
        "tips": [
            "明确各方出资比例和利润分配方式",
            "决策机制需明确（一致决/多数决）",
            "退出机制和清算条款不可忽视",
        ],
    },
    {
        "name": "保密协议 (NDA)",
        "category": "保密协议",
        "description": "适用于合作前或合作中保护商业秘密和敏感信息的标准 NDA。",
        "content": (
            "保密协议\n\n"
            "甲方（披露方）：___________\n"
            "统一社会信用代码：___________\n\n"
            "乙方（接收方）：___________\n"
            "统一社会信用代码：___________\n\n"
            "鉴于双方可能就___________事项进行合作洽谈，甲方可能向乙方披露保密信息。为保护双方合法权益，达成如下协议：\n\n"
            "第一条 保密信息定义\n"
            "本协议所称保密信息包括但不限于：技术资料、商业计划、客户名单、财务数据、产品设计、源代码、算法、合同条款及双方明确标注为\"保密\"的任何信息。无论以口头、书面、电子或其他形式披露均受保护。\n\n"
            "第二条 保密信息例外\n"
            "以下信息不属于保密信息：\n"
            "1. 接收方在披露前已合法持有且有书面证明的；\n"
            "2. 非因接收方过错而进入公共领域的；\n"
            "3. 接收方从有权披露的第三方合法获取的；\n"
            "4. 接收方独立开发且能证明的。\n\n"
            "第三条 保密义务\n"
            "1. 接收方仅可为本协议合作目的使用保密信息。\n"
            "2. 接收方应至少以保护自身同类信息的同等谨慎程度保护保密信息。\n"
            "3. 接收方仅可在\"need-to-know\"基础上向有必要知悉的员工披露，并确保该等员工书面同意遵守至少同等严格的保密义务。\n"
            "4. 未经甲方书面同意，乙方不得复制、传播或向第三方披露保密信息。\n\n"
            "第四条 保密期限\n"
            "本协议保密义务自签署之日起生效，有效期为____年。保密期限届满不影响已在法律保护期内的商业秘密。\n\n"
            "第五条 违约责任\n"
            "乙方违反本协议任何条款的，应向甲方支付违约金人民币___________元，并赔偿甲方因此遭受的全部实际损失（包括合理的律师费）。\n\n"
            "第六条 信息返还\n"
            "合作洽谈终止或甲方请求时，乙方应在____个工作日内返还或销毁所有保密信息及其副本，并向甲方书面确认。\n\n"
            "第七条 其他\n"
            "本协议适用中华人民共和国法律。因本协议发生的争议，提交___________人民法院管辖。\n\n"
            "甲方（盖章）：___________    乙方（盖章）：___________\n"
            "签订日期：____年____月____日"
        ),
        "tips": [
            "明确保密信息的范围和例外情形",
            "保密期限应合理（一般2-5年）",
            "违约责任应具有实际约束力",
        ],
    },
    {
        "name": "简单借款合同",
        "category": "借款合同",
        "description": "适用于个人之间或小微企业的简单借款行为。",
        "content": (
            "借款合同\n\n"
            "出借方（甲方）：___________\n"
            "身份证号/统一社会信用代码：___________\n\n"
            "借款方（乙方）：___________\n"
            "身份证号/统一社会信用代码：___________\n\n"
            "根据《中华人民共和国民法典》，甲乙双方就借款事宜达成如下协议：\n\n"
            "第一条 借款金额\n"
            "甲方向乙方出借人民币___________元（大写：___________）。\n\n"
            "第二条 借款用途\n"
            "本借款用于___________。乙方不得将借款用于非法用途。\n\n"
            "第三条 借款期限\n"
            "借款期限自____年____月____日起至____年____月____日止，共____个月。\n\n"
            "第四条 借款利率\n"
            "1. 年利率为____%。\n"
            "2. 利息计算方式：单利/复利\n"
            "3. 利率不得超过合同成立时一年期贷款市场报价利率（LPR）的四倍。\n\n"
            "第五条 还款方式\n"
            "1. 到期一次性还本付息 / 等额本息分期还款 /___________\n"
            "2. 还款账户：___________\n\n"
            "第六条 担保方式（可选）\n"
            "担保方式为：无担保 / 保证人 / 抵押 / 质押\n"
            "担保详情见附件一《担保协议》。\n\n"
            "第七条 提前还款\n"
            "乙方可提前偿还全部或部分借款，提前____日通知甲方。提前还款按实际使用天数计息。\n\n"
            "第八条 逾期还款\n"
            "乙方逾期未还的，自逾期之日起按年利率____%计收逾期利息（不高于原利率的1.5倍），并承担甲方为实现债权支出的合理费用（含律师费）。\n\n"
            "第九条 争议解决\n"
            "协商不成的，向___________人民法院提起诉讼。\n\n"
            "甲方（签字/盖章）：___________    乙方（签字/盖章）：___________\n"
            "借款日期：____年____月____日"
        ),
        "tips": [
            "明确借款金额、利率和还款计划",
            "利率不超过LPR四倍（民间借贷司法保护上限）",
            "建议约定逾期还款的违约责任",
        ],
    },
]


class TemplateService:
    """合同模板管理。"""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def seed_preset_templates(self, force: bool = False) -> int:
        """将预置模板写入数据库（幂等：已存在则跳过）。

        Args:
            force: 强制更新已有模板的 description 和 tips
        Returns:
            新插入的模板数量
        """
        existing_count = await self.db.scalar(
            select(func.count()).select_from(Template).where(Template.is_deleted == False)  # noqa: E712
        )
        if existing_count and existing_count > 0 and not force:
            return 0

        inserted = 0
        for tpl in _PRESET_TEMPLATES:
            existing = await self.db.scalar(
                select(Template).where(
                    Template.name == tpl["name"],
                    Template.is_deleted == False,  # noqa: E712
                )
            )
            if existing is not None:
                if force:
                    existing.description = tpl.get("description")
                    existing.content = tpl.get("content")
                    existing.tips = json.dumps(tpl.get("tips", []), ensure_ascii=False)
                    existing.category = tpl["category"]
                continue

            template = Template(
                id=uuid.uuid4().hex,
                name=tpl["name"],
                category=tpl["category"],
                description=tpl.get("description"),
                content=tpl.get("content"),
                file_path="",  # 预置模板无实际文件，由一键审核生成
                tips=json.dumps(tpl.get("tips", []), ensure_ascii=False),
                is_active=True,
            )
            self.db.add(template)
            inserted += 1

        if inserted > 0:
            await self.db.flush()
        return inserted

    async def list_templates(
        self,
        category: str | None = None,
        search: str | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[Template], int]:
        """模板列表，支持按分类和关键词筛选。"""
        predicates = [
            Template.is_active == True,  # noqa: E712
            Template.is_deleted == False,  # noqa: E712
        ]
        if category:
            predicates.append(Template.category == category)
        if search:
            predicates.append(Template.name.ilike(f"%{search}%"))

        count_q = (
            select(func.count())
            .select_from(Template)
            .where(*predicates)
        )
        total = await self.db.scalar(count_q) or 0

        q = (
            select(Template)
            .where(*predicates)
            .order_by(Template.usage_count.desc(), Template.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.scalars(q)
        return list(result.all()), total

    async def get_template(self, template_id: str) -> Template:
        """获取模板详情。"""
        template = await self.db.scalar(
            select(Template).where(
                Template.id == template_id,
                Template.is_active == True,  # noqa: E712
                Template.is_deleted == False,  # noqa: E712
            )
        )
        if template is None:
            raise NotFoundException("模板不存在")
        return template

    async def get_hot_templates(self, limit: int = 5) -> list[Template]:
        """获取热门模板（按使用次数排名）。"""
        result = await self.db.scalars(
            select(Template)
            .where(
                Template.is_active == True,  # noqa: E712
                Template.is_deleted == False,  # noqa: E712
            )
            .order_by(Template.usage_count.desc())
            .limit(limit)
        )
        return list(result.all())

    async def increment_usage(self, template_id: str) -> None:
        """增加模板使用计数。"""
        template = await self.get_template(template_id)
        template.usage_count = (template.usage_count or 0) + 1
        await self.db.flush()

    async def one_click_review(
        self,
        template_id: str,
        user_id: str,
    ) -> Contract:
        """一键审核：从模板创建合同，上传 txt/dummy 文件，触发审核。

        因为模板没有实际的 .docx 文件，这里创建一个最小化的 docx 文件
        作为合同载体。

        Returns:
            新创建的 Contract 记录
        """
        template = await self.get_template(template_id)
        await self.increment_usage(template_id)

        # 生成模板内容的简易 .docx 文件
        contract_id = uuid.uuid4().hex
        version = 1

        # 创建最小化的 docx
        doc_path = _create_minimal_docx(
            contract_id,
            template.name,
            template.description or "",
            template.tips or "[]",
            template.content,
        )

        # 保存到合同文件目录
        from app.services.storage_service import StorageService

        file_ext = ".docx"
        relative_path = StorageService.build_file_path(
            user_id, contract_id, version, file_ext
        )
        absolute_path = Path(settings.UPLOAD_DIR).resolve() / relative_path
        absolute_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(doc_path), str(absolute_path))

        # 创建合同记录（模板内容已知，直接写入 parsed_text，跳过 OCR 解析）
        contract = Contract(
            id=contract_id,
            user_id=user_id,
            name=template.name,
            type=template.category,
            file_path=relative_path,
            parsed_text=template.content,  # 模板正文即合同原文
            status="pending_review",  # 跳过解析，直接进入待审核状态
            version=version,
        )
        self.db.add(contract)

        # 创建版本记录
        cv = ContractVersion(
            id=uuid.uuid4().hex,
            contract_id=contract_id,
            version=version,
            file_path=relative_path,
        )
        self.db.add(cv)

        await self.db.flush()
        return contract


def _create_minimal_docx(contract_id: str, name: str, desc: str, tips: str, content: str | None = None) -> str:
    """创建一个最小化的 .docx 文件用于模板一键审核。

    优先使用模板的 content 正文；无 content 时降级为通用占位文本。
    """
    try:
        from docx import Document

        doc = Document()
        doc.add_heading(name, 0)
        if desc:
            doc.add_paragraph(desc)

        if content:
            # 正文按段落拆分写入
            for paragraph in content.split("\n"):
                stripped = paragraph.strip()
                if stripped:
                    doc.add_paragraph(stripped)
        else:
            doc.add_paragraph(f"本文档由模板「{name}」一键生成，请根据实际情况修改后使用。")
            doc.add_paragraph("合同编号：___________")
            doc.add_paragraph("甲方（委托方）：___________")
            doc.add_paragraph("乙方（受托方）：___________")
            doc.add_paragraph("签署日期：____年____月____日")
            doc.add_paragraph("（以下为合同正文，请根据实际情况补充具体条款）")

        output_dir = Path(settings.UPLOAD_DIR).resolve() / "templates"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"{contract_id}.docx"
        doc.save(str(output_path))
        return str(output_path)
    except Exception:
        # 降级：创建纯文本
        output_dir = Path(settings.UPLOAD_DIR).resolve() / "templates"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"{contract_id}.txt"
        if content:
            output_path.write_text(content, encoding="utf-8")
        else:
            output_path.write_text(
                f"{name}\n\n{desc}\n\n此文档由文契风控模板一键生成，请根据实际情况修改。",
                encoding="utf-8",
            )
        return str(output_path)
