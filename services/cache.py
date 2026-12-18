"""Smart cache — saves API credits."""
import time
from datetime import datetime, timezone

# In-memory cache
_cache = {}

# API usage tracking
api_usage = {"odds_api": 0, "sports_api": 0, "last_reset": datetime.now(timezone.utc).isoformat()}


def get_cached(key, ttl):
    if key in _cache:
        data, ts = _cache[key]
        if time.time() - ts < ttl:
            return data
    return None


def set_cache(key, data):
    _cache[key] = (data, time.time())


def track_api(api_name):
    api_usage[api_name] = api_usage.get(api_name, 0) + 1
