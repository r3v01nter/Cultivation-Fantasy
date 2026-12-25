$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)

$Branch = 'main'
$MaxFileSizeBytes = 95MB
$MaxContentScanBytes = 95MB
$ChunkChars = 524288
$ChunkOverlap = 1024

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

# 与方案三一致的高置信度密钥正文正则（跳过 <PAT> 等占位符，绝不回显密钥原文）
$SecretRules = @(
    @{ Name = 'GITHUB_TOKEN';    Regex = '\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})' },
    @{ Name = 'GOOGLE_API_KEY';  Regex = '\bAIza[0-9A-Za-z_-]{20,}' },
    @{ Name = 'API_KEY_SK';      Regex = '\bsk-[A-Za-z0-9_-]{20,}' },
    @{ Name = 'AWS_ACCESS_KEY';  Regex = '\bAKIA[0-9A-Z]{16}\b' },
    @{ Name = 'PRIVATE_KEY';     Regex = '-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----' },
    @{ Name = 'GCP_SA_JSON';     Regex = '"type"\s*:\s*"service_account"[\s\S]{0,600}"private_key"\s*:\s*"-----BEGIN' },
    @{ Name = 'JWT';             Regex = '\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b' },
    @{ Name = 'BEARER_TOKEN';    Regex = '\bBearer\s+[A-Za-z0-9\-._~+/]{20,}=*' },
    @{ Name = 'DB_URL_PASSWORD'; Regex = '\b(?:postgres|postgresql|mysql|mariadb|mongodb(?:\+srv)?|redis|rediss)://[^:\s/]+:[^@\s<>{}]{4,}@' }
)

function Get-FileTextEncoding {
    param([byte[]]$Head)
    if ($Head.Length -ge 2 -and $Head[0] -eq 0xFF -and $Head[1] -eq 0xFE) { return [System.Text.Encoding]::Unicode }
    if ($Head.Length -ge 2 -and $Head[0] -eq 0xFE -and $Head[1] -eq 0xFF) { return [System.Text.Encoding]::BigEndianUnicode }
    if ($Head.Length -ge 3 -and $Head[0] -eq 0xEF -and $Head[1] -eq 0xBB -and $Head[2] -eq 0xBF) { return [System.Text.UTF8Encoding]::new($false) }
    if ($Head.Length -ge 4 -and ($Head.Length % 2 -eq 0)) {
        $evenZero = 0; $oddZero = 0
        for ($i = 0; $i -lt $Head.Length; $i += 2) {
            if ($Head[$i] -eq 0) { $evenZero++ }
            if ($Head[$i + 1] -eq 0) { $oddZero++ }
        }
        $half = $Head.Length / 2.0
        if ($oddZero -gt ($half * 0.6) -and $evenZero -lt ($half * 0.1)) { return [System.Text.Encoding]::Unicode }
        if ($evenZero -gt ($half * 0.6) -and $oddZero -lt ($half * 0.1)) { return [System.Text.Encoding]::BigEndianUnicode }
    }
    foreach ($b in $Head) {
        if ($b -eq 0) { return $null }
    }
    return [System.Text.UTF8Encoding]::new($false)
}

function Find-SecretRulesInFile {
    param([string]$LiteralFilePath)
    $hits = New-Object System.Collections.Generic.List[string]
    $fs = [System.IO.File]::Open($LiteralFilePath, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::ReadWrite)
    try {
        $headBuf = New-Object byte[] 8192
        $headRead = $fs.Read($headBuf, 0, $headBuf.Length)
        if ($headRead -le 0) { return @() }
        $headSlice = New-Object byte[] $headRead
        [Array]::Copy($headBuf, $headSlice, $headRead)
        $enc = Get-FileTextEncoding -Head $headSlice
        if ($null -eq $enc) { return @() }

        $fs.Position = 0
        $sr = New-Object System.IO.StreamReader($fs, $enc, $true)
        $charBuf = New-Object char[] $ChunkChars
        $tail = ''
        while ($true) {
            $readCount = $sr.Read($charBuf, 0, $charBuf.Length)
            if ($readCount -le 0) { break }
            $chunkStr = -join ($charBuf[0..($readCount - 1)])
            $text = $tail + $chunkStr
            foreach ($rule in $SecretRules) {
                if (-not $hits.Contains($rule.Name) -and [regex]::IsMatch($text, $rule.Regex)) {
                    $hits.Add($rule.Name)
                }
            }
            if ($text.Length -gt $ChunkOverlap) {
                $tail = $text.Substring($text.Length - $ChunkOverlap)
            } else {
                $tail = $text
            }
        }
    } finally {
        $fs.Dispose()
    }
    return $hits.ToArray()
}

Set-Location -LiteralPath $PSScriptRoot

$statusLines = @(git -c core.quotepath=false status --porcelain -uall)
if ($LASTEXITCODE -ne 0) {
    Write-Host '[错误] 无法读取 Git 状态，请确认当前目录已正确初始化。' -ForegroundColor Red
    exit 1
}

if ($statusLines.Count -eq 0) {
    Write-Host '当前没有需要同步的更改。' -ForegroundColor Green
    exit 0
}

$blockedSensitive = @()
$blockedSecretContent = @()
$blockedLarge = @()
$blockedCase = @()
$deletedFiles = @()

$trackedLower = @{}
foreach ($tf in @(git -c core.quotepath=false ls-files)) {
    if (-not [string]::IsNullOrWhiteSpace($tf)) {
        $trackedLower[$tf.ToLowerInvariant()] = $tf
    }
}

