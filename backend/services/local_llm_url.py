from urllib.parse import urlsplit


def is_local_llm_url(value):
    if (
        not isinstance(value, str)
        or not value
        or len(value) > 256
        or any(char.isspace() or ord(char) < 32 for char in value)
    ):
        return False
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError:
        return False
    return (
        parsed.scheme in {"http", "https"}
        and parsed.hostname is not None
        and parsed.hostname.lower() in {"127.0.0.1", "localhost"}
        and parsed.username is None
        and parsed.password is None
        and parsed.path in {"", "/"}
        and not parsed.query
        and not parsed.fragment
        and (port is None or 1 <= port <= 65535)
    )


def llm_endpoint(value, path):
    if not is_local_llm_url(value):
        raise ValueError("LLM URL must use localhost or 127.0.0.1 over HTTP or HTTPS.")
    return value.rstrip("/") + path
