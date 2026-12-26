import logging
import socket
import threading
import time
from collections.abc import AsyncIterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import anyio
import httpx
import pytest

from fource.models import ModelContextExceeded, ModelFailed, ModelUnavailable, ServerKind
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


BODY = {"model": "chat-model", "messages": [{"role": "user", "content": "a private prompt"}]}
POOL_FULL = httpx.Response(500, json={"error": {"message": "Context size has been exceeded."}})


async def post(link: Link, *, kind: ServerKind = "llamacpp", seconds: float = 5) -> bytes:
    url, deadline = f"{link.base}/chat/completions", anyio.current_time() + seconds
    async with link.open(url, BODY, kind=kind, deadline=deadline) as body:
        return b"".join([chunk async for chunk in body])


async def test_a_post_carries_the_key_and_its_body_as_json() -> None:
    link, seen = scripted(httpx.Response(200, text="answer"))
    assert await post(link) == b"answer"
    assert (seen[0].method, str(seen[0].url)) == ("POST", f"{BASE}/chat/completions")
    assert seen[0].headers["authorization"] == f"Bearer {KEY}"
    assert seen[0].headers["accept-encoding"] == "identity"
    assert seen[0].headers["content-type"] == "application/json"
    assert seen[0].read().startswith(b'{"model": "chat-model"')


@pytest.mark.parametrize(
    "first", [httpx.Response(503, text="server busy"), httpx.Response(429), POOL_FULL]
)
async def test_a_busy_answer_or_a_refused_connection_is_tried_again_twice(first: Reply) -> None:
    for retried in (first, httpx.ConnectError("refused")):
        link, seen = scripted(retried, retried, httpx.Response(200, text="answer"))
        assert await post(link) == b"answer"
        link, seen = scripted(retried, retried, retried)
        with pytest.raises(ModelUnavailable) as refused:
            await post(link)
        assert len(seen) == 3 and refused.value.reason in {"busy", "pool_full", "unreachable"}


async def test_a_retry_after_that_is_not_one_digit_up_to_5_is_ignored() -> None:
    odd = httpx.Response(503, headers=[(b"Retry-After", b"\xb2")])  # read as "²", a digit
    link, seen = scripted(odd, httpx.Response(200, text="answer"))
    assert await post(link) == b"answer"
    assert len(seen) == 2


@pytest.mark.parametrize(
    "reply",
    [
        httpx.Response(500, json={"error": {"message": "tools need the jinja flag"}}),
        httpx.Response(302, headers={"Location": "http://elsewhere.test/v1/chat/completions"}),
        httpx.RemoteProtocolError("cut"),
    ],
)
async def test_any_other_refusal_or_a_broken_request_is_never_sent_again(reply: Reply) -> None:
    link, seen = scripted(reply)
    with pytest.raises(ModelFailed):
        await post(link)
    assert len(seen) == 1  # one try only; a redirect is not followed


async def test_a_loading_model_is_waited_out_with_a_cheap_get_then_sent_once_more() -> None:
    link, seen = scripted(LOADING, LOADING, LOADING, LISTED, httpx.Response(200, text="answer"))
    assert await post(link) == b"answer"
    assert [request.method for request in seen] == ["POST", "GET", "GET", "GET", "POST"]


async def test_a_model_still_loading_at_the_deadline_is_unavailable() -> None:
    link, _ = scripted(*[LOADING] * 100)
    with pytest.raises(ModelUnavailable) as refused:
        await post(link, seconds=0.05)
    assert refused.value.reason == "loading"


class Endless(httpx.AsyncByteStream):
    def __init__(self) -> None:
        self.closed = False

    async def __aiter__(self) -> AsyncIterator[bytes]:
        while True:
            yield b"data: more\n\n"

    async def aclose(self) -> None:
        self.closed = True


async def test_leaving_early_closes_the_answer_so_the_server_stops_writing() -> None:
    stream = Endless()
    link, _ = scripted(httpx.Response(200, stream=stream))
    deadline = anyio.current_time() + 5
    async with link.open(f"{BASE}/chat/completions", BODY, kind="vllm", deadline=deadline) as body:
        async for _ in body:
            break
    assert stream.closed


