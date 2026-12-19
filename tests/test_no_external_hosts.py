from pathlib import Path

from backend.services.local_llm_url import is_local_llm_url


def test_frontend_has_no_media_pipe_cdn_hosts():
    frontend = Path(__file__).resolve().parents[1] / "frontend"
    forbidden = (
        "cdn.jsdelivr.net",
        "storage.googleapis.com",
        "gstatic.com",
        "fonts.googleapis.com",
    )
    for path in frontend.rglob("*"):
        if path.is_file() and path.suffix.lower() in {".html", ".js", ".mjs"}:
            text = path.read_text(encoding="utf-8")
            assert not any(host in text for host in forbidden), (
                f"External host in {path}"
            )


def test_llm_urls_are_localhost_only():
    assert is_local_llm_url("http://127.0.0.1:1234")
    assert is_local_llm_url("https://localhost:1234")
    assert not is_local_llm_url("https://example.com:1234")
    assert not is_local_llm_url("http://192.168.1.5:1234")