foreach ($line in $statusLines) {
    if ([string]::IsNullOrWhiteSpace($line) -or $line.Length -lt 4) { continue }
    $xy = $line.Substring(0, 2)
    $rawPath = $line.Substring(3).TrimEnd()
    if ($rawPath -match ' -> ') {
        $rawPath = ($rawPath -split ' -> ')[-1]
    }
    $relPath = $rawPath.Trim('"')
    $fileName = [System.IO.Path]::GetFileName($relPath)

    if ($xy -match 'D') {
        $deletedFiles += $relPath
    } else {
        $relKey = $relPath.Replace('\', '/').ToLowerInvariant()
        if ($trackedLower.ContainsKey($relKey) -and $trackedLower[$relKey] -cne $relPath.Replace('\', '/')) {
            $blockedCase += "$relPath <-> $($trackedLower[$relKey])"
        }

        foreach ($pattern in $SensitivePatterns) {
            if ($fileName -imatch $pattern) {
                $blockedSensitive += $relPath
                break
            }
        }

        $fullPath = [System.IO.Path]::GetFullPath([System.IO.Path]::Combine($PSScriptRoot, $relPath.Replace('/', [System.IO.Path]::DirectorySeparatorChar)))
        if ([System.IO.File]::Exists($fullPath)) {
            $item = [System.IO.FileInfo]::new($fullPath)
            if ($item.Length -gt $MaxFileSizeBytes) {
                $sizeMB = [Math]::Round($item.Length / 1MB, 2)
                $blockedLarge += "$relPath ($sizeMB MB)"
            } elseif ($item.Length -le $MaxContentScanBytes) {
                $secretHits = @(Find-SecretRulesInFile -LiteralFilePath $item.FullName)
                if ($secretHits.Count -gt 0) {
                    $blockedSecretContent += "$relPath [$($secretHits -join ', ')]"
                }
            }
        }
    }
}

if ($blockedCase.Count -gt 0) {
    Write-Host '[大小写冲突拦截] 检测到与已跟踪文件仅大小写不同的路径：' -ForegroundColor Red
    $blockedCase | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
    exit 1
}

if ($blockedSensitive.Count -gt 0) {
    Write-Host '[安全拦截] 检测到疑似敏感文件名，已中止提交：' -ForegroundColor Red
    $blockedSensitive | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
    Write-Host '请将其移出目录或加入 .gitignore 后再试。' -ForegroundColor Yellow
    exit 1
}

if ($blockedSecretContent.Count -gt 0) {
    Write-Host '[安全拦截] 检测到疑似密钥正文（已脱敏，不显示原文），已中止提交：' -ForegroundColor Red
    $blockedSecretContent | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
    exit 1
}

if ($blockedLarge.Count -gt 0) {
    Write-Host '[体积拦截] 检测到超过 95 MB 的大文件（接近 GitHub 100 MB 限制），已中止提交：' -ForegroundColor Red
    $blockedLarge | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
    Write-Host '请将其移出目录、加入 .gitignore 或改用 Git LFS 后再试。' -ForegroundColor Yellow
    exit 1
}

if ($deletedFiles.Count -gt 0) {
    Write-Host ("[删除预警] 检测到 {0} 个本地已删除文件；本次同步将同步删除远端 GitHub 上的对应文件：" -f $deletedFiles.Count) -ForegroundColor Yellow
    $deletedFiles | ForEach-Object { Write-Host "  - $_" -ForegroundColor Yellow }
    $confirmDelete = Read-Host '确认将上述删除同步到远端？输入 Y 继续，其他任意输入取消'
    if ($confirmDelete -ine 'Y') {
        Write-Host '[已取消] 未执行提交或推送；如需恢复误删文件，请检查回收站或运行 git checkout -- <文件路径>。' -ForegroundColor Cyan
        exit 1
    }
}

$commitMsg = Read-Host '请输入提交说明（直接按回车使用默认时间）'
if ([string]::IsNullOrWhiteSpace($commitMsg)) {
    $commitMsg = "sync: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
}

$remoteBranchRef = @(git ls-remote --heads origin $Branch 2>$null)
$lsRemoteExit = $LASTEXITCODE
$global:LASTEXITCODE = 0
if ($lsRemoteExit -eq 0 -and $remoteBranchRef.Count -gt 0) {
    Write-Host "正在从 origin/$Branch 拉取最新更新..." -ForegroundColor Cyan
    git pull --rebase --autostash origin $Branch
    if ($LASTEXITCODE -ne 0) {
        Write-Host '[冲突/拉取失败] 无法自动变基，已中止后续提交与推送。' -ForegroundColor Red
        Write-Host '请按以下步骤手动处理：' -ForegroundColor Yellow
        Write-Host '  - 解决冲突并 git add 后继续同步：git rebase --continue' -ForegroundColor Yellow
        Write-Host '  - 放弃本次同步、退回安全状态：git rebase --abort' -ForegroundColor Yellow
        exit 1
    }
} elseif ($lsRemoteExit -eq 0) {
    Write-Host "[提示] 远端分支 origin/$Branch 尚不存在（首次空仓推送），已跳过拉取。" -ForegroundColor Yellow
} else {
    Write-Host "[错误] 无法访问远端 origin/$Branch，请检查网络或运行 gh auth status / gh auth setup-git。" -ForegroundColor Red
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
git push -u origin $Branch
if ($LASTEXITCODE -ne 0) {
    Write-Host '[错误] git push 失败，请检查网络连接或运行 gh auth status / gh auth setup-git。' -ForegroundColor Red
    exit 1
}

Write-Host '同步完成！' -ForegroundColor Green
exit 0
