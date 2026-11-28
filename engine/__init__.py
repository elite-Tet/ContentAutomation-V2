"""Channel 2 Video Engine — shared paths, .env loader, and brand config loader."""
import os
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(ROOT, 'assets')
BRAND_DIR = os.path.join(ROOT, 'brand')

_CHANNEL_CACHE = None


def load_env(path=None):
    """Load simple KEY=VALUE pairs from .env without overriding existing env vars."""
    p = path or os.path.join(ROOT, '.env')
    if not os.path.exists(p):
        return
    with open(p, encoding='utf-8') as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, v = line.split('=', 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and k not in os.environ:
                os.environ[k] = v


def load_channel(force=False):
    """Load brand/channel.yaml defaults (cached)."""
    global _CHANNEL_CACHE
    if _CHANNEL_CACHE is None or force:
        p = os.path.join(BRAND_DIR, 'channel.yaml')
        if os.path.exists(p):
            with open(p, encoding='utf-8') as f:
                _CHANNEL_CACHE = yaml.safe_load(f) or {}
        else:
            _CHANNEL_CACHE = {}
    return _CHANNEL_CACHE


load_env()
