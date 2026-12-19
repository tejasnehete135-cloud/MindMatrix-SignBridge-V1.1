import sys

from backend import config as _config

# Keep legacy imports and importlib.reload(config) working for existing callers.
sys.modules[__name__] = _config
