[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$RepoRoot,
    [Parameter(Mandatory = $true)][string]$InstallRoot,
    [Parameter(Mandatory = $true)][string]$ProfilePath,
    [Parameter(Mandatory = $true)][string]$TempRoot,
    [Parameter(Mandatory = $true)][string]$Ffmpeg,
    [Parameter(Mandatory = $true)][string]$Ffprobe,
    [Parameter(Mandatory = $true)][string]$AsrPython,
    [Parameter(Mandatory = $true)][string]$CudaRuntime,
    [string]$Model = "large-v3",
    [Parameter(Mandatory = $true)][string]$CommonBrainRoot,
    [Parameter(Mandatory = $true)][string]$AssetWriter,
    [Parameter(Mandatory = $true)][string]$CommonBrainValidator,
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$source = [System.IO.Path]::GetFullPath((Join-Path $RepoRoot "skill\shehunshu"))
$target = [System.IO.Path]::GetFullPath($InstallRoot)
$targetParent = Split-Path -Parent $target
$profileTarget = [System.IO.Path]::GetFullPath($ProfilePath)
$profileParent = Split-Path -Parent $profileTarget
$pathComparison = [System.StringComparison]::OrdinalIgnoreCase
$directorySeparators = @([System.IO.Path]::DirectorySeparatorChar, [System.IO.Path]::AltDirectorySeparatorChar)
$normalizedTarget = $target.TrimEnd($directorySeparators)
$targetPrefix = $normalizedTarget + [System.IO.Path]::DirectorySeparatorChar
$profileFileName = [System.IO.Path]::GetFileName($profileTarget)
$reservedTransactionPrefixes = @(
    ".shehunshu.staging.", ".shehunshu.rollback.", "shehunshu.backup.",
    ".profile.staging.", ".profile.rollback."
)

$profileOverlapsInstall = $profileTarget.Equals($normalizedTarget, $pathComparison) -or $profileTarget.StartsWith($targetPrefix, $pathComparison)
$profileUsesReservedPath = $false
foreach ($reservedTransactionPrefix in $reservedTransactionPrefixes) {
    if ($profileFileName.StartsWith($reservedTransactionPrefix, $pathComparison)) {
        $profileUsesReservedPath = $true
        break
    }
}
if ($profileOverlapsInstall -or $profileUsesReservedPath) {
    Write-Error "ProfilePath overlaps the skill destination or a reserved transaction path."
    exit 1
}

if (-not (Test-Path -LiteralPath $source -PathType Container)) {
    Write-Error "Skill source not found."
    exit 1
}

if ((Test-Path -LiteralPath $target) -and -not $Force) {
    Write-Error "Install target already exists. Use -Force to replace it."
    exit 1
}

[System.IO.Directory]::CreateDirectory($targetParent) | Out-Null
[System.IO.Directory]::CreateDirectory($profileParent) | Out-Null
$staging = Join-Path $targetParent (".shehunshu.staging." + [Guid]::NewGuid().ToString("N"))
$profileStaging = Join-Path $profileParent (".profile.staging." + [Guid]::NewGuid().ToString("N") + ".json")
$skillRollback = Join-Path $targetParent (".shehunshu.rollback." + [Guid]::NewGuid().ToString("N"))
$profileRollback = Join-Path $profileParent (".profile.rollback." + [Guid]::NewGuid().ToString("N") + ".json")
$backup = $null
$oldSkillMoved = $false
$newSkillCommitted = $false
$newProfileCommitted = $false
$backupCreated = $false
$transactionSucceeded = $false

try {
    Copy-Item -LiteralPath $source -Destination $staging -Recurse

    $profile = [ordered]@{
        temp_root = $TempRoot
        ffmpeg = $Ffmpeg
        ffprobe = $Ffprobe
        asr_python = $AsrPython
        cuda_runtime = $CudaRuntime
        model = $Model
        compute_type_gpu = "int8_float16"
        compute_type_cpu = "int8"
        codex_skills_root = $targetParent
        common_brain_root = $CommonBrainRoot
        asset_writer = $AssetWriter
        common_brain_validator = $CommonBrainValidator
    }
    $json = $profile | ConvertTo-Json -Depth 4
    [System.IO.File]::WriteAllText($profileStaging, $json + [Environment]::NewLine, [System.Text.UTF8Encoding]::new($false))

    if (-not (Test-Path -LiteralPath (Join-Path $staging "SKILL.md") -PathType Leaf)) {
        throw "Staged skill is missing SKILL.md."
    }
    $stagedProfile = Get-Content -LiteralPath $profileStaging -Raw -Encoding UTF8 | ConvertFrom-Json
    $requiredProfileKeys = @(
        "temp_root", "ffmpeg", "ffprobe", "asr_python", "cuda_runtime", "model",
        "compute_type_gpu", "compute_type_cpu", "codex_skills_root",
        "common_brain_root", "asset_writer", "common_brain_validator"
    )
    foreach ($requiredProfileKey in $requiredProfileKeys) {
        if ($null -eq $stagedProfile.PSObject.Properties[$requiredProfileKey]) {
            throw "Staged profile is missing a required field."
        }
    }

    if (Test-Path -LiteralPath $target) {
        Move-Item -LiteralPath $target -Destination $skillRollback
        $oldSkillMoved = $true
    }
    Move-Item -LiteralPath $staging -Destination $target
    $newSkillCommitted = $true

    if (Test-Path -LiteralPath $profileTarget -PathType Leaf) {
        [System.IO.File]::Replace($profileStaging, $profileTarget, $profileRollback)
        $newProfileCommitted = $true
    }
    elseif (Test-Path -LiteralPath $profileTarget) {
        throw "Profile target exists but is not a file."
    }
    else {
        [System.IO.File]::Move($profileStaging, $profileTarget)
        $newProfileCommitted = $true
    }

    if ($oldSkillMoved) {
        $backup = Join-Path $targetParent ("shehunshu.backup." + (Get-Date -Format "yyyyMMddHHmmssfff") + "." + [Guid]::NewGuid().ToString("N"))
        Move-Item -LiteralPath $skillRollback -Destination $backup
        $oldSkillMoved = $false
        $backupCreated = $true
    }
    if (Test-Path -LiteralPath $profileRollback -PathType Leaf) {
        Remove-Item -LiteralPath $profileRollback -Force
    }
    $transactionSucceeded = $true
    Write-Output "Installed shehunshu skill and local profile."
}
catch {
    $installError = $_
    $rollbackErrors = [System.Collections.Generic.List[string]]::new()

    if ($newProfileCommitted) {
        try {
            if (Test-Path -LiteralPath $profileTarget) {
                Remove-Item -LiteralPath $profileTarget -Force
            }
            if (Test-Path -LiteralPath $profileRollback -PathType Leaf) {
                Move-Item -LiteralPath $profileRollback -Destination $profileTarget
            }
        }
        catch {
            $rollbackErrors.Add("profile rollback failed: $($_.Exception.Message)")
        }
    }

    if ($newSkillCommitted) {
        try {
            if (Test-Path -LiteralPath $target) {
                Remove-Item -LiteralPath $target -Recurse -Force
            }
            if ($backupCreated -and $backup -and (Test-Path -LiteralPath $backup)) {
                Move-Item -LiteralPath $backup -Destination $target
                $backupCreated = $false
            }
            elseif ($oldSkillMoved -and (Test-Path -LiteralPath $skillRollback)) {
                Move-Item -LiteralPath $skillRollback -Destination $target
                $oldSkillMoved = $false
            }
        }
        catch {
            $rollbackErrors.Add("skill rollback failed: $($_.Exception.Message)")
        }
    }

    Write-Error $installError
    if ($rollbackErrors.Count -gt 0) {
        $rollbackErrors | ForEach-Object { Write-Error $_ }
    }
    exit 1
}
finally {
    if (Test-Path -LiteralPath $staging) {
        Remove-Item -LiteralPath $staging -Recurse -Force
    }
    if (Test-Path -LiteralPath $profileStaging) {
        Remove-Item -LiteralPath $profileStaging -Force
    }
    if ($transactionSucceeded) {
        if (Test-Path -LiteralPath $skillRollback) {
            Remove-Item -LiteralPath $skillRollback -Recurse -Force
        }
        if (Test-Path -LiteralPath $profileRollback) {
            Remove-Item -LiteralPath $profileRollback -Force
        }
    }
}
