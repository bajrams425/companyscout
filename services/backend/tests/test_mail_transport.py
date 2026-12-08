"""Offline TLS sink/provider fixtures only. No test can contact a real mailbox."""
import base64
from datetime import datetime, timedelta, timezone
from email import policy
from email.parser import BytesParser
import hashlib
import ipaddress
import json
import os
import socketserver
import ssl
import threading
import time

from cryptography import x509
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
import httpx
import pytest

from app import mail_transport as mail
from app.config import settings


@pytest.fixture(autouse=True)
def enable_controlled_offline_transport(monkeypatch):
    """Only this module's loopback sinks and mocked provider calls may run.

    The separate disconnect-lock regressions retain the production default OFF.
    """
    monkeypatch.setattr(settings, 'outreach_outbound_delivery_enabled', True)
    monkeypatch.setattr(settings, 'outreach_automatic_delivery_enabled', True)
    monkeypatch.setattr(settings, 'outreach_mailbox_access_enabled', True)


@pytest.fixture
def encrypted(tmp_path):
    key = tmp_path / 'encryption.key'; key.write_bytes(Fernet.generate_key()); key.chmod(0o600)
    credentials = tmp_path / 'credentials.fernet'
    mail.store_secret({'password': 'OFFLINE secret password'}, credentials, key)
    return {'key_file': str(key), 'smtp_credential_file': str(credentials), 'imap_credential_file': str(credentials), 'graph_credential_file': str(credentials)}


@pytest.fixture
def tls_certificate(tmp_path):
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost')])
    now = datetime.now(timezone.utc)
    certificate = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(private.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(minutes=1)).not_valid_after(now + timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost'), x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]), critical=False)
        .sign(private, hashes.SHA256()))
    cert = tmp_path / 'test.crt'; key = tmp_path / 'test.key'
    cert.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    key.write_bytes(private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); context.load_cert_chain(cert, key)
    return cert, context


