"""
First Page Metadata Extractor

从PDF首页提取标题、作者、摘要等元数据。
"""

import re
from typing import Dict, List, Any
from ..base import BaseTool, ToolResult


class FirstPageMetadataExtractorTool(BaseTool):
    """首页元数据提取工具"""

    name = "first_page_metadata_extractor"
    description = "从PDF首页提取标题、作者、摘要等元数据"
    parameters = {
        "type": "object",
        "properties": {
            "first_page_text": {
                "type": "string",
                "description": "首页文本"
            }
        },
        "required": ["first_page_text"]
    }

    def execute(self, first_page_text: str) -> ToolResult:
        """
        执行首页元数据提取

        Args:
            first_page_text: 首页文本

        Returns:
            ToolResult: 提取结果
        """
        try:
            lines = first_page_text.split('\n')
            lines = [line.strip() for line in lines if line.strip()]

            # 提取标题（通常是第一行或前几行）
            title_result = self._extract_title(lines)

            # 提取作者（通常在标题之后）
            authors_result = self._extract_authors(lines, title_result.get("end_index", 0))

            # 提取发布日期
            date_result = self._extract_published_date(lines)

            # 提取摘要
            abstract_result = self._extract_abstract(lines)

            return ToolResult(
                success=True,
                data={
                    "title": title_result,
                    "authors": authors_result,
                    "published_date": date_result,
                    "abstract": abstract_result,
                },
                tool_name=self.name,
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                tool_name=self.name,
            )

    def _extract_title(self, lines: List[str]) -> Dict[str, Any]:
        """
        提取标题

        Args:
            lines: 文本行列表

        Returns:
            Dict: 标题结果
        """
        # 标题通常是第一行或前几行
        # 规则：
        # 1. 长度在10-200字符之间
        # 2. 不包含常见非标题词汇
        # 3. 不是全大写（可能是作者信息）

        skip_words = [
            'abstract', 'introduction', 'keywords', 'http', 'doi',
            'journal', 'conference', 'proceedings', 'ieee', 'springer',
            'copyright', 'permission', 'authorized', 'licensed',
            'researchgate', 'publication', 'article in',
            'research article', 'vol.', 'optics express',
            'contents lists available', 'sciencedirect', 'elsevier',
            'regular articles', 'homepage',
            'optical fiber technology',
        ]

        title_lines = []
        end_index = 0

        for i, line in enumerate(lines[:15]):  # 检查前15行
            line_lower = line.lower()

            # 跳过太短或太长的行
            if len(line) < 10 or len(line) > 200:
                continue

            # 跳过包含特定词汇的行
            if any(word in line_lower for word in skip_words):
                continue

            # 跳过全大写的行（可能是作者信息）
            if line.isupper() and len(line) > 20:
                continue

            # 跳过包含@的行（可能是邮箱）
            if '@' in line:
                continue

            # 跳过数字开头的行（可能是页码）
            if line[0].isdigit():
                continue

            # 跳过包含CITATIONS、READS、PUBLICATIONS的行
            if any(word in line for word in ['CITATIONS', 'READS', 'PUBLICATIONS', 'SEE PROFILE']):
                continue

            # 跳过包含作者机构信息的行
            if 'University' in line or 'Institute' in line or 'College' in line:
                continue

            title_lines.append(line)
            end_index = i + 1

            # 如果标题已经足够长，停止
            if len(' '.join(title_lines)) > 150:
                break

        title = ' '.join(title_lines)

        return {
            "value": title,
            "evidence": title_lines[0] if title_lines else "",
            "confidence": 0.8 if title else 0.0,
            "end_index": end_index,
        }

    def _extract_authors(self, lines: List[str], start_index: int) -> Dict[str, Any]:
        """
        提取作者

        Args:
            lines: 文本行列表
            start_index: 开始索引

        Returns:
            Dict: 作者结果
        """
        # 作者通常在标题之后，摘要之前
        # 规则：
        # 1. 包含逗号分隔的人名
        # 2. 可能包含机构信息
        # 3. 不包含"abstract"等关键词

        authors = []
        evidence = ""
        end_index = start_index

        # 从标题结束位置开始查找
        for i in range(start_index, min(start_index + 20, len(lines))):
            line = lines[i]
            line_lower = line.lower()

            # 遇到摘要停止
            if 'abstract' in line_lower:
                break

            # 遇到关键词停止
            if 'keywords' in line_lower:
                break

            # 跳过包含CITATIONS、READS、PUBLICATIONS的行
            if any(word in line for word in ['CITATIONS', 'READS', 'PUBLICATIONS', 'SEE PROFILE']):
                continue

            # 跳过包含机构信息的行
            if 'University' in line or 'Institute' in line or 'College' in line:
                continue

            # 跳过包含Member, IEEE的行
            if 'Member, IEEE' in line or 'Member IEEE' in line:
                continue

            # 检查是否是"X authors:"格式
            if re.match(r'^\d+\s+authors?:', line_lower):
                # 提取作者数量
                author_count = int(re.match(r'^(\d+)', line).group(1))
                # 从后续行中提取作者
                authors = self._extract_authors_from_lines(lines, i + 1, author_count)
                evidence = line
                end_index = i + 1 + author_count
                break

            # 检查是否是人名格式（首字母大写或全大写）
            # 支持 "Yujiao Li" 或 "XIN ZHAO" 格式
            if re.match(r'^[A-Z][a-z]+(?: [A-Z][a-z]+)+', line) or re.match(r'^[A-Z]+(?: [A-Z]+)+', line):
                # 可能是多个人名在同一行
                authors = self._parse_author_line(line)
                evidence = line
                end_index = i + 1
                # 继续查找下一行是否还有作者
                continue

            # 检查是否是逗号分隔的人名（可能以逗号开头）
            if line.startswith(',') and re.match(r'^,\s*[A-Z][a-z]+', line):
                # 可能是 ", Ying Qin" 或 ", Liqin Hu, Kang Li, ..." 格式
                authors.extend(self._parse_author_line(line.lstrip(',').strip()))
                evidence = line
                end_index = i + 1
                # 继续查找下一行是否还有作者
                continue

            # 检查是否是逗号分隔的人名
            if ',' in line and (re.match(r'^[A-Z][a-z]+', line) or re.match(r'^[A-Z]+', line)):
                # 可能是 "Yujiao Li, Ying Qin, ..." 或 "XIN ZHAO,1,2" 格式
                authors.extend(self._parse_author_line(line))
                evidence = line
                end_index = i + 1
                # 继续查找下一行是否还有作者
                continue

            # 检查是否是单个人名（如 "Yujiao Li" 或 "TIANXIONG"）
            if re.match(r'^[A-Z][a-z]+ [A-Z][a-z]+$', line) or re.match(r'^[A-Z]+$', line):
                authors.append(line)
                evidence = line
                end_index = i + 1
                # 继续查找下一行是否还有作者
                continue

        return {
            "value": authors,
            "evidence": evidence,
            "confidence": 0.7 if authors else 0.0,
            "end_index": end_index,
        }

    def _parse_author_line(self, line: str) -> List[str]:
        """
        解析作者行

        Args:
            line: 作者行

        Returns:
            List[str]: 作者列表
        """
        # 移除 "and" 连接词
        line = line.replace(' and ', ', ')

        # 移除上标字母（如 a, b, c）
        line = re.sub(r'\s+[a-z]\s*$', '', line)
        line = re.sub(r'\s+[a-z],', ',', line)

        # 移除问号
        line = line.replace('?', '')

        # 移除数字（如 1,2）
        line = re.sub(r'\d+', '', line)

        # 移除星号
        line = line.replace('*', '')

        # 分割作者
        authors = [author.strip() for author in line.split(',')]

        # 过滤掉太短的项和非人名项
        filtered_authors = []
        for author in authors:
            # 移除上标字母
            author = re.sub(r'\s+[a-z]$', '', author)
            # 移除首尾空格
            author = author.strip()
            # 检查是否是人名格式（首字母大写或全大写）
            if re.match(r'^[A-Z][a-z]+(?: [A-Z][a-z]+)+', author) or re.match(r'^[A-Z]+(?: [A-Z]+)+', author):
                # 转换为首字母大写格式
                author = author.title()
                filtered_authors.append(author)

        return filtered_authors

    def _extract_authors_from_lines(self, lines: List[str], start_index: int, count: int) -> List[str]:
        """
        从多行中提取作者

        Args:
            lines: 文本行列表
            start_index: 开始索引
            count: 作者数量

        Returns:
            List[str]: 作者列表
        """
        authors = []
        # 扩大搜索范围，确保能找到所有作者
        for i in range(start_index, min(start_index + count * 4, len(lines))):
            line = lines[i].strip()

            # 跳过空行
            if not line:
                continue

            # 跳过包含机构信息的行
            if 'University' in line or 'Institute' in line or 'College' in line:
                continue

            # 跳过包含PUBLICATIONS、CITATIONS的行
            if 'PUBLICATIONS' in line or 'CITATIONS' in line:
                continue

            # 跳过SEE PROFILE
            if 'SEE PROFILE' in line:
                continue

            # 检查是否是人名（首字母大写，不包含数字，2-4个单词）
            if re.match(r'^[A-Z][a-z]+(?: [A-Z][a-z]+){1,3}$', line):
                authors.append(line)

            # 如果已经找到足够数量的作者，停止
            if len(authors) >= count:
                break

        return authors

    def _is_author_line(self, line: str) -> bool:
        """
        判断是否是作者行

        Args:
            line: 文本行

        Returns:
            bool: 是否是作者行
        """
        # 作者行特征：
        # 1. 包含逗号分隔的人名
        # 2. 不包含常见非作者词汇
        # 3. 长度适中

        if len(line) < 5 or len(line) > 300:
            return False

        # 包含逗号
        if ',' not in line:
            return False

        # 不包含常见非作者词汇
        skip_words = ['abstract', 'introduction', 'keywords', 'http', 'doi']
        if any(word in line.lower() for word in skip_words):
            return False

        # 包含人名特征（首字母大写）
        parts = line.split(',')
        if len(parts) >= 2:
            # 检查是否有首字母大写的词
            has_capitalized = any(part.strip()[0].isupper() for part in parts if part.strip())
            return has_capitalized

        return False

    def _parse_authors(self, line: str) -> List[str]:
        """
        解析作者列表

        Args:
            line: 作者行

        Returns:
            List[str]: 作者列表
        """
        # 移除机构信息（通常在括号中）
        line = re.sub(r'\([^)]*\)', '', line)

        # 分割作者
        authors = [author.strip() for author in line.split(',')]

        # 过滤掉太短的项
        authors = [author for author in authors if len(author) > 2]

        return authors

    def _extract_published_date(self, lines: List[str]) -> Dict[str, Any]:
        """
        提取发布日期

        Args:
            lines: 文本行列表

        Returns:
            Dict: 日期结果
        """
        # 日期格式：
        # 1. "Article in Journal... · March 2024"
        # 2. "DOI: ... · Month Year"
        # 3. "Published: Month Year"
        # 4. "15 SEPTEMBER 2025" (日 月 年)
        # 5. "Year" (单独的年份)

        months = {
            'january': '01', 'february': '02', 'march': '03', 'april': '04',
            'may': '05', 'june': '06', 'july': '07', 'august': '08',
            'september': '09', 'october': '10', 'november': '11', 'december': '12',
            'jan': '01', 'feb': '02', 'mar': '03', 'apr': '04',
            'jun': '06', 'jul': '07', 'aug': '08', 'sep': '09', 'oct': '10', 'nov': '11', 'dec': '12',
        }

        for line in lines:
            line_lower = line.lower()

            # 匹配 "Article in... · Month Year" 或 "DOI:... · Month Year"
            match = re.search(r'·\s*(\w+)\s+(\d{4})', line)
            if match:
                month_str = match.group(1).lower()
                year = match.group(2)
                month = months.get(month_str, '01')
                return {
                    "value": f"{year}-{month}",
                    "evidence": line,
                    "confidence": 0.85,
                }

            # 匹配 "Published: Month Year"
            match = re.search(r'published[:\s]+(\w+)\s+(\d{4})', line_lower)
            if match:
                month_str = match.group(1).lower()
                year = match.group(2)
                month = months.get(month_str, '01')
                return {
                    "value": f"{year}-{month}",
                    "evidence": line,
                    "confidence": 0.85,
                }

            # 匹配 "15 SEPTEMBER 2025" 格式（日 月 年）
            match = re.search(r'(\d{1,2})\s+(\w+)\s+(\d{4})', line)
            if match:
                day = match.group(1)
                month_str = match.group(2).lower()
                year = match.group(3)
                month = months.get(month_str, '01')
                return {
                    "value": f"{year}-{month}-{day.zfill(2)}",
                    "evidence": line,
                    "confidence": 0.85,
                }

            # 匹配 "Month Year" 格式
            match = re.search(r'(\w+)\s+(\d{4})', line)
            if match:
                month_str = match.group(1).lower()
                year = match.group(2)
                if month_str in months:
                    month = months[month_str]
                    return {
                        "value": f"{year}-{month}",
                        "evidence": line,
                        "confidence": 0.80,
                    }

            # 匹配单独的年份（如 "2024" 或 "(2024)"）
            match = re.search(r'\b((?:19|20)\d{2})\b', line)
            if match and len(line) < 20:  # 避免匹配到长文本中的年份
                year = match.group(1)
                return {
                    "value": year,
                    "evidence": line,
                    "confidence": 0.6,
                }

        return {
            "value": None,
            "evidence": "",
            "confidence": 0.0,
        }

    def _extract_abstract(self, lines: List[str]) -> Dict[str, Any]:
        """
        提取摘要

        Args:
            lines: 文本行列表

        Returns:
            Dict: 摘要结果
        """
        # 查找摘要开始位置
        abstract_start = -1
        for i, line in enumerate(lines):
            line_lower = line.lower().strip()
            # 支持 "Abstract" 和 "A B S T R A C T" 格式
            if 'abstract' in line_lower or 'a b s t r a c t' in line_lower:
                abstract_start = i
                break

        if abstract_start == -1:
            return {
                "value": "",
                "evidence": "",
                "confidence": 0.0,
            }

        # 提取摘要内容
        abstract_lines = []
        for i in range(abstract_start, len(lines)):
            line = lines[i]

            # 遇到关键词或介绍停止
            if i > abstract_start:
                line_lower = line.lower()
                if 'keywords' in line_lower or 'introduction' in line_lower:
                    break
                if re.match(r'^\d+\.', line):  # 遇到编号章节停止
                    break

            abstract_lines.append(line)

        abstract = ' '.join(abstract_lines)

        # 清理摘要文本
        abstract = abstract.replace('Abstract', '').replace('ABSTRACT', '').strip()
        # 清理 "A B S T R A C T" 格式
        abstract = re.sub(r'^A\s+B\s+S\s+T\s+R\s+A\s+C\s+T\s*', '', abstract)
        if abstract.startswith(':') or abstract.startswith('-'):
            abstract = abstract[1:].strip()

        # 限制长度
        if len(abstract) > 1000:
            abstract = abstract[:1000] + '...'

        return {
            "value": abstract,
            "evidence": abstract_lines[0] if abstract_lines else "",
            "confidence": 0.8 if abstract else 0.0,
        }


# 创建全局实例
first_page_metadata_extractor_tool = FirstPageMetadataExtractorTool()
