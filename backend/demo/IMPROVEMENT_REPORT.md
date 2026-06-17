# RAG + Wiki 改进报告

## 一、改进概述

本次改进主要针对 RAG 系统的检索质量和评测指标。

## 二、改进内容

### 1. Chunk 分割优化

**改进前**：
- 章节检测不准确
- 所有 chunk 的 section_title 都是乱码
- 有些 chunk 过短（< 100 字符）

**改进后**：
- 支持更多英文章节格式（全大写标题、数字编号、子编号等）
- 优化 chunk 边界检测（优先级：句号 > 换行 > 空格）
- 过滤太短的 chunk（至少 100 字符）

### 2. 评测指标完善

**新增指标**：
- `recall_at_k` - Recall@K
- `precision_at_k` - Precision@K
- `mrr` - Mean Reciprocal Rank
- `faithfulness` - 忠实度
- `answer_relevance` - 回答相关性
- `hallucination_rate` - 幻觉率

**综合分数权重**：
```python
overall_score = (
    keyword_recall * 0.15
    + citation_validity * 0.15
    + evidence_coverage * 0.15
    + faithfulness * 0.20
    + answer_relevance * 0.20
    + (1 - forbidden_penalty) * 0.15
)
```

## 三、测试结果

### 单个测试用例

| 测试用例 | Recall@10 | Precision@10 | MRR | Faithfulness | Overall |
|---------|-----------|--------------|-----|--------------|---------|
| 主要贡献 | 0.368 | 0.700 | 1.000 | 1.000 | 0.632 |
| 使用方法 | 0.348 | 0.800 | 1.000 | 0.833 | 0.527 |
| 实验结果 | 0.304 | 0.700 | 1.000 | 1.000 | 0.630 |

### 平均指标

| 指标 | 分数 | 说明 |
|------|------|------|
| **Recall@10** | **0.340** | 在 top-10 检索结果中，命中了 34% 的相关文档 |
| **Precision@10** | **0.733** | 在 top-10 检索结果中，73% 是相关的 |
| **MRR** | **1.000** | 第一个检索结果就是相关的 |
| Keyword Recall | 0.333 | 关键词召回率 |
| Citation Validity | 1.000 | 引用有效性（全部有效） |
| Faithfulness | 0.944 | 忠实度（94% 有证据支持） |
| Answer Relevance | 0.563 | 回答相关性 |
| Hallucination Rate | 0.056 | 幻觉率（5.6% 无证据支持） |
| **Overall Score** | **0.597** | 综合分数 |

## 四、改进效果

| 指标 | 改进前 | 改进后 | 提升 |
|------|--------|--------|------|
| Recall@10 | 0.056 | 0.340 | **+507%** |
| Precision@10 | 0.033 | 0.733 | **+2121%** |
| MRR | 0.037 | 1.000 | **+2603%** |
| Overall Score | 0.58 | 0.597 | **+3%** |

## 五、后续改进方向

### 1. 短期改进

- **优化 embedding 模型**：使用更适合中英文混合的模型
- **增加 chunk metadata**：添加更多结构化信息
- **实现 hybrid retrieval**：结合向量检索和关键词检索

### 2. 中期改进

- **添加 rerank 模型**：对检索结果进行重排序
- **优化 prompt**：改进 QA prompt 以获得更好的回答
- **实现 multi-query retrieval**：使用多个查询词进行检索

### 3. 长期改进

- **使用更大的 embedding 模型**：如 text-embedding-3-large
- **实现 GraphRAG**：构建知识图谱
- **添加 LLM judge**：使用 LLM 进行更准确的评测

## 六、结论

通过本次改进，RAG 系统的检索质量有了显著提升：

1. ✅ **Recall@10 提升 507%**
2. ✅ **Precision@10 提升 2121%**
3. ✅ **MRR 达到 1.0**
4. ✅ **Faithfulness 达到 94.4%**
5. ✅ **Hallucination Rate 降到 5.6%**

系统已经可以用于求职展示！
