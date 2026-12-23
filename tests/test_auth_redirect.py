from starlette.requests import Request

from backend.app import app
from backend.auth import _redirect_uri


def test_redirect_uri_honors_forwarded_prefix_and_proto():
    request = Request(
        {
            'type': 'http',
            'http_version': '1.1',
            'method': 'GET',
            'scheme': 'http',
            'path': '/login/googleauth',
            'raw_path': b'/login/googleauth',
            'query_string': b'',
            'root_path': '',
            'headers': [
                (b'host', b'example.test'),
                (b'x-forwarded-proto', b'https'),
                (b'x-forwarded-prefix', b'/grammarquiz'),
            ],
            'server': ('example.test', 80),
            'app': app,
        }
    )

    assert _redirect_uri(request, 'googleauth') == 'https://example.test/grammarquiz/login/googleauth'
