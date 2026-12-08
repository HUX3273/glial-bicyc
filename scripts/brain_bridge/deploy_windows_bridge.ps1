#requires -Version 5.1
$ErrorActionPreference = "Stop"
$Repo = "D:\brain-bridge\repo"
$TaskName = "FSCCL Brain Bridge"
$RunCmd = "D:\brain-bridge\run_host_agent.cmd"
$Server = "hxz@10.108.12.142"
$RemoteRepo = "/data/hxz/glial-bicyc"
$RemoteAgent = "/data/hxz/brain_bridge/server_agent.py"
$RemoteState = "/data/hxz/brain_bridge/state"
$RemoteBundle = "/data/hxz/brain_bridge/incoming.bundle"
$RemotePython = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
$Gh = "D:\brain-bridge\tools\gh\bin\gh.exe"
$Bundle = "D:\brain-bridge\glial-bicyc.bundle"
$Branch = "infra/brain-bridge-supervisor-v2"
$BackupDir = "D:\brain-bridge\backups"
$CandidateHost = "D:\brain-bridge\host_agent_v2.py"
$CandidateServer = "D:\brain-bridge\server_agent.py.new"
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"

function Check($exe,[string[]]$ArgList) {
    & $exe @ArgList
    if ($LASTEXITCODE -ne 0) { throw "$exe failed: $($ArgList -join ' ')" }
}
function Q([string]$s) { return "'" + $s + "'" }
function Remote([string]$cmd) {
    $o = & ssh -o BatchMode=yes -o StrictHostKeyChecking=yes $Server $cmd
    if ($LASTEXITCODE -ne 0) { throw "SSH failed: $cmd" }
    ($o -join [Environment]::NewLine).Trim()
}
function RemoteAgent([string]$op,[hashtable]$payload) {
    $j = $payload | ConvertTo-Json -Depth 20 -Compress
    $b = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($j))
    $cmd = "$(Q $RemotePython) $(Q $RemoteAgent) --repo $(Q $RemoteRepo) --state $(Q $RemoteState) $op --payload $b"
    $out = Remote $cmd
    (($out -split "\r?\n" | Where-Object { $_.Trim() } | Select-Object -Last 1) | ConvertFrom-Json)
}
function ExtractBlob([string]$commit,[string]$path,[string]$dest) {
    $lines = & git -C $Repo show ($commit + ":" + $path)
    if ($LASTEXITCODE -ne 0) { throw "Cannot extract $path from deployment commit." }
    [IO.File]::WriteAllLines($dest,[string[]]$lines,[Text.UTF8Encoding]::new($false))
}

