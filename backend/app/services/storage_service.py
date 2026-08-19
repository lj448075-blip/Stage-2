import os
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings
from app.core.exceptions import AppException


class StorageService:
    """文件存储服务 — 全静态方法，管理合同文件的生命周期。

    目录结构:
        {UPLOAD_DIR}/
          contracts/
            {user_id[:8]}/
              {contract_id}/
                v1_original.{ext}
                v2_original.{ext}
    """

    _BASE: str = "contracts"
    _CHUNK_SIZE: int = 1024 * 1024  # 1 MB 分块读取
    _MAX_BYTES: int = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @staticmethod
    def _resolve_base_dir() -> Path:
        """解析并返回 uploads/contracts/ 目录的绝对路径，目录不存在则创建。"""
        base = Path(settings.UPLOAD_DIR).resolve() / StorageService._BASE
        base.mkdir(parents=True, exist_ok=True)
        return base

    @staticmethod
    def build_file_path(user_id: str, contract_id: str, version: int, ext: str) -> str:
        """构建 DB 中存储的相对路径。

        Returns:
            如 "contracts/abc123de/560b3c.../v1_original.pdf"
        """
        prefix = user_id[:8]
        filename = f"v{version}_original.{ext.lstrip('.')}"
        return f"{StorageService._BASE}/{prefix}/{contract_id}/{filename}"

    @staticmethod
    async def save_contract_file(
        user_id: str, contract_id: str, version: int, file: UploadFile
    ) -> str:
        """将上传文件分块写入磁盘，返回相对路径存入 DB。

        边读边写，不将整个文件加载到内存；同时校验文件大小不超过限制。
        """
        ext = os.path.splitext(file.filename or ".bin")[1].lower() or ".bin"
        relative_path = StorageService.build_file_path(user_id, contract_id, version, ext)
        absolute_path = Path(settings.UPLOAD_DIR).resolve() / relative_path

        # 确保父目录存在
        absolute_path.parent.mkdir(parents=True, exist_ok=True)

        total = 0
        max_bytes = StorageService._MAX_BYTES
        with open(absolute_path, "wb") as f:
            while chunk := await file.read(StorageService._CHUNK_SIZE):
                total += len(chunk)
                if total > max_bytes:
                    # 超出限制，删除已写入的部分
                    f.close()
                    absolute_path.unlink(missing_ok=True)
                    raise AppException(
                        f"文件大小超过限制（最大 {settings.MAX_UPLOAD_SIZE_MB} MB）",
                        status_code=413,
                        error_code="FILE_TOO_LARGE",
                    )
                f.write(chunk)

        return relative_path

    @staticmethod
    def get_absolute_path(relative_path: str) -> Path:
        """将 DB 中存储的相对路径解析为绝对路径。含路径穿越保护。"""
        upload_root = Path(settings.UPLOAD_DIR).resolve()
        resolved = (upload_root / relative_path).resolve()
        if not resolved.is_relative_to(upload_root):
            raise AppException("非法文件路径", status_code=400, error_code="INVALID_PATH")
        return resolved
