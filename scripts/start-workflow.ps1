param(
    [ValidateRange(1024, 65535)][int]$WebPort = 8766,
    [ValidateRange(1024, 65535)][int]$ApiPort = 8000,
    [ValidateSet('development', 'production')][string]$Mode = $(if ($env:WORKFLOW_MODE) { $env:WORKFLOW_MODE } else { 'development' }),
    [switch]$EnableCommentAutomation,
    [switch]$EnablePublishReconciliation,
    [switch]$CheckOnly
)
$ErrorActionPreference = 'Stop'
if ($WebPort -eq $ApiPort) { throw 'WebPort and ApiPort must differ.' }
$Mode = $Mode.ToLowerInvariant()
$root = Split-Path $PSScriptRoot -Parent
$webBuild = Join-Path $root $(if ($Mode -eq 'production') { '.local\web-console-production-dist' } else { '.local\web-console-dist' })
$direct = $Mode -eq 'development' -and (-not $env:WORKFLOW_DEV_DIRECT_PUBLISH -or $env:WORKFLOW_DEV_DIRECT_PUBLISH.Trim().ToLowerInvariant() -in @('1', 'true', 'yes'))
$comments = if ($PSBoundParameters.ContainsKey('EnableCommentAutomation')) { [bool]$EnableCommentAutomation } else { $Mode -eq 'development' -and (-not $env:COMMENT_AUTOMATION_ENABLED -or $env:COMMENT_AUTOMATION_ENABLED -eq '1') }
$reconciliation = if ($PSBoundParameters.ContainsKey('EnablePublishReconciliation')) { [bool]$EnablePublishReconciliation } else { $Mode -eq 'development' -and (-not $env:PUBLISH_RECONCILIATION_ENABLED -or $env:PUBLISH_RECONCILIATION_ENABLED -eq '1') }
$apiBase = "http://127.0.0.1:$ApiPort"
$webBase = "http://127.0.0.1:$WebPort"
$runtimeJson = & python (Join-Path $root 'modules\operations\runtime.py') --root $root --mode $Mode --direct ([int]$direct) --comments ([int]$comments) --reconciliation ([int]$reconciliation) --web-origin $webBase
if ($LASTEXITCODE -ne 0) { throw 'Could not validate workflow runtime configuration.' }
$runtime = $runtimeJson | ConvertFrom-Json
$plan = [ordered]@{ runtime = $runtime; api_base = $apiBase; web_base = $webBase }
if ($CheckOnly) { $plan | ConvertTo-Json -Depth 4; return }

