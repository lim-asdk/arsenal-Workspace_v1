param(
    [int]$Port = 38761,
    [string]$BindHost = "127.0.0.1",
    [string]$PythonExe = ""
)

$repoRoot = Split-Path -Parent $PSScriptRoot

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

$python = Resolve-Python -ExplicitPython $PythonExe
Stop-PortProcesses -TargetPort $Port

Push-Location $repoRoot
try {
    & $python (Join-Path $repoRoot "apps\\server\\main.py") --host $BindHost --port $Port
} finally {
    Pop-Location
}
