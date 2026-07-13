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

function Test-RecordedEvaluationItem {
    param(
        [object]$Item,
        [string]$GroupName,
        [string]$SkillDirectory,
        [switch]$RequireBoundary
    )
    $valid = $true
    if ($Item.prompt -isnot [string] -or [string]::IsNullOrWhiteSpace($Item.prompt)) {
        Write-Output "FAILED: $SkillDirectory test-prompts.json $GroupName item lacks prompt"
        $valid = $false
    }
    if ($Item.expected_behavior -isnot [string] -or [string]::IsNullOrWhiteSpace($Item.expected_behavior)) {
        Write-Output "FAILED: $SkillDirectory test-prompts.json $GroupName item lacks expected_behavior"
        $valid = $false
    }
    if ($Item.passed -isnot [bool]) {
        Write-Output "FAILED: $SkillDirectory test-prompts.json $GroupName item lacks recorded passed boolean"
        $valid = $false
    }
    if ($RequireBoundary -and ($Item.boundary_reason -isnot [string] -or [string]::IsNullOrWhiteSpace($Item.boundary_reason))) {
        Write-Output "FAILED: $SkillDirectory test-prompts.json edge_case item lacks boundary_reason"
        $valid = $false
    }
    return $valid
}

function Test-TriggerEvaluation {
    param([string]$SkillDirectory)

    $recordPath = Join-Path $SkillDirectory "test-prompts.json"
    if (-not (Test-Path -LiteralPath $recordPath -PathType Leaf)) {
        Write-Output "FAILED: $SkillDirectory is missing test-prompts.json"
        return $false
    }
    try {
        $record = Get-Content -LiteralPath $recordPath -Raw -Encoding UTF8 | ConvertFrom-Json
    }
    catch {
        Write-Output "FAILED: $recordPath is not valid JSON"
        return $false
    }

    $valid = $true
    if ($record.evaluator -isnot [string] -or [string]::IsNullOrWhiteSpace($record.evaluator)) {
        Write-Output "FAILED: $recordPath requires evaluator"
        $valid = $false
    }
    $evaluatedAt = [DateTimeOffset]::MinValue
    if ($record.evaluated_at -isnot [string] -or -not [DateTimeOffset]::TryParse($record.evaluated_at, [ref]$evaluatedAt)) {
        Write-Output "FAILED: $recordPath requires a valid evaluated_at timestamp"
        $valid = $false
    }

    $groups = @{
        should_trigger = @($record.should_trigger)
        should_not_trigger = @($record.should_not_trigger)
        edge_case = @($record.edge_case)
        sibling_confusion = @($record.sibling_confusion)
    }
    $minimums = @{ should_trigger = 3; should_not_trigger = 2; edge_case = 1; sibling_confusion = 1 }
    foreach ($groupName in $groups.Keys) {
        if ($groups[$groupName].Count -lt $minimums[$groupName]) {
            Write-Output "FAILED: $recordPath $groupName requires at least $($minimums[$groupName]) item(s)"
            $valid = $false
        }
        foreach ($item in $groups[$groupName]) {
            $itemResult = @(Test-RecordedEvaluationItem -Item $item -GroupName $groupName -SkillDirectory $SkillDirectory -RequireBoundary:($groupName -eq "edge_case"))
            if ($itemResult.Count -gt 1) {
                $itemResult[0..($itemResult.Count - 2)] | ForEach-Object { Write-Output $_ }
            }
            if ($itemResult.Count -eq 0 -or -not [bool]$itemResult[-1]) { $valid = $false }
        }
    }

    $thresholds = $record.thresholds
    $numericTypes = @([byte], [int16], [int32], [int64], [single], [double], [decimal])
    foreach ($thresholdName in @("positive_target", "positive_minimum", "negative_pass_rate", "sibling_pass_rate")) {
        $thresholdValue = $thresholds.$thresholdName
        $isNumeric = $false
        foreach ($numericType in $numericTypes) {
            if ($thresholdValue -is $numericType) { $isNumeric = $true; break }
        }
        if (-not $isNumeric) {
            Write-Output "FAILED: $recordPath threshold $thresholdName must be numeric"
            $valid = $false
        }
    }
    if ($valid -or $null -ne $thresholds) {
        $positiveTarget = [double]$thresholds.positive_target
        $positiveMinimum = [double]$thresholds.positive_minimum
        if ($positiveTarget -ne 1.0 -or $positiveMinimum -lt 0.8 -or $positiveMinimum -gt 1.0) {
            Write-Output "FAILED: $recordPath positive target must be 1.0 and minimum must be between 0.8 and 1.0"
            $valid = $false
        }
        if ([double]$thresholds.negative_pass_rate -ne 1.0 -or [double]$thresholds.sibling_pass_rate -ne 1.0) {
            Write-Output "FAILED: $recordPath negative and sibling thresholds must be 1.0"
            $valid = $false
        }
        if ($groups.should_trigger.Count -gt 0) {
            $positivePassed = @($groups.should_trigger | Where-Object { $_.passed -eq $true }).Count
            if (($positivePassed / $groups.should_trigger.Count) -lt $positiveMinimum) {
                Write-Output "FAILED: $recordPath should_trigger pass rate is below positive_minimum"
                $valid = $false
            }
        }
    }

    foreach ($requiredPassGroup in @("should_not_trigger", "sibling_confusion", "edge_case")) {
        if (@($groups[$requiredPassGroup] | Where-Object { $_.passed -ne $true }).Count -gt 0) {
            Write-Output "FAILED: $recordPath $requiredPassGroup requires every recorded evaluation to pass"
            $valid = $false
        }
    }
    return $valid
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
        continue
    }
    $evaluationResult = @(Test-TriggerEvaluation -SkillDirectory $skillDirectory)
    if ($evaluationResult.Count -gt 1) {
        $evaluationResult[0..($evaluationResult.Count - 2)] | ForEach-Object { Write-Output $_ }
    }
    if ($evaluationResult.Count -eq 0 -or -not [bool]$evaluationResult[-1]) { $failed = $true }
}

if ($failed) {
    exit 1
}

Write-Output "Validated $($skillFiles.Count) generated skill(s)."
exit 0
