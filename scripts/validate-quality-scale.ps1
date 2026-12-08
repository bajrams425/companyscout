param([switch]$Resume,[switch]$Revalidate)
$ErrorActionPreference='Stop'
$taskRoot=Split-Path $PSScriptRoot -Parent
Push-Location $taskRoot
try {
  $taskPassword=[Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
  $taskPort=((Get-Content -LiteralPath .env | Where-Object {$_ -match '^WEB_PORT='}) -replace '^WEB_PORT=','').Trim()
  $taskAccount=@{username=('quality-review-'+[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds());password=$taskPassword;base=('http://localhost:'+$taskPort);resume=[bool]$Resume;revalidate=[bool]$Revalidate} | ConvertTo-Json -Compress
  Get-Content -LiteralPath scripts/create-local-review-admin.py -Raw | docker compose exec -T api sh -c 'cat > /tmp/create-quality-review.py'
  $taskAccount | docker compose exec -T api python /tmp/create-quality-review.py
  if($LASTEXITCODE){throw 'Validation account creation failed.'}
  if($Revalidate -and -not $Resume){
    $taskParents=@{}
    foreach($taskCity in @('berlin','hamburg','munich')){$taskParents[$taskCity]=(Get-Content -LiteralPath ('data/quality-scale-validation/'+$taskCity+'-run.json') -Raw | ConvertFrom-Json).id}
    Get-Content -LiteralPath scripts/revalidate-quality-scale.py -Raw | docker compose exec -T api sh -c 'cat > /tmp/revalidate-quality-scale.py'
    $taskReplays=(@{parents=$taskParents} | ConvertTo-Json -Compress) | docker compose exec -T api python /tmp/revalidate-quality-scale.py
    if($LASTEXITCODE){throw 'Retained-evidence revalidation could not be prepared.'}
    ($taskReplays | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $_.Value | ConvertTo-Json | Set-Content -LiteralPath ('data/quality-scale-validation/'+$_.Name+'-corrected-run.json') -Encoding utf8 }
  }
  $taskAccount | node scripts/quality-scale-validation.mjs
  if($LASTEXITCODE){throw 'At least one city validation failed. Inspect the saved reports; completed cities are retained.'}
} finally {Pop-Location}
