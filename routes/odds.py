"""Odds routes."""
from flask import Blueprint, jsonify, request
import requests
from datetime import datetime, timezone
from config import ODDS_API_KEY, ODDS_API_BASE, ODDS_REGIONS, ODDS_MARKETS, SPORTS, CACHE_TTL_ODDS
from services.cache import get_cached, set_cache, track_api
from utils.helpers import american_to_prob

bp = Blueprint('odds', __name__)

LEAGUE_TO_ODDS = {
    140: "soccer_spain_la_liga", 39: "soccer_epl", 135: "soccer_italy_serie_a",
    78: "soccer_germany_bundesliga", 61: "soccer_france_ligue_one", 262: "soccer_mexico_ligamx",
    2: "soccer_uefa_champs_league", 143: "soccer_spain_copa_del_rey",
    48: "soccer_england_league_cup", 137: "soccer_italy_coppa_italia",
}


def _best_odds(game):
    best = {"home": None, "away": None, "draw": None}
    for bk in game.get("bookmakers", []):
        for m in bk.get("markets", []):
            if m.get("key") == "h2h":
                for o in m.get("outcomes", []):
                    n, p = o.get("name"), o.get("price")
                    if n == game.get("home_team") and (best["home"] is None or p > best["home"]): best["home"] = p
                    elif n == game.get("away_team") and (best["away"] is None or p > best["away"]): best["away"] = p
                    elif n == "Draw" and (best["draw"] is None or p > best["draw"]): best["draw"] = p
    return best


@bp.route("/api/odds/<sport>")
def get_odds(sport):
    if sport not in SPORTS:
        return jsonify({"error": f"Deporte '{sport}' no soportado"}), 400
    cache_key = f"odds_{sport}"
    cached = get_cached(cache_key, CACHE_TTL_ODDS)
    if cached: return jsonify(cached)
    try:
        resp = requests.get(f"{ODDS_API_BASE}/sports/{SPORTS[sport]}/odds",
            params={"apiKey": ODDS_API_KEY, "regions": ODDS_REGIONS, "markets": ODDS_MARKETS, "oddsFormat": "american"}, timeout=10)
        track_api("odds_api")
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


@bp.route("/api/odds/all")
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
            track_api("odds_api")
            if resp.status_code == 200:
                for g in resp.json():
                    start = g.get("commence_time", "")
                    if start and start > now:
                        all_games.append({"id":g.get("id"),"sport":sk,"home":g.get("home_team"),"away":g.get("away_team"),"start_time":start,"odds":_best_odds(g)})
        except: continue
    result = {"games": all_games, "count": len(all_games)}
    set_cache(cache_key, result)
    return jsonify(result)


@bp.route("/api/match/<sport>/<match_id>")
def get_match_detail(sport, match_id):
    if sport not in SPORTS:
        return jsonify({"error": "Deporte no soportado"}), 400
    cache_key = f"match_{sport}_{match_id}"
    cached = get_cached(cache_key, CACHE_TTL_ODDS)
    if cached: return jsonify(cached)
    try:
        all_markets = "h2h,spreads,totals"
        resp = requests.get(f"{ODDS_API_BASE}/sports/{SPORTS[sport]}/odds",
            params={"apiKey": ODDS_API_KEY, "regions": ODDS_REGIONS, "markets": all_markets, "oddsFormat": "american", "eventIds": match_id}, timeout=15)
        track_api("odds_api")
        resp.raise_for_status()
        data = resp.json()
        if not data:
            return jsonify({"error": "Partido no encontrado"}), 404

        game = data[0]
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

        home_probs, away_probs, draw_probs = [], [], []
        for h in h2h_odds:
            if h.get("home"): home_probs.append(american_to_prob(h["home"]))
            if h.get("away"): away_probs.append(american_to_prob(h["away"]))
            if h.get("draw"): draw_probs.append(american_to_prob(h["draw"]))

        avg_home = round(sum(home_probs)/len(home_probs), 1) if home_probs else 0
        avg_away = round(sum(away_probs)/len(away_probs), 1) if away_probs else 0
        avg_draw = round(sum(draw_probs)/len(draw_probs), 1) if draw_probs else 0

        best_home = max([h.get("home",0) for h in h2h_odds if h.get("home")], default=0)
        best_away = max([h.get("away",0) for h in h2h_odds if h.get("away")], default=0)
        best_draw = max([h.get("draw",0) for h in h2h_odds if h.get("draw")], default=0)

        probs = {"home": avg_home, "away": avg_away, "draw": avg_draw}
        best_pick = max(probs, key=probs.get)
        pick_name = game["home_team"] if best_pick == "home" else game["away_team"] if best_pick == "away" else "Empate"

        result = {
            "id": match_id, "sport": sport,
            "home": game["home_team"], "away": game["away_team"],
            "start_time": game.get("commence_time"),
            "probabilities": {"home": avg_home, "away": avg_away, "draw": avg_draw},
            "best_odds": {"home": best_home, "away": best_away, "draw": best_draw},
            "h2h": h2h_odds, "totals": totals_odds, "spreads": spreads_odds,
            "pick": {"team": pick_name, "type": best_pick, "probability": probs[best_pick]},
            "bookmakers_count": len(game.get("bookmakers", [])),
        }
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route("/api/odds/by-league/<int:league_id>")
def get_odds_by_league(league_id):
    odds_key = LEAGUE_TO_ODDS.get(league_id)
    if not odds_key:
        return jsonify({"odds": {}})

    cache_key = f"league_odds_{league_id}"
    cached = get_cached(cache_key, CACHE_TTL_ODDS)
    if cached: return jsonify(cached)

    try:
        resp = requests.get(f"{ODDS_API_BASE}/sports/{odds_key}/odds",
            params={"apiKey": ODDS_API_KEY, "regions": ODDS_REGIONS, "markets": "h2h,totals", "oddsFormat": "decimal"}, timeout=10)
        track_api("odds_api")
        if resp.status_code != 200:
            return jsonify({"odds": {}})

        odds_map = {}
        for game in resp.json():
            home = game.get("home_team", "")
            away = game.get("away_team", "")
            key = f"{home}_vs_{away}"

            best_odds = {"home": None, "draw": None, "away": None, "over": None, "under": None}
            for bk in game.get("bookmakers", [])[:1]:
                for mkt in bk.get("markets", []):
                    if mkt["key"] == "h2h":
                        for o in mkt["outcomes"]:
                            if o["name"] == home: best_odds["home"] = o["price"]
                            elif o["name"] == away: best_odds["away"] = o["price"]
                            elif o["name"] == "Draw": best_odds["draw"] = o["price"]
                    elif mkt["key"] == "totals":
                        for o in mkt["outcomes"]:
                            if o["name"] == "Over": best_odds["over"] = o["price"]
                            elif o["name"] == "Under": best_odds["under"] = o["price"]

            odds_map[key] = best_odds
            odds_map[home.lower()] = {**best_odds, "home_team": home, "away_team": away}
            odds_map[away.lower()] = {**best_odds, "home_team": home, "away_team": away}

        result = {"odds": odds_map, "league_id": league_id}
        set_cache(cache_key, result)
        return jsonify(result)
    except:
        return jsonify({"odds": {}})
