# 启动 NitoMatch 局域网模式（Windows）。
#
# 作用：
#   1. 用已构建好的网页（frontend\dist）启动后端，监听 0.0.0.0:8000，手机可以通过局域网访问；
#   2. 首次运行时在 Windows 防火墙放行 8000 端口（仅本地子网）；
#   3. 显示 iPhone 应打开的地址；
#   4. 在电脑上打开 http://localhost:8000。
#   5. 如果项目根目录有 .env（参考 .env.example），其中的变量会传给分析服务。
#
# 用法：在项目根目录右键“使用 PowerShell 运行”，或执行 .\start-lan.ps1
# 可选：.\start-lan.ps1 -NoOpen -NoPause   （不打开浏览器、结束时不等按键）
param([switch]$NoOpen, [switch]$NoPause, [switch]$SkipFirewall)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
# ffmpeg 目录可用环境变量 NITOMATCH_FFMPEG_DIR 指定（例如 winget 装的 Gyan.FFmpeg 不在 PATH 时）；
# 未设置时直接使用 PATH 里的 ffmpeg（导出 HUD 视频需要它）。
$ffmpegDir = $env:NITOMATCH_FFMPEG_DIR
$py = Join-Path $root 'backend\.venv\Scripts\python.exe'
$dist = Join-Path $root 'frontend\dist\index.html'
$log = Join-Path $root 'data\api.log'

function Finish([int]$Code = 0) {
    if (-not $NoPause) {
        Write-Host ''
        Read-Host '按 Enter 关闭此提示窗口（分析服务会继续在另一个窗口运行）'
    }
    exit $Code
}

if (-not (Test-Path $py)) {
    Write-Host "找不到 Python 虚拟环境：$py" -ForegroundColor Red
    Write-Host '请先在项目根目录运行 .\setup.ps1。' -ForegroundColor Yellow
    Finish 1
}

# 第一次使用或源代码更新后需要的前端构建产物。出发去球场前请先在家构建好。
if (-not (Test-Path $dist)) {
    Write-Host '未找到 frontend\dist，正在构建网页……' -ForegroundColor Cyan
    $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if (-not $npm) { $npm = Get-Command npm -ErrorAction SilentlyContinue }
    if (-not $npm) {
        Write-Host '找不到 npm。请先安装 Node.js 20+（或运行 .\setup.ps1），然后重新运行本脚本。' -ForegroundColor Red
        Finish 1
    }
    Push-Location (Join-Path $root 'frontend')
    try {
        & $npm.Source run build
        if ($LASTEXITCODE -ne 0) { throw '前端构建失败' }
    } catch {
        Write-Host "构建失败：$_" -ForegroundColor Red
        Finish 1
    } finally {
        Pop-Location
    }
}

if ($ffmpegDir -and (Test-Path (Join-Path $ffmpegDir 'ffmpeg.exe'))) {
    $ffmpegHint = "本机 ffmpeg：$ffmpegDir\ffmpeg.exe"
} elseif (Get-Command ffmpeg -ErrorAction SilentlyContinue) {
    $ffmpegHint = "使用 PATH 里的 ffmpeg：$((Get-Command ffmpeg).Source)（导出 HUD 视频需要它）"
} else {
    $ffmpegHint = '未找到 ffmpeg（PATH 与 NITOMATCH_FFMPEG_DIR 都没有）。导出 HUD 视频需要它：winget install Gyan.FFmpeg'
}
Write-Host $ffmpegHint -ForegroundColor DarkGray

# 已经有一个 NitoMatch 在本机运行时，不重复启动。
$running = $false
try {
    $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 2
    $running = [bool]$health.ok
} catch {
    $running = $false
}

