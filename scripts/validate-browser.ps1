param([string]$Port = '3101')
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path $PSScriptRoot -Parent
Push-Location $taskRoot
$taskOriginalPort = $env:WEB_PORT
$taskOriginalOutreachAdmins = $env:OUTREACH_ADMIN_USERS
try {
  $env:WEB_PORT = $Port
  $taskPassword = [Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
  $taskUsername = 'browser-test-' + [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
  # Grant this fixture account outreach administration only inside the
  # explicitly named test stack. Production accounts/settings are untouched.
  $env:OUTREACH_ADMIN_USERS = $taskUsername
  docker compose -p companyscout-test -f docker-compose.yml -f infra/compose.dev.yml -f infra/compose.test.yml up -d --build
  if ($LASTEXITCODE) { throw 'Test Compose stack failed.' }
  docker compose -p companyscout-test exec -T api python -m app.cli seed-profiles
  if ($LASTEXITCODE) { throw 'Test profile seed failed.' }
  $taskAccount = @{username=$taskUsername;password=$taskPassword} | ConvertTo-Json -Compress
  Get-Content -LiteralPath scripts/create-local-review-admin.py -Raw | docker compose -p companyscout-test exec -T api sh -c 'cat > /tmp/create-review.py'
  $taskAccount | docker compose -p companyscout-test exec -T api python /tmp/create-review.py
  if ($LASTEXITCODE) { throw 'Test account creation failed; use a fresh test project or remove the prior test user.' }
  $env:SCOUT_TEST_URL = 'http://localhost:' + $Port
  $env:SCOUT_TEST_USER = $taskUsername
  $env:SCOUT_TEST_PASSWORD = $taskPassword
  Push-Location apps/web
  try { corepack pnpm exec playwright test } finally { Pop-Location }
  if ($LASTEXITCODE) { throw 'Browser test failed.' }
} finally {
  $env:WEB_PORT = $taskOriginalPort
  if ($null -eq $taskOriginalOutreachAdmins) { Remove-Item Env:OUTREACH_ADMIN_USERS -ErrorAction SilentlyContinue }
  else { $env:OUTREACH_ADMIN_USERS = $taskOriginalOutreachAdmins }
  Remove-Item Env:SCOUT_TEST_PASSWORD -ErrorAction SilentlyContinue
  Pop-Location
}
