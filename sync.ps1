$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)

$Branch = 'main'
$MaxFileSizeBytes = 95MB
$SensitivePatterns = @(
    '^\.env$',
    '^\.env\..+$',
    '^auth\.json$',
    '\.pem$',
    '\.key$',
    '^id_rsa',
    '\.pfx$',
    'secret',
    'token',
    'credential'
)

Set-Location -LiteralPath $PSScriptRoot

$statusLines = @(git status --porcelain)
if ($LASTEXITCODE -ne 0) {
    Write-Host '[错误] 无法读取 Git 状态，请确认当前目录已正确初始化。' -ForegroundColor Red
    exit 1
}

if ($statusLines.Count -eq 0) {
    Write-Host '当前没有需要同步的更改。' -ForegroundColor Green
    exit 0
}

$blockedSensitive = @()
$blockedLarge = @()

foreach ($line in $statusLines) {
    if ([string]::IsNullOrWhiteSpace($line) -or $line.Length -lt 4) { continue }
    $xy = $line.Substring(0, 2)
    $rawPath = $line.Substring(3).Trim()
    if ($rawPath -match ' -> ') {
        $rawPath = ($rawPath -split ' -> ')[-1]
    }
    $relPath = $rawPath.Trim('"')
    $fileName = [System.IO.Path]::GetFileName($relPath)

    if ($xy -notmatch 'D') {
        foreach ($pattern in $SensitivePatterns) {
            if ($fileName -imatch $pattern) {
                $blockedSensitive += $relPath
                break
            }
        }

        if (Test-Path -LiteralPath $relPath -PathType Leaf) {
            $item = Get-Item -LiteralPath $relPath -Force
            if ($item.Length -gt $MaxFileSizeBytes) {
                $sizeMB = [Math]::Round($item.Length / 1MB, 2)
                $blockedLarge += "$relPath ($sizeMB MB)"
            }
        }
    }
}

if ($blockedSensitive.Count -gt 0) {
    Write-Host '[安全拦截] 检测到疑似敏感文件，已中止提交：' -ForegroundColor Red
    $blockedSensitive | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
    Write-Host '请将其移出目录或加入 .gitignore 后再试。' -ForegroundColor Yellow
    exit 1
}

if ($blockedLarge.Count -gt 0) {
    Write-Host '[体积拦截] 检测到超过 95 MB 的大文件（接近 GitHub 100 MB 限制），已中止提交：' -ForegroundColor Red
    $blockedLarge | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
    Write-Host '请将其移出目录、加入 .gitignore 或改用 Git LFS 后再试。' -ForegroundColor Yellow
    exit 1
}

$commitMsg = Read-Host '请输入提交说明（直接按回车使用默认时间）'
if ([string]::IsNullOrWhiteSpace($commitMsg)) {
    $commitMsg = "sync: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
}

Write-Host "正在从 origin/$Branch 拉取最新更新..." -ForegroundColor Cyan
git pull --rebase --autostash origin $Branch
if ($LASTEXITCODE -ne 0) {
    Write-Host '[冲突/拉取失败] 无法自动变基，已中止后续提交与推送。' -ForegroundColor Red
    Write-Host '请按以下步骤手动处理：' -ForegroundColor Yellow
    Write-Host '  - 解决冲突并 git add 后继续同步：git rebase --continue' -ForegroundColor Yellow
    Write-Host '  - 放弃本次同步、退回安全状态：git rebase --abort' -ForegroundColor Yellow
    exit 1
}

git add -A
if ($LASTEXITCODE -ne 0) {
    Write-Host '[错误] git add -A 执行失败。' -ForegroundColor Red
    exit 1
}

git commit -m $commitMsg
if ($LASTEXITCODE -ne 0) {
    Write-Host '[错误] git commit 执行失败。' -ForegroundColor Red
    exit 1
}

Write-Host "正在推送到 origin/$Branch..." -ForegroundColor Cyan
git push origin $Branch
if ($LASTEXITCODE -ne 0) {
    Write-Host '[错误] git push 失败，请检查网络连接或运行 gh auth status / gh auth setup-git。' -ForegroundColor Red
    exit 1
}

Write-Host '同步完成！' -ForegroundColor Green
exit 0