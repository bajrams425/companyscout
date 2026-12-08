"""Bounded authenticated mail transport, never recipient verification/probing.

The default boundary permits only the explicitly authorised self-test pair.
Ordinary sending requires explicit non-test mode in both the frozen payload
and runtime configuration. Eligibility, durable reservations and idempotency
belong to the outbox ledger.
Credentials are encrypted local files; this module never stores them in the DB.
"""
import base64
from datetime import datetime, timezone
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import format_datetime, getaddresses, parsedate_to_datetime
import hashlib
import imaplib
import json
import os
from pathlib import Path
import re
import smtplib
import ssl
import stat
import time
from urllib.parse import quote, urlsplit

from cryptography.fernet import Fernet, InvalidToken
from filelock import FileLock
import httpx
from .config import settings

TEST_FROM = 'b.sherifi@digitaldiamonds.agency'
TEST_TO = 'bajrams415@gmail.com'
GRAPH = 'https://graph.microsoft.com/v1.0'
GRAPH_SCOPES = 'offline_access https://graph.microsoft.com/User.Read https://graph.microsoft.com/Mail.Send https://graph.microsoft.com/Mail.Read'
MAX_MESSAGE_BYTES = 256 * 1024
MAX_FEEDBACK_BYTES = 128 * 1024
MAX_SECRET_BYTES = 64 * 1024
MID = re.compile(r'<[^<>\s]+@[^<>\s]+>')
ENHANCED = re.compile(r'(?<!\d)([245]\.[0-7]\.\d{1,3})(?!\d)')


class MailConfigurationError(ValueError):
    pass


class OutboundDeliveryDisabled(MailConfigurationError):
    """Trusted policy refused provider access before any message handoff."""


def require_mailbox_access(config=None):
    # Request/frozen configuration can restrict access, never enable this gate.
    config=config or {}
    if settings.outreach_mailbox_access_enabled is not True or ('mailbox_disconnected' in config and config['mailbox_disconnected'] is not False):
        raise OutboundDeliveryDisabled('Mailbox disconnected — Sending disabled by trusted server configuration. Explicit user authorization is required before reconnection.')


def require_outbound_delivery(config=None):
    require_mailbox_access(config)
    if settings.outreach_outbound_delivery_enabled is not True:
        raise OutboundDeliveryDisabled('Sending disabled by trusted server configuration. Mailbox read access does not authorize outbound delivery.')


def _secure_read(path):
    if not path:
        raise MailConfigurationError('Encrypted credential/key file is not configured.')
    target = Path(path)
    try:
        if target.is_symlink():
            raise MailConfigurationError('Secret files must not be symbolic links.')
        info = target.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_SECRET_BYTES:
            raise MailConfigurationError('Secret file is not a bounded regular file.')
        if os.name != 'nt' and (info.st_mode & 0o077 or info.st_uid not in (os.getuid(), 0)):
            raise MailConfigurationError('Secret file must be owner-only (mode 0600).')
        return target.read_bytes()
    except OSError as error:
        raise MailConfigurationError('Encrypted credential/key file is unavailable.') from error


def load_secret(credential_file, key_file):
    try:
        value = json.loads(Fernet(_secure_read(key_file).strip()).decrypt(_secure_read(credential_file)))
        if not isinstance(value, dict):
            raise ValueError()
        return value
    except (InvalidToken, ValueError, TypeError, UnicodeError) as error:
        raise MailConfigurationError('Encrypted credentials could not be opened with the configured key.') from error


def store_secret(value, credential_file, key_file):
    """Write ciphertext atomically. A configured key must already exist."""
    serialized=json.dumps(value).encode()
    if len(serialized)>MAX_SECRET_BYTES//2:
        raise MailConfigurationError('Credential payload exceeds the bounded secret-file size.')
    encrypted = Fernet(_secure_read(key_file).strip()).encrypt(serialized)
    target = Path(credential_file)
    if target.is_symlink():
        raise MailConfigurationError('Secret files must not be symbolic links.')
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = target.with_name(target.name + '.tmp-' + os.urandom(8).hex())
    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(encrypted); stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def oauth_authority(tenant):
    if not isinstance(tenant, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.\-]{0,253}', tenant):
        raise MailConfigurationError('A valid Microsoft tenant ID/domain is required.')
    return 'https://login.microsoftonline.com/' + tenant + '/oauth2/v2.0'


