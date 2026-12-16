# 結束髮廊分析系統（Django runserver）— Windows PowerShell 版
# 用法: .\kill.ps1            （預設 port 8000）
#       .\kill.ps1 -Port 8080
param([int]$Port = 8000)

Set-Location $PSScriptRoot
$pidFile = Join-Path $PSScriptRoot ".run\server.pid"

function Get-PortPids {
    Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique |
        Where-Object { $_ -gt 0 }
}

function Stop-Tree([int]$procId) {
    # /T 連同子程序（runserver 自動重載的子程序）一起結束
    taskkill /F /T /PID $procId 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { Write-Host "已結束 PID $procId" }
}

$found = $false

# 1) startup.ps1 記錄的 PID
if (Test-Path $pidFile) {
    $saved = (Get-Content $pidFile -Raw).Trim()
    if ($saved -match '^\d+$' -and (Get-Process -Id ([int]$saved) -ErrorAction SilentlyContinue)) {
        $found = $true
        Stop-Tree ([int]$saved)
    }
    Remove-Item $pidFile -Force
}

# 2) 仍佔用 port 的程序（含手動啟動的 runserver）
foreach ($p in @(Get-PortPids)) {
    $found = $true
    Stop-Tree $p
}

# 3) 等待 port 釋放（最多 5 秒）
for ($i = 0; $i -lt 10 -and @(Get-PortPids).Count -gt 0; $i++) { Start-Sleep -Milliseconds 500 }

if (@(Get-PortPids).Count -gt 0) {
    Write-Warning "port $Port 仍被佔用，請手動檢查"
    exit 1
}
if (-not $found) { Write-Host "沒有執行中的服務（port $Port）" }
exit 0
