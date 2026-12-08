param([string]$TestSubnet='', [switch]$SkipBuild)
# Fresh fixture infrastructure, read-only current source and scripts. Stop only;
# retained volumes are available for inspection and explicit operator cleanup.
if($PSVersionTable.PSVersion.Major -lt 7){throw 'Run with pwsh (PowerShell 7 or newer).'}
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$false
$taskRoot=Split-Path $PSScriptRoot -Parent
$taskProject='companyscout-backend-test-'+[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
$taskFolder=Join-Path $taskRoot ('data/backend-tests/'+$taskProject)
New-Item -ItemType Directory -Path $taskFolder | Out-Null
if($TestSubnet){
  $taskAddress=$null
  if($TestSubnet -notmatch '^(10\.\d{1,3}\.\d{1,3}|172\.(1[6-9]|2\d|3[01])\.\d{1,3}|192\.168\.\d{1,3})\.\d{1,3}/28$' -or
    -not [Net.IPAddress]::TryParse(($TestSubnet -split '/')[0],[ref]$taskAddress) -or
    $taskAddress.GetAddressBytes()[3]%16 -ne 0){throw 'Use an explicitly allocated aligned private IPv4 /28 test subnet.'}
}
function New-TaskSecret {
  $taskBytes=New-Object byte[] 32;$taskRng=[Security.Cryptography.RandomNumberGenerator]::Create()
  try {$taskRng.GetBytes($taskBytes)} finally {$taskRng.Dispose()}
  return [BitConverter]::ToString($taskBytes).Replace('-','').ToLowerInvariant()
}
$taskNames=@('POSTGRES_USER','POSTGRES_DB','POSTGRES_PASSWORD','SESSION_SECRET','OUTREACH_ENABLE_PROSPECTS','OUTREACH_OUTBOUND_DELIVERY_ENABLED','OUTREACH_AUTOMATIC_DELIVERY_ENABLED','OUTREACH_MAILBOX_ACCESS_ENABLED')
$taskOld=@{};foreach($key in $taskNames){$taskOld[$key]=[Environment]::GetEnvironmentVariable($key,'Process')}
$env:POSTGRES_USER='companyscout';$env:POSTGRES_DB='companyscout'
$env:POSTGRES_PASSWORD=New-TaskSecret;$env:SESSION_SECRET=New-TaskSecret
$env:OUTREACH_ENABLE_PROSPECTS='false';$env:OUTREACH_OUTBOUND_DELIVERY_ENABLED='false'
$env:OUTREACH_AUTOMATIC_DELIVERY_ENABLED='false';$env:OUTREACH_MAILBOX_ACCESS_ENABLED='false'
$taskBackend=(Join-Path $taskRoot 'services/backend').Replace('\','/')
$taskScripts=$PSScriptRoot.Replace('\','/')
$taskSpec=@{services=@{
  api=@{image='companyscout-api';pull_policy='never';volumes=@(($taskBackend+':/app:ro'),($taskScripts+':/scripts:ro'))}
  migrate=@{image='companyscout-api';pull_policy='never';volumes=@(($taskBackend+':/app:ro'),($taskScripts+':/scripts:ro'))}
};networks=@{default=@{internal=$true}}}
if($TestSubnet){$taskSpec.networks.default.ipam=@{config=@(@{subnet=$TestSubnet})}}
$taskOverride=Join-Path $taskFolder 'compose.test.json'
$taskSpec | ConvertTo-Json -Depth 9 | Set-Content -LiteralPath $taskOverride -Encoding utf8
$taskCompose=@('--project-directory',$taskRoot,'-p',$taskProject,'-f','docker-compose.yml','-f',$taskOverride)
$taskExit=1
Push-Location $taskRoot
try {
  if(-not $SkipBuild){
    docker compose @taskCompose build api migrate *> (Join-Path $taskFolder 'build.log')
    if($LASTEXITCODE){throw 'Backend test image build failed.'}
  }
  docker compose @taskCompose up -d --no-build --wait --wait-timeout 120 db valkey migrate *> (Join-Path $taskFolder 'stack.log')
  if($LASTEXITCODE){throw 'Isolated infrastructure failed; inspect stack.log. If Docker pools are exhausted, supply an unused private /28 with -TestSubnet.'}
  docker compose @taskCompose run --rm --no-deps -e RUN_INTEGRATION=1 api python -m pytest -q -p no:cacheprovider *> (Join-Path $taskFolder 'tests.log')
  $taskExit=$LASTEXITCODE
  Get-Content -LiteralPath (Join-Path $taskFolder 'tests.log') -Tail 40
} finally {
  if($taskProject -notmatch '^companyscout-backend-test-[0-9]+$'){throw 'Unexpected isolated project; stop refused.'}
  docker compose @taskCompose stop *> (Join-Path $taskFolder 'stop.log')
  @{project=$taskProject;test_exit=$taskExit;read_only_source=$true;read_only_scripts=$true;network_internal=$true;subnet=$TestSubnet;mail_flags_all_false=$true;mail_secrets_mounted=$false;stopped_only=$true;volumes_preserved=$true;credentials_logged=$false} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $taskFolder 'result.json') -Encoding utf8
  foreach($key in $taskNames){[Environment]::SetEnvironmentVariable($key,$taskOld[$key],'Process')}
  Pop-Location
}
Write-Output ('Validation artifacts and retained project: '+$taskFolder)
exit $taskExit
