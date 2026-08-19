import uuid

from fastapi import APIRouter, Depends, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.exceptions import AppException
from app.models.user import User
from app.schemas.auth import (
    AvatarResponse,
    BindPhoneRequest,
    ChangePasswordRequest,
    ProfileUpdateRequest,
    UserResponse,
)
from app.services.auth_service import AuthService
from app.services.avatar_service import get_avatar_dir

router = APIRouter()


@router.get("/me", response_model=UserResponse)
async def get_profile(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/me", response_model=UserResponse)
async def update_profile(
    body: ProfileUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = AuthService(db)
    user = await svc.update_profile(current_user.id, body.nickname, body.bio)
    return user


@router.post("/me/change-password", status_code=204)
async def change_password(
    body: ChangePasswordRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = AuthService(db)
    await svc.change_password(current_user.id, body.old_password, body.new_password)
    return None


@router.post("/me/bind-phone", response_model=UserResponse)
async def bind_phone(
    body: BindPhoneRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = AuthService(db)
    user = await svc.bind_phone(current_user.id, body.phone_number, body.verify_code)
    return user


@router.post("/me/avatar", response_model=AvatarResponse)
async def upload_avatar(
    file: UploadFile,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if file.content_type not in ("image/jpeg", "image/png"):
        raise AppException("仅支持 JPG 和 PNG 格式", status_code=400, error_code="INVALID_IMAGE_FORMAT")

    content = await file.read()
    if len(content) > 2 * 1024 * 1024:
        raise AppException("头像文件不超过 2MB", status_code=400, error_code="AVATAR_TOO_LARGE")

    avatar_dir = get_avatar_dir()
    avatar_dir.mkdir(parents=True, exist_ok=True)

    ext = "jpg" if file.content_type == "image/jpeg" else "png"
    filename = f"{uuid.uuid4().hex}.{ext}"
    filepath = avatar_dir / filename

    with open(filepath, "wb") as f:
        f.write(content)

    avatar_url = f"/uploads/avatars/{filename}"
    svc = AuthService(db)
    user = await svc.update_avatar(current_user.id, avatar_url)
    return AvatarResponse(avatar_url=avatar_url)


@router.post("/me/deactivate", status_code=204)
async def deactivate_account(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = AuthService(db)
    await svc.deactivate_account(current_user.id)
    return None