def access_token(config, prefix='graph'):
    require_mailbox_access(config)
    credential_file = config.get(prefix + '_credential_file')
    key_file = config.get('key_file')
    if not credential_file:
        raise MailConfigurationError('Encrypted OAuth token file is not configured.')
    _secure_read(credential_file);_secure_read(key_file)
    with FileLock(str(credential_file) + '.lock', timeout=10):
        secret = load_secret(credential_file, key_file)
        try:
            valid_until = float(secret.get('expires_at') or 0)
        except (ValueError, TypeError):
            valid_until = 0
        if secret.get('access_token') and valid_until > time.time() + 60:
            return secret['access_token']
        if not secret.get('refresh_token') or not config.get('oauth_client_id'):
            raise MailConfigurationError('OAuth token expired; interactive mailbox authentication is required.')
        authority = oauth_authority(config.get('oauth_tenant', 'organizations'))
        scopes = config.get('oauth_scopes') or secret.get('scope') or (GRAPH_SCOPES if prefix == 'graph' else None)
        if not scopes:
            raise MailConfigurationError('Provider-supported OAuth scopes are required for this protocol.')
        try:
            with httpx.Client(timeout=30, follow_redirects=False, trust_env=False) as client:
                response = client.post(authority + '/token', data={'client_id': config['oauth_client_id'], 'grant_type': 'refresh_token', 'refresh_token': secret['refresh_token'], 'scope': scopes})
                if response.status_code != 200:
                    raise MailConfigurationError('OAuth refresh was refused; reconnect the mailbox or contact its administrator.')
                token = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise MailConfigurationError('OAuth refresh is unavailable; no mail was submitted.') from error
        if not token.get('access_token'):
            raise MailConfigurationError('OAuth refresh did not return an access token.')
        secret.update(access_token=token['access_token'], refresh_token=token.get('refresh_token') or secret['refresh_token'],
                      expires_at=time.time() + int(token.get('expires_in', 3600)), scope=token.get('scope') or scopes)
        store_secret(secret, credential_file, key_file)
        return secret['access_token']


