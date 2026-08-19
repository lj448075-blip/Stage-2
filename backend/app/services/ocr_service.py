import asyncio
import logging
import shutil
import tempfile
from pathlib import Path
from typing import Any

import docx
import fitz  # PyMuPDF

from app.core.config import settings

logger = logging.getLogger(__name__)


class OCRService:
    """文本提取服务 — 模块级单例，统一处理 .docx / .pdf / 图片的文本提取。

    PaddleOCR 模型懒加载（~300MB 内存），首次调用时初始化，后续复用。
    """

    _instance: "OCRService | None" = None

    def __init__(self) -> None:
        self._paddle_ocr: Any = None  # PaddleOCR 实例，懒加载

    @classmethod
    def get_instance(cls) -> "OCRService":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    # ------------------------------------------------------------------
    # PaddleOCR 懒加载
    # ------------------------------------------------------------------

    @property
    def _ocr(self) -> Any:
        """懒加载 PaddleOCR 模型；未安装则返回 None。"""
        if self._paddle_ocr is None and settings.OCR_ENABLED:
            try:
                from paddleocr import PaddleOCR  # type: ignore[import-untyped]

                self._paddle_ocr = PaddleOCR(
                    use_angle_cls=True, lang="ch", use_gpu=False
                )
                logger.info("PaddleOCR 模型加载完成")
            except ImportError:
                logger.warning(
                    "PaddleOCR 未安装，图片/扫描件 OCR 功能不可用。"
                    "请执行 pip install paddleocr paddlepaddle 安装。"
                )
                self._paddle_ocr = None
            except Exception as exc:
                logger.error("PaddleOCR 初始化失败: %s", exc)
                self._paddle_ocr = None
        return self._paddle_ocr

    # ------------------------------------------------------------------
    # 主入口
    # ------------------------------------------------------------------

    async def extract_text(self, file_path: str, file_type: str) -> str:
        """按文件类型分发到对应的提取方法。

        Args:
            file_path: 文件的绝对路径
            file_type: "docx" | "pdf" | "image"

        Returns:
            提取到的完整文本（可能为空字符串）
        """
        if file_type == "docx":
            return await self._extract_docx(file_path)
        elif file_type == "pdf":
            return await self._extract_pdf(file_path)
        else:  # image
            return await self._extract_image(file_path)

    # ------------------------------------------------------------------
    # .docx 提取
    # ------------------------------------------------------------------

    async def _extract_docx(self, file_path: str) -> str:
        """使用 python-docx 提取 Word 文档的段落文本。"""

        def _sync() -> str:
            document = docx.Document(file_path)
            paragraphs: list[str] = []
            for para in document.paragraphs:
                if para.text.strip():
                    paragraphs.append(para.text.strip())
            # 也提取表格中的文本
            for table in document.tables:
                for row in table.rows:
                    for cell in row.cells:
                        if cell.text.strip():
                            paragraphs.append(cell.text.strip())
            return "\n".join(paragraphs)

        return await asyncio.to_thread(_sync)

    # ------------------------------------------------------------------
    # .pdf 提取
    # ------------------------------------------------------------------

    async def _extract_pdf(self, file_path: str) -> str:
        """PyMuPDF 提取 PDF 文本；若检测为扫描件则降级到 OCR。

        PDF 只打开一次，page_count 在同步块内获取，避免重复 open/close。
        """

        def _sync() -> tuple[str, int]:
            doc = fitz.open(file_path)
            try:
                texts: list[str] = []
                for page in doc:
                    texts.append(page.get_text())
                return "\n".join(texts), len(doc)
            finally:
                doc.close()

        text, page_count = await asyncio.to_thread(_sync)

        if self._is_scanned_pdf(text, page_count):
            logger.info(
                "PDF 判定为扫描件 (chars/page=%.1f)，降级到 OCR",
                len(text.strip()) / max(page_count, 1),
            )
            return await self._ocr_pdf(file_path)

        return text.strip()

    # ------------------------------------------------------------------
    # 图片提取
    # ------------------------------------------------------------------

    async def _extract_image(self, file_path: str) -> str:
        """使用 PaddleOCR 识别图片中的文字。"""

        def _sync() -> str:
            ocr = self._ocr
            if ocr is None:
                raise RuntimeError(
                    "PaddleOCR 未安装，无法识别图片文字。"
                    "请执行 pip install paddleocr paddlepaddle 安装。"
                )
            result: list[list[list[float | str]]] = ocr.ocr(file_path, cls=True)
            lines: list[str] = []
            if result and result[0]:
                # Each line is [[[x1,y1], [x2,y2], [x3,y3], [x4,y4]], (text, confidence)]
                for line_info in result[0]:  # type: ignore[assignment]
                    if line_info and len(line_info) >= 2:
                        text, _confidence = line_info[1]
                        lines.append(str(text))
            return "\n".join(lines)

        return await asyncio.to_thread(_sync)

    # ------------------------------------------------------------------
    # PDF → OCR（扫描件逐页识别）
    # ------------------------------------------------------------------

    async def _ocr_pdf(self, file_path: str) -> str:
        """将 PDF 逐页渲染为图像，用 PaddleOCR 识别每页文字。

        使用单个临时目录集中管理渲染的页面图片，完成后统一清理，
        避免逐页创建/删除的碎片化 IO。
        """

        def _sync() -> str:
            doc = fitz.open(file_path)
            all_lines: list[str] = []
            tmp_dir = tempfile.mkdtemp(prefix="ocr_pdf_")
            try:
                ocr = self._ocr
                if ocr is None:
                    raise RuntimeError(
                        "PaddleOCR 未安装，无法对扫描件 PDF 进行 OCR 识别。"
                        "请执行 pip install paddleocr paddlepaddle 安装。"
                    )

                for page_num in range(len(doc)):
                    page = doc[page_num]
                    pix = page.get_pixmap(dpi=200)
                    img_path = Path(tmp_dir) / f"page_{page_num}.png"
                    pix.save(str(img_path))

                    result = ocr.ocr(str(img_path), cls=True)
                    if result and result[0]:
                        for line_info in result[0]:  # type: ignore[assignment]
                            if line_info and len(line_info) >= 2:
                                text, _confidence = line_info[1]
                                all_lines.append(str(text))
            finally:
                doc.close()
                # 清理整个临时目录
                shutil.rmtree(tmp_dir, ignore_errors=True)
            return "\n".join(all_lines)

        return await asyncio.to_thread(_sync)

    # ------------------------------------------------------------------
    # 辅助方法
    # ------------------------------------------------------------------

    @staticmethod
    def _is_scanned_pdf(text: str, page_count: int) -> bool:
        """启发式判断：平均每页字符数低于阈值 → 扫描件。

        OCR_SCANNED_PDF_THRESHOLD 默认 50，即每页平均字符数 < 50 时
        判定为扫描件（纯图片 PDF），需要使用 OCR 提取文字。
        """
        if page_count == 0:
            return False
        avg_chars = len(text.strip()) / page_count
        return avg_chars < settings.OCR_SCANNED_PDF_THRESHOLD
