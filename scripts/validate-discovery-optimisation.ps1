param([ValidateSet('Hannover','Berlin')][string]$City='Hannover')
$ErrorActionPreference='Stop'
$taskRoot=Split-Path $PSScriptRoot -Parent
Push-Location $taskRoot
try {
  $taskPort=((Get-Content -LiteralPath .env | Where-Object {$_ -match '^WEB_PORT='}) -replace '^WEB_PORT=','').Trim()
  $taskAccount=@{username=('discovery-optimisation-'+[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds());password=[Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(24));base=('http://localhost:'+$taskPort);city=$City} | ConvertTo-Json -Compress
  Get-Content -LiteralPath scripts/create-local-review-admin.py -Raw | docker compose exec -T api sh -c 'cat > /tmp/create-optimisation-review.py'
  $taskAccount | docker compose exec -T api python /tmp/create-optimisation-review.py
  if($LASTEXITCODE){throw 'Validation account creation failed.'}
  $taskAccount | node scripts/discovery-optimisation.mjs
  if($LASTEXITCODE){throw 'Validation stopped; retained checkpoints allow safe resume.'}
} finally {Pop-Location}
