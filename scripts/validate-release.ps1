param([switch]$Resume,[switch]$Revalidate)
$ErrorActionPreference='Stop'
$taskRoot=Split-Path $PSScriptRoot -Parent
Push-Location $taskRoot
try {
  $taskPassword=[Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
  $taskPort=((Get-Content -LiteralPath .env | Where-Object {$_ -match '^WEB_PORT='}) -replace '^WEB_PORT=','').Trim()
  $taskAccount=@{username=('release-review-'+[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds());password=$taskPassword;base=('http://localhost:'+$taskPort);resume=[bool]$Resume;revalidate=[bool]$Revalidate} | ConvertTo-Json -Compress
  Get-Content -LiteralPath scripts/create-local-review-admin.py -Raw | docker compose exec -T api sh -c 'cat > /tmp/create-release-review.py'
  $taskAccount | docker compose exec -T api python /tmp/create-release-review.py
  if($LASTEXITCODE){throw 'Validation account creation failed.'}
  if($Revalidate -and -not $Resume){
    $taskCheckpoint='data/release-acceptance/full-run-corrected-id.json'
    if(Test-Path -LiteralPath $taskCheckpoint){throw 'A correction checkpoint exists; use -Revalidate -Resume.'}
    $taskParent=(Get-Content -LiteralPath data/release-acceptance/full-run-id.json -Raw | ConvertFrom-Json).id
    Get-Content -LiteralPath scripts/revalidate-quality-scale.py -Raw | docker compose exec -T api sh -c 'cat > /tmp/revalidate-release.py'
    $taskReplays=(@{parents=@{release=$taskParent}} | ConvertTo-Json -Compress) | docker compose exec -T api python /tmp/revalidate-release.py
    if($LASTEXITCODE){throw 'Frozen evidence correction preparation failed.'}
    ($taskReplays | ConvertFrom-Json).release | ConvertTo-Json | Set-Content -LiteralPath $taskCheckpoint -Encoding utf8
  }
  $taskAccount | node scripts/release-full-run.mjs
  if($LASTEXITCODE){throw 'Full-run validation failed. Inspect the saved checkpoint and report.'}
} finally {Pop-Location}
