# 启动 NitoMatch 后端（Windows）。
# 作用：先把本机的 ffmpeg 目录加进 PATH，再起 uvicorn，日志同时写入 data\api.log。
# 原因：nitomatch\core\video\ffmpeg_bin() 只通过 shutil.which("ffmpeg") 找 ffmpeg，
#       进程的 PATH 里没有它就会报 "ffmpeg not found in PATH"。
# 用法：右键“使用 PowerShell 运行”，或在终端里执行 ./start-backend.ps1

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$ffmpegDir = 'C:\Users\LenovoTest\tools\ffmpeg'

if (Test-Path (Join-Path $ffmpegDir 'ffmpeg.exe')) {
    if (($env:PATH -split ';') -notcontains $ffmpegDir) {
        $env:PATH = "$ffmpegDir;$env:PATH"
    }
    Write-Host "ffmpeg: $ffmpegDir\ffmpeg.exe" -ForegroundColor Green
} else {
    Write-Warning "没找到 $ffmpegDir\ffmpeg.exe，视频输出会报 ffmpeg not found in PATH"
}

$py = Join-Path $root 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { throw "找不到 venv: $py" }

$log = Join-Path $root 'data\api.log'
Set-Location (Join-Path $root 'backend')
Write-Host "后端: http://127.0.0.1:8000   日志: $log" -ForegroundColor Cyan

& $py -m uvicorn nitomatch.core.api:app --port 8000 2>&1 | Tee-Object -FilePath $log -Append
