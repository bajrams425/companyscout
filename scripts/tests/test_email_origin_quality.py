import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from email_origin_quality import syntax_check, evidence_url_key, overall_classification


class EmailOriginQualityTests(unittest.TestCase):
    def row(self, **kw):
        values = dict(syntax_valid=True, dns_status='mx_with_resolving_host', generated=False,
                      attribution_supported=True, company_role_supported=True, conflict=False,
                      source_urls=['https://example.de/team/'])
        values.update(kw)
        return overall_classification(**values)

    def test_valid_conventional_addresses(self):
        for value in ('first.last@example.de', "o'brian+work@example.com", 'first_last@sub.example.de'):
            self.assertTrue(syntax_check(value), value)

    def test_bad_syntax_and_header_injection(self):
        for value in ('a..b@example.de', '.a@example.de', 'a@-example.de', 'a@@example.de',
                      'a@example.de\r\nBcc:x@example.de', 'a@localhost', 'mailto:a@example.de'):
            self.assertFalse(syntax_check(value), value)

    def test_dns_alone_cannot_establish_person(self):
        self.assertEqual(self.row(attribution_supported=False), 'Uncertain or conflicting')

    def test_person_without_supported_employer_or_role(self):
        self.assertEqual(self.row(company_role_supported=False), 'Uncertain or conflicting')

    def test_named_address_with_conflicting_source(self):
        self.assertEqual(self.row(conflict=True), 'Uncertain or conflicting')

    def test_repeated_retrieval_not_corroboration(self):
        self.assertEqual(self.row(source_urls=['http://www.example.de/team#x', 'https://example.de/team/?utm_source=a']),
                         'Publicly attributed, single source')

    def test_distinct_person_page_corroboration(self):
        self.assertEqual(self.row(source_urls=['https://example.de/team', 'https://example.de/people/jane']),
                         'Publicly attributed and corroborated')

    def test_null_mx_is_not_mail_service(self):
        self.assertEqual(self.row(dns_status='null_mx_no_mail_service'), 'Invalid format or domain configuration')

    def test_nxdomain_invalid_configuration(self):
        self.assertEqual(self.row(dns_status='domain_nxdomain'), 'Invalid format or domain configuration')

    def test_transient_dns_is_unknown_not_invalid(self):
        self.assertEqual(self.row(dns_status='uncertain_dns_check_incomplete'), 'Uncertain or conflicting')

    def test_implicit_mx_can_be_routing_config_not_mailbox_proof(self):
        self.assertEqual(self.row(dns_status='implicit_mx_address_only'), 'Publicly attributed, single source')

    def test_dns_does_not_verify_generated_suggestion(self):
        self.assertEqual(self.row(generated=True), 'Generated, unverified')

    def test_unknown_person_proof_not_true(self):
        self.assertEqual(self.row(attribution_supported=None), 'Uncertain or conflicting')

    def test_missing_evidence_cannot_be_published(self):
        self.assertEqual(self.row(source_urls=[]), 'Uncertain or conflicting')

    def test_unsupported_international_mailbox_is_unknown_not_invalid(self):
        self.assertIsNone(syntax_check('müller@example.de'))
        self.assertEqual(self.row(syntax_valid=None), 'Uncertain or conflicting')

    def test_evidence_urls_preserve_nontracking_ids(self):
        self.assertNotEqual(evidence_url_key('https://example.de/person?id=1'), evidence_url_key('https://example.de/person?id=2'))


if __name__ == '__main__':
    unittest.main()