New-Item -ItemType Directory -Force $BackupDir | Out-Null
$cmdBackup = Join-Path $BackupDir "run_host_agent.cmd.$Stamp.bak"
$remoteBackup = "$($RemoteAgent).$Stamp.bak"
$oldHead = $null; $taskStopped = $false; $cmdChanged = $false; $agentChanged = $false; $agentBackupReady = $false; $agentBackupSha = $null; $repoChanged = $false
try {
    foreach ($p in @($Repo,$RunCmd,$Gh)) { if (-not (Test-Path $p)) { throw "Missing required path: $p" } }
    $current = (& git -C $Repo branch --show-current).Trim()
    if ($LASTEXITCODE -ne 0 -or $current -eq $Branch) { throw "Use the existing infra/windows-lan-bridge checkout; do not check out the deployment branch." }
    $dirty = & git -C $Repo status --porcelain
    if ($LASTEXITCODE -ne 0 -or $dirty) { throw "Local checkout must be clean." }
    Check $Gh @("auth","status")
    $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction Stop
    $logonType = [string]$task.Principal.LogonType
    if ($logonType -notin @("InteractiveToken","Interactive")) { throw "Task LogonType '$logonType' is not an interactive logon; refusing deployment." }
    if ([string]$task.Settings.MultipleInstances -ne "IgnoreNew") { throw "Task MultipleInstancesPolicy is not IgnoreNew; refusing deployment." }
    if ([string]$task.State -ne "Running") { throw "The existing bridge task is not Running; refusing deployment." }

    # Fetch deployment branch without checkout; keep the live host_agent.py untouched.
    Check "git" @("-C",$Repo,"fetch","origin",("+refs/heads/"+$Branch+":refs/heads/"+$Branch))
    $commit = (& git -C $Repo rev-parse ("refs/heads/"+$Branch)).Trim()
    if ($LASTEXITCODE -ne 0 -or $commit.Length -ne 40) { throw "Cannot resolve deployment commit." }
    ExtractBlob $commit "scripts/brain_bridge/host_agent_v2.py" $CandidateHost
    ExtractBlob $commit "scripts/brain_bridge/server_agent.py" $CandidateServer

    $oldHead = Remote "git -C $(Q $RemoteRepo) rev-parse HEAD"
    if ($oldHead.Length -ne 40) { throw "Cannot read remote canonical HEAD." }
    $pre = RemoteAgent "health" @{}
    if (-not $pre.ok) { throw "Remote health preflight failed." }

    # Prepare the command switch, then pause the poller before changing the remote checkout.
    Copy-Item -Force $RunCmd $cmdBackup
    $txt = [IO.File]::ReadAllText($RunCmd)
    $pat = '(?i)(?:"[^"]*host_agent(?:_v2)?\.py"|[^\s"]*host_agent(?:_v2)?\.py)'
    $rx = [regex]::new($pat,[Text.RegularExpressions.RegexOptions]::IgnoreCase)
    if ($rx.Matches($txt).Count -ne 1) { throw "Expected exactly one host_agent.py reference in run_host_agent.cmd." }
    $newTxt = $rx.Replace($txt,('"'+$CandidateHost+'"'),1)
    Check "schtasks.exe" @("/end","/tn",$TaskName)
    $taskStopped = $true
    $endWait = (Get-Date).AddSeconds(15)
    do {
        Start-Sleep -Milliseconds 500
        $task = Get-ScheduledTask -TaskName $TaskName
    } while ([string]$task.State -eq "Running" -and (Get-Date) -lt $endWait)
    if ([string]$task.State -eq "Running") { throw "Task did not stop; no remote code sync was attempted." }

    # server_agent.py is outside the repository and must be separately installed.
    Remote "cp -p $(Q $RemoteAgent) $(Q $remoteBackup) && sha256sum $(Q $remoteBackup)" | Out-Null
    $agentBackupSha = (Remote "sha256sum $(Q $remoteBackup)").Split()[0].ToLowerInvariant()
    $originalAgentSha = (Remote "sha256sum $(Q $RemoteAgent)").Split()[0].ToLowerInvariant()
    if ($agentBackupSha -ne $originalAgentSha -or $agentBackupSha.Length -ne 64) { throw "Remote server_agent.py backup verification failed." }
    $agentBackupReady = $true
    $remoteTemp = "$($RemoteAgent).new.$Stamp"
    Check "scp" @("-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",$CandidateServer,($Server+":"+ $remoteTemp))
    $localAgentSha = (Get-FileHash $CandidateServer -Algorithm SHA256).Hash.ToLowerInvariant()
    $remoteAgentSha = (Remote "sha256sum $(Q $remoteTemp)").Split()[0].ToLowerInvariant()
    if ($localAgentSha -ne $remoteAgentSha) { throw "server_agent.py SHA-256 mismatch after SCP." }
    $agentChanged = $true
    Remote "chmod 700 $(Q $remoteTemp) && mv -f $(Q $remoteTemp) $(Q $RemoteAgent) && echo INSTALL_OK" | Out-Null

    # Offline source synchronization: bundle -> SCP -> validated server fetch/reset; never git pull.
    $bundleTemp = "$($Bundle).new"
    if (Test-Path $bundleTemp) { Remove-Item -Force $bundleTemp }
    Check "git" @("-C",$Repo,"bundle","create",$bundleTemp,("refs/heads/"+$Branch))
    if (Test-Path $Bundle) { Copy-Item -Force $Bundle "$($Bundle).$Stamp.bak" }
    Move-Item -Force $bundleTemp $Bundle
    Check "scp" @("-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",$Bundle,($Server+":"+ $RemoteBundle))
    $localBundleSha = (Get-FileHash $Bundle -Algorithm SHA256).Hash.ToLowerInvariant()
    $remoteBundleSha = (Remote "sha256sum $(Q $RemoteBundle)").Split()[0].ToLowerInvariant()
    if ($localBundleSha -ne $remoteBundleSha) { throw "Git bundle SHA-256 mismatch after SCP." }
    $repoChanged = $true
    $synced = RemoteAgent "sync_code" @{bundle_path=$RemoteBundle;branch=("refs/heads/"+$Branch);commit=$commit}
    if (-not $synced.ok -or $synced.head -ne $commit) { throw "Remote bundle sync failed or HEAD mismatch." }

    # Task is already stopped. Switch only the command target; keep task settings unchanged.
    [IO.File]::WriteAllText($RunCmd,$newTxt,[Text.UTF8Encoding]::new($false))
    $cmdChanged = $true
    Check "schtasks.exe" @("/run","/tn",$TaskName)
    $startWait = (Get-Date).AddSeconds(20)
    do {
        Start-Sleep -Milliseconds 500
        $task = Get-ScheduledTask -TaskName $TaskName
    } while ([string]$task.State -ne "Running" -and (Get-Date) -lt $startWait)
    if ([string]$task.State -ne "Running") { throw "Task did not return to Running after deployment." }
    $taskStopped = $false

    $post = RemoteAgent "health" @{}
    if (-not $post.ok -or $post.git -ne $commit) { throw "Post-deployment remote health/HEAD mismatch." }

    # No-training end-to-end smoke: runner --help must persist its real exit_code=0.
    $title = "[BRAIN-BRIDGE] deploy smoke $Stamp"
    $body = @"
<!-- BRAIN-BRIDGE-TASK -->
{
  "version": 1,
  "task": "submit",
  "script": "runners/run_t05_autoresearch.py",
  "args": ["--help"],
  "python": "$RemotePython",
  "env": {},
  "timeout_seconds": 120
}
"@
    $url = (& $Gh issue create --repo HUX3273/glial-bicyc --title $title --body $body 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $url -notmatch "/issues/(\d+)$") { throw "Cannot create smoke issue: $url" }
    $number = $Matches[1]; $passed = $false
    for ($i=0; $i -lt 36; $i++) {
        Start-Sleep -Seconds 5
        $comments = & $Gh issue view $number --repo HUX3273/glial-bicyc --json comments --jq ".comments[].body" 2>$null
        if ($LASTEXITCODE -eq 0) {
            $all = $comments -join [Environment]::NewLine
            if ($all -match '"status":\s*"completed"' -and $all -match '"exit_code":\s*0') { $passed = $true; break }
            if ($all -match '"status":\s*"(failed|timeout|supervisor_lost)"') { throw "Smoke job failed; inspect issue #$number." }
        }
    }
    if (-not $passed) { throw "No-training smoke did not prove exit_code=0 within 180 seconds (issue #$number)." }

    Write-Host "DEPLOYMENT VERIFIED: $commit"
    Write-Host "Remote HEAD: $($post.git)"
    Write-Host "Smoke issue: $url"
    Write-Host "Backups: $cmdBackup ; $remoteBackup"
}
catch {
    Write-Error $_
    if ($cmdChanged) {
        try {
            $currentTask = Get-ScheduledTask -TaskName $TaskName
            if ([string]$currentTask.State -eq "Running") {
                Check "schtasks.exe" @("/end","/tn",$TaskName)
                $taskStopped = $true
                Start-Sleep -Seconds 2
            }
        } catch { Write-Warning "Could not stop the v2 host agent before rollback: $_" }
    }
    if ($repoChanged -and $oldHead) { try { Remote "git -C $(Q $RemoteRepo) reset --hard $oldHead" | Out-Null } catch { Write-Warning "Remote HEAD rollback failed: $_" } }
    if ($agentBackupReady) {
        try {
            $restored = Remote "cp -p $(Q $remoteBackup) $(Q $RemoteAgent) && sha256sum $(Q $RemoteAgent)"
            $restoredSha = $restored.Split()[0].ToLowerInvariant()
            if ($restoredSha -ne $agentBackupSha) { throw "restored server_agent.py SHA-256 mismatch: $restoredSha" }
            Write-Warning "Remote server_agent.py restored and SHA-256 verified: $restoredSha"
        } catch {
            Write-Error "CRITICAL: remote server_agent.py rollback failed: $_"
            throw
        }
    }
    if ($cmdChanged -and (Test-Path $cmdBackup)) { try { Copy-Item -Force $cmdBackup $RunCmd } catch { Write-Warning "Host command rollback failed: $_" } }
    throw
}
finally {
    if ($taskStopped) { try { schtasks.exe /run /tn $TaskName | Out-Null } catch { Write-Warning "Could not restart $TaskName in the interactive login session." } }
}
