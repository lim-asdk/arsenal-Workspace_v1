param(
    [string]$PythonExe = ""
)

$repoRoot = Split-Path -Parent $PSScriptRoot
$candidates = @()

function Resolve-CommandPath {
    param([string]$CommandName)

    $command = Get-Command $CommandName -ErrorAction SilentlyContinue
    if ($command -and $command.Source) {
        return $command.Source
    }

    return $null
}

if ($PythonExe) {
    $candidates += $PythonExe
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

$selected = $null
foreach ($candidate in $candidates) {
    if ($candidate -eq "python") {
        $resolved = Resolve-CommandPath -CommandName $candidate
        if ($resolved) {
            $selected = $resolved
            break
        }
        continue
    }
    if (Test-Path $candidate) {
        $selected = $candidate
        break
    }
}

if (-not $selected) {
    throw "No Python interpreter was found."
}

Push-Location $repoRoot
try {
    & $selected (Join-Path $repoRoot "apps\\desktop\\main.py")
} finally {
    Pop-Location
}
