"""Untrusted website transport: DNS answers validated, socket bound to checked IP.

Original hostname remains in Host, TLS SNI and certificate validation. No proxies,
environment proxy settings, automatic redirects, or second DNS lookup are used.
"""
import http.client
import ipaddress
import socket
import ssl
from urllib.parse import urlsplit, urlunsplit


class FetchDenied(ValueError):
    pass


def normalize_url(value: str) -> str:
    value = value.strip()
    if '://' not in value:
        value = 'https://' + value
    p = urlsplit(value)
    if p.scheme not in ('http', 'https') or not p.hostname or p.username or p.password:
        raise FetchDenied('Only credential-free HTTP(S) website URLs are allowed.')
    try:
        port = p.port
        host = p.hostname.encode('idna').decode('ascii').lower().rstrip('.')
    except (ValueError, UnicodeError) as e:
        raise FetchDenied('Invalid host or port.') from e
    if port not in (None, 80 if p.scheme == 'http' else 443):
        raise FetchDenied('Only standard HTTP/HTTPS ports are allowed.')
    if any(ord(c) < 33 for c in value) or '\\' in value or '%' in host:
        raise FetchDenied('Malformed URL.')
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        if '.' not in host or host.endswith(('.local', '.localhost', '.internal', '.test', '.invalid')):
            raise FetchDenied('A public Internet hostname is required.')
    else:
        if not ip.is_global:
            raise FetchDenied('Non-public IP address.')
    authority = f'[{host}]' if ':' in host else host
    return urlunsplit((p.scheme, authority, p.path or '/', p.query, ''))


def public_addresses(host, port, resolver=socket.getaddrinfo):
    answers = resolver(host, port, type=socket.SOCK_STREAM)
    ips = sorted({a[4][0] for a in answers})
    if not ips:
        raise FetchDenied('DNS returned no addresses.')
    for address in ips:
        ip = ipaddress.ip_address(address)
        embedded = [getattr(ip,'ipv4_mapped',None),getattr(ip,'sixtofour',None)]
        if getattr(ip,'teredo',None): embedded.extend(ip.teredo)
        if not ip.is_global or any(x and not x.is_global for x in embedded):
            raise FetchDenied('DNS resolved to a non-public destination.')
    return ips


class BoundHTTP(http.client.HTTPConnection):
    def __init__(self, host, port, address, tls, timeout):
        super().__init__(host, port, timeout=timeout)
        self.address, self.tls = address, tls

    def connect(self):
        family = socket.AF_INET6 if ':' in self.address else socket.AF_INET
        sock = socket.socket(family, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        try:
            sock.connect((self.address, self.port))
            self.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=self.host) if self.tls else sock
        except BaseException:
            sock.close()
            raise


def fetch_once(url, user_agent, max_bytes=2_000_000, timeout=20):
    url = normalize_url(url)
    p = urlsplit(url)
    port = 443 if p.scheme == 'https' else 80
    ips = public_addresses(p.hostname, port)
    # Prefer IPv4 on hosts without outbound IPv6. All returned answers were
    # validated first; this is connection selection, not a validation bypass.
    address = next((ip for ip in ips if ':' not in ip), ips[0])
    conn = BoundHTTP(p.hostname, port, address, p.scheme == 'https', timeout)
    try:
        conn.request('GET', urlunsplit(('', '', p.path or '/', p.query, '')), headers={
            # BoundHTTP inherits HTTPConnection (default port 80), even for TLS.
            # Its automatic Host would append :443 and trigger canonical-host
            # redirects back to the identical HTTPS URL on some web servers.
            'Host': p.netloc, 'User-Agent': user_agent,
            'Accept': 'text/html,application/xhtml+xml,application/pdf;q=0.9,text/vcard;q=0.9,text/plain;q=0.8', 'Accept-Encoding': 'identity'})
        resp = conn.getresponse()
        headers = dict(resp.getheaders())
        length = resp.getheader('Content-Length')
        if length and int(length) > max_bytes:
            raise FetchDenied('Response exceeds HTML size limit.')
        body = resp.read(max_bytes + 1)
        if len(body) > max_bytes:
            raise FetchDenied('Response exceeds HTML size limit.')
        return resp.status, headers, body
    finally:
        conn.close()
