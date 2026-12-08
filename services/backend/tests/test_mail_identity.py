"""Mailbox comparison keys must not invent provider-specific aliases."""
from app.outreach import email_identity


def test_comparison_preserves_dots_plus_suffixes_and_unicode_local_parts():
    assert email_identity('Anna.Beispiel+sales@Company.Example') == 'anna.beispiel+sales@company.example'
    assert email_identity('anna.beispiel@company.example') != email_identity('annabeispiel@company.example')
    assert email_identity('anna+sales@company.example') != email_identity('anna@company.example')
    assert email_identity('groß@company.example') != email_identity('gross@company.example')
    assert email_identity('jörg@company.example') != email_identity('jorg@company.example')


def test_idna_domain_comparison_does_not_transliterate_mailbox():
    assert email_identity('JÖrg@münchen.example') == 'jÖrg@xn--mnchen-3ya.example'