function Test-LocalPort([int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try { return $client.ConnectAsync('127.0.0.1', $Port).Wait(300) -and $client.Connected }
    catch { return $false }
    finally { $client.Dispose() }
}
function Read-LocalJson([string]$Url) {
    try { return Invoke-RestMethod -Uri $Url -TimeoutSec 3 }
    catch { throw "Cannot verify service at $Url. Stop the intended old service before restarting; no process was stopped." }
}
function Assert-Runtime($Actual) {
    foreach ($property in $runtime.PSObject.Properties) {
        $actualProperty = if ($null -ne $Actual) { $Actual.PSObject.Properties[$property.Name] } else { $null }
        if ($null -eq $actualProperty -or $actualProperty.Value -cne $property.Value) {
            throw "Runtime mismatch ($($property.Name)). Stop the intended old workflow and its browser workers before changing modes; no process was stopped."
        }
    }
}
$apiRunning = Test-LocalPort $ApiPort
if ($apiRunning) {
    Assert-Runtime (Read-LocalJson "$apiBase/internal/operations/runtime").data
    if (-not $runtime.authentication_required -and $env:OPENAI_API_KEY -and -not (Read-LocalJson "$apiBase/internal/model/status").data.configured) {
        throw 'The existing API has no configured model. Restart that workflow explicitly to load model settings; no process was stopped.'
    }
}
$webRunning = Test-LocalPort $WebPort
if ($webRunning) {
    $existingWeb = Read-LocalJson "$webBase/runtime-config.json"
    Assert-Runtime $existingWeb.runtime
    if ($existingWeb.api_base -cne $apiBase -or $existingWeb.web_base -cne $webBase) { throw 'Web console runtime address mismatch; no process was stopped.' }
}

# Mutate child-process settings only after both occupied ports have been checked.
$env:WORKFLOW_MODE = $Mode
$env:WORKFLOW_DEV_DIRECT_PUBLISH = [string][int]$direct
$env:COMMENT_AUTOMATION_ENABLED = [string][int]$comments
$env:PUBLISH_RECONCILIATION_ENABLED = [string][int]$reconciliation
$env:WORKFLOW_API_BASE = $apiBase
$env:WORKFLOW_AUTH_REQUIRED = [string][int]$runtime.authentication_required
$env:WORKFLOW_WEB_ORIGIN = $webBase
$workflowTemp = Join-Path $root '.local\tmp'
New-Item -ItemType Directory -Path $workflowTemp -Force | Out-Null
$env:TEMP = $workflowTemp
$env:TMP = $workflowTemp
if (-not $env:FFMPEG_EXECUTABLE) {
    $workflowFfmpeg = Get-ChildItem (Join-Path $root '.local\tool-dependencies\imageio_ffmpeg\binaries') -Filter 'ffmpeg*.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($workflowFfmpeg) { $env:FFMPEG_EXECUTABLE = $workflowFfmpeg.FullName }
}
if ($env:OPENAI_API_KEY) {
    if (-not $env:MODEL_PROVIDER) { $env:MODEL_PROVIDER = 'zpproxy' }
    if (-not $env:MODEL_BASE_URL) { $env:MODEL_BASE_URL = if ($env:MODEL_PROVIDER -eq 'openai') { 'https://api.openai.com/v1' } else { 'https://webaiproxy.top/v1' } }
    if (-not $env:MODEL_ID) { $env:MODEL_ID = 'gpt-5.6-sol' }
    if (-not $env:MODEL_TIMEOUT_SECONDS) { $env:MODEL_TIMEOUT_SECONDS = '240' }
}
& node (Join-Path $root 'apps\web-console\scripts\build.mjs') --out-dir $webBuild
if ($LASTEXITCODE -ne 0) { throw 'Web console build failed.' }
& node (Join-Path $root 'apps\hotspot-desk\scripts\build.mjs') --out-dir (Join-Path $root 'apps\hotspot-desk\dist')
if ($LASTEXITCODE -ne 0) { throw 'Hotspot desk build failed.' }
$utf8 = New-Object System.Text.UTF8Encoding($false)
[IO.File]::WriteAllText((Join-Path $webBuild 'runtime-config.json'), ($plan | ConvertTo-Json -Depth 4), $utf8)
$browserConfig = @{ apiBase = $apiBase; mode = $Mode; authenticationRequired = [bool]$runtime.authentication_required } | ConvertTo-Json -Compress
[IO.File]::WriteAllText((Join-Path $webBuild 'assets\runtime-config.js'), "window.__workflowRuntimeConfig = $browserConfig;", $utf8)

if (-not $apiRunning) {
    Start-Process -WindowStyle Hidden -FilePath python -ArgumentList @('-m', 'uvicorn', 'apps.api.main:create_app', '--factory', '--host', '127.0.0.1', '--port', "$ApiPort") -WorkingDirectory $root -RedirectStandardOutput (Join-Path $root ".local\api-$Mode-$ApiPort.log") -RedirectStandardError (Join-Path $root ".local\api-$Mode-$ApiPort.err.log")
}
for ($i = 0; $i -lt 20 -and -not (Test-LocalPort $ApiPort); $i++) { Start-Sleep -Milliseconds 500 }
Assert-Runtime (Read-LocalJson "$apiBase/internal/operations/runtime").data
if (-not $webRunning) {
    Start-Process -WindowStyle Hidden -FilePath python -ArgumentList @('-m', 'http.server', "$WebPort", '--bind', '127.0.0.1', '--directory', ('"{0}"' -f $webBuild)) -WorkingDirectory $root -RedirectStandardOutput (Join-Path $root ".local\web-$Mode-$WebPort.log") -RedirectStandardError (Join-Path $root ".local\web-$Mode-$WebPort.err.log")
}
for ($i = 0; $i -lt 20 -and -not (Test-LocalPort $WebPort); $i++) { Start-Sleep -Milliseconds 250 }
$startedWeb = Read-LocalJson "$webBase/runtime-config.json"
Assert-Runtime $startedWeb.runtime
if ($startedWeb.api_base -cne $apiBase -or $startedWeb.web_base -cne $webBase) { throw 'Web console runtime address mismatch.' }
Write-Host "Workflow ($Mode): $webBase/"
Write-Host "API: $apiBase/health/live"
