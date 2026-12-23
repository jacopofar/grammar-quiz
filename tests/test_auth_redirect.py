from starlette.requests import Request

from backend.app import app
from backend.auth import _redirect_uri


def _request(*, referer: str | None = None, forwarded_prefix: str | None = None) -> Request:
    headers = [
        (b'host', b'example.test'),
        (b'x-forwarded-proto', b'https'),
    ]
    if referer is not None:
        headers.append((b'referer', referer.encode()))
    if forwarded_prefix is not None:
        headers.append((b'x-forwarded-prefix', forwarded_prefix.encode()))
    return Request(
        {
            'type': 'http',
            'http_version': '1.1',
            'method': 'GET',
            'scheme': 'http',
            'path': '/login/googlelogin',
            'raw_path': b'/login/googlelogin',
            'query_string': b'',
            'root_path': '',
            'headers': headers,
            'server': ('example.test', 80),
            'app': app,
        }
    )


def test_redirect_uri_uses_page_address_to_reconstruct_app_prefix():
    request = _request(referer='https://example.test/grammarquiz/app/#/login')

    assert _redirect_uri(request, 'googleauth') == 'https://example.test/grammarquiz/app/login/googleauth'


def test_redirect_uri_honors_forwarded_prefix_without_referer():
    request = _request(forwarded_prefix='/grammarquiz')

    assert _redirect_uri(request, 'googleauth') == 'https://example.test/grammarquiz/app/login/googleauth'


def test_redirect_uri_defaults_to_app_path_when_no_prefix_is_available():
    request = _request()

    assert _redirect_uri(request, 'googleauth') == 'https://example.test/app/login/googleauth'
