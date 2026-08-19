import os

from fastapi import APIRouter, BackgroundTasks, Depends, Form, Query, Request, UploadFile
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, get_redis
from app.core.config import settings
from app.core.exceptions import AppException
from app.middleware.rate_limit import _RATE_LIMITS, rate_limit_response
from app.models.user import User
from app.schemas.contract import (
    ContractContentUpdateRequest,
    ContractCreateRequest,
    ContractListResponse,
    ContractResponse,
    ContractStatusResponse,
    ContractUpdateRequest,
)
from app.services.contract_service import ContractService
from app.tasks.parse_task import parse_contract_task

router = APIRouter()

# ── 文件校验 ──────────────────────────────────────────────────────────

ALLOWED_EXTENSIONS: set[str] = {".docx", ".pdf", ".jpg", ".jpeg", ".png"}
ALLOWED_CONTENT_TYPES: set[str] = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/pdf",
    "image/jpeg",
    "image/png",
    "application/octet-stream",  # 通用二进制流（curl 等客户端可能不设置精确 MIME）
}


def _validate_file(file: UploadFile) -> str:
    """校验上传文件类型，返回文件类型标识 (docx/pdf/image)。"""
    filename = file.filename or ""
    ext = os.path.splitext(filename)[1].lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise AppException(
            f"不支持的文件格式: {ext or '未知'}，仅支持 PDF / Word / 图片",
            status_code=400,
            error_code="INVALID_FILE_TYPE",
        )

    # 可选：校验 content_type
    if file.content_type and file.content_type not in ALLOWED_CONTENT_TYPES:
        raise AppException(
            f"不支持的文件类型: {file.content_type}",
            status_code=400,
            error_code="INVALID_CONTENT_TYPE",
        )

    if ext == ".docx":
        return "docx"
    elif ext == ".pdf":
        return "pdf"
    else:
        return "image"


def _get_file_type(filename: str) -> str:
    """从文件名提取类型标识。"""
    ext = os.path.splitext(filename)[1].lower()
    if ext == ".docx":
        return "docx"
    elif ext == ".pdf":
        return "pdf"
    else:
        return "image"


# ── 端点 ──────────────────────────────────────────────────────────────


