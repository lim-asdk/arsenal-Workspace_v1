param(
    [int]$Port = 38761,
    [string]$BindHost = "127.0.0.1",
    [string]$PythonExe = "",
    [string]$BrowserPath = "",
    [switch]$NoBrowser
)

$repoRoot = Split-Path -Parent $PSScriptRoot
$logsDir = Join-Path $repoRoot "logs"
$runtimeDir = Join-Path $repoRoot "tmp"
$pidFile = Join-Path $runtimeDir "browser_server.pid"
New-Item -ItemType Directory -Force -Path $logsDir | Out-Null
New-Item -ItemType Directory -Force -Path $runtimeDir | Out-Null

function Resolve-CommandPath {
    param([string]$CommandName)

    $command = Get-Command $CommandName -ErrorAction SilentlyContinue
    if ($command -and $command.Source) {
        return $command.Source
    }

    return $null
}

function Resolve-Python {
    param([string]$ExplicitPython)

    $candidates = @()
    if ($ExplicitPython) {
        $candidates += $ExplicitPython
    }

    $searchRoots = @($repoRoot)
    $cursor = $repoRoot
    for ($i = 0; $i -lt 4; $i++) {
        $parent = Split-Path -Parent $cursor
        if (-not $parent -or $parent -eq $cursor) {
            break
        }
        $searchRoots += $parent
        $cursor = $parent
    }

    foreach ($root in ($searchRoots | Select-Object -Unique)) {
        $candidates += (Join-Path $root ".venv\\Scripts\\python.exe")
    }

    $candidates += "python"

    foreach ($candidate in $candidates) {
        if ($candidate -eq "python") {
            $resolved = Resolve-CommandPath -CommandName $candidate
            if ($resolved) {
                return $resolved
            }
            continue
        }
        if (Test-Path $candidate) {
            return $candidate
        }
    }

    throw "No Python interpreter was found."
}

function Resolve-Browser {
    param([string]$ExplicitBrowser)

    $candidates = @()
    if ($ExplicitBrowser) {
        $candidates += $ExplicitBrowser
    }

    $candidates += @(
        "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
        "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
        "C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe",
        "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe"
    )

    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path $candidate)) {
            return $candidate
        }
    }

    return $null
}

function Get-PortOwningProcesses {
    param([int]$TargetPort)

    $processIds = @()

    try {
        $processIds += Get-NetTCPConnection -LocalPort $TargetPort -State Listen -ErrorAction Stop |
            Select-Object -ExpandProperty OwningProcess -Unique
    } catch {
        $netstatLines = netstat -ano -p tcp | Select-String ":$TargetPort\s+.*LISTENING\s+(\d+)$"
        foreach ($line in $netstatLines) {
            if ($line.Matches.Count -gt 0) {
                $processIds += [int]$line.Matches[0].Groups[1].Value
            }
        }
    }

    return $processIds | Where-Object { $_ -and $_ -ne $PID } | Select-Object -Unique
}

function Stop-PortProcesses {
    param([int]$TargetPort)

    $processIds = Get-PortOwningProcesses -TargetPort $TargetPort
    foreach ($processId in $processIds) {
        try {
            Stop-Process -Id $processId -Force -ErrorAction Stop
            Write-Host "Stopped previous process on port $TargetPort (PID $processId)."
        } catch {
            Write-Warning ("Failed to stop PID {0} on port {1}: {2}" -f $processId, $TargetPort, $_.Exception.Message)
        }
    }
}

function Stop-PidFileProcess {
    param([string]$PidFilePath)

    if (-not (Test-Path $PidFilePath)) {
        return
    }

    try {
        $savedPid = [int](Get-Content $PidFilePath -ErrorAction Stop | Select-Object -First 1)
        $process = Get-Process -Id $savedPid -ErrorAction SilentlyContinue
        if ($process) {
            Stop-Process -Id $savedPid -Force -ErrorAction Stop
            Write-Host "Stopped previous browser server from PID file (PID $savedPid)."
        }
    } catch {
        Write-Warning ("Failed to stop PID from file {0}: {1}" -f $PidFilePath, $_.Exception.Message)
    } finally {
        Remove-Item $PidFilePath -ErrorAction SilentlyContinue
    }
}

function Wait-ForServer {
    param(
        [string]$HealthUrl,
        [int]$TimeoutSeconds = 30
    )

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $response = Invoke-RestMethod -Uri $HealthUrl -Method Get -TimeoutSec 3
            if ($response.status -eq "ok") {
                return $true
            }
        } catch {
            Start-Sleep -Milliseconds 400
        }
    }

    throw "Server did not become ready at $HealthUrl"
}

$python = Resolve-Python -ExplicitPython $PythonExe
$browser = Resolve-Browser -ExplicitBrowser $BrowserPath
$url = "http://$BindHost`:$Port/"
$healthUrl = "http://$BindHost`:$Port/api/health"
$stdoutLog = Join-Path $logsDir "browser_server.stdout.log"
$stderrLog = Join-Path $logsDir "browser_server.stderr.log"
$serverScript = '"' + (Join-Path $repoRoot "apps\\server\\main.py") + '"'

Stop-PortProcesses -TargetPort $Port
Stop-PidFileProcess -PidFilePath $pidFile

$process = Start-Process `
    -FilePath $python `
    -ArgumentList @($serverScript, "--host", $BindHost, "--port", $Port) `
    -WorkingDirectory $repoRoot `
    -RedirectStandardOutput $stdoutLog `
    -RedirectStandardError $stderrLog `
    -PassThru

Set-Content -Path $pidFile -Value $process.Id -Encoding ascii

Wait-ForServer -HealthUrl $healthUrl | Out-Null

Write-Host "Browser server started at $url (PID $($process.Id))."
Write-Host "Stdout log: $stdoutLog"
Write-Host "Stderr log: $stderrLog"

if (-not $NoBrowser) {
    if ($browser) {
        Start-Process -FilePath $browser -ArgumentList @("--new-window", $url) | Out-Null
    } else {
        Start-Process $url | Out-Null
    }
}
