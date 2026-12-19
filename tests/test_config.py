import importlib
import logging

import pytest

import config

CONFIG_KEYS = (
    "SIGNBRIDGE_START_PAGE",
    "SIGNBRIDGE_WINDOW_WIDTH",
    "SIGNBRIDGE_WINDOW_HEIGHT",
    "SIGNBRIDGE_RECOGNITION_CONFIDENCE_THRESHOLD",
    "SIGNBRIDGE_SAMPLE_LIMIT_BYTES",
    "SIGNBRIDGE_LLM_URL",
    "SIGNBRIDGE_LLM_MODEL",
    "SIGNBRIDGE_LLM_TIMEOUT_SECONDS",
    "SIGNBRIDGE_LLM_MAX_TOKENS",
    "SIGNBRIDGE_LLM_TEMPERATURE",
    "SIGNBRIDGE_ALLOW_UNSAFE_MODEL",
    "SIGNBRIDGE_DEBUG",
)


@pytest.fixture(autouse=True)
def clean_config_environment(monkeypatch):
    for key in CONFIG_KEYS:
        monkeypatch.delenv(key, raising=False)
    yield


def reload_config():
    return importlib.reload(config)


def test_config_defaults(monkeypatch):
    loaded = reload_config()

    assert loaded.RECOGNITION_CONFIDENCE_THRESHOLD == 0.8
    assert loaded.SAMPLE_DISK_LIMIT_BYTES == 1000000000
    assert loaded.LLM_URL == "http://127.0.0.1:1234"
    assert loaded.LLM_MODEL == "qwen/qwen3-4b"
    assert loaded.LLM_TIMEOUT_SECONDS == 4.0
    assert loaded.LLM_MAX_TOKENS == 60
    assert loaded.LLM_TEMPERATURE == 0.1
    assert loaded.ALLOW_UNSAFE_MODEL is False
    assert loaded.DEBUG is False


def test_real_environment_overrides_dotenv(monkeypatch, tmp_path):
    env_path = tmp_path / ".env"
    env_path.write_text(
        "SIGNBRIDGE_WINDOW_WIDTH=1600\nSIGNBRIDGE_START_PAGE=language.html\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("SIGNBRIDGE_WINDOW_WIDTH", "1920")

    config.load_environment(env_path)

    assert config.os.environ["SIGNBRIDGE_WINDOW_WIDTH"] == "1920"
    assert config.os.environ["SIGNBRIDGE_START_PAGE"] == "language.html"


def test_invalid_config_values_fall_back(monkeypatch, caplog):
    monkeypatch.setenv("SIGNBRIDGE_WINDOW_WIDTH", "12")
    monkeypatch.setenv("SIGNBRIDGE_WINDOW_HEIGHT", "99999")
    monkeypatch.setenv("SIGNBRIDGE_RECOGNITION_CONFIDENCE_THRESHOLD", "1.5")
    monkeypatch.setenv("SIGNBRIDGE_START_PAGE", "../login.html")
    monkeypatch.setenv("SIGNBRIDGE_LLM_URL", "https://example.com:1234")
    monkeypatch.setenv("SIGNBRIDGE_SAMPLE_LIMIT_BYTES", "not-an-integer")
    monkeypatch.setenv("SIGNBRIDGE_ALLOW_UNSAFE_MODEL", "maybe")
    monkeypatch.setenv("SIGNBRIDGE_DEBUG", "maybe")

    loaded = reload_config()

    assert loaded.RECOGNITION_CONFIDENCE_THRESHOLD == 0.8
    assert loaded.LLM_URL == "http://127.0.0.1:1234"
    assert loaded.SAMPLE_DISK_LIMIT_BYTES == 1000000000
    assert loaded.ALLOW_UNSAFE_MODEL is False
    assert loaded.DEBUG is False
    messages = [record.getMessage() for record in caplog.records]
    assert "12" not in " ".join(messages)
    assert "99999" not in " ".join(messages)
    assert "https://example.com:1234" not in " ".join(messages)


def test_valid_environment_values_are_applied(monkeypatch):
    monkeypatch.setenv("SIGNBRIDGE_WINDOW_WIDTH", "1920")
    monkeypatch.setenv("SIGNBRIDGE_WINDOW_HEIGHT", "1080")
    monkeypatch.setenv("SIGNBRIDGE_RECOGNITION_CONFIDENCE_THRESHOLD", "0.75")
    monkeypatch.setenv("SIGNBRIDGE_START_PAGE", "language.html")
    monkeypatch.setenv("SIGNBRIDGE_LLM_URL", "http://localhost:1234")
    monkeypatch.setenv("SIGNBRIDGE_LLM_MODEL", "Qwen3-4B-Local")
    monkeypatch.setenv("SIGNBRIDGE_LLM_TIMEOUT_SECONDS", "8")
    monkeypatch.setenv("SIGNBRIDGE_LLM_MAX_TOKENS", "96")
    monkeypatch.setenv("SIGNBRIDGE_LLM_TEMPERATURE", "0.2")
    monkeypatch.setenv("SIGNBRIDGE_SAMPLE_LIMIT_BYTES", "2000000")
    monkeypatch.setenv("SIGNBRIDGE_ALLOW_UNSAFE_MODEL", "1")
    monkeypatch.setenv("SIGNBRIDGE_DEBUG", "true")

    loaded = reload_config()

    assert loaded.RECOGNITION_CONFIDENCE_THRESHOLD == 0.75
    assert loaded.LLM_URL == "http://localhost:1234"
    assert loaded.LLM_MODEL == "Qwen3-4B-Local"
    assert loaded.LLM_TIMEOUT_SECONDS == 8.0
    assert loaded.LLM_MAX_TOKENS == 96
    assert loaded.LLM_TEMPERATURE == 0.2
    assert loaded.SAMPLE_DISK_LIMIT_BYTES == 2000000
    assert loaded.ALLOW_UNSAFE_MODEL is True
    assert loaded.DEBUG is True


def test_debug_configuration_enables_debug_logging(monkeypatch, tmp_path):
    monkeypatch.setenv("SIGNBRIDGE_DEBUG", "1")
    reload_config()
    from backend.infra import logging_setup

    logging_setup = importlib.reload(logging_setup)
    logger = logging.getLogger("mindmatrix-signbridge")
    original_handlers = logger.handlers[:]
    original_level = logger.level
    logger.handlers.clear()
    monkeypatch.setattr(logging_setup, "app_data_dir", lambda: tmp_path)

    try:
        assert logging_setup.configure_logging().level == logging.DEBUG
    finally:
        for handler in logger.handlers:
            handler.close()
        logger.handlers[:] = original_handlers
        logger.setLevel(original_level)


def test_dotenv_parser_ignores_comments_and_quotes(monkeypatch, tmp_path):
    env_path = tmp_path / ".env"
    env_path.write_text(
        "# comment\n"
        "SIGNBRIDGE_WINDOW_WIDTH=1600\n"
        'SIGNBRIDGE_WINDOW_HEIGHT="900"\n'
        "INVALID-NAME=ignored\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "env_file_path", lambda: env_path)

    assert config.parse_env_file(env_path) == {
        "SIGNBRIDGE_WINDOW_WIDTH": "1600",
        "SIGNBRIDGE_WINDOW_HEIGHT": "900",
    }
