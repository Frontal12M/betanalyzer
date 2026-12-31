"""Calendar routes — today's games, by date."""
from flask import Blueprint, jsonify
import requests
from datetime import datetime, timezone
from config import FOOTBALL_API_KEY, FOOTBALL_API_BASE, FOOTBALL_LEAGUES, CACHE_TTL_UPCOMING
from services.cache import get_cached, set_cache, track_api

bp = Blueprint('calendar', __name__)


@bp.route("/api/calendar/today")
def get_today_games():
    cache_key = "calendar_today"
    cached = get_cached(cache_key, CACHE_TTL_UPCOMING)
    if cached: return jsonify(cached)
    headers = {"x-apisports-key": FOOTBALL_API_KEY}
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    leagues_data = []
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures", headers=headers, params={"date": today}, timeout=15)
        track_api("sports_api")
        if resp.status_code == 200:
            by_league = {}
            for fix in resp.json().get("response", []):
                league = fix.get("league", {}); lid = league.get("id"); lname = league.get("name", "")
                country = league.get("country", ""); logo = league.get("logo", ""); flag = league.get("flag", "")
                teams = fix.get("teams", {}); goals = fix.get("goals", {})
                status = fix.get("fixture", {}).get("status", {}); fdate = fix.get("fixture", {}).get("date", "")
                if lid not in by_league:
                    by_league[lid] = {"id": lid, "name": lname, "country": country, "logo": logo, "flag": flag, "games": []}
                by_league[lid]["games"].append({
                    "id": fix.get("fixture", {}).get("id"), "home": teams.get("home", {}).get("name", ""),
                    "away": teams.get("away", {}).get("name", ""), "home_logo": teams.get("home", {}).get("logo", ""),
                    "away_logo": teams.get("away", {}).get("logo", ""), "home_goals": goals.get("home"),
                    "away_goals": goals.get("away"), "status": status.get("short", "NS"),
                    "elapsed": status.get("elapsed"), "time": fdate,
                })
            PRIORITY_LEAGUES = set(FOOTBALL_LEAGUES.values()) | {3, 848, 529, 66, 40, 136, 141, 88, 94, 13, 11}
            # Display order: top leagues first
            LEAGUE_ORDER = {39:1, 140:2, 135:3, 78:4, 61:5, 2:6, 307:7, 262:8, 40:9, 94:10, 143:11, 48:12, 137:13, 529:14}
            for lid, ldata in by_league.items():
                ldata["priority"] = lid in PRIORITY_LEAGUES
            leagues_data = sorted(by_league.values(), key=lambda x: (0 if x["priority"] else 1, LEAGUE_ORDER.get(x.get("id",0), 50), -len(x["games"])))
    except Exception as e:
        print(f"[Calendar error] {e}")
    result = {"date": today, "leagues": leagues_data, "total_games": sum(len(l["games"]) for l in leagues_data)}
    set_cache(cache_key, result)
    return jsonify(result)


@bp.route("/api/calendar/<date>")
def get_calendar_date(date):
    cache_key = f"calendar_{date}"
    cached = get_cached(cache_key, CACHE_TTL_UPCOMING)
    if cached: return jsonify(cached)
    headers = {"x-apisports-key": FOOTBALL_API_KEY}
    leagues_data = []
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures", headers=headers, params={"date": date}, timeout=15)
        track_api("sports_api")
        if resp.status_code == 200:
            by_league = {}
            for fix in resp.json().get("response", []):
                league = fix.get("league", {}); lid = league.get("id"); lname = league.get("name", "")
                country = league.get("country", ""); logo = league.get("logo", ""); flag = league.get("flag", "")
                teams = fix.get("teams", {}); goals = fix.get("goals", {})
                status = fix.get("fixture", {}).get("status", {}); fdate = fix.get("fixture", {}).get("date", "")
                if lid not in by_league:
                    by_league[lid] = {"id": lid, "name": lname, "country": country, "logo": logo, "flag": flag, "games": []}
                by_league[lid]["games"].append({
                    "id": fix.get("fixture", {}).get("id"), "home": teams.get("home", {}).get("name", ""),
                    "away": teams.get("away", {}).get("name", ""), "home_logo": teams.get("home", {}).get("logo", ""),
                    "away_logo": teams.get("away", {}).get("logo", ""), "home_goals": goals.get("home"),
                    "away_goals": goals.get("away"), "status": status.get("short", "NS"),
                    "elapsed": status.get("elapsed"), "time": fdate,
                })
            PRIORITY_LEAGUES = set(FOOTBALL_LEAGUES.values()) | {3, 848, 529, 66, 40, 136, 141, 88, 94, 13, 11}
            # Display order: top leagues first
            LEAGUE_ORDER = {39:1, 140:2, 135:3, 78:4, 61:5, 2:6, 307:7, 262:8, 40:9, 94:10, 143:11, 48:12, 137:13, 529:14}
            for lid, ldata in by_league.items():
                ldata["priority"] = lid in PRIORITY_LEAGUES
            leagues_data = sorted(by_league.values(), key=lambda x: (0 if x["priority"] else 1, LEAGUE_ORDER.get(x.get("id",0), 50), -len(x["games"])))
    except Exception as e:
        print(f"[Calendar error] {e}")
    result = {"date": date, "leagues": leagues_data, "total_games": sum(len(l["games"]) for l in leagues_data)}
    set_cache(cache_key, result)
    return jsonify(result)
