param([switch]$Resume,[switch]$FieldControls)
$ErrorActionPreference='Stop'
$taskRoot=Split-Path $PSScriptRoot -Parent
Push-Location $taskRoot
try {
  $taskPassword=[Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
  $taskPort=((Get-Content -LiteralPath .env | Where-Object {$_ -match '^WEB_PORT='}) -replace '^WEB_PORT=','').Trim()
  $taskInput=@{username=('coverage-review-'+[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds());password=$taskPassword;base=('http://localhost:'+$taskPort);resume=[bool]$Resume}
  if($FieldControls){$taskInput.sources=@('field-controls')}
  $taskAccount=$taskInput | ConvertTo-Json -Compress
  Get-Content -LiteralPath scripts/create-local-review-admin.py -Raw | docker compose exec -T api sh -c 'cat > /tmp/create-coverage-review.py'
  $taskAccount | docker compose exec -T api python /tmp/create-coverage-review.py
  if($LASTEXITCODE){throw 'Validation account creation failed.'}
  $taskAccount | node scripts/coverage-validation.mjs
  if($LASTEXITCODE){throw 'Coverage experiment failed. Inspect the stored run/report.'}
} finally {Pop-Location}