@router.post("/upload", response_model=ContractResponse, status_code=201)
async def upload_contract(
    file: UploadFile,
    metadata: str = Form(..., description="合同元数据 JSON 字符串"),
    background_tasks: BackgroundTasks = None,  # type: ignore[assignment]
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    """上传合同文件并启动后台解析。

    - file: 支持 .docx / .pdf / .jpg / .jpeg / .png，单文件 ≤ 50 MB
    - metadata: JSON 字符串，对应 ContractCreateRequest

    注意：上传合同不受套餐限制，套餐限制仅针对 AI 审核功能。
    """
    # 1. 校验文件
    file_type = _validate_file(file)

    # 2. 解析元数据
    try:
        meta = ContractCreateRequest.model_validate_json(metadata)
    except Exception as e:
        raise AppException(
            f"元数据格式错误: {e}", status_code=400, error_code="INVALID_METADATA"
        )

    # 3. 创建合同记录 + 保存文件（上传不受套餐限制）
    svc = ContractService(db)
    contract = await svc.create_contract(current_user.id, file, meta)

    # 4. 显式提交事务（确保后台任务能读到合同记录）
    #    get_db 的 commit 发生在 yield 之后 / BackgroundTasks 之后，
    #    而后台任务需要立即读到已提交的数据，因此必须在此提前提交。
    await db.commit()

    # 5. 入队后台解析任务
    background_tasks.add_task(
        parse_contract_task,
        contract.id,
        contract.file_path,
        file_type,
    )

    return contract


@router.get("/", response_model=ContractListResponse)
async def list_contracts(
    skip: int = Query(default=0, ge=0, description="跳过条数"),
    limit: int = Query(default=20, ge=1, le=100, description="每页条数"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取当前用户的合同列表（未删除，按创建时间倒序）。"""
    svc = ContractService(db)
    items, total = await svc.list_contracts(current_user.id, skip, limit)
    return ContractListResponse(items=items, total=total)


@router.get("/{contract_id}", response_model=ContractResponse)
async def get_contract(
    contract_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取单个合同详情。"""
    svc = ContractService(db)
    return await svc.get_contract(contract_id, current_user.id)


@router.get("/{contract_id}/status", response_model=ContractStatusResponse)
async def get_contract_status(
    contract_id: str,
    request: Request,
    redis: Redis = Depends(get_redis),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """轮询合同解析/审核状态（前端每 4s 调用一次）。"""
    # 轮询端点限流: 每用户 120次/分钟
    max_req, window = _RATE_LIMITS["polling"]
    result = await rate_limit_response(request, "polling", current_user.id, max_req, window)
    if result is not None:
        return result

    svc = ContractService(db)
    contract = await svc.get_contract(contract_id, current_user.id)

    # 从 Redis 读取后台任务写入的实时状态
    status_key = f"contract:parse:{contract_id}"
    redis_status = await redis.hgetall(status_key)
    error_message = redis_status.get("error") if redis_status else None

    return ContractStatusResponse(
        id=contract.id,
        status=contract.status,
        parsed_text=contract.parsed_text,
        error_message=error_message,
    )


@router.patch("/{contract_id}", response_model=ContractResponse)
async def update_contract(
    contract_id: str,
    body: ContractUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """更新合同元数据（名称、类型、对方名称、金额等）。"""
    svc = ContractService(db)
    return await svc.update_contract(contract_id, current_user.id, body)


@router.delete("/{contract_id}", status_code=204)
async def delete_contract(
    contract_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """软删除合同（移入回收站，30 天内可恢复）。"""
    svc = ContractService(db)
    await svc.soft_delete_contract(contract_id, current_user.id)
    return None


@router.patch("/{contract_id}/content")
async def update_contract_content(
    contract_id: str,
    body: ContractContentUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """保存合同原文（HTML 富文本），自动版本号 +1 并创建历史版本记录。"""
    svc = ContractService(db)
    result = await svc.update_contract_content(contract_id, current_user.id, body.content)
    return result


@router.get("/{contract_id}/export")
async def export_contract(
    contract_id: str,
    fmt: str = Query(default="txt", alias="format", description="导出格式: txt | html | docx | pdf"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """导出合同文本（基于用户最新编辑的内容）。

    - format=txt: 剥离 HTML 标签，返回纯文本
    - format=html: 返回 TipTap 编辑后的 HTML 富文本
    - format=docx: 导出为 Word 文档
    - format=pdf: 导出为 PDF 文档
    """
    import os
    import tempfile
    from urllib.parse import quote

    from fastapi.responses import FileResponse, Response

    if fmt not in ("txt", "html", "docx", "pdf"):
        raise AppException(
            "format 参数必须为 txt、html、docx 或 pdf",
            status_code=400,
            error_code="INVALID_FORMAT",
        )

    svc = ContractService(db)
    contract_data = await svc.get_contract_for_export(contract_id, current_user.id)
    content = contract_data["parsed_text"] or ""
    contract_name = contract_data["name"]

    from bs4 import BeautifulSoup

    def _is_html(text: str) -> bool:
        return text.strip().startswith("<")

    def _plain_text_to_html(text: str) -> str:
        """将纯文本转换为结构化 HTML，自动识别标题、章节、条款等。"""
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        if not lines:
            return ""

        import re

        def is_sub_clause(line: str) -> bool:
            return bool(re.match(r"^[0-9]+\.[0-9]+", line))

        def is_section_title(line: str) -> bool:
            if re.match(r"^第[一二三四五六七八九十百千0-9]+[章节条编篇]", line):
                return True
            if re.match(r"^[一二三四五六七八九十]+、", line):
                return True
            if re.match(r"^[0-9]+[、\s]", line) and len(line) < 40:
                return True
            if re.match(r"^[0-9]+\.$", line) and len(line) < 10:
                return True
            if re.match(r"^[（(][一二三四五六七八九十0-9]+[）)]", line) and len(line) < 40:
                return True
            return False

        def is_contract_title(line: str, index: int) -> bool:
            if index > 3:
                return False
            if len(line) < 4 or len(line) > 40:
                return False
            if re.search(r"(合同|协议|承诺书|保证书|意向书|备忘录|章程|约定书)$", line):
                return True
            if re.match(r"^[\u4e00-\u9fa5]+（[^）]+）$", line) and len(line) < 30:
                return True
            return False

        def is_ending(line: str) -> bool:
            if re.match(r"^(以下空白|无正文|签章|签字|盖章|签署|签订日期|签订地点)", line):
                return True
            if re.match(r"^[甲乙丙丁]方（盖章|签字|签章）", line):
                return True
            if re.match(r"^法定代表人", line):
                return True
            if re.match(r"^日期：?\s*$", line):
                return True
            return False

        result: list[str] = []
        found_title = False
        in_party_section = False
        party_buffer: list[str] = []

        def flush_party():
            nonlocal in_party_section
            if party_buffer:
                result.append('<div class="contract-party-section">')
                result.append(f"<p>{''.join(party_buffer)}</p>")
                result.append("</div>")
                party_buffer.clear()
            in_party_section = False

        for i, line in enumerate(lines):
            if not found_title and is_contract_title(line, i):
                flush_party()
                result.append(f'<h1 class="contract-title">{line}</h1>')
                found_title = True
                continue

            if is_sub_clause(line):
                flush_party()
                result.append(f'<h3 class="contract-clause">{line}</h3>')
                continue

            if is_section_title(line):
                flush_party()
                result.append(f'<h2 class="contract-section">{line}</h2>')
                continue

            if is_ending(line):
                flush_party()
                result.append(f'<p class="contract-ending">{line}</p>')
                continue

            flush_party()
            result.append(f'<p class="contract-paragraph">{line}</p>')

        flush_party()

        if not found_title and result:
            first = lines[0]
            if first and len(first) < 50:
                result.pop(0)
                result.insert(0, f'<h1 class="contract-title">{first}</h1>')

        return "\n".join(result)

    if not _is_html(content):
        content = _plain_text_to_html(content)

    if fmt == "txt":
        soup = BeautifulSoup(content, "html.parser")

        # 规范化TXT格式：保留段落结构，段落间空行
        lines: list[str] = []
        for element in soup.contents:
            if not hasattr(element, "get_text"):
                continue
            text = element.get_text().strip()
            if not text:
                continue
            if element.name in ("h1", "h2", "h3"):
                # 标题前后空行
                lines.append("")
                lines.append(text)
                lines.append("")
            elif element.name in ("ul", "ol"):
                # 列表
                for li in element.find_all("li"):
                    li_text = li.get_text().strip()
                    if li_text:
                        lines.append(f"  • {li_text}")
                lines.append("")
            else:
                # 普通段落
                lines.append(text)
                lines.append("")

        text_content = "\n".join(lines).strip() + "\n"
        # 添加 UTF-8 BOM，兼容 Windows 记事本
        text_content_bom = "\ufeff" + text_content

        filename = f"{contract_name}.txt"
        encoded_filename = quote(filename)
        return Response(
            content=text_content_bom,
            media_type="text/plain; charset=utf-8",
            headers={
                "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}",
            },
        )

    if fmt == "html":
        filename = f"{contract_name}.html"
        full_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{contract_name}</title>
<style>
  @page {{ size: A4; margin: 2.5cm 2cm; }}
  body {{
    font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans SC", "SimSun", sans-serif;
    font-size: 14px;
    line-height: 1.75;
    color: #333;
    max-width: 800px;
    margin: 0 auto;
    padding: 40px;
  }}
  h1, h2, h3 {{
    font-family: "Microsoft YaHei", "PingFang SC", "SimHei", sans-serif;
    color: #222;
    margin-top: 1.5em;
    margin-bottom: 0.6em;
  }}
  h1 {{ font-size: 22px; }}
  h2 {{ font-size: 18px; }}
  h3 {{ font-size: 16px; }}
  p {{
    text-indent: 2em;
    margin: 0.8em 0;
  }}
  ul, ol {{
    margin: 0.8em 0 0.8em 2em;
  }}
  li {{
    margin: 0.4em 0;
  }}
  strong {{ font-weight: 700; }}
</style>
</head>
<body>
<h1 style="text-align:center;text-indent:0;">{contract_name}</h1>
{content}
</body>
</html>"""
        encoded_filename = quote(filename)
        return Response(
            content=full_html,
            media_type="text/html; charset=utf-8",
            headers={
                "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}",
            },
        )

    if fmt == "docx":
        from docx import Document
        from docx.shared import Pt, Cm, RGBColor
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml.ns import qn
        from lxml import etree

        doc = Document()

        section = doc.sections[0]
        section.top_margin = Cm(2.54)
        section.bottom_margin = Cm(2.54)
        section.left_margin = Cm(3.17)
        section.right_margin = Cm(3.17)

        def _set_run_font(run, font_name="宋体", size=None, bold=None, italic=None, underline=None, color=None):
            run.font.name = font_name
            rpr = run._element.get_or_add_rPr()
            rFonts = rpr.find(qn("w:rFonts"))
            if rFonts is None:
                rFonts = etree.SubElement(rpr, qn("w:rFonts"))
            rFonts.set(qn("w:eastAsia"), font_name)
            rFonts.set(qn("w:ascii"), font_name)
            rFonts.set(qn("w:hAnsi"), font_name)
            if size is not None:
                run.font.size = Pt(size)
            if bold is not None:
                run.font.bold = bold
            if italic is not None:
                run.font.italic = italic
            if underline is not None:
                run.font.underline = underline
            if color is not None:
                run.font.color.rgb = color

        def _set_para_format(para, first_line_indent=None, left_indent=None,
                             space_before=None, space_after=None,
                             line_spacing=None, alignment=None):
            pf = para.paragraph_format
            if first_line_indent is not None:
                pf.first_line_indent = Pt(first_line_indent) if first_line_indent > 0 else Pt(0)
            if left_indent is not None:
                pf.left_indent = Pt(left_indent)
            if space_before is not None:
                pf.space_before = Pt(space_before)
            if space_after is not None:
                pf.space_after = Pt(space_after)
            if line_spacing is not None:
                pf.line_spacing = line_spacing
            if alignment is not None:
                pf.alignment = alignment

        soup_check = BeautifulSoup(content, "html.parser")
        has_h1_title = bool(
            soup_check.find("h1", class_="contract-title")
            or soup_check.find("h1")
        )

        if not has_h1_title:
            title_para = doc.add_paragraph()
            _set_para_format(
                title_para, first_line_indent=0, space_before=0,
                space_after=24, line_spacing=1.5,
                alignment=WD_ALIGN_PARAGRAPH.CENTER,
            )
            title_run = title_para.add_run(contract_name)
            _set_run_font(title_run, font_name="黑体", size=22, bold=True)

        soup = BeautifulSoup(content, "html.parser")

        def _iter_block_elements(parent):
            block_tags = {
                "h1", "h2", "h3", "h4", "h5", "h6",
                "p", "ul", "ol", "blockquote", "pre",
            }
            container_tags = {"div", "section", "article", "main", "body", "html"}
            for child in parent.children:
                if not hasattr(child, "name") or not child.name:
                    if hasattr(child, "strip") and child.strip():
                        yield ("text", str(child))
                    continue
                name = child.name.lower()
                if name in container_tags:
                    yield from _iter_block_elements(child)
                elif name in block_tags:
                    yield (name, child)
                elif child.get_text(strip=True):
                    yield ("p", child)

        def _add_inline_runs(paragraph, element, font_name="宋体", font_size=12,
                            bold=False, italic=False, underline=False, strike=False, color=None):
            for child in element.children:
                if not hasattr(child, "name") or not child.name:
                    text = str(child)
                    if text:
                        run = paragraph.add_run(text)
                        _set_run_font(
                            run, font_name=font_name, size=font_size,
                            bold=bold, italic=italic, underline=underline, color=color,
                        )
                        if strike:
                            rpr = run._element.get_or_add_rPr()
                            strike_el = etree.SubElement(rpr, qn("w:strike"))
                            strike_el.set(qn("w:val"), "true")
                    continue

                name = child.name.lower()
                child_bold = bold or name in ("strong", "b")
                child_italic = italic or name in ("em", "i")
                child_underline = underline or name == "u"
                child_strike = strike or name in ("s", "strike", "del")
                child_color = color
                child_font = font_name
                child_size = font_size

                if name == "mark":
                    child_color = RGBColor(0xC8, 0xA9, 0x6E)
                    child_bold = True
                if name == "code":
                    child_font = "Consolas"
                if name == "a":
                    child_color = RGBColor(0xC8, 0xA9, 0x6E)
                    child_underline = True

                if name in ("strong", "b", "em", "i", "u", "s", "strike", "del",
                            "mark", "span", "a", "label", "code", "sub", "sup"):
                    _add_inline_runs(
                        paragraph, child,
                        font_name=child_font, font_size=child_size,
                        bold=child_bold, italic=child_italic,
                        underline=child_underline, strike=child_strike,
                        color=child_color,
                    )
                else:
                    text = child.get_text()
                    if text:
                        run = paragraph.add_run(text)
                        _set_run_font(
                            run, font_name=child_font, size=child_size,
                            bold=child_bold, italic=child_italic,
                            underline=child_underline, color=child_color,
                        )
                        if child_strike:
                            rpr = run._element.get_or_add_rPr()
                            strike_el = etree.SubElement(rpr, qn("w:strike"))
                            strike_el.set(qn("w:val"), "true")

        for tag, element in _iter_block_elements(soup):
            cls = element.get("class", []) if hasattr(element, "get") else []
            if isinstance(cls, list):
                cls_str = " ".join(cls)
            else:
                cls_str = str(cls)

            if tag == "text":
                p = doc.add_paragraph()
                _set_para_format(p, first_line_indent=24, line_spacing=1.5)
                run = p.add_run(element)
                _set_run_font(run, font_name="宋体", size=12)
                continue

            if tag == "h1":
                if "contract-title" in cls_str:
                    p = doc.add_paragraph()
                    _set_para_format(
                        p, first_line_indent=0, space_before=0,
                        space_after=24, line_spacing=1.5,
                        alignment=WD_ALIGN_PARAGRAPH.CENTER,
                    )
                    _add_inline_runs(p, element, font_name="黑体", font_size=22, bold=True)
                else:
                    p = doc.add_paragraph()
                    _set_para_format(
                        p, first_line_indent=0, space_before=18,
                        space_after=12, line_spacing=1.5,
                        alignment=WD_ALIGN_PARAGRAPH.CENTER,
                    )
                    _add_inline_runs(p, element, font_name="黑体", font_size=18, bold=True)

            elif tag == "h2":
                p = doc.add_paragraph()
                _set_para_format(
                    p, first_line_indent=0, space_before=16,
                    space_after=8, line_spacing=1.5,
                    alignment=WD_ALIGN_PARAGRAPH.LEFT,
                )
                _add_inline_runs(p, element, font_name="黑体", font_size=15, bold=True)

            elif tag == "h3":
                p = doc.add_paragraph()
                _set_para_format(
                    p, first_line_indent=0, space_before=12,
                    space_after=6, line_spacing=1.5,
                    alignment=WD_ALIGN_PARAGRAPH.LEFT,
                )
                _add_inline_runs(p, element, font_name="黑体", font_size=13, bold=True)

            elif tag in ("h4", "h5", "h6"):
                p = doc.add_paragraph()
                _set_para_format(
                    p, first_line_indent=0, space_before=10,
                    space_after=4, line_spacing=1.5,
                )
                _add_inline_runs(p, element, font_name="黑体", font_size=12, bold=True)

            elif tag == "p":
                if "contract-ending" in cls_str:
                    p = doc.add_paragraph()
                    _set_para_format(
                        p, first_line_indent=0, space_before=16,
                        space_after=0, line_spacing=1.5,
                    )
                    _add_inline_runs(p, element, font_name="宋体", font_size=12, bold=True)
                elif "contract-title" in cls_str:
                    continue
                elif "contract-paragraph" in cls_str:
                    p = doc.add_paragraph()
                    _set_para_format(
                        p, first_line_indent=24, space_before=0,
                        space_after=0, line_spacing=1.75,
                    )
                    _add_inline_runs(p, element, font_name="宋体", font_size=12)
                else:
                    p = doc.add_paragraph()
                    _set_para_format(
                        p, first_line_indent=24, space_before=0,
                        space_after=0, line_spacing=1.5,
                    )
                    _add_inline_runs(p, element, font_name="宋体", font_size=12)

            elif tag == "ul":
                for li in element.find_all("li", recursive=False):
                    li_para = doc.add_paragraph()
                    _set_para_format(
                        li_para, first_line_indent=0, left_indent=36,
                        space_before=2, space_after=2, line_spacing=1.5,
                    )
                    bullet_run = li_para.add_run("\u2022  ")
                    _set_run_font(bullet_run, font_name="宋体", size=12)
                    _add_inline_runs(li_para, li, font_name="宋体", font_size=12)

            elif tag == "ol":
                idx = 1
                for li in element.find_all("li", recursive=False):
                    li_para = doc.add_paragraph()
                    _set_para_format(
                        li_para, first_line_indent=0, left_indent=36,
                        space_before=2, space_after=2, line_spacing=1.5,
                    )
                    num_run = li_para.add_run(f"{idx}. ")
                    _set_run_font(num_run, font_name="宋体", size=12)
                    _add_inline_runs(li_para, li, font_name="宋体", font_size=12)
                    idx += 1

            elif tag == "blockquote":
                p = doc.add_paragraph()
                _set_para_format(
                    p, first_line_indent=0, left_indent=36,
                    space_before=6, space_after=6, line_spacing=1.5,
                )
                _add_inline_runs(
                    p, element, font_name="宋体", font_size=12, italic=True,
                    color=RGBColor(0x66, 0x66, 0x66),
                )

            elif tag == "pre":
                p = doc.add_paragraph()
                _set_para_format(
                    p, first_line_indent=0, left_indent=12,
                    space_before=6, space_after=6, line_spacing=1.3,
                )
                code_text = element.get_text()
                if code_text:
                    run = p.add_run(code_text)
                    _set_run_font(run, font_name="Consolas", size=10.5)

            else:
                text = element.get_text(strip=True)
                if text:
                    p = doc.add_paragraph()
                    _set_para_format(p, first_line_indent=24, line_spacing=1.5)
                    run = p.add_run(text)
                    _set_run_font(run, font_name="宋体", size=12)

        with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
            tmp_path = tmp.name
        doc.save(tmp_path)

        filename = f"{contract_name}.docx"
        encoded_filename = quote(filename)
        return FileResponse(
            path=tmp_path,
            filename=filename,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={
                "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}",
            },
        )

    if fmt == "pdf":
        from weasyprint import HTML

        soup_check = BeautifulSoup(content, "html.parser")
        has_title = bool(
            soup_check.find("h1", class_="contract-title")
            or soup_check.find("h1")
        )

        title_html = "" if has_title else f'<h1 class="contract-title">{contract_name}</h1>'

        full_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{contract_name}</title>
<style>
  @page {{
    size: A4;
    margin: 2.5cm 2.5cm 2cm 2.5cm;
    @bottom-center {{
      content: counter(page) " / " counter(pages);
      font-size: 9pt;
      color: #666;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Noto Sans CJK SC", "WenQuanYi Micro Hei", "PingFang SC", "Microsoft YaHei", "SimSun", "宋体", serif;
    font-size: 12pt;
    line-height: 1.75;
    color: #1a1a2e;
    margin: 0;
    padding: 0;
  }}
  .contract-title, h1 {{
    text-align: center;
    font-size: 20pt;
    font-weight: bold;
    margin: 0 0 28pt 0;
    font-family: "Noto Sans CJK SC", "WenQuanYi Micro Hei", "SimHei", "黑体", sans-serif;
    letter-spacing: 2pt;
    page-break-after: avoid;
  }}
  .contract-section, h2 {{
    font-size: 15pt;
    font-weight: bold;
    margin: 20pt 0 10pt 0;
    font-family: "Noto Sans CJK SC", "WenQuanYi Micro Hei", "SimHei", "黑体", sans-serif;
    color: #1a1a2e;
    page-break-after: avoid;
    padding-left: 10pt;
    border-left: 4pt solid #C8A96E;
  }}
  .contract-clause, h3 {{
    font-size: 13pt;
    font-weight: bold;
    margin: 14pt 0 6pt 0;
    font-family: "Noto Sans CJK SC", "WenQuanYi Micro Hei", "SimHei", "黑体", sans-serif;
    color: #2a2a4e;
    page-break-after: avoid;
  }}
  .contract-paragraph, p {{
    text-indent: 2em;
    margin: 6pt 0;
    text-align: justify;
  }}
  .contract-ending {{
    text-indent: 0;
    margin-top: 16pt;
    font-weight: 500;
  }}
  .contract-party-section {{
    margin: 12pt 0 18pt 0;
    padding: 12pt 16pt;
    background: #faf7f0;
    border: 1pt solid #e8dfc8;
    border-radius: 4pt;
  }}
  .contract-party-section p {{
    text-indent: 0;
    margin: 4pt 0;
  }}
  ul, ol {{
    margin: 8pt 0 8pt 2em;
    padding-left: 0;
  }}
  li {{
    margin: 4pt 0;
    text-indent: 0;
  }}
  strong, b {{ font-weight: bold; }}
  em, i {{ font-style: italic; }}
  u {{ text-decoration: underline; }}
  mark {{
    background: rgba(200, 169, 110, 0.3);
    padding: 1pt 3pt;
    border-radius: 2pt;
  }}
  a {{
    color: #C8A96E;
    text-decoration: underline;
  }}
  blockquote {{
    margin: 8pt 0;
    padding-left: 12pt;
    border-left: 3pt solid #dcdfe6;
    color: #555;
    font-style: italic;
  }}
  pre {{
    background: #f5f5f5;
    padding: 10pt;
    border-radius: 4pt;
    font-family: Consolas, Monaco, monospace;
    font-size: 10pt;
    white-space: pre-wrap;
    text-indent: 0;
  }}
</style>
</head>
<body>
{title_html}
{content}
</body>
</html>"""

        # 保存到临时文件
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp_path = tmp.name

        HTML(string=full_html).write_pdf(tmp_path)

        filename = f"{contract_name}.pdf"
        encoded_filename = quote(filename)
        return FileResponse(
            path=tmp_path,
            filename=filename,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}",
            },
        )
