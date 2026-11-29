$ErrorActionPreference = 'Stop'
$taskRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$taskConfig = Get-Content -LiteralPath (Join-Path $taskRoot 'configs\qwen3.5-9b.json') -Raw | ConvertFrom-Json
$taskClient = [System.Net.Sockets.TcpClient]::new()
try {
    $taskConnect = $taskClient.ConnectAsync($taskConfig.server.host, $taskConfig.server.port)
    if ($taskConnect.Wait(1000) -and $taskClient.Connected) {
        throw "Port $($taskConfig.server.port) is already in use."
    }
} catch [System.AggregateException] {
    # Connection refused means the port is available.
} finally {
    $taskClient.Dispose()
}
$taskLinuxRoot = '/mnt/' + $taskRoot.Substring(0, 1).ToLowerInvariant() + '/' + $taskRoot.Substring(3).Replace('\', '/')
$taskLogs = Join-Path $taskRoot 'logs\qwen3.5-9b'
New-Item -ItemType Directory -Path $taskLogs -Force | Out-Null
$taskProcess = Start-Process -FilePath 'wsl.exe' -ArgumentList @('-d', 'Ubuntu-24.04', '--', 'bash', "`"$taskLinuxRoot/scripts/serve-qwen.sh`"") -WindowStyle Hidden -RedirectStandardOutput (Join-Path $taskLogs 'server.stdout.log') -RedirectStandardError (Join-Path $taskLogs 'server.stderr.log') -PassThru
[pscustomobject]@{
    windows_pid = $taskProcess.Id
    started_at_utc = [DateTime]::UtcNow.ToString('o')
    url = "http://$($taskConfig.server.host):$($taskConfig.server.port)"
} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $taskLogs 'process.json') -Encoding utf8
Write-Output "Starting Qwen3.5-9B at http://$($taskConfig.server.host):$($taskConfig.server.port). Logs: $taskLogs"
