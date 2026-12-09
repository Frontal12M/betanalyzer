from flask import Flask, jsonify, request, render_template
from flask_cors import CORS
import requests
import time
import json
import os
from datetime import datetime, timezone
from config import *

app = Flask(__name__)
CORS(app)

# =============================================================
# TICKET TRACKING DATABASE (JSON file)
# =============================================================
TICKETS_FILE = os.path.join(os.path.dirname(__file__), "tickets.json")

def load_tickets():
    if os.path.exists(TICKETS_FILE):
        with open(TICKETS_FILE, "r") as f:
            return json.load(f)
    return {"budget": 100, "tickets": [], "stats": {"total_bet": 0, "total_won": 0, "wins": 0, "losses": 0, "pending": 0}}

def save_tickets(data):
    with open(TICKETS_FILE, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

# =============================================================
# CACHE
# =============================================================
cache = {}

def get_cached(key, ttl):
    if key in cache:
        data, ts = cache[key]
        if time.time() - ts < ttl:
            return data
    return None

def set_cache(key, data):
    cache[key] = (data, time.time())

# =============================================================
# FRONTEND
# =============================================================
@app.route("/")
def index():
    return render_template("index.html")

# =============================================================
# LIVE GAMES - ALL SPORTS
# =============================================================
@app.route("/api/live/all")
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

# =============================================================
# ODDS
# =============================================================
@app.route("/api/odds/<sport>")
def get_odds(sport):
    if sport not in SPORTS:
        return jsonify({"error": f"Deporte '{sport}' no soportado"}), 400
    cache_key = f"odds_{sport}"
    cached = get_cached(cache_key, CACHE_TTL_ODDS)
    if cached: return jsonify(cached)
    try:
        resp = requests.get(f"{ODDS_API_BASE}/sports/{SPORTS[sport]}/odds",
            params={"apiKey": ODDS_API_KEY, "regions": ODDS_REGIONS, "markets": ODDS_MARKETS, "oddsFormat": "american"}, timeout=10)
        resp.raise_for_status()
        games = []
        for game in resp.json():
            p = {"id":game.get("id"),"sport":sport,"home":game.get("home_team"),"away":game.get("away_team"),"start_time":game.get("commence_time"),"bookmakers":[]}
            for bk in game.get("bookmakers",[])[:3]:
                b = {"name":bk.get("title"),"markets":{}}
                for m in bk.get("markets",[]):
                    mk = {"key":m.get("key"),"outcomes":[{"name":o.get("name"),"price":o.get("price"),"point":o.get("point")} for o in m.get("outcomes",[])]}
                    b["markets"][m.get("key")] = mk
                p["bookmakers"].append(b)
            games.append(p)
        result = {"sport": sport, "games": games, "count": len(games)}
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/odds/all")
def get_all_odds():
    cache_key = "odds_all"
    cached = get_cached(cache_key, CACHE_TTL_ODDS)
    if cached: return jsonify(cached)
    all_games = []
    now = datetime.now(timezone.utc).isoformat()
    for sk in SPORTS:
        try:
            resp = requests.get(f"{ODDS_API_BASE}/sports/{SPORTS[sk]}/odds",
                params={"apiKey": ODDS_API_KEY, "regions": ODDS_REGIONS, "markets": "h2h", "oddsFormat": "american"}, timeout=10)
            if resp.status_code == 200:
                for g in resp.json():
                    start = g.get("commence_time", "")
                    if start and start > now:  # Only future games
                        all_games.append({"id":g.get("id"),"sport":sk,"home":g.get("home_team"),"away":g.get("away_team"),"start_time":start,"odds":_best_odds(g)})
        except: continue
    result = {"games": all_games, "count": len(all_games)}
    set_cache(cache_key, result)
    return jsonify(result)

def _best_odds(game):
    best = {"home":None,"away":None,"draw":None}
    for bk in game.get("bookmakers",[]):
        for m in bk.get("markets",[]):
            if m.get("key") == "h2h":
                for o in m.get("outcomes",[]):
                    n, p = o.get("name"), o.get("price")
                    if n == game.get("home_team") and (best["home"] is None or p > best["home"]): best["home"] = p
                    elif n == game.get("away_team") and (best["away"] is None or p > best["away"]): best["away"] = p
                    elif n == "Draw" and (best["draw"] is None or p > best["draw"]): best["draw"] = p
    return best

# =============================================================
# FOOTBALL SPECIFIC
# =============================================================
@app.route("/api/football/live")
def get_football_live():
    cache_key = "football_live"
    cached = get_cached(cache_key, CACHE_TTL_LIVE)
    if cached: return jsonify(cached)
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
            headers={"x-apisports-key": FOOTBALL_API_KEY}, params={"live": "all"}, timeout=10)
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

