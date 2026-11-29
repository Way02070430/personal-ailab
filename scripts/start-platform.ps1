$ErrorActionPreference = 'Stop'
$taskRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$taskClient = [System.Net.Sockets.TcpClient]::new()
try {
    $taskConnect = $taskClient.ConnectAsync('127.0.0.1', 8010)
    if ($taskConnect.Wait(1000) -and $taskClient.Connected) { throw 'Port 8010 is already in use.' }
} catch [System.AggregateException] {
    # Connection refused means the port is available.
} finally { $taskClient.Dispose() }
$taskLinuxRoot = '/mnt/' + $taskRoot.Substring(0, 1).ToLowerInvariant() + '/' + $taskRoot.Substring(3).Replace('\', '/')
$taskLogs = Join-Path $taskRoot 'logs\platform'
New-Item -ItemType Directory -Path $taskLogs -Force | Out-Null
$taskProcess = Start-Process -FilePath 'wsl.exe' -ArgumentList @('-d', 'Ubuntu-24.04', '--', 'bash', "`"$taskLinuxRoot/scripts/serve-platform.sh`"") -WindowStyle Hidden -RedirectStandardOutput (Join-Path $taskLogs 'server.stdout.log') -RedirectStandardError (Join-Path $taskLogs 'server.stderr.log') -PassThru
[pscustomobject]@{
    windows_pid = $taskProcess.Id
    started_at_utc = [DateTime]::UtcNow.ToString('o')
    url = 'http://127.0.0.1:8010'
} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $taskLogs 'process.json') -Encoding utf8
Write-Output "Starting Personal Qwen at http://127.0.0.1:8010. Logs: $taskLogs"