@pytest.fixture
def smtp_sink(encrypted, tls_certificate):
    servers = []
    def start(*, rcpt='250 2.1.5 Recipient accepted', data='354 Continue', final='250 2.0.0 queued OFFLINE-123', disconnect=False, auth='235 2.7.0 Authenticated', security='tls'):
        cert, context = tls_certificate
        state = {'commands': [], 'messages': []}
        class Server(socketserver.ThreadingTCPServer):
            allow_reuse_address = True; daemon_threads = True
            def get_request(self):
                stream, address = super().get_request()
                return (context.wrap_socket(stream, server_side=True) if security == 'tls' else stream), address
        class Handler(socketserver.StreamRequestHandler):
            def reply(self, value):
                self.wfile.write(value.encode() + b'\r\n'); self.wfile.flush()
            def handle(self):
                self.reply('220 OFFLINE controlled SMTP')
                while True:
                    line = self.rfile.readline()
                    if not line:
                        return
                    command = line.decode().rstrip('\r\n'); verb = command.split(' ', 1)[0].upper()
                    state['commands'].append(verb)  # Never retain authentication material.
                    if verb in ('EHLO', 'HELO'):
                        self.reply('250-OFFLINE\r\n250-STARTTLS\r\n250 AUTH PLAIN LOGIN XOAUTH2')
                    elif verb == 'STARTTLS':
                        self.reply('220 Begin TLS')
                        self.connection = context.wrap_socket(self.connection, server_side=True)
                        self.rfile = self.connection.makefile('rb'); self.wfile = self.connection.makefile('wb')
                    elif verb == 'AUTH':
                        self.reply(auth)
                    elif verb == 'MAIL':
                        self.reply('250 2.1.0 Sender accepted')
                    elif verb == 'RCPT':
                        self.reply(rcpt)
                    elif verb == 'DATA':
                        self.reply(data)
                        if not data.startswith('354'):
                            continue
                        content = []
                        while True:
                            value = self.rfile.readline()
                            if value == b'.\r\n' or not value:
                                break
                            content.append(value[1:] if value.startswith(b'..') else value)
                        state['messages'].append(b''.join(content))
                        if disconnect:
                            return
                        self.reply(final)
                    elif verb == 'QUIT':
                        self.reply('221 Bye'); return
                    else:
                        self.reply('250 OK')
        server = Server(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start(); servers.append((server, thread))
        config = {**encrypted, 'transport': 'smtp', 'smtp_host': '127.0.0.1', 'smtp_port': server.server_address[1],
                  'smtp_security': security, 'smtp_username': mail.TEST_FROM, 'ca_file': str(cert), 'timeout_seconds': 2,
                  'mailbox_disconnected': False}
        return config, state
    yield start
    for server, thread in servers:
        server.shutdown(); server.server_close(); thread.join(timeout=3)


def frozen():
    return mail.build_frozen_message({'from_address': mail.TEST_FROM, 'to_address': mail.TEST_TO,
        'message_id': '<offline-stable-message@companyscout.example>', 'subject': 'CompanyScout OFFLINE test',
        'text_body': 'Offline only.\n.leading dot\nStop: http://localhost:3100/unsubscribe/opaque',
        'html_body': '<p>Offline only.</p><a href="http://localhost:3100/unsubscribe/opaque">Stop sending offers</a>'})


@pytest.mark.parametrize('security', ['tls', 'starttls'])
def test_actual_authenticated_tls_smtp_requires_final_data_acknowledgement(smtp_sink, security):
    config, state = smtp_sink(security=security)
    connection = mail.test_connection(config)
    assert connection['connected'] and not connection['submission_tested'] and 'RCPT' not in state['commands']
    message = frozen(); result = mail.submit_message(message, config)
    assert result['state'] == 'accepted' and result['accepted'] and result['delivery_status'] == 'unknown'
    assert result['submission_evidence']['stage'] == 'final_DATA_response' and result['smtp_code'] == 250
    assert len(state['messages']) == 1 and state['messages'][0] == base64.b64decode(message['raw_b64'])
    assert state['commands'].count('RCPT') == 1 and 'AUTH' in state['commands']


@pytest.mark.parametrize('response,reason,invalid,state', [
    ('550 5.1.1 No such mailbox', 'invalid_email', True, 'rejected'),
    ('550 Mailbox unavailable', 'recipient_rejected', False, 'rejected'),
    ('550 5.7.1 DMARC provider policy', 'sender_failure', False, 'rejected'),
    ('450 4.2.2 Mailbox full', 'temporary_failure', False, 'deferred')])
def test_actual_rcpt_rejection_classifies_enhanced_codes_not_bare_550(smtp_sink, response, reason, invalid, state):
    config, captured = smtp_sink(rcpt=response)
    result = mail.submit_message(frozen(), config)
    assert result['state'] == state and result['reason_code'] == reason and result['permanent_invalid'] is invalid
    assert not result['accepted'] and not captured['messages'] and 'DATA' not in captured['commands']


def test_rcpt_acceptance_without_data_acceptance_never_counts_as_accepted(smtp_sink):
    config, state = smtp_sink(data='451 4.3.0 Temporarily unavailable')
    result = mail.submit_message(frozen(), config)
    assert result['state'] == 'deferred' and not result['accepted'] and not state['messages']


def test_disconnect_after_data_is_unknown_and_reservation_must_be_held(smtp_sink):
    config, state = smtp_sink(disconnect=True)
    result = mail.submit_message(frozen(), config)
    assert len(state['messages']) == 1 and result['state'] == 'unknown_outcome' and result['hold_reservation']
    assert not result['accepted'] and state['commands'].count('DATA') == 1


def test_final_data_policy_rejection_and_auth_failure_are_not_invalid_recipients(smtp_sink):
    config, _ = smtp_sink(final='550 5.7.1 Content policy')
    result = mail.submit_message(frozen(), config)
    assert result['reason_code'] == 'sender_failure' and not result['permanent_invalid'] and not result['accepted']
    config, state = smtp_sink(auth='535 5.7.8 Login refused')
    result = mail.submit_message(frozen(), config)
    assert result['reason_code'] == 'sender_failure' and 'RCPT' not in state['commands']


def test_smtp_xoauth2_uses_encrypted_token_and_unsupported_mode_stays_disconnected(smtp_sink):
    config,state=smtp_sink()
    mail.store_secret({'access_token':'OFFLINE-OAuth-token','expires_at':time.time()+3600},config['smtp_credential_file'],config['key_file'])
    config['smtp_auth_mode']='xoauth2'
    assert mail.submit_message(frozen(),config)['state']=='accepted' and 'AUTH' in state['commands']
    config['smtp_security']='plaintext'
    assert not mail.test_connection(config)['connected']
    assert mail.submit_message(frozen(),config)['reason_code']=='sender_configuration'


@pytest.mark.parametrize('change', ['envelope_to', 'envelope_from', 'to', 'from', 'cc', 'bcc', 'resent', 'hash', 'message_id','line_endings'])
def test_final_boundary_blocks_every_nonallowlisted_envelope_or_header_before_connect(monkeypatch, change):
    message = frozen(); parsed = BytesParser(policy=policy.SMTP).parsebytes(base64.b64decode(message['raw_b64']))
    if change == 'envelope_to': message['envelope_to'].append('other@example.invalid')
    elif change == 'envelope_from': message['envelope_from'] = 'other@example.invalid'
    elif change in ('to', 'from'): parsed.replace_header(change, 'other@example.invalid')
    elif change == 'cc': parsed['Cc'] = mail.TEST_TO  # Even a duplicate authorised address is forbidden CC.
    elif change == 'bcc': parsed['Bcc'] = 'other@example.invalid'
    elif change == 'resent': parsed['Resent-To'] = 'other@example.invalid'
    elif change == 'hash': message['sha256'] = '0' * 64
    elif change=='line_endings':
        raw=base64.b64decode(message['raw_b64']).replace(b'\r\n',b'\n');message['raw_b64']=base64.b64encode(raw).decode();message['sha256']=hashlib.sha256(raw).hexdigest()
    else: message['message_id'] = '<different@example.invalid>'
    if change in ('to', 'from', 'cc', 'bcc', 'resent'):
        raw = parsed.as_bytes(); message['raw_b64'] = base64.b64encode(raw).decode(); message['sha256'] = hashlib.sha256(raw).hexdigest()
    monkeypatch.setattr(mail, '_smtp_connect', lambda config: pytest.fail('Disallowed recipient reached SMTP connection'))
    with pytest.raises(mail.MailConfigurationError): mail.submit_message(message, {})


def test_frozen_and_runtime_both_require_explicit_nontest_mode_and_parent_body_aliases(monkeypatch):
    payload={'from_email':'sender@example.invalid','to_email':'person@example.invalid','message_id':'<offline@example.invalid>',
             'subject':'OFFLINE only','text':'Actual reviewed plain body','html':'<p>Actual reviewed HTML body</p>',
             'date':'2026-11-19T12:00:00+00:00','test_mode':False}
    message=mail.build_frozen_message(payload)
    parsed=BytesParser(policy=policy.default).parsebytes(base64.b64decode(message['raw_b64']))
    assert parsed.get_body(preferencelist=('plain',)).get_content().strip()=='Actual reviewed plain body'
    assert 'Actual reviewed HTML body' in parsed.get_body(preferencelist=('html',)).get_content()
    assert parsed['Date'].datetime.year==2026
    with pytest.raises(mail.MailConfigurationError): mail.submit_message(message,{})
    with pytest.raises(mail.MailConfigurationError): mail.submit_message(frozen(),{'test_mode':False,'from_email':'sender@example.invalid'})
    captured=[]
    monkeypatch.setattr(mail,'_smtp_submit',lambda frozen,raw,config:captured.append(config) or {'state':'accepted','accepted':True})
    assert mail.submit_message(message,{'test_mode':False,'from_email':'sender@example.invalid'})['state']=='accepted'
    assert captured[0]['test_mode'] is False


def test_identity_and_encrypted_secret_files_fail_closed(encrypted, tmp_path):
    secret_path = encrypted['smtp_credential_file']
    assert b'OFFLINE secret password' not in open(secret_path, 'rb').read()
    assert mail.load_secret(secret_path, encrypted['key_file'])['password'] == 'OFFLINE secret password'
    wrong = tmp_path / 'wrong.key'; wrong.write_bytes(Fernet.generate_key()); wrong.chmod(0o600)
    with pytest.raises(mail.MailConfigurationError): mail.load_secret(secret_path, wrong)
    with pytest.raises(mail.MailConfigurationError): mail._identity_authorized(['different@example.invalid'], {})
    with pytest.raises(mail.MailConfigurationError): mail._identity_authorized(['different@example.invalid'], {'authorized_from': [{'address': mail.TEST_FROM}]})
    mail._identity_authorized(['different@example.invalid'], {'authorized_from': [{'address': mail.TEST_FROM, 'authorization_reference': 'OFFLINE reviewed provider alias', 'reviewed_by': 'fixture-admin', 'reviewed_at': '2026-11-19'}]})
    if os.name != 'nt':
        os.chmod(secret_path, 0o644)
        with pytest.raises(mail.MailConfigurationError): mail.load_secret(secret_path, encrypted['key_file'])


@pytest.fixture
def graph_config(encrypted):
    mail.store_secret({'access_token': 'OFFLINE-access-token', 'refresh_token': 'OFFLINE-refresh-token', 'expires_at': time.time() + 3600}, encrypted['graph_credential_file'], encrypted['key_file'])
    return {**encrypted, 'transport': 'graph', 'oauth_tenant': 'organizations', 'oauth_client_id': 'OFFLINE-client-id', 'graph_folder_id': 'dedicated-feedback-folder', 'mailbox_disconnected': False}


@pytest.mark.parametrize('status,expected', [(202, 'accepted'), (429, 'deferred'), (403, 'rejected'), (503, 'unknown_outcome')])
def test_graph_mime_submission_identity_and_actual_response_semantics(monkeypatch, graph_config, status, expected):
    requests = []; message = frozen()
    def provider(request):
        requests.append(request)
        if request.url.path.endswith('/me'):
            return httpx.Response(200, json={'mail': mail.TEST_FROM, 'userPrincipalName': mail.TEST_FROM, 'id': 'OFFLINE-user'})
        assert request.url.path == '/v1.0/me/sendMail' and request.method == 'POST'
        assert base64.b64decode(request.content) == base64.b64decode(message['raw_b64'])
        return httpx.Response(status, headers={'request-id': 'OFFLINE-submission', 'retry-after': '60'})
    monkeypatch.setattr(mail, '_graph_client', lambda token: httpx.Client(transport=httpx.MockTransport(provider)))
    result = mail.submit_message(message, graph_config)
    assert result['state'] == expected and result['delivery_status'] == 'unknown'
    assert len(requests) == 2 and result['accepted'] is (status == 202)
    if status == 202: assert result['submission_evidence']['request_id'] == 'OFFLINE-submission'


def test_graph_lost_response_does_not_allow_blind_retry(monkeypatch, graph_config):
    def provider(request):
        if request.method == 'GET': return httpx.Response(200, json={'mail': mail.TEST_FROM})
        raise httpx.ReadTimeout('OFFLINE response loss', request=request)
    monkeypatch.setattr(mail, '_graph_client', lambda token: httpx.Client(transport=httpx.MockTransport(provider)))
    result = mail.submit_message(frozen(), graph_config)
    assert result['state'] == 'unknown_outcome' and result['hold_reservation'] and not result['accepted']


def test_real_refresh_code_rotates_ciphertext_without_exposing_tokens(monkeypatch, graph_config):
    mail.store_secret({'access_token': 'expired', 'refresh_token': 'OFFLINE-old-refresh', 'expires_at': 1}, graph_config['graph_credential_file'], graph_config['key_file'])
    client_class = httpx.Client
    def provider(request):
        assert request.url.host == 'login.microsoftonline.com' and request.url.path.endswith('/token')
        assert b'grant_type=refresh_token' in request.content
        return httpx.Response(200, json={'access_token': 'OFFLINE-new-access', 'refresh_token': 'OFFLINE-new-refresh', 'expires_in': 1800})
    monkeypatch.setattr(mail.httpx, 'Client', lambda **kwargs: client_class(transport=httpx.MockTransport(provider)))
    assert mail.access_token(graph_config) == 'OFFLINE-new-access'
    stored = mail.load_secret(graph_config['graph_credential_file'], graph_config['key_file'])
    assert stored['refresh_token'] == 'OFFLINE-new-refresh' and stored['expires_at'] > time.time()
    assert b'OFFLINE-new-refresh' not in open(graph_config['graph_credential_file'], 'rb').read()


def dsn(status='5.1.1', action='failed', recipient='bajrams415@gmail.com'):
    return (f'Message-ID: <OFFLINE-notification@example.invalid>\r\nContent-Type: multipart/report; report-type=delivery-status; boundary="offline"\r\n\r\n'
        '--offline\r\nContent-Type: text/plain\r\n\r\nPRIVATE_BODY_NOT_EXPORTED\r\n'
        '--offline\r\nContent-Type: message/delivery-status\r\n\r\nReporting-MTA: dns; example.invalid\r\nOriginal-Envelope-Id: OFFLINE-ledger-id\r\n\r\n'
        f'Final-Recipient: rfc822; {recipient}\r\nAction: {action}\r\nStatus: {status}\r\nDiagnostic-Code: smtp; {status} OFFLINE diagnostic\r\n\r\n'
        '--offline\r\nContent-Type: text/rfc822-headers\r\n\r\nMessage-ID: <offline-stable-message@companyscout.example>\r\nTo: bajrams415@gmail.com\r\n\r\n--offline--\r\n').encode()


@pytest.mark.parametrize('status,action,classification,invalid', [('5.1.1', 'failed', 'invalid_email', True), ('5.7.1', 'failed', 'sender_failure', False), ('4.2.2', 'delayed', 'temporary_failure', False), ('2.0.0', 'delivered', 'delivered', False)])
def test_dsn_metadata_is_correlatable_but_never_applies_untrusted_claims(status, action, classification, invalid):
    events = mail.parse_feedback(dsn(status, action), uid=4, uidvalidity='88')
    assert len(events) == 1
    event = events[0]
    assert event['classification'] == classification and event['permanent_invalid'] is invalid
    assert event['original_message_ids'] == ['<offline-stable-message@companyscout.example>']
    assert event['recipient'] == mail.TEST_TO and event['original_envelope_id'] == 'OFFLINE-ledger-id'
    assert event['requires_ledger_match'] and not event['notification_authenticated']
    assert 'PRIVATE_BODY_NOT_EXPORTED' not in json.dumps(event)
    assert events == mail.parse_feedback(dsn(status, action), uid=4, uidvalidity='88')


def test_replies_autoreplies_and_unrelated_mail_are_separate_and_body_never_returned():
    raw = b'Message-ID: <reply@example.invalid>\r\nFrom: bajrams415@gmail.com\r\nTo: b.sherifi@digitaldiamonds.agency\r\nIn-Reply-To: <offline-stable-message@companyscout.example>\r\n\r\nPRIVATE_BODY_NOT_EXPORTED'
    assert mail.parse_feedback(raw)[0]['kind'] == 'human_reply'
    assert mail.parse_feedback(b'Auto-Submitted: auto-replied\r\n' + raw)[0]['kind'] == 'auto_reply'
    assert 'PRIVATE_BODY_NOT_EXPORTED' not in json.dumps(mail.parse_feedback(raw))
    assert mail.parse_feedback(b'Subject: Undeliverable does not prove invalidity\r\n\r\nUnrelated message') == []
    with pytest.raises(mail.MailConfigurationError): mail.parse_feedback(b'x' * (mail.MAX_FEEDBACK_BYTES + 1))


def test_imap_only_configured_readonly_folder_fetches_dsn_bodies_and_reply_headers(monkeypatch):
    reply = b'From: bajrams415@gmail.com\r\nTo: b.sherifi@digitaldiamonds.agency\r\nIn-Reply-To: <offline-stable-message@companyscout.example>\r\n\r\n'
    content = {1: b'Subject: unrelated\r\n\r\n', 2: reply, 3: dsn()}; calls = []
    class Inbox:
        def select(self, folder, readonly): calls.append(('select', folder, readonly)); return 'OK', [b'3']
        def response(self, name): return name, [b'88']
        def uid(self, verb, *args):
            calls.append((verb, *args))
            if verb == 'search': return 'OK', [b'1 2 3']
            uid = int(args[0]); body = content[uid]
            if 'HEADER.FIELDS' in args[1]: body = body.split(b'\r\n\r\n', 1)[0] + b'\r\n\r\n'
            return 'OK', [(b'1 (RFC822.SIZE ' + str(len(content[uid])).encode(), body), b')']
        def logout(self): calls.append(('logout',))
    monkeypatch.setattr(mail, '_imap_connect', lambda config: Inbox())
    result = mail.fetch_feedback({'imap_folder': 'CompanyScout feedback'}, limit=3)
    assert calls[0] == ('select', '"CompanyScout feedback"', True)
    assert [e['kind'] for e in result['events']] == ['human_reply', 'dsn']
    body_fetches = [call for call in calls if call[0] == 'fetch' and call[-1] == '(BODY.PEEK[])']
    assert len(body_fetches) == 1 and body_fetches[0][1] == '3'
    assert result['last_uid'] == 3 and result['uidvalidity'] == '88'
    with pytest.raises(mail.MailConfigurationError): mail.fetch_feedback({'imap_folder': 'CompanyScout feedback'}, expected_uidvalidity='changed')


def test_graph_feedback_pagination_stays_inside_selected_folder_and_preserves_same_date_pages(monkeypatch,graph_config):
    calls=[];base=mail.GRAPH+'/me/mailFolders/dedicated-feedback-folder/messages'
    def provider(request):
        calls.append(str(request.url))
        if request.url.path.endswith('/me'):return httpx.Response(200,json={'mail':mail.TEST_FROM})
        if request.url.params.get('$skiptoken')=='next':return httpx.Response(200,json={'value':[]})
        return httpx.Response(200,json={'value':[{'id':'fixture-message','receivedDateTime':'2026-11-19T12:00:00Z',
            'internetMessageHeaders':[{'name':'From','value':mail.TEST_TO},{'name':'To','value':mail.TEST_FROM},
                {'name':'In-Reply-To','value':'<offline-stable-message@companyscout.example>'}]}],
            '@odata.nextLink':base+'?$skiptoken=next'})
    monkeypatch.setattr(mail,'_graph_client',lambda token:httpx.Client(transport=httpx.MockTransport(provider)))
    first=mail.fetch_feedback(graph_config,limit=1)
    assert first['events'][0]['kind']=='human_reply' and first['more_available']
    assert json.loads(first['last_uid'])['next_url']==base+'?$skiptoken=next'
    last=mail.fetch_feedback(graph_config,after_uid=first['last_uid'],limit=1)
    assert not last['events'] and not last['more_available'] and last['last_uid']=='2026-11-19T12:00:00Z'
    assert any('$skiptoken=next' in url for url in calls)
    bad=json.dumps({'next_url':'https://attacker.example.invalid/messages','watermark':'2026-11-19T12:00:00Z'})
    with pytest.raises(mail.MailConfigurationError):mail.fetch_feedback(graph_config,after_uid=bad)
