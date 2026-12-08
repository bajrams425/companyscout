param([Parameter(Mandatory=$true)][string]$WebImage,[string]$Port='3102',[string]$TestSubnet='',[string]$TestHostSubnet='')
if($PSVersionTable.PSVersion.Major -lt 7){throw 'Run this isolated runner with pwsh (PowerShell 7 or newer).'}
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$false
$taskWorkspace=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
if($Port -eq '3100' -or $Port -notmatch '^31\d{2}$') {throw 'A dedicated isolated 31xx browser port is required; production 3100 is forbidden.'}
if(Get-NetTCPConnection -State Listen -LocalPort ([int]$Port) -ErrorAction SilentlyContinue) {throw 'The requested browser port is occupied; no service was stopped.'}
foreach($taskSubnet in @($TestSubnet,$TestHostSubnet)) {if($taskSubnet){
  $taskAddress=$null
  if($taskSubnet -notmatch '^(10\.\d{1,3}\.\d{1,3}|172\.(1[6-9]|2\d|3[01])\.\d{1,3}|192\.168\.\d{1,3})\.\d{1,3}/28$' -or
    -not [Net.IPAddress]::TryParse(($taskSubnet -split '/')[0],[ref]$taskAddress) -or $taskAddress.GetAddressBytes()[3]%16 -ne 0 -or
    $taskAddress.ToString() -ne ($taskSubnet -split '/')[0]){throw 'Use an explicitly allocated, aligned private IPv4 /28 subnet for this isolated test project.'}
}}
if($TestHostSubnet -and (-not $TestSubnet -or $TestHostSubnet -eq $TestSubnet)){throw 'The optional web-only host-access subnet requires a separate, disjoint internal /28 subnet.'}
$taskStamp=[DateTimeOffset]::UtcNow.ToString('yyyyMMddHHmmss')
$taskProject='companyscout-email-dashboard-browser-'+$taskStamp
$taskFolder=Join-Path $taskWorkspace ('data/email-dashboard-20261120/browser-'+$taskStamp)
$taskUsername='dashboard-browser-'+$taskStamp
function New-TaskSecret {
  $bytes=New-Object byte[] 32;$rng=[Security.Cryptography.RandomNumberGenerator]::Create()
  try {$rng.GetBytes($bytes)} finally {$rng.Dispose()}
  return [BitConverter]::ToString($bytes).Replace('-','').ToLowerInvariant()
}
$taskPassword=New-TaskSecret
$taskEnvNames=@('POSTGRES_USER','POSTGRES_DB','POSTGRES_PASSWORD','SESSION_SECRET','WEB_PORT','OUTREACH_ADMIN_USERS','OUTREACH_ENABLE_PROSPECTS','OUTREACH_OUTBOUND_DELIVERY_ENABLED','OUTREACH_AUTOMATIC_DELIVERY_ENABLED','OUTREACH_MAILBOX_ACCESS_ENABLED','COOKIE_SECURE','SCOUT_TEST_URL','SCOUT_TEST_USER','SCOUT_TEST_PASSWORD','SCOUT_DASHBOARD_FIXTURES')
$taskOldEnv=@{};foreach($key in $taskEnvNames){$taskOldEnv[$key]=[Environment]::GetEnvironmentVariable($key,'Process')}
$env:POSTGRES_USER='companyscout';$env:POSTGRES_DB='companyscout';$env:POSTGRES_PASSWORD=New-TaskSecret;$env:SESSION_SECRET=New-TaskSecret
$env:WEB_PORT=$Port;$env:OUTREACH_ADMIN_USERS=$taskUsername;$env:COOKIE_SECURE='false'
$env:OUTREACH_ENABLE_PROSPECTS='false';$env:OUTREACH_OUTBOUND_DELIVERY_ENABLED='false';$env:OUTREACH_AUTOMATIC_DELIVERY_ENABLED='false';$env:OUTREACH_MAILBOX_ACCESS_ENABLED='false'
New-Item -ItemType Directory -Force -Path $taskFolder | Out-Null
$taskOverride=Join-Path $taskFolder 'compose.offline.json'
$taskProviderTrap=@'
import app.mail_transport as mail
def forbidden(*args, **kwargs):
    raise RuntimeError('OFFLINE browser fixture forbids all mailbox provider access')
