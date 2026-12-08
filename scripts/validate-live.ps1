$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path $PSScriptRoot -Parent
Push-Location $taskRoot
try {
  $taskPassword = [Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
  $taskPort = ((Get-Content -LiteralPath .env | Where-Object { $_ -match '^WEB_PORT=' }) -replace '^WEB_PORT=','').Trim()
  $taskAccount = @{username=('live-review-' + [DateTimeOffset]::UtcNow.ToUnixTimeSeconds());password=$taskPassword;base=('http://localhost:'+$taskPort)} | ConvertTo-Json -Compress
  Get-Content -LiteralPath scripts/create-local-review-admin.py -Raw | docker compose exec -T api sh -c 'cat > /tmp/create-review.py'
  $taskAccount | docker compose exec -T api python /tmp/create-review.py
  if ($LASTEXITCODE) { throw 'Review account creation failed.' }
  $taskAccount | node scripts/live-smoke.mjs
  if ($LASTEXITCODE) { throw 'Live smoke failed; inspect saved run and worker logs.' }
} finally { Pop-Location }
