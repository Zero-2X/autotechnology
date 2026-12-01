param(
    [ValidateRange(1024, 65535)][int]$WebPort = 8766,
    [ValidateRange(1024, 65535)][int]$ApiPort = 8000,
    [switch]$EnableCommentAutomation,
    [switch]$EnablePublishReconciliation,
    [switch]$CheckOnly
)
$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'start-workflow.ps1') -Mode production @PSBoundParameters
