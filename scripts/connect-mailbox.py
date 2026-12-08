"""Interactive Microsoft Graph delegated device sign-in; never sends mail.

Run only when the user is ready to authenticate. Requires an existing Entra
public-client application permitting device flow and delegated User.Read,
Mail.Send, Mail.Read and offline_access. GoDaddy/tenant admin consent may be
required. Passwords, tokens and the device_code are never printed.
"""
import argparse
import os
from pathlib import Path
import sys
import time
from urllib.parse import urlsplit

import httpx
from cryptography.fernet import Fernet

backend = Path(__file__).resolve().parents[1] / 'services' / 'backend'
if backend.is_dir():
    sys.path.insert(0, str(backend))
elif Path('/app/app').is_dir():
    sys.path.insert(0, '/app')
from app.mail_transport import GRAPH_SCOPES, MailConfigurationError, oauth_authority, store_secret


def validate_verification_uri(value):
    """Allow only HTTPS verification pages on exact Microsoft identity hosts."""
    try:
        if not isinstance(value, str) or not value or len(value) > 2048 or any(ord(c) <= 32 or ord(c) == 127 for c in value) or '\\' in value:
            raise ValueError()
        parsed = urlsplit(value)
        if parsed.scheme != 'https' or parsed.hostname not in ('microsoft.com', 'www.microsoft.com', 'login.microsoft.com', 'login.microsoftonline.com') or parsed.username is not None or parsed.password is not None or parsed.port not in (None, 443) or parsed.fragment:
            raise ValueError()
    except (ValueError, TypeError):
        raise MailConfigurationError('Identity provider returned an unexpected verification URL.') from None
    return value


def connect(client_id, tenant, credential_file, key_file, *, new_user_authorization=False):
    if new_user_authorization is not True:
        raise MailConfigurationError('Mailbox connection is intentionally disabled until a new explicit user instruction is received.')
    credential_file = Path(credential_file); key_file = Path(key_file)
    if not credential_file.is_absolute() or not key_file.is_absolute():
        raise MailConfigurationError('Credential and encryption-key paths must be absolute, outside the repository/database.')
    repository = Path(__file__).resolve().parents[1]
    if repository != Path('/') and (key_file.resolve().is_relative_to(repository) or credential_file.resolve().is_relative_to(repository)):
        raise MailConfigurationError('Mail secrets must be outside the repository.')
    authority = oauth_authority(tenant)
    with httpx.Client(timeout=30, follow_redirects=False, trust_env=False) as client:
        response = client.post(authority + '/devicecode', data={'client_id': client_id, 'scope': GRAPH_SCOPES})
        if response.status_code != 200:
            raise MailConfigurationError('Device flow unavailable. Check Entra public-client registration, tenant/client ID and GoDaddy/admin permissions.')
        challenge = response.json(); verification_uri = validate_verification_uri(challenge.get('verification_uri'))
        print('Open: ' + verification_uri, flush=True)
        print('Code: ' + challenge['user_code'], flush=True)
        deadline = time.monotonic() + min(1800, int(challenge.get('expires_in', 900)))
        interval = max(5, int(challenge.get('interval', 5)))
        token = None
        while time.monotonic() < deadline:
            time.sleep(interval)
            response = client.post(authority + '/token', data={'grant_type': 'urn:ietf:params:oauth:grant-type:device_code',
                                                            'client_id': client_id, 'device_code': challenge['device_code']})
            value = response.json()
            if response.status_code == 200 and value.get('access_token'):
                token = value; break
            if value.get('error') == 'slow_down':
                interval += 5
            elif value.get('error') != 'authorization_pending':
                raise MailConfigurationError('Interactive authentication was refused/expired; no mailbox credentials were stored.')
        if not token:
            raise MailConfigurationError('Device sign-in expired; no mailbox credentials were stored.')
    # Provision a local key only after the explicitly requested sign-in worked.
    key_file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not key_file.exists():
        fd = os.open(key_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(Fernet.generate_key())
    store_secret({'access_token': token['access_token'], 'refresh_token': token.get('refresh_token'),
                  'expires_at': time.time() + int(token.get('expires_in', 3600)), 'scope': token.get('scope') or GRAPH_SCOPES,
                  'client_id': client_id, 'tenant': tenant}, credential_file, key_file)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client-id', required=True)
    parser.add_argument('--tenant', default='organizations')
    parser.add_argument('--credential-file', required=True)
    parser.add_argument('--key-file', required=True)
    parser.add_argument('--new-user-authorization', action='store_true', help='Use only after a new explicit user instruction; never enables delivery.')
    args = parser.parse_args()
    try:
        connect(args.client_id, args.tenant, args.credential_file, args.key_file, new_user_authorization=args.new_user_authorization)
    except (MailConfigurationError, httpx.HTTPError, OSError, ValueError, KeyError) as error:
        print('Mailbox authentication was not completed. Check non-secret configuration and provider/admin permissions.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
