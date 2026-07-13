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
$backup = $null
$targetMoved = $false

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

    if (Test-Path -LiteralPath $target) {
        $backup = Join-Path $targetParent ("shehunshu.backup." + (Get-Date -Format "yyyyMMddHHmmssfff") + "." + [Guid]::NewGuid().ToString("N"))
        Move-Item -LiteralPath $target -Destination $backup
        $targetMoved = $true
    }

    try {
        Move-Item -LiteralPath $staging -Destination $target
    }
    catch {
        if ($targetMoved -and $backup -and -not (Test-Path -LiteralPath $target)) {
            Move-Item -LiteralPath $backup -Destination $target
            $targetMoved = $false
        }
        throw
    }

    Move-Item -LiteralPath $profileStaging -Destination $profileTarget -Force
    Write-Output "Installed shehunshu skill and local profile."
}
catch {
    Write-Error $_
    exit 1
}
finally {
    if (Test-Path -LiteralPath $staging) {
        Remove-Item -LiteralPath $staging -Recurse -Force
    }
    if (Test-Path -LiteralPath $profileStaging) {
        Remove-Item -LiteralPath $profileStaging -Force
    }
}
