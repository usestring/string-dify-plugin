import json
import sys
from pathlib import Path

import httpx
import pytest

PLUGIN_DIR = Path(__file__).resolve().parents[1] / "string_web_access"
sys.path.insert(0, str(PLUGIN_DIR))

TEST_KEY = "test-key-0000"


class FakeAPI:
    """Answers the String API from a queue of canned responses and records every request."""

    def __init__(self) -> None:
        self.responses: list[httpx.Response | Exception] = []
        self.requests: list[httpx.Request] = []

    def add(self, status: int = 200, body=None, text: str | None = None, headers=None) -> None:
        if text is not None:
            self.responses.append(httpx.Response(status, text=text, headers=headers))
        else:
            self.responses.append(httpx.Response(status, json=body, headers=headers))

    def fail(self, exc: Exception) -> None:
        self.responses.append(exc)

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if not self.responses:
            raise AssertionError(f"unexpected request {request.method} {request.url}")
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def body(self, index: int = -1):
        return json.loads(self.requests[index].content or b"null")


@pytest.fixture
def api(monkeypatch):
    fake = FakeAPI()
    real_client = httpx.Client

    def client(**kwargs):
        return real_client(transport=httpx.MockTransport(fake.handler), **kwargs)

    monkeypatch.setattr(httpx, "Client", client)
    yield fake
    assert not fake.responses, "a canned response was never requested"


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    import time

    clock = {"now": 1000.0}
    monkeypatch.setattr(time, "monotonic", lambda: clock["now"])
    monkeypatch.setattr(time, "sleep", lambda seconds: clock.__setitem__("now", clock["now"] + seconds))
