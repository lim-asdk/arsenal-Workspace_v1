param(
    [string]$PythonExe = ""
)

$repoRoot = Split-Path -Parent $PSScriptRoot
$candidates = @()

if ($PythonExe) {
    $candidates += $PythonExe
}

$candidates += @(
    (Join-Path $repoRoot ".venv\\Scripts\\python.exe"),
    "python"
)

$selected = $null
foreach ($candidate in $candidates) {
    if ($candidate -eq "python") {
        $selected = $candidate
        break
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
    & $selected (Join-Path $repoRoot "tests\\smoke_workspace.py")
} finally {
    Pop-Location
}
