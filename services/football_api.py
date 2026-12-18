"""API-Sports Football helper functions."""
import requests
from config import FOOTBALL_API_KEY, FOOTBALL_API_BASE, CACHE_TTL_TEAM
from services.cache import get_cached, set_cache, track_api
from utils.helpers import normalize_team_name


def search_team(name):
    cache_key = f"team_search_{name}"
    cached = get_cached(cache_key, CACHE_TTL_TEAM)
    if cached:
        return cached
    search_names = [name]
    normalized = normalize_team_name(name)
    if normalized != name:
        search_names.append(normalized)
    for search_name in search_names:
        try:
            resp = requests.get(f"{FOOTBALL_API_BASE}/teams",
                headers={"x-apisports-key": FOOTBALL_API_KEY},
                params={"search": search_name}, timeout=10)
            track_api("sports_api")
            if resp.status_code == 200:
                teams = resp.json().get("response", [])
                if teams:
                    result = {"id": teams[0]["team"]["id"], "name": teams[0]["team"]["name"], "logo": teams[0]["team"]["logo"]}
                    set_cache(cache_key, result)
                    return result
        except:
            pass
    return None


def get_team_fixtures(team_id, last=5):
    cache_key = f"team_fixtures_{team_id}_{last}"
    cached = get_cached(cache_key, 3600)
    if cached:
        return cached
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"team": team_id, "last": last}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            result = resp.json().get("response", [])
            set_cache(cache_key, result)
            return result
    except:
        pass
    return []


def get_fixture_stats(fixture_id):
    cache_key = f"fixture_stats_{fixture_id}"
    cached = get_cached(cache_key, CACHE_TTL_TEAM)
    if cached:
        return cached
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures/statistics",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"fixture": fixture_id}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            result = resp.json().get("response", [])
            set_cache(cache_key, result)
            return result
    except:
        pass
    return []


def get_h2h(team1_id, team2_id):
    cache_key = f"h2h_{team1_id}_{team2_id}"
    cached = get_cached(cache_key, CACHE_TTL_TEAM)
    if cached:
        return cached
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures/headtohead",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"h2h": f"{team1_id}-{team2_id}", "last": 5}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            result = resp.json().get("response", [])
            set_cache(cache_key, result)
            return result
    except:
        pass
    return []


def extract_stat(stats, stat_name):
    for s in stats:
        if s.get("type") == stat_name:
            return s.get("value", 0)
    return 0
