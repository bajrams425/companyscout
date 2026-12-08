$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path $PSScriptRoot -Parent
$taskEnvPath = Join-Path $taskRoot '.env'
if (Test-Path -LiteralPath $taskEnvPath) { Write-Output '.env already exists; retained.'; exit 0 }
$taskDatabaseSecret = [Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
$taskSessionSecret = [Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(48))
$taskEnv = Get-Content -LiteralPath (Join-Path $taskRoot '.env.example') -Raw
$taskEnv = $taskEnv.Replace('POSTGRES_PASSWORD=', 'POSTGRES_PASSWORD=' + $taskDatabaseSecret).Replace('SESSION_SECRET=', 'SESSION_SECRET=' + $taskSessionSecret)
[System.IO.File]::WriteAllText($taskEnvPath, $taskEnv)
Write-Output 'Created .env with random database and session secrets. No login password is set.'
