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
$quoteCharacters = [string][char]34 + [string][char]39
$unixHomePatterns = @(
    $unixHomePrefixes | ForEach-Object {
        "(?i)(?:^|\s|[" + [regex]::Escape($quoteCharacters) + "])" + [regex]::Escape($_) + "[^/\s]+"
    }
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
$secretPattern = "(?i)(?:^|\s|[" + [regex]::Escape($quoteCharacters) + "])(?:" + $secretWords + ")\s*[:=]\s*\S.*$"
$privateArtifactExtensions = @(
    ".srt", ".vtt", ".ass", ".ssa",
    ".png", ".jpg", ".jpeg", ".webp",
    ".mp4", ".mov", ".mkv", ".avi", ".webm",
    ".mp3", ".wav", ".m4a", ".flac"
)
$publicDocumentationImageExtensions = @(".png", ".jpg", ".jpeg", ".webp")

$insideGit = $false
try {
    $insideGit = ((& git -C $root rev-parse --is-inside-work-tree 2>$null) -eq "true")
}
catch {
    $insideGit = $false
}

if ($insideGit) {
    $previousOutputEncoding = $OutputEncoding
    $previousConsoleOutputEncoding = [Console]::OutputEncoding
    try {
        $utf8NoBom = [System.Text.UTF8Encoding]::new($false)
        $OutputEncoding = $utf8NoBom
        [Console]::OutputEncoding = $utf8NoBom
        $trackedFiles = @(& git -c core.quotepath=false -C $root ls-files)
    }
    finally {
        $OutputEncoding = $previousOutputEncoding
        [Console]::OutputEncoding = $previousConsoleOutputEncoding
    }
    $files = @(
        $trackedFiles | ForEach-Object {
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

function Read-PublicScanText {
    param([string]$Path)

    $bytes = [System.IO.File]::ReadAllBytes($Path)
    if ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF) {
        return [System.Text.Encoding]::UTF8.GetString($bytes, 3, $bytes.Length - 3)
    }
    if ($bytes.Length -ge 2 -and $bytes[0] -eq 0xFF -and $bytes[1] -eq 0xFE) {
        return [System.Text.Encoding]::Unicode.GetString($bytes, 2, $bytes.Length - 2)
    }
    if ($bytes.Length -ge 2 -and $bytes[0] -eq 0xFE -and $bytes[1] -eq 0xFF) {
        return [System.Text.Encoding]::BigEndianUnicode.GetString($bytes, 2, $bytes.Length - 2)
    }

    $sampleLength = [Math]::Min($bytes.Length, 1024)
    $evenNulls = 0
    $oddNulls = 0
    for ($index = 0; $index -lt $sampleLength; $index++) {
        if ($bytes[$index] -eq 0) {
            if (($index % 2) -eq 0) { $evenNulls++ } else { $oddNulls++ }
        }
    }
    $minimumNulls = [Math]::Max(2, [Math]::Floor($sampleLength / 8))
    if ($oddNulls -ge $minimumNulls -and $oddNulls -gt ($evenNulls * 2)) {
        return [System.Text.Encoding]::Unicode.GetString($bytes)
    }
    if ($evenNulls -ge $minimumNulls -and $evenNulls -gt ($oddNulls * 2)) {
        return [System.Text.Encoding]::BigEndianUnicode.GetString($bytes)
    }
    return [System.Text.UTF8Encoding]::new($false, $true).GetString($bytes)
}

$publicReadmeText = @()
if ($insideGit) {
    foreach ($readmeName in @("README.md", "README.en.md")) {
        $readmePath = Join-Path $root $readmeName
        if (Test-Path -LiteralPath $readmePath -PathType Leaf) {
            $publicReadmeText += Read-PublicScanText -Path $readmePath
        }
    }
}

function Test-PublicDocumentationImage {
    param(
        [string]$DisplayName,
        [string]$Extension
    )

    if (-not ($publicDocumentationImageExtensions -contains $Extension)) {
        return $false
    }
    $normalizedName = $DisplayName.Replace($backslash, $slash)
    if (-not $normalizedName.StartsWith("docs/assets/", [System.StringComparison]::OrdinalIgnoreCase)) {
        return $false
    }
    $markdownReferencePattern = "\(" + [regex]::Escape($normalizedName) + "\)"
    foreach ($readmeText in $publicReadmeText) {
        if ([regex]::IsMatch($readmeText, $markdownReferencePattern, [System.Text.RegularExpressions.RegexOptions]::IgnoreCase)) {
            return $true
        }
    }
    return $false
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
    $isPublicDocumentationImage = Test-PublicDocumentationImage -DisplayName $displayName -Extension $extension
    if (($privateArtifactExtensions -contains $extension) -and -not $isPublicDocumentationImage) {
        $violations.Add("${displayName}: private media artifact is not public-safe")
    }

    try {
        $text = Read-PublicScanText -Path $fullPath
        $lines = @($text -split "`r`n|`n|`r")
    }
    catch {
        continue
    }
    for ($index = 0; $index -lt $lines.Count; $index++) {
        $line = $lines[$index]
        if ($line -match $windowsAbsolutePattern -or $line -match $uncAbsolutePattern) {
            $violations.Add("${displayName}:$($index + 1): private absolute path")
        }
        foreach ($unixHomePattern in $unixHomePatterns) {
            if ($line -match $unixHomePattern) {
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