@app.route("/api/football/upcoming/<league>")
def get_football_upcoming(league):
    if league not in FOOTBALL_LEAGUES:
        return jsonify({"error": f"Liga '{league}' no soportada"}), 400
    cache_key = f"football_upcoming_{league}"
    cached = get_cached(cache_key, CACHE_TTL_UPCOMING)
    if cached: return jsonify(cached)
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"league": FOOTBALL_LEAGUES[league], "season": 2026, "next": 10}, timeout=10)
        resp.raise_for_status()
        games = [{"id":f.get("fixture",{}).get("id"),"date":f.get("fixture",{}).get("date"),"home":f.get("teams",{}).get("home",{}).get("name"),"away":f.get("teams",{}).get("away",{}).get("name")} for f in resp.json().get("response",[])]
        result = {"league": league, "games": games, "count": len(games)}
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/football/standings/<league>")
def get_football_standings(league):
    if league not in FOOTBALL_LEAGUES:
        return jsonify({"error": f"Liga '{league}' no soportada"}), 400
    cache_key = f"football_standings_{league}"
    cached = get_cached(cache_key, CACHE_TTL_UPCOMING)
    if cached: return jsonify(cached)
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/standings",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"league": FOOTBALL_LEAGUES[league], "season": 2026}, timeout=10)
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

