"""Pure, conservative audit helpers. No DNS, HTTP, mailbox or database operations."""
from email.headerregistry import Address
from email.errors import HeaderParseError
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

INVALID_DNS = {'null_mx_no_mail_service', 'domain_nxdomain', 'mx_hosts_without_address', 'no_mx_or_address'}
SUITABLE_DNS = {'mx_with_resolving_host', 'implicit_mx_address_only'}


def syntax_check(email):
    """Validate conventional ASCII addr-spec; Unicode mailbox capability stays unknown."""
    if not isinstance(email, str) or email != email.strip() or len(email) > 254 or any(ord(c) < 33 for c in email):
        return False
    if not email.isascii():
        return None  # SMTPUTF8/IDNA input is outside this conventional-ASCII audit.
    try:
        parsed = Address(addr_spec=email)
        local, domain = parsed.username, parsed.domain
        if not local or not domain or len(local.encode('utf-8')) > 64:
            return False
        if parsed.display_name or email.count('@') != 1 or email.startswith(('mailto:', '<')):
            return False
        labels = domain.split('.')
        return len(labels) > 1 and all(re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?', s) for s in labels)
    except (ValueError, IndexError, HeaderParseError):
        return False


def evidence_url_key(url):
    """Repeated retrievals/fragments/tracking links do not create corroboration."""
    p = urlsplit(url)
    if p.scheme not in ('http', 'https') or not p.hostname or p.username or p.password:
        raise ValueError('Evidence must be a credential-free HTTP(S) source URL.')
    query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
             if not k.lower().startswith('utm_') and k.lower() not in ('gclid', 'fbclid')]
    # HTTP/HTTPS and www variants of one page are a single publication for this audit.
    return urlunsplit(('https', p.hostname.lower().removeprefix('www.'), p.path.rstrip('/') or '/', urlencode(sorted(query)), ''))


def overall_classification(*, syntax_valid, dns_status, generated, attribution_supported,
                           company_role_supported, conflict, source_urls):
    if syntax_valid is False or dns_status in INVALID_DNS:
        return 'Invalid format or domain configuration'
    if syntax_valid is not True:
        return 'Uncertain or conflicting'
    if generated is True:
        return 'Generated, unverified'
    if dns_status not in SUITABLE_DNS or conflict or attribution_supported is not True or company_role_supported is not True:
        return 'Uncertain or conflicting'
    urls = {evidence_url_key(url) for url in source_urls}
    if not urls:
        return 'Uncertain or conflicting'
    return 'Publicly attributed and corroborated' if len(urls) > 1 else 'Publicly attributed, single source'