if (-not $running) {
    # 在单独窗口里运行 uvicorn，日志也会显示在那个窗口。
    # .env（可选）在子进程里解析，避免把值拼进命令行时的引号问题。
    # 变量名只允许字母、数字、下划线（与 start.sh 一致）：非法行跳过，而不是让 Set-Item 抛错。
    $inner = @"
if ('$ffmpegDir') { `$env:PATH = '$ffmpegDir;' + `$env:PATH }
Set-Location -LiteralPath '$root\backend'
Get-Content -LiteralPath '$root\.env' -ErrorAction SilentlyContinue | Where-Object { `$_ -match '^\s*[^#\s][^=]*=' } | ForEach-Object { `$kv = `$_ -split '=', 2; `$name = `$kv[0].Trim(); if (`$name -notmatch '^[A-Za-z0-9_]+$') { return }; if (-not (Test-Path ('env:' + `$name))) { Set-Item -Path ('env:' + `$name) -Value (`$kv[1].Trim().Trim('"').Trim("'")) } }
& '$py' -m uvicorn nitomatch.core.api:app --host 0.0.0.0 --port 8000 2>&1 | Tee-Object -FilePath '$log' -Append
"@
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($inner))
    Start-Process powershell -ArgumentList '-NoExit', '-EncodedCommand', $encoded

    Write-Host '正在启动分析服务，请稍候……' -ForegroundColor Cyan
    $deadline = (Get-Date).AddSeconds(90)
    $ready = $false
    while ((Get-Date) -lt $deadline) {
        try {
            $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 2
            if ($health.ok) { $ready = $true; break }
        } catch {
            Start-Sleep -Milliseconds 700
        }
    }
    if (-not $ready) {
        Write-Host '分析服务没有在规定时间内启动。请查看新开的那个 PowerShell 窗口里的报错。' -ForegroundColor Red
        Finish 1
    }
} else {
    Write-Host '分析服务已经在本机运行，将直接使用它。' -ForegroundColor Yellow
    Write-Host '如果刚更新过网页或代码，请先关闭原来的服务窗口，再运行本脚本。' -ForegroundColor Yellow
}

# 首次运行：仅允许本地子网访问 8000 端口（手机热点也属于本地子网）。
$ruleName = 'NitoMatch LAN 8000'
$ruleExists = $false
try {
    $ruleExists = [bool](Get-NetFirewallRule -DisplayName $ruleName -ErrorAction Stop)
} catch {
    $ruleExists = $false
}
if (-not $ruleExists -and -not $SkipFirewall) {
    Write-Host '首次运行需要在 Windows 防火墙放行 8000 端口（仅限本地局域网）。' -ForegroundColor Cyan
    Write-Host '如果弹出“用户账户控制”，请点“是”；否则可以跳过，但手机可能打不开页面。' -ForegroundColor DarkGray
    try {
        $fw = @"
New-NetFirewallRule -DisplayName '$ruleName' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8000 -Profile Any -RemoteAddress LocalSubnet -ErrorAction Stop | Out-Null
"@
        $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
        $principal = New-Object Security.Principal.WindowsPrincipal($identity)
        if ($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
            Invoke-Expression $fw
        } else {
            $fwEncoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($fw))
            Start-Process powershell -Verb RunAs -Wait -ArgumentList '-NoProfile', '-EncodedCommand', $fwEncoded
        }
        Write-Host '防火墙规则已添加：NitoMatch LAN 8000。' -ForegroundColor Green
    } catch {
        Write-Host "未能自动添加防火墙规则：$_" -ForegroundColor Yellow
        Write-Host "仍可让手机尝试访问；如果打不开，请在管理员 PowerShell 中执行：" -ForegroundColor Yellow
        Write-Host "New-NetFirewallRule -DisplayName '$ruleName' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8000 -Profile Any -RemoteAddress LocalSubnet" -ForegroundColor DarkGray
    }
}

# 让后端告诉我们它在局域网里的地址。
$lan = $null
try {
    $lan = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/network' -TimeoutSec 3
} catch {
    $lan = $null
}

Write-Host ''
Write-Host '================ NitoMatch ================' -ForegroundColor Cyan
Write-Host '电脑上打开： http://localhost:8000' -ForegroundColor White
if ($lan -and $lan.urls -and $lan.urls.Count -gt 0) {
    Write-Host '让 iPhone 和电脑连同一个热点或同一个 Wi-Fi，然后在 iPhone 的 Safari 打开：' -ForegroundColor White
    foreach ($u in $lan.urls) {
        Write-Host "    $u" -ForegroundColor Green
    }
    try { Set-Clipboard -Value $lan.urls[0] } catch { }
    Write-Host '已尝试把第一个地址复制到剪贴板。' -ForegroundColor DarkGray
} else {
    Write-Host '没有检测到局域网地址。请确认电脑已连接 iPhone 热点或 Wi-Fi，然后重新打开本脚本。' -ForegroundColor Yellow
}
Write-Host ''
Write-Host '提示：' -ForegroundColor Cyan
Write-Host '  - 手机和电脑必须在同一个热点/Wi-Fi 里，电脑上的分析服务要一直运行。'
Write-Host '  - 这个项目没有账号登录；请不要在不可信的公共 Wi-Fi 上公开访问地址。'
Write-Host '  - iPhone 上打开页面后，点“分享 → 添加到主屏幕”，就能像 App 一样使用。'
Write-Host '  - 若手机打不开，先检查 Windows 防火墙是否允许了 8000 端口。'
Write-Host '==========================================' -ForegroundColor Cyan

if (-not $NoOpen) {
    try { Start-Process 'http://localhost:8000' } catch { }
}
Finish 0
