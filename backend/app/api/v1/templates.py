import json
from pathlib import Path

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.config import settings
from app.core.exceptions import AppException
from app.models.user import User
from app.schemas.contract import ContractResponse
from app.schemas.template import (
    TemplateHotResponse,
    TemplateListResponse,
    TemplateResponse,
)
from app.services.storage_service import StorageService
from app.services.template_service import TemplateService, _create_minimal_docx
router = APIRouter()

# 模板类别列表
CATEGORIES = ["劳动合同", "租赁合同", "采购合同", "服务合同", "合作协议", "保密协议", "借款合同", "其他"]


@router.get("/categories")
async def list_categories():
    """获取模板分类列表。"""
    return [{"value": c, "label": c} for c in CATEGORIES]


@router.get("/hot", response_model=list[TemplateHotResponse])
async def get_hot_templates(
    db: AsyncSession = Depends(get_db),
):
    """获取热门模板 Top 5。"""
    svc = TemplateService(db)
    templates = await svc.get_hot_templates(5)
    return [
        TemplateHotResponse(
            id=t.id,
            name=t.name,
            category=t.category,
            description=t.description,
            usage_count=t.usage_count or 0,
        )
        for t in templates
    ]


@router.get("/", response_model=TemplateListResponse)
async def list_templates(
    category: str | None = Query(None, description="分类筛选"),
    search: str | None = Query(None, description="关键词搜索"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """获取模板列表（支持按分类、关键词筛选）。"""
    svc = TemplateService(db)
    items, total = await svc.list_templates(category, search, skip, limit)
    return TemplateListResponse(
        items=[TemplateResponse.from_orm_with_tips(t) for t in items],
        total=total,
    )


@router.get("/{template_id}", response_model=TemplateResponse)
async def get_template(
    template_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取模板详情。"""
    svc = TemplateService(db)
    template = await svc.get_template(template_id)
    return TemplateResponse.from_orm_with_tips(template)


@router.post("/{template_id}/review", response_model=ContractResponse, status_code=201)
async def one_click_review(
    template_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """一键审核：从模板创建合同，原文即模板正文，跳过解析直接进入待审核状态。"""
    from app.services.review_service import ReviewService

    # 1. 创建合同 + 版本（模板正文已作为 parsed_text 写入，状态直接为 pending_review）
    t_svc = TemplateService(db)
    contract = await t_svc.one_click_review(template_id, current_user.id)

    # 2. 提交事务
    await db.commit()

    # 注：模板正文已知，无需后台 OCR 解析；用户可在合同详情页直接查看原文并发起 AI 审核

    return ContractResponse(
        id=contract.id,
        user_id=contract.user_id,
        name=contract.name,
        type=contract.type,
        file_path=contract.file_path,
        status=contract.status,
        version=contract.version,
        is_deleted=False,
        created_at=contract.created_at,
        updated_at=contract.updated_at,
    )


@router.get("/{template_id}/download")
async def download_template(
    template_id: str,
    db: AsyncSession = Depends(get_db),
):
    """下载模板文件。若模板无实际文件，动态生成一个带填写提示的 docx 并返回。

    路径解析统一使用 StorageService.get_absolute_path，以防止路径穿越。
    """
    from app.services.storage_service import StorageService
    from fastapi.responses import FileResponse
    from pathlib import Path

    svc = TemplateService(db)
    template = await svc.get_template(template_id)

    absolute_path: Path | None = None
    if template.file_path:
        try:
            absolute_path = StorageService.get_absolute_path(template.file_path)
            if not absolute_path.exists():
                absolute_path = None
        except AppException:
            absolute_path = None

    if absolute_path is None:
        # 动态生成 docx
        from app.services.template_service import _create_minimal_docx

        absolute_path = Path(
            _create_minimal_docx(template.id, template.name, template.description or "", template.tips or "[]", template.content)
        )

    filename = f"{template.name}.docx"
    return FileResponse(
        path=str(absolute_path),
        filename=filename,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
