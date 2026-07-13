[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Root,

    [string]$ValidatorPath = (Join-Path $HOME ".codex\skills\.system\skill-creator\scripts\quick_validate.py")
)

$ErrorActionPreference = "Stop"
$rootPath = [System.IO.Path]::GetFullPath($Root)

if (-not (Test-Path -LiteralPath $rootPath -PathType Container)) {
    Write-Error "Generated skill root does not exist: $rootPath"
    exit 1
}

if (-not (Test-Path -LiteralPath $ValidatorPath -PathType Leaf)) {
    Write-Error "Official quick_validate.py not found: $ValidatorPath"
    exit 1
}

$skillFiles = @(Get-ChildItem -LiteralPath $rootPath -Recurse -File -Filter "SKILL.md" | Sort-Object FullName)
if ($skillFiles.Count -eq 0) {
    Write-Error "No SKILL.md files found under: $rootPath"
    exit 1
}

$failed = $false
foreach ($skillFile in $skillFiles) {
    $skillDirectory = $skillFile.Directory.FullName
    Write-Output "Validating generated skill: $skillDirectory"
    $validationOutput = & python -X utf8 $ValidatorPath $skillDirectory 2>&1
    $validationExitCode = $LASTEXITCODE
    $validationOutput | ForEach-Object { Write-Output $_ }
    if ($validationExitCode -ne 0) {
        Write-Output "FAILED: $skillDirectory"
        $failed = $true
    }
}

if ($failed) {
    exit 1
}

Write-Output "Validated $($skillFiles.Count) generated skill(s)."
exit 0
