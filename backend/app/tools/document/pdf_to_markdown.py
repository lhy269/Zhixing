"""
PDF to Markdown Converter (流式版)

使用 pdfminer.six 逐页流式提取，支持图片检测。
每页处理完立即 yield，不累积全文。
"""

import os
import gc
import re
import logging
from typing import Dict, Any, Generator, List
from ..base import BaseTool, ToolResult
from ...core.config import settings

logger = logging.getLogger(__name__)


class PDFToMarkdownTool(BaseTool):
    """PDF 转 Markdown 工具（流式）"""

    name = "pdf_to_markdown"
    description = "将 PDF 转换为 Markdown 格式（流式处理）"
    parameters = {
        "type": "object",
        "properties": {
            "pdf_path": {"type": "string", "description": "PDF 文件路径"},
            "output_path": {"type": "string", "description": "输出路径（可选）"}
        },
        "required": ["pdf_path"]
    }

    def execute(self, pdf_path: str, output_path: str = None, enable_multimodal: bool | None = None) -> ToolResult:
        """
        一次性执行，返回 page-aware markdown。

        Args:
            pdf_path: PDF 文件路径
            output_path: 输出路径（可选）
            enable_multimodal: 是否启用多模态（图片描述）
                - None: 使用 settings.USE_MULTIMODAL 配置
                - False: 强制不调用 vision_client
                - True: 强制启用 vision_client

        Returns:
            ToolResult with data:
                - markdown: str (完整 markdown)
                - pages: list[dict] (每页信息)
                - stats: dict (统计信息)
        """
        try:
            if not os.path.exists(pdf_path):
                return ToolResult(
                    success=False,
                    error=f"PDF file not found: {pdf_path}",
                    tool_name=self.name,
                )

            # 收集所有页面
            pages = []
            markdown_parts = []
            total_chars = 0

            for page_data in self.iter_pages(pdf_path, enable_multimodal=enable_multimodal):
                pages.append({
                    "page_num": page_data["page_num"],
                    "markdown": page_data["markdown"],
                    "text": page_data["text"],
                    "char_count": page_data["char_count"],
                    "has_image": page_data.get("has_image", False),
                    "blocks": [],  # 稍后由 block classifier 填充
                })
                markdown_parts.append(page_data["markdown"])
                total_chars += page_data["char_count"]

            markdown_text = "\n\n".join(markdown_parts)

            if output_path:
                os.makedirs(os.path.dirname(output_path), exist_ok=True)
                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write(markdown_text)

            return ToolResult(
                success=True,
                data={
                    "markdown": markdown_text,
                    "pages": pages,
                    "output_path": output_path,
                    "stats": {
                        "total_pages": len(pages),
                        "total_chars": total_chars,
                    }
                },
                tool_name=self.name,
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e), tool_name=self.name)

    def iter_pages(self, pdf_path: str, enable_multimodal: bool | None = None) -> Generator[Dict[str, Any], None, None]:
        """
        流式逐页提取 PDF 文本（生成器）

        Args:
            pdf_path: PDF 文件路径
            enable_multimodal: 是否启用多模态（图片描述）
                - None: 使用 settings.USE_MULTIMODAL 配置
                - False: 强制不调用 vision_client
                - True: 强制启用 vision_client

        Yields:
            Dict: 包含 page_num, markdown, char_count, has_image, images, image_descriptions
        """
        from pdfminer.high_level import extract_pages
        from pdfminer.layout import LTTextContainer, LTFigure, LTImage

        page_num = 0

        for page_layout in extract_pages(pdf_path):
            page_num += 1

            # 提取当前页文本和图片
            page_text = ""
            images = []

            for element in page_layout:
                if isinstance(element, LTTextContainer):
                    page_text += element.get_text()
                elif isinstance(element, LTFigure):
                    # 检测图片/图表
                    images.append({
                        "type": "figure",
                        "bbox": element.bbox,
                    })

            # 检查单页字符数
            if len(page_text) > settings.MAX_CHARS_PER_PAGE:
                logger.warning(f"页面 {page_num} 字符数 {len(page_text)} 超过限制，截断")
                page_text = page_text[:settings.MAX_CHARS_PER_PAGE]

            # 确定是否启用多模态
            use_multimodal = enable_multimodal if enable_multimodal is not None else settings.USE_MULTIMODAL

            # 如果有图片且启用了多模态，使用视觉模型生成图片描述
            image_descriptions = []
            if images and use_multimodal:
                try:
                    import fitz  # PyMuPDF
                    from ...core.llm import vision_client

                    # 使用 PyMuPDF 提取图片
                    doc = fitz.open(pdf_path)
                    if page_num <= len(doc):
                        page = doc[page_num - 1]
                        image_list = page.get_images()

                        for i, img_info in enumerate(image_list):
                            xref = img_info[0]
                            try:
                                # 提取图片
                                base_image = doc.extract_image(xref)
                                if base_image:
                                    image_bytes = base_image["image"]
                                    # 使用视觉模型描述图片
                                    description = vision_client.describe_image_from_bytes(image_bytes)
                                    image_descriptions.append({
                                        "index": i,
                                        "description": description,
                                    })
                            except Exception as e:
                                logger.warning(f"图片 {i} 提取失败: {e}")
                                image_descriptions.append({
                                    "index": i,
                                    "description": f"[图片 {i+1} 提取失败]",
                                })

                    doc.close()
                except ImportError:
                    logger.warning("PyMuPDF 未安装，跳过图片提取。请运行: pip install pymupdf")
                    for i, img in enumerate(images):
                        image_descriptions.append({
                            "index": i,
                            "description": f"[图片 {i+1}，需要安装 PyMuPDF 才能提取]",
                        })
                except Exception as e:
                    logger.warning(f"图片描述生成失败: {e}")
                    for i, img in enumerate(images):
                        image_descriptions.append({
                            "index": i,
                            "description": f"[图片 {i+1}，描述生成失败]",
                        })

            # 格式化为 markdown
            markdown = self._format_page(page_num, page_text, image_descriptions)

            yield {
                "page_num": page_num,
                "markdown": markdown,
                "text": page_text,
                "char_count": len(page_text),
                "has_image": len(images) > 0,
                "images": images,
                "image_descriptions": image_descriptions,
            }

            # 每页后释放内存
            del page_text, markdown, images, image_descriptions
            if page_num % 5 == 0:
                gc.collect()
                logger.debug(f"已处理 {page_num} 页")

        logger.info(f"PDF 提取完成：共 {page_num} 页")

    def _format_page(self, page_num: int, text: str, image_descriptions: List[Dict] = None) -> str:
        """格式化单页为 Markdown"""
        lines = []
        for line in text.split('\n'):
            stripped = line.strip()
            if not stripped:
                continue
            # 检测章节标题
            if len(stripped) <= 100 and re.match(r'^\d+\.?\s+[A-Z]', stripped):
                lines.append(f"## {stripped}")
            elif stripped in ['Abstract', 'ABSTRACT', 'Introduction', 'INTRODUCTION',
                              'Conclusion', 'CONCLUSION', 'References', 'REFERENCES',
                              'Method', 'METHOD', 'Results', 'RESULTS',
                              'Discussion', 'DISCUSSION']:
                lines.append(f"# {stripped}")
            else:
                lines.append(stripped)

        # 添加图片描述
        if image_descriptions:
            lines.append("")
            for img_desc in image_descriptions:
                lines.append(f"![{img_desc.get('description', '图片')}]")

        return "\n".join(lines)


pdf_to_markdown_tool = PDFToMarkdownTool()
