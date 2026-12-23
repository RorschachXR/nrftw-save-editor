param(
    [string]$GameDir = "",
    [string]$MelonVersion = "v0.7.5"
)

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

Write-Host "========================================================" -ForegroundColor DarkYellow
Write-Host "  NRFTW Live Bridge 一键安装工具 (MelonLoader $MelonVersion)" -ForegroundColor Yellow
Write-Host "========================================================" -ForegroundColor DarkYellow

if (-not $GameDir) {
    $candidates = @(
        "D:\Steam\steamapps\common\NoRestForTheWicked",
        "C:\Program Files (x86)\Steam\steamapps\common\NoRestForTheWicked",
        "E:\SteamLibrary\steamapps\common\NoRestForTheWicked",
        "F:\SteamLibrary\steamapps\common\NoRestForTheWicked"
    )
    foreach ($c in $candidates) {
        if (Test-Path (Join-Path $c "NoRestForTheWicked.exe")) {
            $GameDir = $c
            break
        }
    }
}

if (-not $GameDir -or -not (Test-Path (Join-Path $GameDir "NoRestForTheWicked.exe"))) {
    $GameDir = Read-Host "请输入《恶意不息》游戏安装目录（含 NoRestForTheWicked.exe）"
}

if (-not (Test-Path (Join-Path $GameDir "NoRestForTheWicked.exe"))) {
    Write-Host "[错误] 未在目录中找到 NoRestForTheWicked.exe: $GameDir" -ForegroundColor Red
    exit 1
}

Write-Host "[目录] 游戏路径: $GameDir" -ForegroundColor Cyan

# Step 1: Install MelonLoader v0.7.5 if missing
$mlDir = Join-Path $GameDir "MelonLoader"
$versionDll = Join-Path $GameDir "version.dll"
if (-not (Test-Path $mlDir) -or -not (Test-Path $versionDll)) {
    Write-Host "[1/2] 未检测到 MelonLoader，正在下载 $MelonVersion..." -ForegroundColor Cyan
    $zipPath = Join-Path $env:TEMP "MelonLoader-$MelonVersion.x64.zip"
    $url = "https://github.com/LavaGang/MelonLoader/releases/download/$MelonVersion/MelonLoader.x64.zip"
    try {
        Invoke-WebRequest -Uri $url -OutFile $zipPath -UseBasicParsing
    } catch {
        Write-Host "[错误] 下载 MelonLoader 失败: $($_.Exception.Message)" -ForegroundColor Red
        Write-Host "       请手动下载 $url 并解压到: $GameDir" -ForegroundColor Yellow
        exit 1
    }
    Write-Host "      正在解压 MelonLoader 到游戏目录..." -ForegroundColor Cyan
    Expand-Archive -Path $zipPath -DestinationPath $GameDir -Force
    Remove-Item $zipPath -Force -ErrorAction SilentlyContinue
} else {
    Write-Host "[1/2] 检测到已安装 MelonLoader，跳过下载。" -ForegroundColor Green
}

# Step 2: Copy compiled NRFTWLiveBridge.dll into Mods\
$dllSrc = Join-Path $PSScriptRoot "bin\Release\net6.0\NRFTWLiveBridge.dll"
if (-not (Test-Path $dllSrc)) {
    Write-Host "[2/2] 未找到编译产物，尝试使用 dotnet 编译..." -ForegroundColor Cyan
    $mlNet6 = Join-Path $GameDir "MelonLoader\net6"
    dotnet build (Join-Path $PSScriptRoot "NRFTWLiveBridge.csproj") -c Release -p:MelonLoaderNet6Dir="$mlNet6"
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $dllSrc)) {
        Write-Host "[错误] 编译 NRFTWLiveBridge.dll 失败。" -ForegroundColor Red
        exit 1
    }
}

$modsDir = Join-Path $GameDir "Mods"
New-Item -ItemType Directory -Force -Path $modsDir | Out-Null
Copy-Item -Path $dllSrc -Destination (Join-Path $modsDir "NRFTWLiveBridge.dll") -Force

Write-Host "[2/2] 已安装 NRFTWLiveBridge.dll -> $modsDir\NRFTWLiveBridge.dll" -ForegroundColor Green
Write-Host ""
Write-Host "安装完成！接下来的使用步骤：" -ForegroundColor Yellow
Write-Host "  1. 启动《恶意不息》（首次启动 MelonLoader 会自动生成代理程序集，约需 1-2 分钟）"
Write-Host "  2. 进入【单人】角色存档世界"
Write-Host "  3. 打开网页编辑器 -> 点击「即时添加」即可向游戏背包实时发放任意物品！"
Write-Host ""
Write-Host "注意：本插件仅在单人离线世界生效，联机模式会自动禁用以防失步。" -ForegroundColor Gray
