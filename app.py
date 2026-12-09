from flask import Flask, jsonify, request, render_template
from flask_cors import CORS
import requests
import time
from datetime import datetime, timezone
from config import *

app = Flask(__name__)
CORS(app)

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
    for sk in SPORTS:
        try:
            resp = requests.get(f"{ODDS_API_BASE}/sports/{SPORTS[sk]}/odds",
                params={"apiKey": ODDS_API_KEY, "regions": ODDS_REGIONS, "markets": "h2h", "oddsFormat": "american"}, timeout=10)
            if resp.status_code == 200:
                for g in resp.json():
                    all_games.append({"sport":sk,"home":g.get("home_team"),"away":g.get("away_team"),"start_time":g.get("commence_time"),"odds":_best_odds(g)})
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
# ANALYSIS & TICKETS
# =============================================================
@app.route("/api/analysis/<sport>")
def get_analysis(sport):
    if sport not in SPORTS and sport != "all":
        return jsonify({"error": f"Deporte '{sport}' no soportado"}), 400
    checks = list(SPORTS.keys()) if sport == "all" else [sport]
    picks = []
    for s in checks:
        try:
            resp = requests.get(f"{ODDS_API_BASE}/sports/{SPORTS[s]}/odds",
                params={"apiKey": ODDS_API_KEY, "regions": ODDS_REGIONS, "markets": "h2h", "oddsFormat": "decimal"}, timeout=10)
            if resp.status_code != 200: continue
            for g in resp.json():
                a = _analyze(g, s)
                if a: picks.append(a)
        except: continue
    picks.sort(key=lambda x: x["confidence_score"], reverse=True)
    return jsonify({"picks": picks[:15], "generated_at": datetime.now(timezone.utc).isoformat()})

def _analyze(game, sport):
    home, away = game.get("home_team"), game.get("away_team")
    ho, ao = [], []
    for bk in game.get("bookmakers",[]):
        for m in bk.get("markets",[]):
            if m.get("key") == "h2h":
                for o in m.get("outcomes",[]):
                    if o.get("name") == home: ho.append(o.get("price",0))
                    elif o.get("name") == away: ao.append(o.get("price",0))
    if not ho or not ao: return None
    ah, aa = sum(ho)/len(ho), sum(ao)/len(ao)
    hp, ap = (1/ah)*100 if ah>0 else 0, (1/aa)*100 if aa>0 else 0
    if hp > ap: pick, prob, odds = home, hp, ah
    else: pick, prob, odds = away, ap, aa
    if prob < 55: return None
    conf = "alta" if prob >= 75 else "media" if prob >= 65 else "baja"
    return {"sport":sport,"match":f"{home} vs {away}","home":home,"away":away,"start_time":game.get("commence_time"),"pick":pick,"probability":round(prob,1),"odds_decimal":round(odds,2),"confidence":conf,"confidence_score":round(prob,1),"home_prob":round(hp,1),"away_prob":round(ap,1)}

@app.route("/api/ticket/generate")
def generate_ticket():
    legs = int(request.args.get("legs", 3))
    min_conf = float(request.args.get("min_confidence", 65))
    picks = []
    for sk in SPORTS:
        try:
            resp = requests.get(f"{ODDS_API_BASE}/sports/{SPORTS[sk]}/odds",
                params={"apiKey": ODDS_API_KEY, "regions": ODDS_REGIONS, "markets": "h2h", "oddsFormat": "decimal"}, timeout=10)
            if resp.status_code != 200: continue
            for g in resp.json():
                a = _analyze(g, sk)
                if a and a["confidence_score"] >= min_conf: picks.append(a)
        except: continue
    picks.sort(key=lambda x: x["confidence_score"], reverse=True)
    sel = picks[:legs]
    combined = 1.0
    for p in sel: combined *= p["odds_decimal"]
    return jsonify({"ticket":{"type":"parlay","legs":len(sel),"picks":sel,"combined_odds":round(combined,2),"potential_return_per_100":round(combined*100,2)},"generated_at":datetime.now(timezone.utc).isoformat()})

@app.route("/api/health")
def health():
    return jsonify({"status":"ok","version":"3.0.0","name":"BetAnalyzer Pro API"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=True)
