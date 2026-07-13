[CmdletBinding()]
param(
    [string]$RepoRoot,
    [switch]$SkipUnitTests
)

$ErrorActionPreference = "Stop"
if ([string]::IsNullOrWhiteSpace($RepoRoot)) {
    $RepoRoot = Split-Path -Parent $PSScriptRoot
}
$root = [System.IO.Path]::GetFullPath($RepoRoot)
$portableValidator = Join-Path $root "scripts\validate_skill.py"
$privacyScan = Join-Path $root "scripts\privacy_scan.ps1"
$generatedValidator = Join-Path $root "skill\shehunshu\scripts\validate_generated_skills.ps1"
$rootSkill = Join-Path $root "skill\shehunshu"
$validFixture = Join-Path $root "tests\fixtures\generated-skills\valid-skill"
$invalidFixture = Join-Path $root "tests\fixtures\generated-skills\invalid-skill"

function Invoke-CheckedPython {
    param([string[]]$Arguments)
    & python -X utf8 @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Python command failed with exit code $LASTEXITCODE."
    }
}

Push-Location $root
try {
    if (-not $SkipUnitTests) {
        Invoke-CheckedPython -Arguments @("-m", "unittest", "discover", "-s", "tests", "-v")
    }

    Invoke-CheckedPython -Arguments @($portableValidator, $rootSkill)
    & powershell -NoProfile -ExecutionPolicy Bypass -File $generatedValidator -Root $validFixture -ValidatorPath $portableValidator
    if ($LASTEXITCODE -ne 0) {
        throw "Valid generated-skill fixture failed portable validation."
    }

    $previousErrorActionPreference = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $invalidOutput = & powershell -NoProfile -ExecutionPolicy Bypass -File $generatedValidator -Root $invalidFixture -ValidatorPath $portableValidator 2>&1
    $invalidExitCode = $LASTEXITCODE
    $ErrorActionPreference = $previousErrorActionPreference
    if ($invalidExitCode -ne 1 -or (($invalidOutput -join "`n") -notmatch "Unexpected key\(s\)")) {
        $invalidOutput | ForEach-Object { Write-Output $_ }
        throw "Invalid generated-skill fixture did not fail for Unexpected key(s)."
    }
    Write-Output "Invalid generated-skill fixture was rejected as expected."

    & powershell -NoProfile -ExecutionPolicy Bypass -File $privacyScan -RepoRoot $root
    if ($LASTEXITCODE -ne 0) {
        throw "Privacy scan failed with exit code $LASTEXITCODE."
    }
}
catch {
    Write-Error $_
    exit 1
}
finally {
    Pop-Location
}

Write-Output "Public repository validation passed."
exit 0
