import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import anyio
import httpx
import pytest

from fource.models import ModelUnavailable
from fource.models.link import Link

pytestmark = pytest.mark.anyio
BASE = "http://models.test:8080/v1"
KEY = "model-key-value"
LOADING = httpx.Response(
    503, json={"error": {"message": "Loading model", "type": "unavailable_error", "code": 503}}
)
LISTED = httpx.Response(200, json={"data": []})
Reply = httpx.Response | Exception


def scripted(*replies: Reply) -> tuple[Link, list[httpx.Request]]:
    """A link to a server that gives `replies` in order and records every request."""
    script, seen = list(replies), list[httpx.Request]()

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        reply = script.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    return Link(BASE, api_key=KEY, transport=httpx.MockTransport(answer), pause=0.01), seen


async def test_a_get_carries_the_key_and_asks_for_an_unencoded_answer() -> None:
    link, seen = scripted(LISTED)
    assert await link.get(f"{link.base}/models") == (200, b'{"data":[]}')
    assert (seen[0].method, str(seen[0].url)) == ("GET", f"{BASE}/models")
    assert seen[0].headers["authorization"] == f"Bearer {KEY}"
    assert seen[0].headers["accept-encoding"] == "identity"
    assert (link.base, link.root) == (BASE, "http://models.test:8080")


async def test_a_get_raises_for_a_refusal_or_no_server_and_gives_any_other_answer() -> None:
    url, later = f"{BASE}/models", anyio.current_time() + 5
    for reply, reason in [
        (httpx.Response(401), "auth"),
        (httpx.Response(403), "auth"),
        (httpx.Response(502), "unavailable"),
        (httpx.ConnectError("refused"), "unreachable"),
        (httpx.ConnectTimeout("slow"), "unreachable"),
        (httpx.ReadTimeout("slow"), "unreachable"),
    ]:
        link, _ = scripted(reply)
        with pytest.raises(ModelUnavailable) as refused:
            await link.get(url, deadline=later)
        assert refused.value.reason == reason
    link, seen = scripted(LOADING, LOADING, httpx.Response(404, text="404 page not found"))
    assert await link.get(url, deadline=later) == (404, b"404 page not found")
    assert len(seen) == 3  # llama.cpp loading its model is waited out


async def test_a_get_without_a_deadline_never_waits_for_a_load() -> None:
    link, seen = scripted(LOADING)  # health asks this way: one request, no wait
    with pytest.raises(ModelUnavailable) as refused:
        await link.get(f"{BASE}/models")
    assert (refused.value.reason, len(seen)) == ("loading", 1)


class _Lists(BaseHTTPRequestHandler):
    """A real model server on this machine, for the one test a mock transport can't do: httpx
    ignores environment proxies whenever a transport is passed in."""

    def log_message(self, format: str, *args: object) -> None:
        return None

    def do_GET(self) -> None:
        self.send_response(200)
        self.send_header("Content-Length", "11")
        self.end_headers()
        self.wfile.write(b'{"data":[]}')


async def test_the_environment_cannot_put_a_proxy_in_the_way(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Lists)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    proxy = socket.socket()
    proxy.bind(("127.0.0.1", 0))
    proxy.listen(8)
    proxy.settimeout(0.5)
    junk = f"http://127.0.0.1:{proxy.getsockname()[1]}"
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy"):
        monkeypatch.setenv(name, junk)
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)
    link = Link(f"http://127.0.0.1:{server.server_address[1]}/v1")
    try:
        assert await link.get(f"{link.base}/models") == (200, b'{"data":[]}')  # straight there
        with pytest.raises(TimeoutError):
            proxy.accept()  # and the proxy never heard a thing
    finally:
        await link.close()
        proxy.close()
        server.shutdown()
        server.server_close()
