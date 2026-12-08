param([ValidateSet('discovery','baseline','fixed','impressum','combined')][string]$Phase='discovery')
$ErrorActionPreference='Stop'
$taskRoot=Split-Path $PSScriptRoot -Parent
Push-Location $taskRoot
try {
  $taskPort=((Get-Content -LiteralPath .env | Where-Object {$_ -match '^WEB_PORT='}) -replace '^WEB_PORT=','').Trim()
  $taskAccount=@{username=('poleposition-review-'+[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds());password=[Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(24));base=('http://localhost:'+$taskPort);phase=$Phase} | ConvertTo-Json -Compress
  Get-Content -LiteralPath scripts/create-local-review-admin.py -Raw | docker compose exec -T api sh -c 'cat > /tmp/create-poleposition-review.py'
  $taskAccount | docker compose exec -T api python /tmp/create-poleposition-review.py
  if($LASTEXITCODE){throw 'Validation account creation failed.'}
  $taskAccount | node scripts/poleposition-validation.mjs
  if($LASTEXITCODE){throw 'Validation did not complete. Inspect saved checkpoints before resuming the same phase.'}
} finally {Pop-Location}
