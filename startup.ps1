# 啟動髮廊分析系統（Django runserver，背景執行）— Windows PowerShell 版
# 用法: .\startup.ps1                              （預設 127.0.0.1:8000）
#       .\startup.ps1 -BindHost 0.0.0.0 -Port 8080
# 啟動前會先執行 kill.ps1，結束舊的服務。
# 日誌: logs\server.log（請求紀錄與錯誤在 logs\server.err.log）  PID: .run\server.pid
param([string]$BindHost = "127.0.0.1", [int]$Port = 8000)

Set-Location $PSScriptRoot

# 1) 先結束舊服務
& (Join-Path $PSScriptRoot "kill.ps1") -Port $Port
if ($LASTEXITCODE -ne 0) { Write-Error "kill.ps1 失敗，中止啟動"; exit 1 }

# 2) 找 Python：專案 .venv 優先，其次是專案資料夾本身的 venv
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = Join-Path $PSScriptRoot "Scripts\python.exe" }
if (-not (Test-Path $py)) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $cmd) { Write-Error "找不到 Python"; exit 1 }
    $py = $cmd.Source
}
Write-Host "Python: $py"

# 3) 第一次使用：建立資料庫、匯入資料、訓練模型
if (-not (Test-Path "db.sqlite3")) {
    Write-Host "建立資料庫並匯入資料..."
    & $py manage.py migrate --noinput; if ($LASTEXITCODE -ne 0) { exit 1 }
    & $py manage.py import_posts;      if ($LASTEXITCODE -ne 0) { exit 1 }
} else {
    & $py manage.py migrate --noinput | Out-Null; if ($LASTEXITCODE -ne 0) { exit 1 }
}
if (-not (Test-Path "artifacts\metrics.json")) {
    Write-Host "訓練模型（約 40 秒）..."
    & $py manage.py train_models; if ($LASTEXITCODE -ne 0) { exit 1 }
}

# 4) 背景啟動（隱藏視窗）
New-Item -ItemType Directory -Force logs, .run | Out-Null
$env:PYTHONUNBUFFERED = "1"
$proc = Start-Process -FilePath $py `
    -ArgumentList "manage.py", "runserver", "${BindHost}:$Port" `
    -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput "logs\server.log" -RedirectStandardError "logs\server.err.log"
Set-Content -Path ".run\server.pid" -Value $proc.Id -Encoding ascii

# 5) 等待服務可連線（最多 20 秒）
for ($i = 0; $i -lt 40; $i++) {
    if ($proc.HasExited) { break }
    $c = New-Object System.Net.Sockets.TcpClient
    try { $c.Connect("127.0.0.1", $Port); $c.Close()
          Write-Host "已啟動：http://127.0.0.1:$Port/   (PID $($proc.Id)，日誌 logs\server.log)"
          Write-Host "結束服務：.\kill.ps1$(if ($Port -ne 8000) { " -Port $Port" })"
          exit 0 }
    catch { $c.Close(); Start-Sleep -Milliseconds 500 }
}

Write-Warning "啟動失敗或逾時，最後錯誤紀錄："
Get-Content "logs\server.err.log" -Tail 20 -ErrorAction SilentlyContinue
exit 1