# =============================================================
# MATCH DETAIL - All markets for one game
# =============================================================
@app.route("/api/match/<sport>/<match_id>")
def get_match_detail(sport, match_id):
    if sport not in SPORTS:
        return jsonify({"error": "Deporte no soportado"}), 400
    cache_key = f"match_{sport}_{match_id}"
    cached = get_cached(cache_key, CACHE_TTL_ODDS)
    if cached: return jsonify(cached)
    try:
        # Get all available markets
        all_markets = "h2h,spreads,totals"
        resp = requests.get(f"{ODDS_API_BASE}/sports/{SPORTS[sport]}/odds",
            params={"apiKey": ODDS_API_KEY, "regions": ODDS_REGIONS, "markets": all_markets, "oddsFormat": "american", "eventIds": match_id}, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        if not data:
            return jsonify({"error": "Partido no encontrado"}), 404

        game = data[0]
        # Process all bookmakers and markets
        h2h_odds = []
        totals_odds = []
        spreads_odds = []

        for bk in game.get("bookmakers", []):
            bk_name = bk.get("title")
            for market in bk.get("markets", []):
                key = market.get("key")
                outcomes = market.get("outcomes", [])
                if key == "h2h":
                    entry = {"bookmaker": bk_name}
                    for o in outcomes:
                        if o["name"] == game["home_team"]: entry["home"] = o["price"]
                        elif o["name"] == game["away_team"]: entry["away"] = o["price"]
                        elif o["name"] == "Draw": entry["draw"] = o.get("price")
                    h2h_odds.append(entry)
                elif key == "totals":
                    for o in outcomes:
                        totals_odds.append({"bookmaker": bk_name, "type": o["name"], "line": o.get("point"), "price": o["price"]})
                elif key == "spreads":
                    for o in outcomes:
                        team = "home" if o["name"] == game["home_team"] else "away"
                        spreads_odds.append({"bookmaker": bk_name, "team": team, "team_name": o["name"], "line": o.get("point"), "price": o["price"]})

        # Calculate implied probabilities
        home_probs, away_probs, draw_probs = [], [], []
        for h in h2h_odds:
            if h.get("home"): home_probs.append(_american_to_prob(h["home"]))
            if h.get("away"): away_probs.append(_american_to_prob(h["away"]))
            if h.get("draw"): draw_probs.append(_american_to_prob(h["draw"]))

        avg_home = round(sum(home_probs)/len(home_probs), 1) if home_probs else 0
        avg_away = round(sum(away_probs)/len(away_probs), 1) if away_probs else 0
        avg_draw = round(sum(draw_probs)/len(draw_probs), 1) if draw_probs else 0

        # Best odds
        best_home = max([h.get("home",0) for h in h2h_odds if h.get("home")], default=0)
        best_away = max([h.get("away",0) for h in h2h_odds if h.get("away")], default=0)
        best_draw = max([h.get("draw",0) for h in h2h_odds if h.get("draw")], default=0)

        # Pick recommendation
        probs = {"home": avg_home, "away": avg_away, "draw": avg_draw}
        best_pick = max(probs, key=probs.get)
        pick_name = game["home_team"] if best_pick == "home" else game["away_team"] if best_pick == "away" else "Empate"

        result = {
            "id": match_id,
            "sport": sport,
            "home": game["home_team"],
            "away": game["away_team"],
            "start_time": game.get("commence_time"),
            "probabilities": {"home": avg_home, "away": avg_away, "draw": avg_draw},
            "best_odds": {"home": best_home, "away": best_away, "draw": best_draw},
            "h2h": h2h_odds,
            "totals": totals_odds,
            "spreads": spreads_odds,
            "pick": {"team": pick_name, "type": best_pick, "probability": probs[best_pick]},
            "bookmakers_count": len(game.get("bookmakers", [])),
        }
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

def _american_to_prob(odds):
    if odds > 0: return round(100 / (odds + 100) * 100, 1)
    else: return round(abs(odds) / (abs(odds) + 100) * 100, 1)

# =============================================================
# TEAM STATS (API-Football)
# =============================================================
def _search_team(name):
    """Search for a team and return its ID"""
    cache_key = f"team_search_{name}"
    cached = get_cached(cache_key, 86400)  # Cache 24h
    if cached: return cached
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/teams", headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"search": name}, timeout=10)
        if resp.status_code == 200:
            teams = resp.json().get("response", [])
            if teams:
                result = {"id": teams[0]["team"]["id"], "name": teams[0]["team"]["name"], "logo": teams[0]["team"]["logo"]}
                set_cache(cache_key, result)
                return result
    except: pass
    return None

def _get_team_fixtures(team_id, last=5):
    """Get last N fixtures for a team with basic info"""
    cache_key = f"team_fixtures_{team_id}_{last}"
    cached = get_cached(cache_key, 3600)  # Cache 1h
    if cached: return cached
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures", headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"team": team_id, "last": last}, timeout=10)
        if resp.status_code == 200:
            result = resp.json().get("response", [])
            set_cache(cache_key, result)
            return result
    except: pass
    return []

def _get_fixture_stats(fixture_id):
    """Get detailed stats for a fixture (corners, shots, fouls)"""
    cache_key = f"fixture_stats_{fixture_id}"
    cached = get_cached(cache_key, 86400)  # Cache 24h (past games don't change)
    if cached: return cached
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures/statistics", headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"fixture": fixture_id}, timeout=10)
        if resp.status_code == 200:
            result = resp.json().get("response", [])
            set_cache(cache_key, result)
            return result
    except: pass
    return []

def _get_h2h(team1_id, team2_id):
    """Get head-to-head history"""
    cache_key = f"h2h_{team1_id}_{team2_id}"
    cached = get_cached(cache_key, 86400)
    if cached: return cached
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures/headtohead", headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"h2h": f"{team1_id}-{team2_id}", "last": 5}, timeout=10)
        if resp.status_code == 200:
            result = resp.json().get("response", [])
            set_cache(cache_key, result)
            return result
    except: pass
    return []

def _extract_stat(stats, stat_name):
    """Extract a specific stat from fixture statistics"""
    for s in stats:
        if s.get("type") == stat_name:
            return s.get("value", 0)
    return 0

@app.route("/api/match/stats/<home_name>/<away_name>")
def get_match_stats(home_name, away_name):
    cache_key = f"match_stats_{home_name}_{away_name}"
    cached = get_cached(cache_key, 3600)
    if cached: return jsonify(cached)

    # Search both teams
    home_team = _search_team(home_name)
    away_team = _search_team(away_name)
    if not home_team or not away_team:
        return jsonify({"error": "No se encontraron los equipos"}), 404

    # Get last 5 fixtures per team
    home_fixtures = _get_team_fixtures(home_team["id"], 5)
    away_fixtures = _get_team_fixtures(away_team["id"], 5)

    # Get detailed stats for last 3 fixtures per team
    home_stats_list, away_stats_list = [], []
    for fix in home_fixtures[:3]:
        fid = fix.get("fixture", {}).get("id")
        if fid:
            stats = _get_fixture_stats(fid)
            for s in stats:
                if s.get("team", {}).get("id") == home_team["id"]:
                    home_stats_list.append(s.get("statistics", []))
    for fix in away_fixtures[:3]:
        fid = fix.get("fixture", {}).get("id")
        if fid:
            stats = _get_fixture_stats(fid)
            for s in stats:
                if s.get("team", {}).get("id") == away_team["id"]:
                    away_stats_list.append(s.get("statistics", []))

    def avg_stat(stats_list, name):
        vals = [_extract_stat(s, name) for s in stats_list]
        vals = [v for v in vals if v is not None and isinstance(v, (int, float))]
        return round(sum(vals)/len(vals), 1) if vals else 0

    # Calculate averages
    home_avg = {
        "goals": avg_stat(home_stats_list, "Goals") if home_stats_list else 0,
        "shots": avg_stat(home_stats_list, "Total Shots"),
        "shots_on": avg_stat(home_stats_list, "Shots on Goal"),
        "corners": avg_stat(home_stats_list, "Corner Kicks"),
        "fouls": avg_stat(home_stats_list, "Fouls"),
        "yellow": avg_stat(home_stats_list, "Yellow Cards"),
        "red": avg_stat(home_stats_list, "Red Cards"),
        "possession": avg_stat(home_stats_list, "Ball Possession"),
        "offsides": avg_stat(home_stats_list, "Offsides"),
    }
    away_avg = {
        "goals": avg_stat(away_stats_list, "Goals") if away_stats_list else 0,
        "shots": avg_stat(away_stats_list, "Total Shots"),
        "shots_on": avg_stat(away_stats_list, "Shots on Goal"),
        "corners": avg_stat(away_stats_list, "Corner Kicks"),
        "fouls": avg_stat(away_stats_list, "Fouls"),
        "yellow": avg_stat(away_stats_list, "Yellow Cards"),
        "red": avg_stat(away_stats_list, "Red Cards"),
        "possession": avg_stat(away_stats_list, "Ball Possession"),
        "offsides": avg_stat(away_stats_list, "Offsides"),
    }

    # Calculate goals from fixtures if stats didn't have them
    if not home_avg["goals"]:
        hg = []
        for f in home_fixtures:
            g = f.get("goals", {})
            ht = f.get("teams", {})
            if ht.get("home", {}).get("id") == home_team["id"]: hg.append(g.get("home", 0) or 0)
            else: hg.append(g.get("away", 0) or 0)
        home_avg["goals"] = round(sum(hg)/len(hg), 1) if hg else 0
    if not away_avg["goals"]:
        ag = []
        for f in away_fixtures:
            g = f.get("goals", {})
            at = f.get("teams", {})
            if at.get("home", {}).get("id") == away_team["id"]: ag.append(g.get("home", 0) or 0)
            else: ag.append(g.get("away", 0) or 0)
        away_avg["goals"] = round(sum(ag)/len(ag), 1) if ag else 0

    # Recent form
    def get_form(fixtures, team_id):
        form = []
        for f in fixtures[:5]:
            g = f.get("goals", {}); t = f.get("teams", {})
            is_home = t.get("home", {}).get("id") == team_id
            scored = g.get("home", 0) if is_home else g.get("away", 0)
            conceded = g.get("away", 0) if is_home else g.get("home", 0)
            if scored is None: scored = 0
            if conceded is None: conceded = 0
            if scored > conceded: form.append("W")
            elif scored == conceded: form.append("D")
            else: form.append("L")
        return form

    home_form = get_form(home_fixtures, home_team["id"])
    away_form = get_form(away_fixtures, away_team["id"])

    # H2H
    h2h = _get_h2h(home_team["id"], away_team["id"])
    h2h_summary = {"home_wins": 0, "away_wins": 0, "draws": 0, "matches": []}
    for f in h2h:
        g = f.get("goals", {}); t = f.get("teams", {})
        hg, ag = g.get("home", 0) or 0, g.get("away", 0) or 0
        hn, an = t.get("home", {}).get("name", ""), t.get("away", {}).get("name", "")
        if hg > ag:
            if t.get("home", {}).get("id") == home_team["id"]: h2h_summary["home_wins"] += 1
            else: h2h_summary["away_wins"] += 1
        elif ag > hg:
            if t.get("away", {}).get("id") == home_team["id"]: h2h_summary["home_wins"] += 1
            else: h2h_summary["away_wins"] += 1
        else: h2h_summary["draws"] += 1
        h2h_summary["matches"].append({"home": hn, "away": an, "score": f"{hg}-{ag}", "date": f.get("fixture", {}).get("date", "")[:10]})

    result = {
        "home": {"name": home_team["name"], "logo": home_team.get("logo"), "form": home_form, "avg": home_avg},
        "away": {"name": away_team["name"], "logo": away_team.get("logo"), "form": away_form, "avg": away_avg},
        "h2h": h2h_summary,
        "games_analyzed": len(home_stats_list) + len(away_stats_list),
    }
    set_cache(cache_key, result)
    return jsonify(result)

# =============================================================
# ANALYSIS & TICKETS
# =============================================================
@app.route("/api/analysis/<sport>")
def get_analysis(sport):
    if sport not in SPORTS and sport != "all":
        return jsonify({"error": f"Deporte '{sport}' no soportado"}), 400
    checks = list(SPORTS.keys()) if sport == "all" else [sport]
    picks = []
    now = datetime.now(timezone.utc).isoformat()
    for s in checks:
        try:
            resp = requests.get(f"{ODDS_API_BASE}/sports/{SPORTS[s]}/odds",
                params={"apiKey": ODDS_API_KEY, "regions": ODDS_REGIONS, "markets": "h2h", "oddsFormat": "decimal"}, timeout=10)
            if resp.status_code != 200: continue
            for g in resp.json():
                if g.get("commence_time", "") <= now: continue
                a = _analyze(g, s, min_prob=0)  # Show ALL matches
                if a: picks.append(a)
        except: continue
    picks.sort(key=lambda x: x["confidence_score"], reverse=True)
    return jsonify({"picks": picks[:30], "generated_at": datetime.now(timezone.utc).isoformat()})

def _analyze(game, sport, min_prob=0):
    home, away = game.get("home_team"), game.get("away_team")
    ho, ao, do_ = [], [], []
    for bk in game.get("bookmakers",[]):
        for m in bk.get("markets",[]):
            if m.get("key") == "h2h":
                for o in m.get("outcomes",[]):
                    if o.get("name") == home: ho.append(o.get("price",0))
                    elif o.get("name") == away: ao.append(o.get("price",0))
                    elif o.get("name") == "Draw": do_.append(o.get("price",0))
    if not ho or not ao: return None
    ah, aa = sum(ho)/len(ho), sum(ao)/len(ao)
    ad = sum(do_)/len(do_) if do_ else 0
    hp, ap = (1/ah)*100 if ah>0 else 0, (1/aa)*100 if aa>0 else 0
    dp = (1/ad)*100 if ad>0 else 0
    if hp > ap and hp > dp: pick, prob, odds = home, hp, ah
    elif ap > hp and ap > dp: pick, prob, odds = away, ap, aa
    elif dp > 0: pick, prob, odds = "Empate", dp, ad
    else: pick, prob, odds = home, hp, ah
    if prob < min_prob: return None
    conf = "alta" if prob >= 75 else "media" if prob >= 65 else "baja"
    return {"sport":sport,"match":f"{home} vs {away}","home":home,"away":away,"start_time":game.get("commence_time"),"pick":pick,"probability":round(prob,1),"odds_decimal":round(odds,2),"confidence":conf,"confidence_score":round(prob,1),"home_prob":round(hp,1),"away_prob":round(ap,1),"draw_prob":round(dp,1)}

@app.route("/api/ticket/generate")
def generate_ticket():
    legs = int(request.args.get("legs", 3))
    min_conf = float(request.args.get("min_confidence", 55))
    sport_filter = request.args.get("sport", "all")
    picks = []
    now = datetime.now(timezone.utc).isoformat()
    checks = list(SPORTS.keys()) if sport_filter == "all" else [sport_filter] if sport_filter in SPORTS else list(SPORTS.keys())
    for sk in checks:
        try:
            resp = requests.get(f"{ODDS_API_BASE}/sports/{SPORTS[sk]}/odds",
                params={"apiKey": ODDS_API_KEY, "regions": ODDS_REGIONS, "markets": "h2h", "oddsFormat": "decimal"}, timeout=10)
            if resp.status_code != 200: continue
            for g in resp.json():
                if g.get("commence_time", "") <= now: continue
                a = _analyze(g, sk, min_prob=min_conf)
                if a: picks.append(a)
        except: continue
    picks.sort(key=lambda x: x["confidence_score"], reverse=True)
    sel = picks[:legs]
    combined = 1.0
    for p in sel: combined *= p["odds_decimal"]
    return jsonify({"ticket":{"type":"parlay","legs":len(sel),"picks":sel,"combined_odds":round(combined,2),"potential_return_per_100":round(combined*100,2)},"generated_at":datetime.now(timezone.utc).isoformat()})

# =============================================================
# TICKET TRACKING
# =============================================================
@app.route("/api/tickets", methods=["GET"])
def get_tickets():
    data = load_tickets()
    # Recalculate stats
    stats = {"total_bet": 0, "total_won": 0, "wins": 0, "losses": 0, "pending": 0}
    for t in data["tickets"]:
        stats["total_bet"] += t.get("amount", 0)
        if t["status"] == "won":
            stats["wins"] += 1
            stats["total_won"] += t.get("payout", 0)
        elif t["status"] == "lost":
            stats["losses"] += 1
        else:
            stats["pending"] += 1
    data["stats"] = stats
    profit = stats["total_won"] - stats["total_bet"]
    total_decided = stats["wins"] + stats["losses"]
    data["stats"]["profit"] = round(profit, 2)
    data["stats"]["roi"] = round((profit / stats["total_bet"]) * 100, 1) if stats["total_bet"] > 0 else 0
    data["stats"]["win_rate"] = round((stats["wins"] / total_decided) * 100, 1) if total_decided > 0 else 0
    return jsonify(data)

@app.route("/api/tickets/save", methods=["POST"])
def save_ticket():
    data = load_tickets()
    ticket = request.json
    ticket["id"] = len(data["tickets"]) + 1
    ticket["created_at"] = datetime.now(timezone.utc).isoformat()
    ticket["status"] = "pending"  # pending, won, lost
    ticket["payout"] = 0
    if "amount" not in ticket:
        ticket["amount"] = 100
    data["tickets"].append(ticket)
    save_tickets(data)
    return jsonify({"success": True, "ticket_id": ticket["id"], "message": f"Ticket #{ticket['id']} guardado"})

@app.route("/api/tickets/<int:ticket_id>/result", methods=["POST"])
def update_ticket_result(ticket_id):
    data = load_tickets()
    for t in data["tickets"]:
        if t["id"] == ticket_id:
            result = request.json
            t["status"] = result.get("status", "lost")  # won or lost
            if t["status"] == "won":
                t["payout"] = round(t["amount"] * t.get("combined_odds", 1), 2)
            else:
                t["payout"] = 0
            save_tickets(data)
            return jsonify({"success": True, "ticket": t})
    return jsonify({"error": "Ticket no encontrado"}), 404

@app.route("/api/tickets/<int:ticket_id>/delete", methods=["POST"])
def delete_ticket(ticket_id):
    data = load_tickets()
    data["tickets"] = [t for t in data["tickets"] if t["id"] != ticket_id]
    save_tickets(data)
    return jsonify({"success": True})

@app.route("/api/tickets/budget", methods=["POST"])
def update_budget():
    data = load_tickets()
    data["budget"] = request.json.get("budget", 100)
    save_tickets(data)
    return jsonify({"success": True, "budget": data["budget"]})

@app.route("/api/health")
def health():
    return jsonify({"status":"ok","version":"4.0.0","name":"BetAnalyzer Pro API"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=True)