async def test_a_body_that_cannot_be_decoded_is_unreadable() -> None:
    gzip = {"Content-Encoding": "gzip"}
    link, _ = scripted(httpx.Response(200, headers=gzip, stream=httpx.ByteStream(b"plain")))
    with pytest.raises(ModelFailed) as failed:
        await post(link)
    assert failed.value.reason == "unreadable"


async def test_no_text_from_the_transport_reaches_the_error_or_the_log(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    broken = httpx.RemoteProtocolError("illegal status line: b'PRIVATE-MARKER not http'")
    link, _ = scripted(broken)
    with pytest.raises(ModelFailed) as failed:
        await post(link)
    error = failed.value
    assert (error.reason, error.__cause__, error.__suppress_context__) == ("broken", None, True)
    assert "PRIVATE-MARKER" not in str(error) + caplog.text
    assert "models.test" not in caplog.text and KEY not in caplog.text


async def test_a_retry_that_would_pass_the_deadline_is_not_waited_for() -> None:
    link, seen = scripted(httpx.Response(503, headers={"Retry-After": "5"}))
    with pytest.raises(ModelUnavailable) as refused:
        await post(link, seconds=0.02)  # the 5 s it asks for are 0.05 s at this pause
    assert (refused.value.reason, len(seen)) == ("busy", 1)


async def test_an_error_s_text_is_cut_and_still_classed_but_an_oversize_list_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    long = "maximum context length" + " " * 70_000  # past the 64 KiB read of an error's text
    link, _ = scripted(httpx.Response(400, text=long))
    with pytest.raises(ModelContextExceeded):
        await post(link)
    link, _ = scripted(httpx.Response(400, text=" " * 70_000 + "maximum context length"))
    with pytest.raises(ModelFailed) as unseen:  # nothing past the cut is read
        await post(link)
    assert unseen.value.reason == "failed"
    monkeypatch.setattr("fource.models.link.MAX_ANSWER_BYTES", 4)
    link, _ = scripted(LISTED)
    with pytest.raises(ModelFailed) as failed:
        await link.get(f"{link.base}/models")
    assert failed.value.reason == "too_large"


class Cut(httpx.AsyncByteStream):
    async def __aiter__(self) -> AsyncIterator[bytes]:
        yield b"data: a"
        raise httpx.ReadError("PRIVATE-MARKER")


async def test_no_log_names_the_server_and_no_error_keeps_the_transport_s_as_its_cause(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)  # httpx writes each request's URL at INFO
    link, _ = scripted(LISTED, httpx.RemoteProtocolError("PRIVATE-MARKER"))
    await link.get(f"{link.base}/models")
    with pytest.raises(ModelFailed) as listing:
        await link.get(f"{link.base}/models")
    link, _ = scripted(httpx.Response(200, stream=Cut()))
    with pytest.raises(ModelFailed) as answering:
        await post(link)
    for error in (listing.value, answering.value):
        assert (error.reason, error.__cause__, error.__suppress_context__) == ("broken", None, True)
    assert "models.test" not in caplog.text


class _SlowLists(BaseHTTPRequestHandler):
    """A model server slow to give its list, as a cold one on a busy machine is: a fresh Ollama
    once took over 5 s for its first list."""

    def log_message(self, format: str, *args: object) -> None:
        return None

    def do_GET(self) -> None:
        time.sleep(0.6)
        self.send_response(200)
        self.send_header("Content-Length", "11")
        self.end_headers()
        self.wfile.write(b'{"data":[]}')


async def test_a_list_for_a_call_is_waited_for_within_the_call_s_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("fource.models.link.GET_TIMEOUT", httpx.Timeout(0.2, connect=2.0))
    server = ThreadingHTTPServer(("127.0.0.1", 0), _SlowLists)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    link = Link(f"http://127.0.0.1:{server.server_address[1]}/v1")
    try:
        with pytest.raises(ModelUnavailable):  # health's GET gives up at its own short limit
            await link.get(f"{link.base}/models")
        later = anyio.current_time() + 30  # a call's: it waits as long as the call may
        assert await link.get(f"{link.base}/models", deadline=later) == (200, b'{"data":[]}')
    finally:
        await link.close()
        server.shutdown()
        server.server_close()
