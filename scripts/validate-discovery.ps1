param([ValidateSet('control-baseline','control-fixed','overture')][string]$Phase='control-baseline')
$ErrorActionPreference='Stop'
$taskRoot=Split-Path $PSScriptRoot -Parent
Push-Location $taskRoot
try {
  $taskPassword=[Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
  $taskPort=((Get-Content -LiteralPath .env | Where-Object {$_ -match '^WEB_PORT='}) -replace '^WEB_PORT=','').Trim()
  $taskAccount=@{username=('discovery-review-'+[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds());password=$taskPassword;base=('http://localhost:'+$taskPort);phase=$Phase} | ConvertTo-Json -Compress
  Get-Content -LiteralPath scripts/create-local-review-admin.py -Raw | docker compose exec -T api sh -c 'cat > /tmp/create-discovery-review.py'
  $taskAccount | docker compose exec -T api python /tmp/create-discovery-review.py
  if($LASTEXITCODE){throw 'Validation account creation failed.'}
  $taskAccount | node scripts/discovery-validation.mjs
  if($LASTEXITCODE){throw 'Controlled validation failed. Inspect the stored report and run.'}
} finally {Pop-Location}
