"""Live games — all sports."""
from flask import Blueprint, jsonify
import requests
from config import FOOTBALL_API_KEY, LIVE_APIS, CACHE_TTL_LIVE
from services.cache import get_cached, set_cache, track_api

bp = Blueprint('live', __name__)


@bp.route("/api/live/all")
def get_all_live():
    cache_key = "live_all"
    cached = get_cached(cache_key, CACHE_TTL_LIVE)
    if cached:
        return jsonify(cached)

    headers = {"x-apisports-key": FOOTBALL_API_KEY}
    all_games = []

    # NBA
    try:
        resp = requests.get(LIVE_APIS["nba"], headers=headers, params={"live": "all"}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            for g in resp.json().get("response", []):
                scores = g.get("scores", {})
                teams = g.get("teams", {})
                status = g.get("status", {})
                hs = scores.get("home", {}).get("total") if scores.get("home") else 0
                aws = scores.get("away", {}).get("total") if scores.get("away") else 0
                q = status.get("short", "")
                c = status.get("timer") or ""
                if status.get("long") == "Halftime": q, c = "HT", ""
                all_games.append({"sport":"nba","home":teams.get("home",{}).get("code",""),"away":teams.get("away",{}).get("code",""),"homeFull":teams.get("home",{}).get("name",""),"awayFull":teams.get("away",{}).get("name",""),"homeScore":hs or 0,"awayScore":aws or 0,"period":q,"clock":str(c),"homeLogo":teams.get("home",{}).get("logo",""),"awayLogo":teams.get("away",{}).get("logo","")})
    except: pass

    # NHL
    try:
        resp = requests.get(LIVE_APIS["nhl"], headers=headers, params={"live": "all"}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            for g in resp.json().get("response", []):
                teams = g.get("teams", {})
                scores = g.get("scores", {})
                st = g.get("status", {}).get("short", "")
                all_games.append({"sport":"nhl","home":teams.get("home",{}).get("name","")[:3].upper(),"away":teams.get("away",{}).get("name","")[:3].upper(),"homeFull":teams.get("home",{}).get("name",""),"awayFull":teams.get("away",{}).get("name",""),"homeScore":scores.get("home") or 0,"awayScore":scores.get("away") or 0,"period":st,"clock":"","homeLogo":teams.get("home",{}).get("logo",""),"awayLogo":teams.get("away",{}).get("logo","")})
    except: pass

    # NFL
    try:
        resp = requests.get(LIVE_APIS["nfl"], headers=headers, params={"live": "all"}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            for g in resp.json().get("response", []):
                teams = g.get("teams", {})
                scores = g.get("scores", {})
                game = g.get("game", {})
                st = game.get("status", {})
                all_games.append({"sport":"nfl","home":teams.get("home",{}).get("code",""),"away":teams.get("away",{}).get("code",""),"homeFull":teams.get("home",{}).get("name",""),"awayFull":teams.get("away",{}).get("name",""),"homeScore":scores.get("home",{}).get("total") or 0,"awayScore":scores.get("away",{}).get("total") or 0,"period":st.get("short",""),"clock":str(st.get("timer","")),"homeLogo":teams.get("home",{}).get("logo",""),"awayLogo":teams.get("away",{}).get("logo","")})
    except: pass

    # Football
    try:
        resp = requests.get(LIVE_APIS["football"], headers=headers, params={"live": "all"}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            for fix in resp.json().get("response", []):
                league = fix.get("league", {})
                teams = fix.get("teams", {})
                goals = fix.get("goals", {})
                status = fix.get("fixture", {}).get("status", {})
                elapsed = status.get("elapsed") or ""
                short = status.get("short", "")
                period = "HT" if short == "HT" else f"{elapsed}'"
                all_games.append({"sport":"football","home":teams.get("home",{}).get("name","")[:3].upper(),"away":teams.get("away",{}).get("name","")[:3].upper(),"homeFull":teams.get("home",{}).get("name",""),"awayFull":teams.get("away",{}).get("name",""),"homeScore":goals.get("home") or 0,"awayScore":goals.get("away") or 0,"period":period,"clock":"","league":league.get("name",""),"homeLogo":teams.get("home",{}).get("logo",""),"awayLogo":teams.get("away",{}).get("logo","")})
    except: pass

    result = {"games": all_games, "count": len(all_games)}
    set_cache(cache_key, result)
    return jsonify(result)
