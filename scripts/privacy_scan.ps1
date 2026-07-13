[CmdletBinding()]
param(
    [string]$RepoRoot = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = "Stop"
$root = [System.IO.Path]::GetFullPath($RepoRoot)
$separator = [char]92
$privateRoots = @(
    ("C:" + $separator + "Users" + $separator + "Damon"),
    ("D:" + $separator + "ai" + $separator + [string]([char]0x77E5) + [char]0x8BC6 + [char]0x5E93),
    ("F:" + $separator)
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
$privateArtifactExtensions = @(".srt", ".vtt", ".ass", ".ssa", ".png", ".jpg", ".jpeg", ".webp")

$insideGit = $false
try {
    $insideGit = ((& git -C $root rev-parse --is-inside-work-tree 2>$null) -eq "true")
}
catch {
    $insideGit = $false
}

if ($insideGit) {
    $relativeFiles = @(& git -C $root ls-files)
}
else {
    $relativeFiles = @(
        Get-ChildItem -LiteralPath $root -Recurse -File |
            Where-Object { $_.FullName -notmatch "[\\/]\.git([\\/]|$)" } |
            ForEach-Object { [System.IO.Path]::GetRelativePath($root, $_.FullName) }
    )
}

$violations = [System.Collections.Generic.List[string]]::new()
foreach ($relativeFile in $relativeFiles) {
    if ([string]::IsNullOrWhiteSpace($relativeFile)) { continue }
    $fullPath = Join-Path $root $relativeFile
    if (-not (Test-Path -LiteralPath $fullPath -PathType Leaf)) { continue }

    $fileName = [System.IO.Path]::GetFileName($relativeFile)
    $extension = [System.IO.Path]::GetExtension($relativeFile).ToLowerInvariant()
    if ($fileName -ieq "profile.json") {
        $violations.Add("${relativeFile}: real profile file is not public-safe")
    }
    if ($privateArtifactExtensions -contains $extension) {
        $violations.Add("${relativeFile}: private subtitle or screenshot artifact is not public-safe")
    }

    try {
        $lines = [System.IO.File]::ReadAllLines($fullPath, [System.Text.UTF8Encoding]::new($false))
    }
    catch {
        continue
    }
    for ($index = 0; $index -lt $lines.Count; $index++) {
        $line = $lines[$index]
        foreach ($privateRoot in $privateRoots) {
            if ($line.IndexOf($privateRoot, [System.StringComparison]::OrdinalIgnoreCase) -ge 0) {
                $violations.Add("${relativeFile}:$($index + 1): private absolute path")
            }
        }
        if ($line -match $secretPattern) {
            $violations.Add("${relativeFile}:$($index + 1): possible credential assignment")
        }
    }
}

if ($violations.Count -gt 0) {
    $violations | Sort-Object -Unique | ForEach-Object { Write-Output $_ }
    Write-Error "Privacy scan failed with $($violations.Count) finding(s)."
    exit 1
}

Write-Output "Privacy scan passed for $($relativeFiles.Count) file(s)."
exit 0
