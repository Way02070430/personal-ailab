$ErrorActionPreference = 'Stop'
$taskRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$taskLinuxRoot = '/mnt/' + $taskRoot.Substring(0, 1).ToLowerInvariant() + '/' + $taskRoot.Substring(3).Replace('\', '/')
$taskLogDir = Join-Path $taskRoot 'logs\ecs'
New-Item -ItemType Directory -Path $taskLogDir -Force | Out-Null
foreach ($taskMode in @('model', 'view')) {
    $taskLockCheck = "mkdir -p ~/.local/state/personal-qwen; flock -n ~/.local/state/personal-qwen/ecs-$taskMode.lock true"
    & wsl.exe -d Ubuntu-24.04 -- bash -c $taskLockCheck
    if ($LASTEXITCODE -eq 1) {
        Write-Output "ECS $taskMode link is already running."
        continue
    }
    if ($LASTEXITCODE -ne 0) { throw 'Cannot check ECS link lock.' }
    $taskLinkProcess = Start-Process -FilePath wsl.exe -ArgumentList @('-d', 'Ubuntu-24.04', '--', 'bash', "`"$taskLinuxRoot/scripts/serve-ecs-link.sh`"", $taskMode) -WindowStyle Hidden -RedirectStandardOutput (Join-Path $taskLogDir "$taskMode.stdout.log") -RedirectStandardError (Join-Path $taskLogDir "$taskMode.stderr.log") -PassThru
    Write-Output "Starting $taskMode link (Windows PID $($taskLinkProcess.Id))."
}
Write-Output 'Private ECS platform address: http://127.0.0.1:8012'
