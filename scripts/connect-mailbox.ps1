param(
  [Parameter(Mandatory=$true)][string]$ClientId,
  [Parameter(Mandatory=$true)][string]$Tenant,
  [switch]$NewUserAuthorization
)
$ErrorActionPreference='Stop'
if (-not $NewUserAuthorization) {
  throw 'Mailbox connection is intentionally disabled. A new explicit user instruction is required before using -NewUserAuthorization. This flag never enables outbound delivery.'
}
$taskRoot=Split-Path $PSScriptRoot -Parent
Push-Location $taskRoot
try {
  docker volume inspect companyscout_mail_secrets *> $null
  if($LASTEXITCODE) {
    docker volume create companyscout_mail_secrets | Out-Null
    if($LASTEXITCODE){throw 'Cannot provision the separate mailbox secret volume.'}
  }
  $taskCompose=@('-f','docker-compose.yml','-f','infra/compose.mail.yml')
  # Initialize only the explicitly named secret-volume root; never touch data.
  docker compose @taskCompose run --rm --no-deps -T --user root api python -c "import os; from pathlib import Path; p=Path('/run/companyscout-mail-secrets'); assert p.is_dir() and not p.is_symlink(); os.chown(p,10001,10001); os.chmod(p,0o700)"
  if($LASTEXITCODE){throw 'Cannot initialize mailbox secret-directory permissions.'}
  $taskScript=(Resolve-Path -LiteralPath scripts/connect-mailbox.py).Path
  docker compose @taskCompose run --rm --no-deps -T --volume "${taskScript}:/tmp/connect-mailbox.py:ro" api python /tmp/connect-mailbox.py --client-id $ClientId --tenant $Tenant --credential-file /run/companyscout-mail-secrets/microsoft.enc --key-file /run/companyscout-mail-secrets/encryption.key --new-user-authorization
  if($LASTEXITCODE){throw 'Microsoft sign-in was not completed; no message was sent.'}
  Write-Output 'Mailbox tokens encrypted. Configure the same tenant/client IDs in CompanyScout, mount infra/compose.mail.yml for api/worker, then test the connection. No mail was sent.'
} finally { Pop-Location }
