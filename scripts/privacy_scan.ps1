[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = "Stop"
$root = [System.IO.Path]::GetFullPath($RepoRoot)
$backslash = [string][char]92
$slashClass = "[" + [regex]::Escape($backslash) + "/]"
$windowsAbsolutePattern = "(?i)(?<![A-Za-z0-9_])[A-Za-z]:" + $slashClass + "[^\s`"'<>|]+"
$uncAbsolutePattern = "(?i)" + [regex]::Escape($backslash + $backslash) + "[^\s`"'<>|]+" + $slashClass + "[^\s`"'<>|]+"
$slash = [string][char]47
$unixHomePrefixes = @(
    ($slash + "home" + $slash),
    ($slash + "Users" + $slash)
)
$secretWords = @(
    ("api" + "[_-]?" + "key"),
    ("access" + "[_-]?" + "token"),
    ("auth" + "[_-]?" + "token"),
    ("cook" + "ie"),
    ("creden" + "tial"),
    ("pass" + "word"),
    ("sec" + "ret")
) -join "|"
$secretPattern = "(?i)(" + $secretWords + ")\s*[:=]\s*[`"']?[A-Za-z0-9_./+\-=]{8,}"
$privateArtifactExtensions = @(
    ".srt", ".vtt", ".ass", ".ssa",
    ".png", ".jpg", ".jpeg", ".webp",
    ".mp4", ".mov", ".mkv", ".avi", ".webm",
    ".mp3", ".wav", ".m4a", ".flac"
)

$insideGit = $false
try {
    $insideGit = ((& git -C $root rev-parse --is-inside-work-tree 2>$null) -eq "true")
}
catch {
    $insideGit = $false
}

if ($insideGit) {
    $files = @(
        & git -C $root ls-files | ForEach-Object {
            [PSCustomObject]@{
                FullName = Join-Path $root $_
                DisplayName = $_
            }
        }
    )
}
else {
    $gitMarkers = @(
        ($backslash + ".git" + $backslash),
        ($slash + ".git" + $slash)
    )
    $files = @(
        Get-ChildItem -LiteralPath $root -Recurse -File |
            Where-Object {
                $_.FullName.IndexOf($gitMarkers[0], [System.StringComparison]::OrdinalIgnoreCase) -lt 0 -and
                $_.FullName.IndexOf($gitMarkers[1], [System.StringComparison]::OrdinalIgnoreCase) -lt 0
            } |
            ForEach-Object {
                [PSCustomObject]@{
                    FullName = $_.FullName
                    DisplayName = $_.FullName
                }
            }
    )
}

$violations = [System.Collections.Generic.List[string]]::new()
foreach ($file in $files) {
    $fullPath = $file.FullName
    $displayName = $file.DisplayName
    if (-not (Test-Path -LiteralPath $fullPath -PathType Leaf)) { continue }

    $fileName = [System.IO.Path]::GetFileName($fullPath)
    $extension = [System.IO.Path]::GetExtension($fullPath).ToLowerInvariant()
    if ($fileName -ieq "profile.json") {
        $violations.Add("${displayName}: real profile file is not public-safe")
    }
    if ($privateArtifactExtensions -contains $extension) {
        $violations.Add("${displayName}: private media artifact is not public-safe")
    }

    try {
        $lines = [System.IO.File]::ReadAllLines($fullPath, [System.Text.UTF8Encoding]::new($false))
    }
    catch {
        continue
    }
    for ($index = 0; $index -lt $lines.Count; $index++) {
        $line = $lines[$index]
        if ($line -match $windowsAbsolutePattern -or $line -match $uncAbsolutePattern) {
            $violations.Add("${displayName}:$($index + 1): private absolute path")
        }
        foreach ($unixHomePrefix in $unixHomePrefixes) {
            if ($line.IndexOf($unixHomePrefix, [System.StringComparison]::OrdinalIgnoreCase) -ge 0) {
                $violations.Add("${displayName}:$($index + 1): private user home path")
            }
        }
        if ($line -match $secretPattern) {
            $violations.Add("${displayName}:$($index + 1): possible credential assignment")
        }
    }
}

if ($violations.Count -gt 0) {
    $violations | Sort-Object -Unique | ForEach-Object { Write-Output $_ }
    Write-Error "Privacy scan failed with $($violations.Count) finding(s)."
    exit 1
}

Write-Output "Privacy scan passed for $($files.Count) file(s)."
exit 0
