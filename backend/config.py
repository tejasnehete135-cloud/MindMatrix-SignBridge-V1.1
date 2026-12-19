import logging
import os
import re
from pathlib import Path

from backend.services.local_llm_url import is_local_llm_url

logger = logging.getLogger("mindmatrix-signbridge")


def env_file_path():
    return Path(__file__).resolve().parents[1] / ".env"


def parse_env_file(path):
    values = {}
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return values
    except (OSError, UnicodeDecodeError):
        logger.warning("Could not read environment file.")
        return values
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key] = value
    return values


def load_environment(path=None):
    source = env_file_path() if path is None else Path(path)
    for key, value in parse_env_file(source).items():
        os.environ.setdefault(key, value)


load_environment()


def warning(key):
    logger.warning("Invalid configuration for %s; using the default.", key)


def integer_setting(key, default, minimum, maximum):
    raw = os.environ.get(key)
    if raw is None:
        return default
    try:
        value = int(raw)
        if minimum <= value <= maximum:
            return value
    except (TypeError, ValueError):
        pass
    warning(key)
    return default


def float_setting(key, default, minimum, maximum):
    raw = os.environ.get(key)
    if raw is None:
        return default
    try:
        value = float(raw)
        if minimum <= value <= maximum:
            return value
    except (TypeError, ValueError):
        pass
    warning(key)
    return default


def boolean_setting(key, default=False):
    raw = os.environ.get(key)
    if raw is None:
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    warning(key)
    return default


def llm_url_setting():
    default = "http://127.0.0.1:1234"
    raw = os.environ.get("SIGNBRIDGE_LLM_URL")
    if raw is None:
        return default
    if is_local_llm_url(raw):
        return raw
    warning("SIGNBRIDGE_LLM_URL")
    return default


def llm_model_setting():
    default = "qwen/qwen3-4b"
    raw = os.environ.get("SIGNBRIDGE_LLM_MODEL")
    if raw is None:
        return default
    model = raw.strip()
    if 1 <= len(model) <= 128 and not any(
        char.isspace() and char != " " for char in model
    ):
        return model
    warning("SIGNBRIDGE_LLM_MODEL")
    return default


LLM_TIMEOUT_SECONDS = float_setting(
    "SIGNBRIDGE_LLM_TIMEOUT_SECONDS",
    4.0,
    0.5,
    60.0,
)


LLM_MAX_TOKENS = integer_setting(
    "SIGNBRIDGE_LLM_MAX_TOKENS",
    60,
    16,
    256,
)


LLM_TEMPERATURE = float_setting(
    "SIGNBRIDGE_LLM_TEMPERATURE",
    0.1,
    0.0,
    1.0,
)


def allow_unsafe_model_setting():
    default = False
    raw = os.environ.get("SIGNBRIDGE_ALLOW_UNSAFE_MODEL")
    if raw is None:
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    warning("SIGNBRIDGE_ALLOW_UNSAFE_MODEL")
    return default


APP_NAME = "MindMatrix SignBridge"
SAMPLE_DISK_LIMIT_BYTES = integer_setting(
    "SIGNBRIDGE_SAMPLE_LIMIT_BYTES",
    1000000000,
    1,
    1000000000000,
)
RECOGNITION_CONFIDENCE_THRESHOLD = float_setting(
    "SIGNBRIDGE_RECOGNITION_CONFIDENCE_THRESHOLD",
    0.8,
    0.0,
    1.0,
)
RECOGNITION_SMOOTHING_WINDOW = 8
RECOGNITION_HOLD_SECONDS = 0.6
RECOGNITION_NO_HAND_RESET_SECONDS = 0.5
RECOGNITION_COOLDOWN_SECONDS = 0.8
LLM_URL = llm_url_setting()
LLM_MODEL = llm_model_setting()
ALLOW_UNSAFE_MODEL = allow_unsafe_model_setting()
DEBUG = boolean_setting("SIGNBRIDGE_DEBUG")
os.environ["SIGNBRIDGE_LLM_URL"] = LLM_URL
os.environ["SIGNBRIDGE_LLM_MODEL"] = LLM_MODEL
os.environ["SIGNBRIDGE_LLM_TIMEOUT_SECONDS"] = str(LLM_TIMEOUT_SECONDS)
os.environ["SIGNBRIDGE_LLM_MAX_TOKENS"] = str(LLM_MAX_TOKENS)
os.environ["SIGNBRIDGE_LLM_TEMPERATURE"] = str(LLM_TEMPERATURE)
os.environ["SIGNBRIDGE_ALLOW_UNSAFE_MODEL"] = "1" if ALLOW_UNSAFE_MODEL else "0"
