"""Offline tests of the actual standalone OAuth helper; no sign-in is started."""
import importlib.util
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location('companyscout_connect_mailbox', Path(__file__).resolve().parents[1] / 'connect-mailbox.py')
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)


@pytest.mark.parametrize('uri', [
    'https://login.microsoft.com/device',
    'https://microsoft.com/devicelogin',
    'https://www.microsoft.com/devicelogin',
    'https://login.microsoftonline.com/common/oauth2/deviceauth',
    'https://login.microsoft.com:443/device'])
def test_current_and_existing_microsoft_verification_pages_are_accepted(uri):
    assert helper.validate_verification_uri(uri) == uri


@pytest.mark.parametrize('uri', [
    None, '', 'http://login.microsoft.com/device',
    'https://login.microsoft.com.attacker.invalid/device',
    'https://microsoft.com.attacker.invalid/devicelogin',
    'https://attacker.invalid/device',
    'https://user:password@login.microsoft.com/device',
    'https://user@login.microsoft.com/device',
    'https://login.microsoft.com:444/device',
    'https://login.microsoft.com:invalid/device',
    'https://login.microsoft.com/device#unexpected',
    'https://login.microsoft.com\\@attacker.invalid/device',
    'https://login.microsoft.com/device\r\nInjected: header',
    ' https://login.microsoft.com/device'])
def test_malformed_or_untrusted_verification_pages_are_rejected(uri):
    with pytest.raises(helper.MailConfigurationError):
        helper.validate_verification_uri(uri)


@pytest.mark.parametrize('authorization', [False, None, 'true', 1])
def test_connection_requires_new_explicit_authorization_before_any_io(monkeypatch, authorization):
    def forbidden(*args, **kwargs):
        pytest.fail('Disconnected helper must not access paths, providers, or secret storage.')
    monkeypatch.setattr(helper.httpx, 'Client', forbidden)
    monkeypatch.setattr(helper, 'Path', forbidden)
    monkeypatch.setattr(helper, 'store_secret', forbidden)
    with pytest.raises(helper.MailConfigurationError, match='new explicit user instruction'):
        helper.connect('unused-client', 'unused-tenant', 'unused-file', 'unused-key',
                       new_user_authorization=authorization)


def test_connection_defaults_to_disconnected_before_io(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('Default helper invocation must not start authentication.')
    monkeypatch.setattr(helper.httpx, 'Client', forbidden)
    monkeypatch.setattr(helper, 'Path', forbidden)
    with pytest.raises(helper.MailConfigurationError, match='new explicit user instruction'):
        helper.connect('unused-client', 'unused-tenant', 'unused-file', 'unused-key')


def test_cli_without_new_authorization_refuses_before_authentication(monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        pytest.fail('CLI must not start authentication without new authorization.')
    monkeypatch.setattr(helper.httpx, 'Client', forbidden)
    monkeypatch.setattr(helper, 'Path', forbidden)
    monkeypatch.setattr(helper.sys, 'argv', ['connect-mailbox.py', '--client-id', 'unused',
                                          '--credential-file', 'unused', '--key-file', 'unused'])
    assert helper.main() == 1
    assert 'not completed' in capsys.readouterr().err
