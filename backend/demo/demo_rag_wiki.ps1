# RAG + Wiki Demo Script
# 演示知行工作台的 RAG + Wiki 功能

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "知行工作台 RAG + Wiki Demo" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 配置
$BASE_URL = "http://localhost:8000"
$WORKSPACE_ID = "default"

# 检查服务是否运行
Write-Host "[1/8] 检查服务状态..." -ForegroundColor Yellow
try {
    $health = Invoke-RestMethod -Uri "$BASE_URL/health" -Method Get
    Write-Host "  服务状态: $($health.status)" -ForegroundColor Green
} catch {
    Write-Host "  错误: 服务未运行，请先启动后端服务" -ForegroundColor Red
    Write-Host "  运行: cd backend && python run.py" -ForegroundColor Red
    exit 1
}

# 上传知识源
Write-Host ""
Write-Host "[2/8] 上传知识源（会议纪要）..." -ForegroundColor Yellow

$meeting_note = @"
会议主题：项目进展讨论

参会人员：张三、李四、王五、赵六

主要议题：

1. 数据标注进度
目前数据标注工作已经完成了80%的进度。其中，训练集标注完成95%，验证集标注完成85%，测试集标注完成70%。
主要的困难在于部分数据的标注质量需要进一步提升，特别是边界情况的处理。
建议增加标注质量检查的频率，并建立标注质量评估标准。

2. 模型训练计划
模型训练计划分为三个阶段：
第一阶段：使用现有数据进行基线模型训练，预计需要2周时间。
第二阶段：使用增强数据进行模型微调，预计需要3周时间。
第三阶段：进行模型评估和优化，预计需要1周时间。
总计需要6周时间完成整个训练流程。

3. 风险评估
主要风险包括：
- 数据标注质量不达标，可能导致模型性能下降
- 训练时间可能超出预期，需要提前准备计算资源
- 模型泛化能力不足，需要增加数据多样性

4. 下一步计划
- 完成剩余20%的数据标注工作
- 启动基线模型训练
- 建立模型评估指标体系
- 准备模型部署环境
"@

$ingestBody = @{
    source_type = "meeting_note"
    title = "项目进展会议纪要"
    text_content = $meeting_note
    origin = "upload"
} | ConvertTo-Json

try {
    $ingestResult = Invoke-RestMethod -Uri "$BASE_URL/api/workspaces/$WORKSPACE_ID/knowledge/sources" -Method Post -Body $ingestBody -ContentType "application/json"
    Write-Host "  知识源创建成功:" -ForegroundColor Green
    Write-Host "    Source ID: $($ingestResult.source_id)" -ForegroundColor Gray
    Write-Host "    Version ID: $($ingestResult.version_id)" -ForegroundColor Gray
    Write-Host "    Chunks: $($ingestResult.chunks_count)" -ForegroundColor Gray
    Write-Host "    Status: $($ingestResult.index_status)" -ForegroundColor Gray
    $sourceId = $ingestResult.source_id
} catch {
    Write-Host "  错误: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

# 查看知识源
Write-Host ""
Write-Host "[3/8] 查看知识源列表..." -ForegroundColor Yellow

try {
    $sources = Invoke-RestMethod -Uri "$BASE_URL/api/workspaces/$WORKSPACE_ID/knowledge/sources" -Method Get
    Write-Host "  知识源数量: $($sources.total)" -ForegroundColor Green
    foreach ($source in $sources.items) {
        Write-Host "    - $($source.title) ($($source.type)) - $($source.status)" -ForegroundColor Gray
    }
} catch {
    Write-Host "  错误: $($_.Exception.Message)" -ForegroundColor Red
}

# 知识问答
Write-Host ""
Write-Host "[4/8] 知识问答..." -ForegroundColor Yellow

$qaBody = @{
    question = "当前主要风险是什么？"
    top_k = 5
} | ConvertTo-Json

try {
    $qaResult = Invoke-RestMethod -Uri "$BASE_URL/api/workspaces/$WORKSPACE_ID/knowledge/qa" -Method Post -Body $qaBody -ContentType "application/json"
    Write-Host "  问题: $($qaResult.question)" -ForegroundColor Green
    Write-Host "  回答: $($qaResult.answer)" -ForegroundColor Cyan
    Write-Host "  检索 chunks: $($qaResult.retrieved_chunks)" -ForegroundColor Gray
    Write-Host "  引用数量: $($qaResult.citation_map.Count)" -ForegroundColor Gray
} catch {
    Write-Host "  错误: $($_.Exception.Message)" -ForegroundColor Red
}

# Wiki 提取
Write-Host ""
Write-Host "[5/8] Wiki 提取（风险台账）..." -ForegroundColor Yellow

try {
    $wikiResult = Invoke-RestMethod -Uri "$BASE_URL/api/workspaces/$WORKSPACE_ID/wiki/extract?page_type=risk_register&page_title=风险台账&top_k=10" -Method Post
    Write-Host "  Wiki 提取成功:" -ForegroundColor Green
    Write-Host "    Page ID: $($wikiResult.page_id)" -ForegroundColor Gray
    Write-Host "    Items: $($wikiResult.items_count)" -ForegroundColor Gray
} catch {
    Write-Host "  错误: $($_.Exception.Message)" -ForegroundColor Red
}

# 查看 Wiki 页面
Write-Host ""
Write-Host "[6/8] 查看 Wiki 页面..." -ForegroundColor Yellow

try {
    $pages = Invoke-RestMethod -Uri "$BASE_URL/api/workspaces/$WORKSPACE_ID/wiki/pages" -Method Get
    Write-Host "  Wiki 页面数量: $($pages.total)" -ForegroundColor Green
    foreach ($page in $pages.items) {
        Write-Host "    - $($page.title) ($($page.page_type))" -ForegroundColor Gray
    }
} catch {
    Write-Host "  错误: $($_.Exception.Message)" -ForegroundColor Red
}

# 生成报告
Write-Host ""
Write-Host "[7/8] 生成报告..." -ForegroundColor Yellow

try {
    $reportResult = Invoke-RestMethod -Uri "$BASE_URL/api/workspaces/$WORKSPACE_ID/reports/generate-with-evidence?title=项目进展报告&requirements=请生成一份项目进展报告，包含风险分析和下一步计划&use_wiki=true" -Method Post
    Write-Host "  报告生成成功:" -ForegroundColor Green
    Write-Host "    Document ID: $($reportResult.document_id)" -ForegroundColor Gray
    Write-Host "    Title: $($reportResult.title)" -ForegroundColor Gray
    Write-Host "  报告内容预览:" -ForegroundColor Cyan
    Write-Host "    $($reportResult.content.Substring(0, [Math]::Min(200, $reportResult.content.Length)))..." -ForegroundColor Gray
} catch {
    Write-Host "  错误: $($_.Exception.Message)" -ForegroundColor Red
}

# 查看运行轨迹
Write-Host ""
Write-Host "[8/8] 查看运行轨迹..." -ForegroundColor Yellow

try {
    $runs = Invoke-RestMethod -Uri "$BASE_URL/api/workspaces/$WORKSPACE_ID/replay/runs?page_size=5" -Method Get
    Write-Host "  运行记录数量: $($runs.total)" -ForegroundColor Green
    foreach ($run in $runs.items) {
        Write-Host "    - $($run.id.Substring(0, 8))... ($($run.stage)) - $($run.status)" -ForegroundColor Gray
    }
} catch {
    Write-Host "  错误: $($_.Exception.Message)" -ForegroundColor Red
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Demo 完成！" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "API 文档: $BASE_URL/docs" -ForegroundColor Yellow