mail._graph_client=forbidden
mail._smtp_connect=forbidden
mail._imap_connect=forbidden
'@
$taskTaxonomy="from app.cli import DEFAULTS; "
$taskApiEntry=$taskProviderTrap+"`n"+$taskTaxonomy+"import app.main as main; main.taxonomy=lambda: {'keys':sorted({k for row in DEFAULTS for k in row[3]}),'url':'OFFLINE BROWSER TAXONOMY','sha256':'OFFLINE'}; import uvicorn; uvicorn.run(main.app,host='0.0.0.0',port=8000)"
$taskWorkerEntry=$taskProviderTrap+"`n"+$taskTaxonomy+"from app import jobs; import runpy; jobs.taxonomy=lambda: {'keys':sorted({k for row in DEFAULTS for k in row[3]}),'url':'OFFLINE BROWSER TAXONOMY','sha256':'OFFLINE'}; runpy.run_module('tests.fixture_worker',run_name='__main__')"
$taskConfig=@{services=@{api=@{image='companyscout-api';pull_policy='never';command=@('python','-c',$taskApiEntry)};migrate=@{image='companyscout-api';pull_policy='never'};worker=@{image='companyscout-api';pull_policy='never';command=@('python','-c',$taskWorkerEntry)};web=@{image=$WebImage;pull_policy='never'};db=@{pull_policy='never'};valkey=@{pull_policy='never'}}}
if($TestSubnet){$taskConfig.networks=@{default=@{internal=$true;ipam=@{config=@(@{subnet=$TestSubnet})}}}}
if($TestHostSubnet){
  $taskConfig.networks.host_access=@{internal=$false;ipam=@{config=@(@{subnet=$TestHostSubnet})}}
  $taskConfig.services.web.networks=@('default','host_access')
}
$taskConfig | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $taskOverride -Encoding UTF8
$taskCompose=@('--project-directory',$taskWorkspace,'-p',$taskProject,'-f','docker-compose.yml','-f','infra/compose.dev.yml','-f','infra/compose.test.yml','-f',$taskOverride)
$taskExit=1
Push-Location $taskWorkspace
try {
  $taskImageId=docker image inspect $WebImage --format '{{.Id}}'
  if($LASTEXITCODE){throw 'The dedicated tested frontend image is unavailable; no image pull or build was attempted.'}
  @{project=$taskProject;port=$Port;frontend_image=$WebImage;frontend_image_id=$taskImageId;credentials_stored=$false;mail_secrets_mounted=$false;outbound=$false;automatic=$false;mailbox_access=$false;external_discovery='OFFLINE FIXTURES';provider_boundaries='hard refusal stubs';test_subnet=$TestSubnet;internal_network=[bool]$TestSubnet;web_only_host_access_subnet=$TestHostSubnet} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $taskFolder 'context.json') -Encoding UTF8
  docker compose @taskCompose up -d --no-build --wait --wait-timeout 180 *> (Join-Path $taskFolder 'stack.log')
  if($LASTEXITCODE){Get-Content (Join-Path $taskFolder 'stack.log') -Tail 35;throw 'Isolated browser stack failed.'}
  $taskHostReady=$false
  for($taskProbe=0;$taskProbe -lt 30;$taskProbe++){
    try {$taskHostResponse=Invoke-WebRequest -Uri ('http://localhost:'+$Port+'/') -TimeoutSec 3 -UseBasicParsing;if($taskHostResponse.StatusCode -eq 200){$taskHostReady=$true;break}}catch{}
    Start-Sleep -Milliseconds 500
  }
  @{url=('http://localhost:'+$Port+'/');method='GET';host_http_200=$taskHostReady} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $taskFolder 'host-preflight.json') -Encoding UTF8
  if(-not $taskHostReady){throw 'The isolated web port is not host-accessible. No browser tests were attempted.'}
  Get-Content -LiteralPath scripts/seed-email-dashboard-fixtures.py -Raw | docker compose @taskCompose exec -T api sh -c 'cat > /tmp/seed-email-dashboard-fixtures.py'
  if($LASTEXITCODE){throw 'Cannot stage the guarded fictional fixture seed.'}
  $taskManifest=@{username=$taskUsername;password=$taskPassword} | ConvertTo-Json -Compress | docker compose @taskCompose exec -T -e SCOUT_BROWSER_FIXTURE=email-dashboard api python /tmp/seed-email-dashboard-fixtures.py
  if($LASTEXITCODE){throw 'Guarded dashboard fixture seed failed; no database was reset.'}
  $taskManifest | Set-Content -LiteralPath (Join-Path $taskFolder 'fixtures.json') -Encoding UTF8
  $env:SCOUT_TEST_URL='http://localhost:'+$Port;$env:SCOUT_TEST_USER=$taskUsername;$env:SCOUT_TEST_PASSWORD=$taskPassword
  $env:SCOUT_DASHBOARD_FIXTURES=Join-Path $taskFolder 'fixtures.json'
  Push-Location apps/web
  try {& corepack pnpm exec playwright test *> (Join-Path $taskFolder 'browser.log');$taskExit=$LASTEXITCODE} finally {Pop-Location}
  Get-Content (Join-Path $taskFolder 'browser.log') -Tail 85
  Get-Content -LiteralPath scripts/verify-email-dashboard-fixture-state.py -Raw | docker compose @taskCompose exec -T api sh -c 'cat > /tmp/verify-email-dashboard-fixture-state.py'
  if($LASTEXITCODE){throw 'Cannot stage the read-only fixture-state verification.'}
  $taskSafety=Get-Content -LiteralPath (Join-Path $taskFolder 'fixtures.json') -Raw | docker compose @taskCompose exec -T -e SCOUT_BROWSER_FIXTURE=email-dashboard api python /tmp/verify-email-dashboard-fixture-state.py
  if($LASTEXITCODE){$taskExit=1;throw 'Post-browser safety/history verification failed.'}
  $taskSafety | Set-Content -LiteralPath (Join-Path $taskFolder 'safety-result.json') -Encoding UTF8
  New-Item -ItemType Directory -Force -Path (Join-Path $taskFolder 'screenshots') | Out-Null
  Get-ChildItem -LiteralPath apps/web/test-results -File -Filter '*.png' -ErrorAction SilentlyContinue | ForEach-Object {Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $taskFolder ('screenshots/'+$_.Name))}
  docker compose @taskCompose logs --no-color api worker *> (Join-Path $taskFolder 'application.log')
} catch {Write-Output $_.Exception.Message}
finally {
  if($taskProject -notmatch '^companyscout-email-dashboard-browser-\d{14}$'){throw 'Unexpected project name; cleanup refused.'}
  docker compose @taskCompose stop *> (Join-Path $taskFolder 'stop.log')
  @{project=$taskProject;port=$Port;browser_exit=$taskExit;stopped_only=$true;volumes_preserved=$true;credentials_stored=$false;logs=$taskFolder} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $taskFolder 'result.json') -Encoding UTF8
  foreach($key in $taskEnvNames){[Environment]::SetEnvironmentVariable($key,$taskOldEnv[$key],'Process')}
  $taskPassword=$null;Pop-Location
}
Write-Output ('Validation artifacts: '+$taskFolder)
exit $taskExit
