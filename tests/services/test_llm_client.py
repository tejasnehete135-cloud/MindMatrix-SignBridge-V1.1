import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import URLError

import pytest

from backend.services.llm_client import SYSTEM_PROMPT, LLMClient
from backend.services.local_llm_url import is_local_llm_url


class FakeServer:
    def __init__(
        self,
        *,
        models_status=200,
        models_body=None,
        completion_status=200,
        reply=None,
        delay=0,
    ):
        self.completion_status = completion_status
        self.reply = reply
        self.delay = delay
        self.received = []
        models_body = models_body or {"data": [{"id": "test-model"}]}

        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                body = json.dumps(models_body).encode("utf-8")
                self.send_response(models_status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                owner.received.append(
                    json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                )
                if owner.delay:
                    time.sleep(owner.delay)
                if owner.completion_status == "invalid-json":
                    body = b"{bad json"
                    status = 200
                else:
                    body = json.dumps(
                        owner.reply
                        or {"choices": [{"message": {"content": "Thank you."}}]}
                    ).encode("utf-8")
                    status = owner.completion_status
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                try:
                    self.wfile.write(body)
                except OSError:
                    pass

            def log_message(self, _format, *_args):
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_args):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=1)


def test_prompt_is_conservative_and_success_uses_local_chat_endpoint():
    with FakeServer() as server:
        client = LLMClient(server.url)
        text, reason = client.polish(["Thank you"], "en", "Thank you")
    assert text == "Thank you."
    assert reason is None
    prompt = server.received[0]["messages"][0]["content"]
    assert prompt == SYSTEM_PROMPT
    assert "Never claim" in prompt
    assert "Improve basic grammar" in prompt
    assert "Language: English" in server.received[0]["messages"][1]["content"]
    assert "Thank you" in server.received[0]["messages"][1]["content"]
    assert server.received[0]["temperature"] <= 0.2
    assert server.received[0]["stream"] is False


def test_spelled_word_sentence_uses_local_model_and_validates_output():
    with FakeServer(reply={"choices": [{"message": {"content": "I need water."}}]}) as server:
        text, reason = LLMClient(server.url).sentence_from_spelling("WATER", "en")
    assert (text, reason) == ("I need water.", None)
    assert "WATER" in server.received[0]["messages"][1]["content"]
    assert server.received[0]["stream"] is False

    with FakeServer(reply={"choices": [{"message": {"content": "I need help."}}]}) as server:
        text, reason = LLMClient(server.url).sentence_from_spelling("WATER", "en")
    assert text is None
    assert reason == "invalid_reply"


@pytest.mark.parametrize(
    ("reply", "reason"),
    [
        ("Here is the sentence: Thank you.", "unsafe_reply"),
        ("**Thank you.**", "unsafe_reply"),
        ("Thank you, friend.", "unsafe_reply"),
        ("Thank you " + "very " * 20, "unsafe_reply"),
        ("धन्यवाद", "unsafe_reply"),
        ("", "empty_reply"),
    ],
)
def test_unsafe_or_empty_replies_are_rejected(reply, reason):
    response = (
        {"choices": [{"message": {"content": reply}}]}
        if reply
        else {"choices": [{"message": {"content": ""}}]}
    )
    with FakeServer(reply=response) as server:
        polished, actual_reason = LLMClient(server.url).polish(
            ["Thank you"],
            "en",
            "Thank you",
        )
    assert polished is None
    assert actual_reason == reason


def test_invalid_completion_json_and_http_error_fall_back():
    with FakeServer(completion_status="invalid-json") as server:
        assert LLMClient(server.url).polish(["Thank you"], "en", "Thank you") == (
            None,
            "invalid_json",
        )
    with FakeServer(completion_status=500) as server:
        assert LLMClient(server.url).polish(["Thank you"], "en", "Thank you") == (
            None,
            "http_error",
        )


def test_timeout_and_connection_refused_are_reported_without_retries(monkeypatch):
    with FakeServer(delay=0.2) as server:
        result = LLMClient(server.url, timeout=0.05).polish(
            ["Thank you"],
            "en",
            "Thank you",
        )
    assert result == (None, "timeout")

    class RefusedOpener:
        def open(self, _request, timeout):
            raise URLError(ConnectionRefusedError("connection refused"))

    monkeypatch.setattr(
        "backend.services.llm_client.build_opener",
        lambda *_args, **_kwargs: RefusedOpener(),
    )
    assert LLMClient("http://127.0.0.1:1234").polish(
        ["Help"], "en", "I need help."
    ) == (
        None,
        "connection_error",
    )


def test_invalid_model_json_and_nonlocal_url_are_rejected():
    with FakeServer(models_body={"invalid": True}) as server:
        assert LLMClient(server.url).polish(["Help"], "en", "I need help.") == (
            None,
            "model_unavailable",
        )
    for url in (
        "https://example.com",
        "http://192.168.1.2:1234",
        "ftp://localhost:1234",
        "http://user@localhost:1234",
        "http://localhost:1234\n",
    ):
        assert not is_local_llm_url(url)
    assert is_local_llm_url("http://127.0.0.1:1234")


def test_llm_health_reports_model_name():
    with FakeServer() as server:
        assert LLMClient(server.url).health_check() == {
            "reachable": True,
            "model_name": "test-model",
        }


def test_reasoning_blocks_are_removed_before_validation():
    assert (
        LLMClient.clean_reply("<think>Private reasoning</think>Thank you.")
        == "Thank you."
    )
    assert LLMClient.clean_reply("<think>Hidden reasoning without a closing tag") == ""


def test_configured_model_must_exist_and_content_lists_are_supported():
    with FakeServer(
        models_body={"data": [{"id": "test-model"}]},
        reply={"choices": [{"message": {"content": [{"text": "Thank you."}]}}]},
    ) as server:
        polished, reason = LLMClient(
            server.url,
            model_name="missing-model",
        ).polish(["Thank you"], "en", "Thank you")
    assert polished is None
    assert reason == "model_unavailable"

    with FakeServer(
        models_body={"data": [{"id": "test-model"}]},
        reply={"choices": [{"message": {"content": [{"text": "Thank you."}]}}]},
    ) as server:
        polished, reason = LLMClient(
            server.url,
            model_name="test-model",
        ).polish(["Thank you"], "en", "Thank you")
    assert polished == "Thank you."
    assert reason is None
