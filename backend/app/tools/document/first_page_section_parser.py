"""
First Page Section Parser

对首页进行区域切分，提取各个区块。
"""

import re
from typing import Dict, List, Any
from ..base import BaseTool, ToolResult


class FirstPageSectionParserTool(BaseTool):
    """首页区域切分工具"""

    name = "first_page_section_parser"
    description = "对首页进行区域切分，提取各个区块"
    parameters = {
        "type": "object",
        "properties": {
            "first_page_text": {
                "type": "string",
                "description": "首页文本"
            },
            "pdf_metadata": {
                "type": "object",
                "description": "PDF元数据"
            }
        },
        "required": ["first_page_text"]
    }

    def execute(self, first_page_text: str, pdf_metadata: Dict = None) -> ToolResult:
        """
        执行首页区域切分

        Args:
            first_page_text: 首页文本
            pdf_metadata: PDF元数据

        Returns:
            ToolResult: 切分结果
        """
        try:
            lines = first_page_text.split('\n')
            lines = [line.strip() for line in lines if line.strip()]

            # 规范化文本（处理空格分隔的字母）
            normalized_text = self._normalize_text(first_page_text)
            normalized_lines = normalized_text.split('\n')
            normalized_lines = [line.strip() for line in normalized_lines if line.strip()]

            # 切分各个区块
            sections = {}

            # 1. publisher_header（出版商头部）
            sections["publisher_header"] = self._extract_publisher_header(lines)

            # 2. journal_header（期刊头部）
            sections["journal_header"] = self._extract_journal_header(lines)

            # 3. article_type（文章类型）
            sections["article_type"] = self._extract_article_type(lines)

            # 4. title_block（标题区块）
            sections["title_block"] = self._extract_title_block(lines, normalized_lines)

            # 5. author_block（作者区块）
            sections["author_block"] = self._extract_author_block(lines, normalized_lines)

            # 6. affiliation_block（机构区块）
            sections["affiliation_block"] = self._extract_affiliation_block(lines)

            # 7. article_info_block（文章信息区块）
            sections["article_info_block"] = self._extract_article_info_block(lines, normalized_lines)

            # 8. keywords_block（关键词区块）
            sections["keywords_block"] = self._extract_keywords_block(lines, normalized_lines)

            # 9. abstract_block（摘要区块）
            sections["abstract_block"] = self._extract_abstract_block(lines, normalized_lines)

            # 10. footer_metadata_block（页脚元数据区块）
            sections["footer_metadata_block"] = self._extract_footer_metadata_block(lines)

            return ToolResult(
                success=True,
                data=sections,
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _normalize_text(self, text: str) -> str:
        """
        规范化文本，处理空格分隔的字母

        Args:
            text: 原始文本

        Returns:
            str: 规范化后的文本
        """
        # 处理 "A B S T R A C T" -> "ABSTRACT"
        text = re.sub(r'A\s+B\s+S\s+T\s+R\s+A\s+C\s+T', 'ABSTRACT', text)
        # 处理 "A R T I C L E  I N F O" -> "ARTICLE INFO"
        text = re.sub(r'A\s+R\s+T\s+I\s+C\s+L\s+E\s+I\s+N\s+F\s+O', 'ARTICLE INFO', text)
        return text

    def _extract_publisher_header(self, lines: List[str]) -> Dict[str, Any]:
        """
        提取出版商头部

        Args:
            lines: 文本行列表

        Returns:
            Dict: 出版商头部信息
        """
        publisher_keywords = [
            'elsevier', 'springer', 'ieee', 'wiley', 'taylor', 'francis',
            'oxford university press', 'cambridge university press',
            'science direct', 'sciencedirect'
        ]

        for i, line in enumerate(lines[:5]):
            line_lower = line.lower()
            for keyword in publisher_keywords:
                if keyword in line_lower:
                    return {
                        "text": line,
                        "line_index": i,
                        "publisher": keyword,
                    }

        return {"text": "", "line_index": -1, "publisher": ""}

    def _extract_journal_header(self, lines: List[str]) -> Dict[str, Any]:
        """
        提取期刊头部

        Args:
            lines: 文本行列表

        Returns:
            Dict: 期刊头部信息
        """
        # 匹配 "Journal Name, Vol. XX, No. XX, Year" 格式
        vol_pattern = r'Vol\.\s*\d+,\s*No\.\s*\d+'

        for i, line in enumerate(lines[:5]):
            if re.search(vol_pattern, line):
                return {
                    "text": line,
                    "line_index": i,
                }

        # 匹配期刊名（全大写，包含逗号）
        for i, line in enumerate(lines[:5]):
            if line.isupper() and ',' in line and len(line) > 10:
                return {
                    "text": line,
                    "line_index": i,
                }

        # 匹配期刊名（首字母大写，包含 "Journal" 或 "Technology"）
        journal_keywords = ['journal', 'technology', 'transactions', 'letters', 'review']
        for i, line in enumerate(lines[:5]):
            line_lower = line.lower()
            # 跳过包含 "Vol." 的行（已经在上面处理过）
            if 'vol.' in line_lower:
                continue
            if any(keyword in line_lower for keyword in journal_keywords):
                # 检查是否是首字母大写格式
                if re.match(r'^[A-Z][a-z]+(?: [A-Z][a-z]+)+', line):
                    return {
                        "text": line,
                        "line_index": i,
                    }

        return {"text": "", "line_index": -1}

    def _extract_article_type(self, lines: List[str]) -> Dict[str, Any]:
        """
        提取文章类型

        Args:
            lines: 文本行列表

        Returns:
            Dict: 文章类型信息
        """
        article_types = [
            'research article', 'review article', 'regular articles',
            'short communication', 'letter', 'editorial',
            'conference paper', 'technical paper'
        ]

        for i, line in enumerate(lines[:10]):
            line_lower = line.lower()
            for article_type in article_types:
                if article_type in line_lower:
                    return {
                        "text": line,
                        "line_index": i,
                        "type": article_type,
                    }

        return {"text": "", "line_index": -1, "type": ""}

    def _extract_title_block(self, lines: List[str], normalized_lines: List[str]) -> Dict[str, Any]:
        """
        提取标题区块

        Args:
            lines: 原始文本行列表
            normalized_lines: 规范化后的文本行列表

        Returns:
            Dict: 标题区块信息
        """
        # 跳过前面的出版商、期刊、文章类型行
        skip_keywords = [
            'elsevier', 'springer', 'ieee', 'wiley', 'science direct', 'sciencedirect',
            'journal', 'vol.', 'no.', 'article', 'research', 'review', 'regular',
            'contents lists available', 'homepage', 'www.',
            'a r t i c l e  i n f o', 'a b s t r a c t', 'article info', 'abstract',
            'keywords', 'optical fiber technology'
        ]

        title_lines = []
        start_index = -1
        end_index = -1

        for i, line in enumerate(lines):
            line_lower = line.lower()

            # 跳过包含跳过关键词的行
            if any(keyword in line_lower for keyword in skip_keywords):
                continue

            # 跳过全大写的短行（可能是期刊名）
            if line.isupper() and len(line) < 30:
                continue

            # 跳过数字开头的行（页码）
            if line[0].isdigit():
                continue

            # 跳过空行
            if not line:
                continue

            # 开始收集标题
            if start_index == -1:
                start_index = i

            # 检查是否是作者行（首字母大写或全大写，包含逗号和数字）
            # 支持 "Yujiao Li" 或 "XIN ZHAO,1,2" 格式
            is_author_line = (
                re.match(r'^[A-Z][a-z]+(?: [A-Z][a-z]+)+', line) or
                re.match(r'^[A-Z]+(?: [A-Z]+)+,\d', line) or
                re.match(r'^[A-Z]+\s+[A-Z]+,\d', line)
            )

            if is_author_line and len(title_lines) > 0:
                # 遇到作者行，停止收集标题
                break

            title_lines.append(line)
            end_index = i

            # 如果标题已经足够长，停止
            if len(' '.join(title_lines)) > 150:
                break

        title_text = ' '.join(title_lines)

        return {
            "text": title_text,
            "lines": title_lines,
            "start_index": start_index,
            "end_index": end_index,
        }

    def _extract_author_block(self, lines: List[str], normalized_lines: List[str]) -> Dict[str, Any]:
        """
        提取作者区块

        Args:
            lines: 原始文本行列表
            normalized_lines: 规范化后的文本行列表

        Returns:
            Dict: 作者区块信息
        """
        # 查找标题区块结束位置
        title_block = self._extract_title_block(lines, normalized_lines)
        title_end = title_block.get("end_index", -1)

        if title_end == -1:
            return {"text": "", "lines": [], "start_index": -1, "end_index": -1}

        # 从标题结束位置开始查找作者
        author_lines = []
        start_index = -1
        end_index = -1

        for i in range(title_end + 1, min(title_end + 20, len(lines))):
            line = lines[i]
            line_lower = line.lower()

            # 遇到摘要停止
            if 'abstract' in line_lower or 'a b s t r a c t' in line_lower:
                break

            # 遇到关键词停止
            if 'keywords' in line_lower:
                break

            # 遇到 ARTICLE INFO 停止
            if 'article info' in line_lower or 'a r t i c l e  i n f o' in line_lower:
                break

            # 遇到机构信息停止（但要先检查是否是作者行）
            if 'university' in line_lower or 'institute' in line_lower or 'college' in line_lower:
                # 检查是否是作者行（包含逗号和数字，如 "XIN ZHAO,1,2"）
                if not re.match(r'^[A-Z\s]+,\d', line):
                    break

            # 遇到邮箱停止
            if '@' in line:
                break

            # 遇到纯数字行停止（可能是页码）
            if re.match(r'^\d+$', line):
                break

            # 收集作者行
            if start_index == -1:
                start_index = i

            author_lines.append(line)
            end_index = i

        author_text = ' '.join(author_lines)

        return {
            "text": author_text,
            "lines": author_lines,
            "start_index": start_index,
            "end_index": end_index,
        }

    def _extract_affiliation_block(self, lines: List[str]) -> Dict[str, Any]:
        """
        提取机构区块

        Args:
            lines: 文本行列表

        Returns:
            Dict: 机构区块信息
        """
        affiliation_keywords = [
            'university', 'institute', 'college', 'school', 'department',
            'laboratory', 'center', 'centre', 'academy'
        ]

        affiliation_lines = []
        start_index = -1
        end_index = -1

        for i, line in enumerate(lines):
            line_lower = line.lower()

            # 检查是否包含机构关键词
            if any(keyword in line_lower for keyword in affiliation_keywords):
                if start_index == -1:
                    start_index = i
                affiliation_lines.append(line)
                end_index = i

        affiliation_text = ' '.join(affiliation_lines)

        return {
            "text": affiliation_text,
            "lines": affiliation_lines,
            "start_index": start_index,
            "end_index": end_index,
        }

    def _extract_article_info_block(self, lines: List[str], normalized_lines: List[str]) -> Dict[str, Any]:
        """
        提取文章信息区块

        Args:
            lines: 原始文本行列表
            normalized_lines: 规范化后的文本行列表

        Returns:
            Dict: 文章信息区块信息
        """
        # 查找 ARTICLE INFO 或 Keywords
        info_keywords = ['article info', 'a r t i c l e  i n f o', 'keywords']

        info_lines = []
        start_index = -1
        end_index = -1

        for i, line in enumerate(normalized_lines):
            line_lower = line.lower()

            if any(keyword in line_lower for keyword in info_keywords):
                start_index = i
                info_lines.append(line)
                end_index = i

                # 继续收集后续行
                for j in range(i + 1, min(i + 10, len(normalized_lines))):
                    next_line = normalized_lines[j]
                    next_line_lower = next_line.lower()

                    # 遇到摘要停止
                    if 'abstract' in next_line_lower:
                        break

                    info_lines.append(next_line)
                    end_index = j

                break

        info_text = ' '.join(info_lines)

        return {
            "text": info_text,
            "lines": info_lines,
            "start_index": start_index,
            "end_index": end_index,
        }

    def _extract_keywords_block(self, lines: List[str], normalized_lines: List[str]) -> Dict[str, Any]:
        """
        提取关键词区块

        Args:
            lines: 原始文本行列表
            normalized_lines: 规范化后的文本行列表

        Returns:
            Dict: 关键词区块信息
        """
        keywords_lines = []
        start_index = -1
        end_index = -1

        for i, line in enumerate(normalized_lines):
            line_lower = line.lower()

            if 'keywords' in line_lower:
                start_index = i
                keywords_lines.append(line)
                end_index = i

                # 继续收集后续行
                for j in range(i + 1, min(i + 5, len(normalized_lines))):
                    next_line = normalized_lines[j]
                    next_line_lower = next_line.lower()

                    # 遇到摘要停止
                    if 'abstract' in next_line_lower:
                        break

                    keywords_lines.append(next_line)
                    end_index = j

                break

        keywords_text = ' '.join(keywords_lines)

        return {
            "text": keywords_text,
            "lines": keywords_lines,
            "start_index": start_index,
            "end_index": end_index,
        }

    def _extract_abstract_block(self, lines: List[str], normalized_lines: List[str]) -> Dict[str, Any]:
        """
        提取摘要区块

        Args:
            lines: 原始文本行列表
            normalized_lines: 规范化后的文本行列表

        Returns:
            Dict: 摘要区块信息
        """
        abstract_keywords = ['abstract', 'a b s t r a c t']

        abstract_lines = []
        start_index = -1
        end_index = -1

        for i, line in enumerate(normalized_lines):
            line_lower = line.lower()

            if any(keyword in line_lower for keyword in abstract_keywords):
                start_index = i
                abstract_lines.append(line)
                end_index = i

                # 继续收集后续行
                for j in range(i + 1, len(normalized_lines)):
                    next_line = normalized_lines[j]
                    next_line_lower = next_line.lower()

                    # 遇到 1. Introduction 停止
                    if re.match(r'^\d+\.\s*introduction', next_line_lower):
                        break

                    # 遇到 Keywords 停止
                    if 'keywords' in next_line_lower:
                        break

                    abstract_lines.append(next_line)
                    end_index = j

                break

        abstract_text = ' '.join(abstract_lines)

        return {
            "text": abstract_text,
            "lines": abstract_lines,
            "start_index": start_index,
            "end_index": end_index,
        }

    def _extract_footer_metadata_block(self, lines: List[str]) -> Dict[str, Any]:
        """
        提取页脚元数据区块

        Args:
            lines: 文本行列表

        Returns:
            Dict: 页脚元数据区块信息
        """
        footer_patterns = [
            r'Vol\.\s*\d+,\s*No\.\s*\d+',
            r'pp\.\s*\d+',
            r'pages?\s*\d+',
            r'DOI:',
            r'doi:',
            r'https?://doi\.org',
        ]

        footer_lines = []
        start_index = -1
        end_index = -1

        for i, line in enumerate(lines):
            for pattern in footer_patterns:
                if re.search(pattern, line):
                    if start_index == -1:
                        start_index = i
                    footer_lines.append(line)
                    end_index = i
                    break

        footer_text = ' '.join(footer_lines)

        return {
            "text": footer_text,
            "lines": footer_lines,
            "start_index": start_index,
            "end_index": end_index,
        }


# 创建全局实例
first_page_section_parser_tool = FirstPageSectionParserTool()
