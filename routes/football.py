"""Football-specific routes — live, upcoming, standings."""
from flask import Blueprint, jsonify
import requests
from config import FOOTBALL_API_KEY, FOOTBALL_API_BASE, FOOTBALL_LEAGUES, CACHE_TTL_LIVE, CACHE_TTL_UPCOMING, CACHE_TTL_STANDINGS
from services.cache import get_cached, set_cache, track_api

bp = Blueprint('football', __name__)


@bp.route("/api/football/live")
def get_football_live():
    cache_key = "football_live"
    cached = get_cached(cache_key, CACHE_TTL_LIVE)
    if cached: return jsonify(cached)
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
            headers={"x-apisports-key": FOOTBALL_API_KEY}, params={"live": "all"}, timeout=10)
        track_api("sports_api")
        resp.raise_for_status()
        games = []
        for fix in resp.json().get("response", []):
            l = fix.get("league",{}); t = fix.get("teams",{}); g = fix.get("goals",{}); s = fix.get("fixture",{}).get("status",{})
            games.append({"id":fix.get("fixture",{}).get("id"),"league":l.get("name"),"home":t.get("home",{}).get("name"),"away":t.get("away",{}).get("name"),"home_goals":g.get("home"),"away_goals":g.get("away"),"status":s.get("short"),"elapsed":s.get("elapsed")})
        result = {"games": games, "count": len(games)}
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route("/api/football/upcoming/<league>")
def get_football_upcoming(league):
    if league not in FOOTBALL_LEAGUES:
        return jsonify({"error": f"Liga '{league}' no soportada"}), 400
    cache_key = f"football_upcoming_{league}"
    cached = get_cached(cache_key, CACHE_TTL_UPCOMING)
    if cached: return jsonify(cached)
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"league": FOOTBALL_LEAGUES[league], "season": 2025, "next": 10}, timeout=10)
        track_api("sports_api")
        resp.raise_for_status()
        games = [{"id":f.get("fixture",{}).get("id"),"date":f.get("fixture",{}).get("date"),"home":f.get("teams",{}).get("home",{}).get("name"),"away":f.get("teams",{}).get("away",{}).get("name")} for f in resp.json().get("response",[])]
        result = {"league": league, "games": games, "count": len(games)}
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route("/api/football/standings/<league>")
def get_football_standings(league):
    if league not in FOOTBALL_LEAGUES:
        return jsonify({"error": f"Liga '{league}' no soportada"}), 400
    cache_key = f"football_standings_{league}"
    cached = get_cached(cache_key, CACHE_TTL_STANDINGS)
    if cached: return jsonify(cached)
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/standings",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"league": FOOTBALL_LEAGUES[league], "season": 2025}, timeout=10)
        track_api("sports_api")
        resp.raise_for_status()
        standings = []
        for entry in resp.json().get("response",[]):
            for group in entry.get("league",{}).get("standings",[]):
                for team in group:
                    standings.append({"rank":team.get("rank"),"team":team.get("team",{}).get("name"),"points":team.get("points"),"played":team.get("all",{}).get("played"),"won":team.get("all",{}).get("win"),"drawn":team.get("all",{}).get("draw"),"lost":team.get("all",{}).get("lose"),"form":team.get("form")})
        result = {"league": league, "standings": standings}
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500
