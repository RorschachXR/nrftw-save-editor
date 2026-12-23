param(
    [string]$GameDir = "D:\Steam\steamapps\common\NoRestForTheWicked",
    [switch]$RemoveMelonLoader
)

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

$modDll = Join-Path $GameDir "Mods\NRFTWLiveBridge.dll"
if (Test-Path $modDll) {
    Remove-Item $modDll -Force
    Write-Host "[已移除] $modDll" -ForegroundColor Green
} else {
    Write-Host "[提示] 未找到 $modDll" -ForegroundColor Gray
}

if ($RemoveMelonLoader) {
    foreach ($item in @("MelonLoader", "version.dll", "dobby.dll")) {
        $p = Join-Path $GameDir $item
        if (Test-Path $p) {
            Remove-Item $p -Recurse -Force
            Write-Host "[已移除] $p" -ForegroundColor Green
        }
    }
}
