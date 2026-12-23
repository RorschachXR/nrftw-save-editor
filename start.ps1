param(
    [switch]$Dev,
    [switch]$Rebuild,
    [int]$Port = 5173
)

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

Set-Location -Path $PSScriptRoot
$Host.UI.RawUI.WindowTitle = "《恶意不息》存档编辑器 - NRFTW Save Editor"

Write-Host "========================================================" -ForegroundColor DarkYellow
Write-Host "  《恶意不息》存档编辑器 (NRFTW Save Editor)" -ForegroundColor Yellow
Write-Host "========================================================" -ForegroundColor DarkYellow

# Double-click launch does not inherit shell-initialized fnm PATH; auto-load it.
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    $fnmCmd = Get-Command fnm -ErrorAction SilentlyContinue
    if ($fnmCmd) {
        try {
            fnm env --shell powershell | Out-String | Invoke-Expression
        } catch {
            # fall through to directory probing
        }
    }
}

if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    $candidateDirs = @(
        (Join-Path $env:APPDATA "fnm\aliases\default"),
        (Join-Path $env:LOCALAPPDATA "fnm\aliases\default"),
        (Join-Path $env:ProgramFiles "nodejs")
    )
    $fnmRoots = @(
        (Join-Path $env:APPDATA "fnm\node-versions"),
        (Join-Path $env:LOCALAPPDATA "fnm\node-versions")
    )
    foreach ($root in $fnmRoots) {
        if (Test-Path $root) {
            $versions = Get-ChildItem -Path $root -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending
            foreach ($v in $versions) {
                $candidateDirs += (Join-Path $v.FullName "installation")
            }
        }
    }
    foreach ($dir in $candidateDirs) {
        if ($dir -and (Test-Path (Join-Path $dir "node.exe"))) {
            $env:PATH = "$dir;$env:PATH"
            Write-Host "[环境] 已自动加载 Node.js: $dir" -ForegroundColor Gray
            break
        }
    }
}

if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Write-Host "[错误] 未检测到 Node.js，请先安装 Node.js 18+（或确保 fnm 已配置默认版本）后重试。" -ForegroundColor Red
    exit 1
}

Write-Host ("[环境] Node.js " + (node -v)) -ForegroundColor Gray

if (-not (Test-Path "node_modules")) {
    Write-Host "[1/3] 首次运行，正在使用 npm 安装依赖..." -ForegroundColor Cyan
    npm install
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} else {
    Write-Host "[1/3] 依赖已就绪。" -ForegroundColor Gray
}

if ($Dev) {
    Write-Host "[启动] 开发模式: http://127.0.0.1:$Port" -ForegroundColor Green
    npx vite --host 127.0.0.1 --port $Port --open
    exit $LASTEXITCODE
}

if ($Rebuild -or -not (Test-Path "dist\index.html")) {
    Write-Host "[2/3] 正在构建项目..." -ForegroundColor Cyan
    npm run build
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} else {
    Write-Host "[2/3] 构建产物已就绪。" -ForegroundColor Gray
}

Write-Host "[3/3] 正在启动本地服务并自动打开浏览器: http://127.0.0.1:$Port" -ForegroundColor Green
Write-Host "      按 Ctrl+C 停止服务。" -ForegroundColor Gray
Write-Host ""
npx vite preview --host 127.0.0.1 --port $Port --open
exit $LASTEXITCODE
