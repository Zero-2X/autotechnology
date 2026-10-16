param([int]$WebPort = 8766, [int]$ApiPort = 8000)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$console = Join-Path $root 'apps\web-console'
$webBuild = Join-Path $root '.local\web-console-dist'
# Browser workers inherit a project-local temporary directory. This avoids
# depending on the system drive for Chromium profiles and upload staging.
$workflowTemp = Join-Path $root '.local\tmp'
New-Item -ItemType Directory -Path $workflowTemp -Force | Out-Null
$env:TEMP = $workflowTemp
$env:TMP = $workflowTemp
if (-not $env:FFMPEG_EXECUTABLE) {
    $workflowFfmpeg = Get-ChildItem (Join-Path $root '.local\tool-dependencies\imageio_ffmpeg\binaries') -Filter 'ffmpeg*.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($workflowFfmpeg) { $env:FFMPEG_EXECUTABLE = $workflowFfmpeg.FullName }
}
# Model access is optional.  When a key is present, select the documented
# OpenAI-compatible proxy without ever writing the key to disk or displaying it.
if ($env:OPENAI_API_KEY) {
    if (-not $env:MODEL_PROVIDER) { $env:MODEL_PROVIDER = 'zpproxy' }
    if (-not $env:MODEL_BASE_URL) {
        $env:MODEL_BASE_URL = if ($env:MODEL_PROVIDER -eq 'openai') { 'https://api.openai.com/v1' } else { 'https://webaiproxy.top/v1' }
    }
    if (-not $env:MODEL_ID) { $env:MODEL_ID = 'gpt-5.6-sol' }
    # Structured multi-platform generation can take a few minutes through the
    # configured proxy; keep the timeout server-side so the browser never sees
    # tokens and a six-platform request does not fail while the model is still
    # producing the independent variants.
    if (-not $env:MODEL_TIMEOUT_SECONDS) { $env:MODEL_TIMEOUT_SECONDS = '240' }
}
$env:PUBLISH_RECONCILIATION_ENABLED = '1'
$env:COMMENT_AUTOMATION_ENABLED = '1'
$env:WORKFLOW_API_BASE = "http://127.0.0.1:$ApiPort"
# Development-only direct publishing: the local test operator explicitly
# opted out of the review gate while validating browser delivery. Keep this
# opt-in scoped to the local launcher; production deployments must unset it.
if (-not $env:WORKFLOW_DEV_DIRECT_PUBLISH) { $env:WORKFLOW_DEV_DIRECT_PUBLISH = '1' }
node (Join-Path $console 'scripts\build.mjs') --out-dir $webBuild
function Test-LocalEndpoint([string]$Url) {
    try { Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 1 | Out-Null; return $true } catch { return $false }
}

function Test-ModelConfigured([int]$Port) {
    try {
        $status = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/internal/model/status" -TimeoutSec 2
        return [bool]($status.data.configured)
    } catch {
        return $false
    }
}

$apiRunning = Test-LocalEndpoint "http://127.0.0.1:$ApiPort/health/live"
$apiNeedsStart = -not $apiRunning
if ($apiRunning -and $env:OPENAI_API_KEY -and -not (Test-ModelConfigured $ApiPort)) {
    # A long-lived API process may have been started before the model env was
    # connected.  Restart only this local listener so the current launcher
    # settings take effect; no credentials are read or written here.
    $listener = Get-NetTCPConnection -LocalPort $ApiPort -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($listener) { Stop-Process -Id $listener.OwningProcess -Force }
    Start-Sleep -Milliseconds 500
    $apiNeedsStart = $true
}
if ($apiNeedsStart) {
    Start-Process -WindowStyle Hidden -FilePath python -ArgumentList @('-m','uvicorn','apps.api.main:create_app','--factory','--host','127.0.0.1','--port',"$ApiPort") -WorkingDirectory $root -RedirectStandardOutput (Join-Path $root '.local\api-server.log') -RedirectStandardError (Join-Path $root '.local\api-server-error.log')
}
$ready = $false
for ($i = 0; $i -lt 20; $i++) {
    if (Test-LocalEndpoint "http://127.0.0.1:$ApiPort/health/live") { $ready = $true; break }
    Start-Sleep -Milliseconds 500
}
if (-not $ready) { throw "API failed to start; check whether port $ApiPort is already in use." }
if (-not (Test-LocalEndpoint "http://127.0.0.1:$WebPort/")) {
    Start-Process -WindowStyle Hidden -FilePath python -ArgumentList @('-m','http.server',"$WebPort",'--bind','127.0.0.1','--directory',$webBuild) -WorkingDirectory $root -RedirectStandardOutput (Join-Path $root '.local\web-server.log') -RedirectStandardError (Join-Path $root '.local\web-server-error.log')
}
$webReady = $false
for ($i = 0; $i -lt 20; $i++) {
    if (Test-LocalEndpoint "http://127.0.0.1:$WebPort/") { $webReady = $true; break }
    Start-Sleep -Milliseconds 250
}
if (-not $webReady) { throw "Web console failed to start; check whether port $WebPort is already in use." }
Write-Host "Web: http://127.0.0.1:$WebPort/"
Write-Host "API:  http://127.0.0.1:$ApiPort/health/live"