def _mailboxes(values):
    if isinstance(values, str):
        values = [values]
    if not isinstance(values, (list, tuple)) or any(not isinstance(v, str) or '\r' in v or '\n' in v for v in values):
        raise MailConfigurationError('Malformed mail address header.')
    parsed = getaddresses(values)
    addresses = [address for _, address in parsed]
    if any(not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", a) for a in addresses):
        raise MailConfigurationError('Malformed mailbox address.')
    return [a.casefold() for a in addresses]


def _test_pair(sender, recipients):
    if _mailboxes([sender]) != [TEST_FROM] or _mailboxes(recipients) != [TEST_TO]:
        raise MailConfigurationError('Live-test allowlist blocks this sender or recipient. Prospect sending is disabled.')


def _individual_pair(sender, recipients, test_mode=True):
    if len(_mailboxes([sender])) != 1 or len(_mailboxes(recipients)) != 1:
        raise MailConfigurationError('Exactly one sender and one individual recipient are required.')
    if test_mode:
        _test_pair(sender, recipients)


def build_frozen_message(payload):
    """Render once before queuing; persist this returned JSON object unchanged."""
    sender = payload.get('from_address') or payload.get('from_email') or payload.get('sender') or payload.get('envelope_from')
    recipient = payload.get('to_address') or payload.get('to_email') or payload.get('recipient')
    test_mode = payload.get('test_mode') is not False
    if payload.get('cc') or payload.get('bcc'):
        raise MailConfigurationError('The authorised self-test permits no CC/BCC.')
    _individual_pair(sender, [recipient], test_mode)
    message_id = payload.get('message_id')
    if not isinstance(message_id, str) or not MID.fullmatch(message_id):
        raise MailConfigurationError('A stable application Message-ID is required before queuing.')
    message = EmailMessage(policy=policy.SMTP)
    message['From'] = sender; message['To'] = recipient; message['Message-ID'] = message_id
    date = payload.get('date')
    if date:
        try:
            date = datetime.fromisoformat(date)
        except (ValueError, TypeError):
            date = parsedate_to_datetime(date)
        if date.tzinfo is None:
            raise MailConfigurationError('Frozen message date must include a timezone.')
    message['Date'] = format_datetime(date or datetime.now(timezone.utc))
    message['Subject'] = payload.get('subject') or ''
    for name, value in (payload.get('headers') or {}).items():
        if name.casefold() not in ('list-unsubscribe', 'list-unsubscribe-post', 'x-companyscout-message-id'):
            raise MailConfigurationError('Unapproved frozen message header.')
        if name.casefold() == 'list-unsubscribe-post' and not payload.get('one_click_verified'):
            raise MailConfigurationError('One-click headers require a verified public endpoint and signing setup.')
        message[name] = value
    message.set_content(payload.get('text_body') or payload.get('body_text') or payload.get('text') or payload.get('body') or '')
    if payload.get('html_body') or payload.get('body_html') or payload.get('html'):
        message.add_alternative(payload.get('html_body') or payload.get('body_html') or payload['html'], subtype='html')
    raw = message.as_bytes()
    if len(raw) > MAX_MESSAGE_BYTES:
        raise MailConfigurationError('Frozen message exceeds the bounded message size.')
    return {'envelope_from': sender, 'envelope_to': [recipient], 'message_id': message_id,
            'raw_b64': base64.b64encode(raw).decode('ascii'), 'sha256': hashlib.sha256(raw).hexdigest(), 'test_mode': test_mode}


def _validate_frozen(frozen, config=None):
    try:
        raw = base64.b64decode(frozen['raw_b64'], validate=True)
    except (ValueError, KeyError, TypeError) as error:
        raise MailConfigurationError('Frozen message is not valid base64 MIME.') from error
    if not raw or len(raw) > MAX_MESSAGE_BYTES or hashlib.sha256(raw).hexdigest() != frozen.get('sha256'):
        raise MailConfigurationError('Frozen message hash/size does not match the reviewed payload.')
    if re.search(br'(?<!\r)\n|\r(?!\n)',raw):
        raise MailConfigurationError('Frozen SMTP MIME must use canonical CRLF line endings.')
    test_mode = frozen.get('test_mode') is not False or (config or {}).get('test_mode') is not False
    _individual_pair(frozen.get('envelope_from'), frozen.get('envelope_to'), test_mode)
    message = BytesParser(policy=policy.default).parsebytes(raw)
    if message.defects or len(message.get_all('From') or []) != 1 or len(message.get_all('To') or []) != 1:
        raise MailConfigurationError('Frozen message has malformed or repeated address headers.')
    _individual_pair(str(message['From']), [str(message['To'])], test_mode)
    if _mailboxes([str(message['From'])]) != _mailboxes([frozen['envelope_from']]) or _mailboxes([str(message['To'])]) != _mailboxes(frozen['envelope_to']):
        raise MailConfigurationError('Frozen address headers differ from the actual SMTP/API envelope.')
    if any(message.get_all(name) for name in ('Cc', 'Bcc', 'Resent-To', 'Resent-Cc', 'Resent-Bcc', 'Resent-From')):
        raise MailConfigurationError('Live-test boundary blocks CC/BCC/resent recipients.')
    if message.get_all('Sender') and _mailboxes([str(message['Sender'])]) != _mailboxes([frozen['envelope_from']]):
        raise MailConfigurationError('Frozen Sender header is not the authorised identity.')
    if len(message.get_all('Message-ID') or []) != 1 or str(message['Message-ID']) != frozen.get('message_id'):
        raise MailConfigurationError('Frozen Message-ID differs from its outbox identity.')
    return raw


def _identity_authorized(identity_addresses, config):
    desired = TEST_FROM if config.get('test_mode') is not False else config.get('from_email')
    if not desired or len(_mailboxes([desired])) != 1:
        raise MailConfigurationError('An explicit reviewed From identity is required.')
    desired = _mailboxes([desired])[0]
    if desired in {str(a).casefold() for a in identity_addresses if a}:
        return
    for alias in config.get('authorized_from') or []:
        if isinstance(alias, dict) and str(alias.get('address') or '').casefold() == desired and all(alias.get(k) for k in ('authorization_reference', 'reviewed_at', 'reviewed_by')):
            return
    raise MailConfigurationError('Authenticated mailbox does not match From; reviewed provider send-as authorization is required.')


def _diagnostic(value, secrets=()):
    result = value.decode('utf-8', errors='replace') if isinstance(value, bytes) else str(value or '')
    for secret in secrets:
        if secret:
            result = result.replace(secret, '[redacted]')
    return re.sub(r'[\x00-\x1f\x7f]', ' ', result)[:1000]


def classify_failure(code, diagnostic, stage='rcpt'):
    diagnostic = _diagnostic(diagnostic)
    found = ENHANCED.search(diagnostic); enhanced = found.group(1) if found else None
    sender = stage in ('connect', 'tls', 'auth', 'mail_from') or bool(enhanced and enhanced.startswith('5.7.'))
    temporary = bool(code and 400 <= code < 500) or enhanced == '5.2.2'
    invalid = stage in ('rcpt', 'dsn') and enhanced in ('5.1.1', '5.1.3')
    reason = 'sender_failure' if sender else 'invalid_email' if invalid else 'temporary_failure' if temporary else 'recipient_rejected' if stage in ('rcpt', 'dsn') else 'submission_rejected'
    return {'state': 'deferred' if temporary else 'rejected', 'reason_code': reason, 'scope': 'sender' if sender else 'recipient' if stage in ('rcpt', 'dsn') else 'message',
            'smtp_code': code, 'enhanced_code': enhanced, 'diagnostic': diagnostic, 'permanent_invalid': invalid,
            'pause_sender': sender, 'accepted': False, 'delivery_status': 'unknown'}


def _tls_context(config):
    context = ssl.create_default_context(cafile=config.get('ca_file'))
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


def _smtp_connect(config):
    require_mailbox_access(config)
    security = config.get('smtp_security', 'starttls')
    if security not in ('starttls', 'tls'):
        raise MailConfigurationError('Only certificate-verified STARTTLS or implicit TLS SMTP is implemented.')
    host = config.get('smtp_host'); username = config.get('smtp_username')
    if not isinstance(host, str) or not host or not username:
        raise MailConfigurationError('SMTP host and authenticated username are required.')
    _identity_authorized([username], config)
    timeout = min(60, max(1, int(config.get('timeout_seconds', 30))))
    connection = None
    try:
        if security == 'tls':
            connection = smtplib.SMTP_SSL(host, int(config.get('smtp_port', 465)), timeout=timeout, context=_tls_context(config))
        else:
            connection = smtplib.SMTP(host, int(config.get('smtp_port', 587)), timeout=timeout)
            connection.ehlo(); connection.starttls(context=_tls_context(config))
        connection.ehlo()
        mode = config.get('smtp_auth_mode', 'password')
        if mode == 'password':
            secret = load_secret(config.get('smtp_credential_file'), config.get('key_file'))
            if not isinstance(secret.get('password'), str) or not secret['password']:
                raise MailConfigurationError('Encrypted SMTP password is missing.')
            connection.login(username, secret['password'])
        elif mode == 'xoauth2':
            token = access_token(config, 'smtp')
            connection.auth('XOAUTH2', lambda challenge=None: f'user={username}\x01auth=Bearer {token}\x01\x01' if challenge is None else '', initial_response_ok=True)
        else:
            raise MailConfigurationError('Unsupported SMTP authentication mode; connection is disabled.')
        return connection
    except Exception:
        if connection:
            connection.close()
        raise


def _smtp_submit(frozen, raw, config):
    require_outbound_delivery(config)
    connection = None; stage = 'connect'; data_inflight = False
    try:
        connection = _smtp_connect(config)
        stage = 'mail_from'; code, response = connection.mail(frozen['envelope_from'])
        if code != 250:
            return classify_failure(code, response, stage)
        stage = 'rcpt'; code, response = connection.rcpt(frozen['envelope_to'][0])
        if code not in (250, 251):
            return classify_failure(code, response, stage)
        require_outbound_delivery(config)
        stage = 'data_command'; connection.putcmd('data'); code, response = connection.getreply()
        if code != 354:
            return classify_failure(code, response, stage)
        # From this point even a socket failure can leave remote acceptance
        # unknown. Never automatically retry it or release the reservation.
        require_outbound_delivery(config)
        data_inflight = True; stage = 'data_final'
        wire = re.sub(br'(?m)^\.', b'..', raw)
        if not wire.endswith(b'\r\n'):
            wire += b'\r\n'
        connection.send(wire + b'.\r\n'); code, response = connection.getreply()
        if code == 250:
            return {'state': 'accepted', 'accepted': True, 'reason_code': 'provider_accepted', 'scope': 'message', 'smtp_code': code,
                    'enhanced_code': '2.0.0', 'diagnostic': _diagnostic(response), 'delivery_status': 'unknown',
                    'submission_evidence': {'transport': 'smtp', 'stage': 'final_DATA_response', 'code': code, 'response': _diagnostic(response)}}
        return classify_failure(code, response, stage)
    except smtplib.SMTPAuthenticationError as error:
        return classify_failure(error.smtp_code, 'Authentication refused by configured provider.', 'auth')
    except smtplib.SMTPResponseException as error:
        return classify_failure(error.smtp_code, error.smtp_error, stage)
    except (OSError, smtplib.SMTPException) as error:
        if data_inflight:
            return {'state': 'unknown_outcome', 'accepted': False, 'reason_code': 'submission_outcome_unknown', 'scope': 'message',
                    'delivery_status': 'unknown', 'hold_reservation': True, 'diagnostic': 'Connection failed after DATA was permitted; reconcile before any resubmission.'}
        return {'state': 'deferred', 'accepted': False, 'reason_code': 'sender_failure', 'scope': 'sender', 'pause_sender': True,
                'delivery_status': 'unknown', 'diagnostic': 'SMTP connection/TLS failed before message DATA; no acceptance was acknowledged.'}
    finally:
        if connection:
            connection.close()


def _graph_client(token):
    require_mailbox_access()
    return httpx.Client(timeout=30, follow_redirects=False, trust_env=False, headers={'Authorization': 'Bearer ' + token})


def _graph_identity(client, config):
    require_mailbox_access(config)
    response = client.get(GRAPH + '/me', params={'$select': 'id,mail,userPrincipalName'})
    if response.status_code != 200:
        raise MailConfigurationError('Microsoft Graph identity check failed; reconnect or obtain the required delegated permissions.')
    identity = response.json()
    _identity_authorized([identity.get('mail'), identity.get('userPrincipalName')], config)
    return identity


def _graph_submit(frozen, raw, config):
    require_outbound_delivery(config)
    token = access_token(config, 'graph')
    with _graph_client(token) as client:
        _graph_identity(client, config)
        try:
            require_outbound_delivery(config)
            response = client.post(GRAPH + '/me/sendMail', content=base64.b64encode(raw), headers={'Content-Type': 'text/plain'})
        except httpx.HTTPError:
            return {'state': 'unknown_outcome', 'accepted': False, 'reason_code': 'submission_outcome_unknown', 'scope': 'message',
                    'hold_reservation': True, 'delivery_status': 'unknown', 'diagnostic': 'Graph submission response was lost; reconcile before any resubmission.'}
        if response.status_code == 202:
            return {'state': 'accepted', 'accepted': True, 'reason_code': 'provider_accepted', 'scope': 'message', 'delivery_status': 'unknown',
                    'submission_evidence': {'transport': 'microsoft_graph', 'http_status': 202, 'request_id': response.headers.get('request-id'),
                                            'client_request_id': response.headers.get('client-request-id'), 'message_id': frozen['message_id'],
                                            'note': '202 acknowledges submission, not inbox delivery. Provider Internet Message-ID may require Sent Items reconciliation.'}}
        if response.status_code >= 500:
            return {'state': 'unknown_outcome', 'accepted': False, 'reason_code': 'submission_outcome_unknown', 'scope': 'message',
                    'hold_reservation': True, 'delivery_status': 'unknown', 'http_status': response.status_code, 'diagnostic': 'Graph returned a server error after submission; reconcile before retry.'}
        return {'state': 'deferred' if response.status_code == 429 else 'rejected', 'accepted': False, 'reason_code': 'sender_failure', 'scope': 'sender',
                'pause_sender': True, 'http_status': response.status_code, 'retry_after': response.headers.get('retry-after'), 'delivery_status': 'unknown',
                'diagnostic': 'Microsoft Graph refused the submission; authentication, quota or provider policy requires review.'}


def submit_message(frozen, config):
    require_outbound_delivery(config)
    raw = _validate_frozen(frozen, config)  # Final boundary: before any provider call.
    config = {**config, 'test_mode': frozen.get('test_mode') is not False or config.get('test_mode') is not False}
    if config.get('from_email') and _mailboxes([config['from_email']]) != _mailboxes([frozen['envelope_from']]):
        raise MailConfigurationError('Configured From differs from the frozen reviewed sender.')
    config['from_email'] = frozen['envelope_from']
    mode = config.get('transport', 'smtp')
    try:
        if mode in ('graph', 'microsoft_graph'):
            result = _graph_submit(frozen, raw, config)
        elif mode == 'smtp':
            result = _smtp_submit(frozen, raw, config)
        else:
            raise MailConfigurationError('Unsupported mail transport; nothing was submitted.')
    except OutboundDeliveryDisabled:
        raise
    except MailConfigurationError as error:
        result = {'state': 'rejected', 'accepted': False, 'reason_code': 'sender_configuration', 'scope': 'sender', 'pause_sender': True, 'diagnostic': str(error), 'delivery_status': 'unknown'}
    except httpx.HTTPError:
        result = {'state': 'deferred', 'accepted': False, 'reason_code': 'sender_failure', 'scope': 'sender', 'pause_sender': True, 'diagnostic': 'Provider identity/authentication connection failed before submission.', 'delivery_status': 'unknown'}
    return {**result, 'message_id': frozen['message_id']}


def test_connection(config):
    """Authenticate and verify identity. Never issues MAIL, RCPT or sendMail."""
    require_mailbox_access(config)
    try:
        if config.get('transport', 'smtp') in ('graph', 'microsoft_graph'):
            with _graph_client(access_token(config, 'graph')) as client:
                _graph_identity(client, config)
        elif config.get('transport', 'smtp') == 'smtp':
            connection = _smtp_connect(config); connection.close()
        else:
            raise MailConfigurationError('Unsupported transport is disabled.')
        return {'connected': True, 'sender': config.get('from_email') or TEST_FROM, 'submission_tested': False,
                'feedback_connected': False, 'note': 'Authentication succeeded; no message was submitted and incoming feedback must be checked separately.'}
    except (MailConfigurationError, OSError, smtplib.SMTPException, httpx.HTTPError, ValueError):
        return {'connected': False, 'sender': TEST_FROM, 'submission_tested': False, 'feedback_connected': False,
                'note': 'Mailbox connection failed; verify configuration, authentication and provider permission. No message was sent.'}


def parse_feedback(raw, *, uid=None, uidvalidity=None, headers_only=False):
    """Return correlation metadata only; caller must match ledger ID + recipient.

    An authenticated mailbox is not proof that a notification itself is genuine.
    This function never changes delivery/suppression state or returns mail bodies.
    """
    if not isinstance(raw, bytes) or len(raw) > MAX_FEEDBACK_BYTES:
        raise MailConfigurationError('Feedback message exceeds the bounded parse size.')
    message = BytesParser(policy=policy.default).parsebytes(raw, headersonly=headers_only)
    notification_id = str(message.get('Message-ID') or '')
    base = {'notification_message_id': notification_id, 'uid': uid, 'uidvalidity': uidvalidity,
            'requires_ledger_match': True, 'notification_authenticated': False}
    events = []
    is_dsn = message.get_content_type() == 'message/delivery-status' or (message.get_content_type() == 'multipart/report' and message.get_param('report-type') == 'delivery-status')
    if is_dsn and not headers_only:
        original_ids = set(MID.findall(str(message.get('In-Reply-To') or '')))
        envelope_id = None; recipient_blocks = []
        for part in message.walk():
            if part.get_content_type() == 'message/delivery-status':
                for block in part.get_payload() if isinstance(part.get_payload(), list) else []:
                    envelope_id = block.get('Original-Envelope-Id') or envelope_id
                    original_ids.update(MID.findall(str(block.get('Original-Message-ID') or '')))
                    if block.get('Final-Recipient'):
                        recipient_blocks.append(block)
            elif part.get_content_type() in ('message/rfc822', 'text/rfc822-headers'):
                content = part.get_payload()
                if isinstance(content, list):
                    for original in content:
                        original_ids.update(MID.findall(str(original.get('Message-ID') or '')))
                else:
                    value = part.get_payload(decode=True)
                    if isinstance(value, bytes):
                        original = BytesParser(policy=policy.default).parsebytes(value, headersonly=True)
                        original_ids.update(MID.findall(str(original.get('Message-ID') or '')))
        for block in recipient_blocks:
            recipient = str(block['Final-Recipient']).split(';', 1)[-1].strip()
            status_code = str(block.get('Status') or '')
            diagnostic = _diagnostic(block.get('Diagnostic-Code') or '')
            failure = classify_failure(550 if status_code.startswith('5') else 450 if status_code.startswith('4') else 250,
                                       status_code + ' ' + diagnostic, 'dsn')
            action = str(block.get('Action') or '').casefold()
            classification = 'delivered' if action == 'delivered' and status_code.startswith('2.') else failure['reason_code'] if action in ('failed', 'delayed') else 'dsn_requires_review'
            event = {**base, 'kind': 'dsn', 'original_message_ids': sorted(original_ids), 'original_envelope_id': envelope_id,
                     'recipient': recipient, 'action': action, 'status': status_code, 'diagnostic': diagnostic, 'classification': classification,
                     'permanent_invalid': failure['permanent_invalid'] if action == 'failed' else False}
            event['event_key'] = hashlib.sha256(json.dumps(event, sort_keys=True).encode()).hexdigest()
            events.append(event)
    elif not is_dsn:
        references = list(dict.fromkeys(MID.findall(' '.join(str(message.get(name) or '') for name in ('In-Reply-To', 'References')))))
        if references:
            auto = str(message.get('Auto-Submitted') or 'no').casefold() != 'no' or bool(message.get('X-Autoreply') or message.get('X-Autorespond') or message.get('List-Id')) or str(message.get('Precedence') or '').casefold() in ('bulk', 'junk', 'list')
            event = {**base, 'kind': 'auto_reply' if auto else 'human_reply', 'original_message_ids': references,
                     'sender_addresses': [a for _, a in getaddresses(message.get_all('From') or [])],
                     'recipient_addresses': [a for _, a in getaddresses(message.get_all('To') or [])], 'classification': 'auto_reply' if auto else 'reply_pending_review'}
            event['event_key'] = hashlib.sha256(json.dumps(event, sort_keys=True).encode()).hexdigest(); events.append(event)
    return events


FEEDBACK_HEADERS = 'MESSAGE-ID IN-REPLY-TO REFERENCES FROM TO AUTO-SUBMITTED CONTENT-TYPE DATE PRECEDENCE X-AUTOREPLY X-AUTORESPOND LIST-ID'


def _imap_connect(config):
    require_mailbox_access(config)
    security = config.get('imap_security', 'tls'); host = config.get('imap_host'); username = config.get('imap_username')
    if security not in ('tls', 'starttls') or not host or not username or not config.get('imap_folder'):
        raise MailConfigurationError('TLS IMAP host, username and one explicit feedback folder are required.')
    _identity_authorized([username], config)
    class BoundedSSL(imaplib.IMAP4_SSL):
        def read(self, size):
            if size > MAX_FEEDBACK_BYTES:
                raise imaplib.IMAP4.abort('Feedback literal exceeds size budget.')
            return super().read(size)
    class BoundedPlain(imaplib.IMAP4):
        def read(self, size):
            if size > MAX_FEEDBACK_BYTES:
                raise imaplib.IMAP4.abort('Feedback literal exceeds size budget.')
            return super().read(size)
    connection = BoundedSSL(host, int(config.get('imap_port', 993)), ssl_context=_tls_context(config), timeout=30) if security == 'tls' else BoundedPlain(host, int(config.get('imap_port', 143)), timeout=30)
    try:
        if security == 'starttls':
            connection.starttls(ssl_context=_tls_context(config))
        mode = config.get('imap_auth_mode', 'password')
        if mode == 'password':
            secret = load_secret(config.get('imap_credential_file'), config.get('key_file'))
            if not secret.get('password'):
                raise MailConfigurationError('Encrypted IMAP password is missing.')
            connection.login(username, secret['password'])
        elif mode == 'xoauth2':
            token = access_token(config, 'imap')
            connection.authenticate('XOAUTH2', lambda challenge: f'user={username}\x01auth=Bearer {token}\x01\x01'.encode())
        else:
            raise MailConfigurationError('Unsupported IMAP authentication mode.')
        return connection
    except Exception:
        connection.shutdown(); raise


def fetch_feedback(config, after_uid=0, limit=50, expected_uidvalidity=None):
    """Only configured folder, read-only; replies use headers, DSNs bounded MIME."""
    require_mailbox_access(config)
    if config.get('transport', 'smtp') in ('graph', 'microsoft_graph'):
        return _graph_feedback(config, after_uid, limit)
    if not isinstance(after_uid, int) or after_uid < 0 or not 1 <= limit <= 100:
        raise MailConfigurationError('Invalid bounded feedback cursor/limit.')
    folder = config.get('imap_folder')
    if not isinstance(folder, str) or not folder or len(folder) > 200 or any(ord(c) < 32 for c in folder):
        raise MailConfigurationError('One explicit IMAP feedback folder is required.')
    connection = _imap_connect(config)
    try:
        status, _ = connection.select('"' + folder.replace('\\', '\\\\').replace('"', '\\"') + '"', readonly=True)
        if status != 'OK':
            raise MailConfigurationError('Configured IMAP feedback folder cannot be selected.')
        response = connection.response('UIDVALIDITY')[1]
        validity = (response[0].decode() if response and response[0] else None)
        if expected_uidvalidity is not None and str(expected_uidvalidity) != validity:
            raise MailConfigurationError('IMAP UIDVALIDITY changed; reconcile feedback cursor before polling.')
        status, data = connection.uid('search', None, 'UID ' + str(after_uid + 1) + ':*')
        if status != 'OK':
            raise MailConfigurationError('Feedback folder UID search failed.')
        ids = sorted(int(value) for value in (data[0] or b'').split() if value.isdigit() and int(value) > after_uid)[:limit]
        events = []; skipped = 0; cursor = after_uid
        for uid in ids:
            status, response = connection.uid('fetch', str(uid), '(RFC822.SIZE BODY.PEEK[HEADER.FIELDS (' + FEEDBACK_HEADERS + ')])')
            literal = next((part for part in response if isinstance(part, tuple)), None)
            if status != 'OK' or not literal:
                raise MailConfigurationError('Feedback header fetch failed; cursor not advanced.')
            header = literal[1]; found = re.search(br'RFC822.SIZE (\d+)', literal[0]); size = int(found.group(1)) if found else MAX_FEEDBACK_BYTES + 1
            message = BytesParser(policy=policy.default).parsebytes(header, headersonly=True)
            is_dsn = message.get_content_type() == 'message/delivery-status' or (message.get_content_type() == 'multipart/report' and message.get_param('report-type') == 'delivery-status')
            if is_dsn and size <= MAX_FEEDBACK_BYTES:
                status, response = connection.uid('fetch', str(uid), '(BODY.PEEK[])')
                content = next((part[1] for part in response if isinstance(part, tuple)), None)
                if status != 'OK' or content is None:
                    raise MailConfigurationError('Bounded DSN fetch failed; cursor not advanced.')
                events.extend(parse_feedback(content, uid=uid, uidvalidity=validity))
            elif is_dsn:
                skipped += 1
            else:
                events.extend(parse_feedback(header, uid=uid, uidvalidity=validity, headers_only=True))
            cursor = uid
        return {'connected': True, 'events': events, 'last_uid': cursor, 'uidvalidity': validity, 'folder': folder,
                'scanned_headers': len(ids), 'oversized_dsns_skipped': skipped, 'note': 'Notifications require ledger/recipient matching; mailbox access alone does not authenticate their claims.'}
    finally:
        try:
            connection.logout()
        except (OSError, imaplib.IMAP4.error):
            connection.shutdown()


def _graph_feedback(config, after, limit):
    require_mailbox_access(config)
    folder = config.get('graph_folder_id')
    if not isinstance(folder, str) or not folder or len(folder) > 500 or not 1 <= limit <= 100:
        raise MailConfigurationError('One explicit Microsoft Graph feedback folder ID is required.')
    endpoint = GRAPH + '/me/mailFolders/' + quote(folder, safe='') + '/messages'
    next_url = None
    if isinstance(after,str) and after.startswith('{') and len(after)<8192:
        try:
            cursor_data=json.loads(after);next_url=cursor_data['next_url'];after=cursor_data.get('watermark')
            parsed=urlsplit(next_url);expected=urlsplit(endpoint)
            if parsed.scheme!='https' or parsed.hostname!='graph.microsoft.com' or parsed.port not in (None,443) or parsed.username or parsed.password or parsed.path!=expected.path:
                raise ValueError()
        except (ValueError,TypeError,KeyError):
            raise MailConfigurationError('Graph feedback pagination is not within the configured provider folder.')
    # A bounded page cursor is pinned to this Graph folder; never follow an
    # arbitrary URL or drop same-timestamp records at a page boundary.
    if after not in (0, None, '') and not re.fullmatch(r'\d{4}-\d\d-\d\dT[\d:.]+Z', str(after)):
        raise MailConfigurationError('Invalid Graph feedback date cursor.')
    with _graph_client(access_token(config, 'graph')) as client:
        _graph_identity(client, config)
        params = {'$top': str(limit), '$select': 'id,internetMessageHeaders,receivedDateTime', '$orderby': 'receivedDateTime asc'}
        if after:
            params['$filter'] = 'receivedDateTime ge ' + str(after)
        response = client.get(next_url or endpoint, params=None if next_url else params)
        if response.status_code != 200:
            raise MailConfigurationError('Microsoft Graph feedback folder read failed; Mail.Read permission and folder access are required.')
        events = []; cursor = after; skipped = 0
        for item in response.json().get('value') or []:
            header = ''.join(str(h.get('name')) + ': ' + str(h.get('value')).replace('\r', ' ').replace('\n', ' ') + '\r\n' for h in item.get('internetMessageHeaders') or [] if str(h.get('name') or '').upper() in FEEDBACK_HEADERS.split()).encode()
            parsed = BytesParser(policy=policy.default).parsebytes(header, headersonly=True)
            dsn = parsed.get_content_type() == 'multipart/report' and parsed.get_param('report-type') == 'delivery-status'
            if dsn:
                with client.stream('GET', endpoint + '/' + quote(item['id'], safe='') + '/$value') as stream:
                    if stream.status_code != 200:
                        raise MailConfigurationError('Microsoft Graph DSN fetch failed.')
                    chunks = []; size = 0
                    for chunk in stream.iter_bytes():
                        size += len(chunk)
                        if size > MAX_FEEDBACK_BYTES:
                            skipped += 1; chunks = []; break
                        chunks.append(chunk)
                    if chunks:
                        events.extend(parse_feedback(b''.join(chunks), uid=item['id'], uidvalidity=folder))
            else:
                events.extend(parse_feedback(header, uid=item['id'], uidvalidity=folder, headers_only=True))
            cursor = item.get('receivedDateTime') or cursor
        next_page=response.json().get('@odata.nextLink')
        if next_page:
            parsed=urlsplit(next_page);expected=urlsplit(endpoint)
            if parsed.scheme!='https' or parsed.hostname!='graph.microsoft.com' or parsed.port not in (None,443) or parsed.username or parsed.password or parsed.path!=expected.path or len(next_page)>7000:
                raise MailConfigurationError('Graph returned pagination outside the configured feedback folder.')
        output_cursor=json.dumps({'next_url':next_page,'watermark':cursor},sort_keys=True) if next_page else cursor
        return {'connected': True, 'events': events, 'last_uid': output_cursor, 'uidvalidity': folder, 'folder': folder,
                'scanned_headers': len(response.json().get('value') or []), 'oversized_dsns_skipped': skipped,
                'more_available': bool(response.json().get('@odata.nextLink')), 'note': 'Inclusive watermark can repeat events; event_key and ledger correlation must be idempotent. Inbox receipt remains unknown without reliable matched evidence.'}
