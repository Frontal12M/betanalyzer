"""Player props routes."""
from flask import Blueprint, jsonify, request as flask_request
import requests
from datetime import datetime, timezone
from config import ODDS_API_KEY, ODDS_API_BASE, SPORTS, CACHE_TTL_ODDS, CACHE_TTL_ANALYSIS
from services.cache import get_cached, set_cache, track_api
from utils.helpers import odds_to_prob, odds_to_decimal

bp = Blueprint('props', __name__)

PROP_MARKETS = {
    "nba": {"player_points": "Puntos", "player_rebounds": "Rebotes", "player_assists": "Asistencias", "player_threes": "Triples"},
    "nfl": {"player_pass_tds": "TDs Pase", "player_rush_yds": "Yds Carrera", "player_reception_yds": "Yds Recepcion", "player_anytime_td": "Anota TD"},
    "nhl": {"player_points": "Puntos", "player_shots_on_goal": "Tiros a Gol", "player_assists": "Asistencias"},
}
PROP_MARKETS_FUTBOL = {"player_goal_scorer_anytime": "Anota Gol", "player_shots_on_target": "Tiros a Puerta", "player_assists": "Asistencias"}
FUTBOL_ODDS_SPORTS = ["soccer_epl", "soccer_spain_la_liga", "soccer_italy_serie_a", "soccer_germany_bundesliga", "soccer_france_ligue_one", "soccer_usa_mls", "soccer_mexico_ligamx", "soccer_uefa_champs_league", "soccer_spain_copa_del_rey"]


@bp.route("/api/props/events/<sport>")
def get_props_events(sport):
    cache_key = f"props_events_{sport}"
    cached = get_cached(cache_key, CACHE_TTL_ODDS)
    if cached: return jsonify(cached)
    try:
        if sport == "futbol":
            all_events = []
            for sk in FUTBOL_ODDS_SPORTS[:4]:
                resp = requests.get(f"{ODDS_API_BASE}/sports/{sk}/events", params={"apiKey": ODDS_API_KEY}, timeout=10)
                track_api("odds_api")
                if resp.status_code == 200:
                    events = resp.json()
                    for e in events: e["sport_key"] = sk
                    all_events.extend(events[:5])
            events = all_events
        else:
            odds_sport = SPORTS.get(sport)
            if not odds_sport: return jsonify({"error": f"Deporte '{sport}' no soportado"}), 400
            resp = requests.get(f"{ODDS_API_BASE}/sports/{odds_sport}/events", params={"apiKey": ODDS_API_KEY}, timeout=10)
            track_api("odds_api")
            if resp.status_code != 200: return jsonify({"error": "No se pudieron obtener eventos"}), 500
            events = resp.json()
        now = datetime.now(timezone.utc).isoformat()
        upcoming = [e for e in events if e.get("commence_time", "") > now]
        upcoming.sort(key=lambda x: x.get("commence_time", ""))
        result = [{"id": e["id"], "home": e.get("home_team", ""), "away": e.get("away_team", ""), "time": e.get("commence_time", ""), "sport_key": e.get("sport_key", SPORTS.get(sport, "")), "sport_title": e.get("sport_title", sport.upper())} for e in upcoming[:15]]
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route("/api/props/event/<sport>/<event_id>")
def get_event_props(sport, event_id):
    cache_key = f"props_{sport}_{event_id}"
    cached = get_cached(cache_key, CACHE_TTL_ODDS)
    if cached: return jsonify(cached)
    try:
        if sport == "futbol":
            markets_dict = PROP_MARKETS_FUTBOL
            sport_key = flask_request.args.get("sport_key", "soccer_epl")
        else:
            markets_dict = PROP_MARKETS.get(sport, {})
            sport_key = SPORTS.get(sport)
        if not markets_dict or not sport_key: return jsonify({"error": "Deporte no soportado para props"}), 400
        market_keys = ",".join(markets_dict.keys())
        resp = requests.get(f"{ODDS_API_BASE}/sports/{sport_key}/events/{event_id}/odds", params={"apiKey": ODDS_API_KEY, "regions": "us", "markets": market_keys, "oddsFormat": "american"}, timeout=15)
        track_api("odds_api")
        if resp.status_code != 200: return jsonify({"error": "No hay props disponibles"}), 404
        data = resp.json()
        bookmakers = data.get("bookmakers", [])
        props_by_market = {}
        for bk in bookmakers:
            bk_name = bk.get("title", bk.get("key", ""))
            for mkt in bk.get("markets", []):
                mkt_key = mkt.get("key", ""); mkt_label = markets_dict.get(mkt_key, mkt_key)
                if mkt_key not in props_by_market: props_by_market[mkt_key] = {"label": mkt_label, "players": {}}
                for outcome in mkt.get("outcomes", []):
                    player = outcome.get("description", "Unknown"); name = outcome.get("name", ""); price = outcome.get("price", 0); point = outcome.get("point")
                    player_key = f"{player}_{name}_{point}"
                    if player_key not in props_by_market[mkt_key]["players"]:
                        props_by_market[mkt_key]["players"][player_key] = {"player": player, "type": name, "line": point, "best_odds": price, "best_book": bk_name, "odds_count": 1}
                    else:
                        existing = props_by_market[mkt_key]["players"][player_key]
                        existing["odds_count"] += 1
                        if price > existing["best_odds"]: existing["best_odds"] = price; existing["best_book"] = bk_name
        result_markets = []
        for mkt_key, mkt_data in props_by_market.items():
            players_list = sorted(mkt_data["players"].values(), key=lambda x: (x["player"], x["type"]))
            grouped = {}
            for p in players_list:
                if p["player"] not in grouped: grouped[p["player"]] = {"player": p["player"], "lines": []}
                grouped[p["player"]]["lines"].append({"type": p["type"], "line": p["line"], "odds": p["best_odds"], "book": p["best_book"], "books_count": p["odds_count"]})
            result_markets.append({"market": mkt_key, "label": mkt_data["label"], "players": list(grouped.values())})
        result = {"event": {"id": event_id, "home": data.get("home_team", ""), "away": data.get("away_team", ""), "time": data.get("commence_time", "")}, "markets": result_markets, "bookmakers_count": len(bookmakers)}
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route("/api/props/auto-ticket/<sport>")
def auto_generate_prop_tickets(sport):
    cache_key = f"prop_tickets_{sport}"
    cached = get_cached(cache_key, CACHE_TTL_ANALYSIS)
    if cached: return jsonify(cached)
    try:
        if sport == "futbol":
            markets_dict = PROP_MARKETS_FUTBOL; odds_sports = FUTBOL_ODDS_SPORTS[:3]
        else:
            markets_dict = PROP_MARKETS.get(sport, {}); odds_sport = SPORTS.get(sport)
            if not odds_sport: return jsonify({"error": f"Deporte '{sport}' no soportado"}), 400
            odds_sports = [odds_sport]
        all_events = []
        for sk in odds_sports:
            resp = requests.get(f"{ODDS_API_BASE}/sports/{sk}/events", params={"apiKey": ODDS_API_KEY}, timeout=10)
            track_api("odds_api")
            if resp.status_code == 200:
                events = resp.json(); now = datetime.now(timezone.utc).isoformat()
                for e in events:
                    if e.get("commence_time", "") > now: e["sport_key"] = sk; all_events.append(e)
        all_events.sort(key=lambda x: x.get("commence_time", "")); all_events = all_events[:8]
        if not all_events: return jsonify({"error": "No hay eventos disponibles"}), 404
        all_props = []
        for event in all_events:
            eid = event["id"]; sk = event.get("sport_key", odds_sports[0])
            market_keys = ",".join(markets_dict.keys())
            resp = requests.get(f"{ODDS_API_BASE}/sports/{sk}/events/{eid}/odds", params={"apiKey": ODDS_API_KEY, "regions": "us", "markets": market_keys, "oddsFormat": "american"}, timeout=15)
            track_api("odds_api")
            if resp.status_code != 200: continue
            data = resp.json(); bookmakers = data.get("bookmakers", [])
            home = data.get("home_team", event.get("home_team", "")); away = data.get("away_team", event.get("away_team", ""))
            match_time = data.get("commence_time", event.get("commence_time", ""))
            for bk in bookmakers:
                bk_name = bk.get("title", bk.get("key", ""))
                for mkt in bk.get("markets", []):
                    mkt_key = mkt.get("key", ""); mkt_label = markets_dict.get(mkt_key, mkt_key)
                    for outcome in mkt.get("outcomes", []):
                        if outcome.get("name") not in ("Over", "Yes"): continue
                        player = outcome.get("description", ""); price = outcome.get("price", 0); point = outcome.get("point")
                        if not player or price == 0: continue
                        prop_id = f"{player}_{mkt_key}_{point}"
                        existing = None
                        for p in all_props:
                            if p["id"] == prop_id: existing = p; break
                        if existing:
                            existing["books"].append({"book": bk_name, "odds": price})
                            if price > existing["best_odds"]: existing["best_odds"] = price; existing["best_book"] = bk_name
                        else:
                            all_props.append({"id": prop_id, "player": player, "market": mkt_label, "market_key": mkt_key, "line": point, "best_odds": price, "best_book": bk_name, "match": f"{home} vs {away}", "home": home, "away": away, "time": match_time, "books": [{"book": bk_name, "odds": price}]})
        if not all_props: return jsonify({"error": "No hay props disponibles"}), 404

        for p in all_props:
            books_count = len(p["books"]); odds = p["best_odds"]
            if -130 <= odds <= -100: odds_score = 90
            elif -150 <= odds < -130: odds_score = 75
            elif 100 <= odds <= 120: odds_score = 80
            elif 120 < odds <= 150: odds_score = 65
            elif odds < -150: odds_score = 50
            else: odds_score = 40
            consensus_score = min(books_count * 15, 60)
            p["value_score"] = odds_score + consensus_score; p["books_count"] = books_count
            if odds <= -110 and books_count >= 3: p["tier"] = "seguro"
            elif -150 <= odds <= 120 and books_count >= 2: p["tier"] = "medio"
            else: p["tier"] = "riesgo"

        all_props.sort(key=lambda x: x["value_score"], reverse=True)
        safe_picks = [p for p in all_props if p["tier"] == "seguro"][:3]
        medium_picks = sorted([p for p in all_props if p["value_score"] >= 70], key=lambda x: x["value_score"], reverse=True)
        risky_picks = sorted([p for p in all_props if 100 <= p["best_odds"] <= 200], key=lambda x: x["best_odds"], reverse=True)

        def diversify(picks, max_picks=3):
            result = []; seen_matches = set()
            for p in picks:
                if p["match"] not in seen_matches and len(result) < max_picks: result.append(p); seen_matches.add(p["match"])
            if len(result) < max_picks:
                for p in picks:
                    if p not in result and len(result) < max_picks: result.append(p)
            return result

        def _calc_real_prob(p):
            odds = p["best_odds"]; books = p["books"]
            implied = odds_to_prob(odds)
            all_implied = [odds_to_prob(b["odds"]) for b in books]
            avg_implied = sum(all_implied) / len(all_implied) if all_implied else implied
            margin_adj = 4.5; real_prob = min(max(avg_implied - margin_adj, 10), 90)
            if len(books) >= 6: real_prob += 2
            elif len(books) >= 4: real_prob += 1
            return round(min(real_prob, 90), 1)

        def _risk_level(prob):
            if prob >= 55: return {"level": "bajo", "color": "#22c55e", "label": "SEGURO"}
            elif prob >= 45: return {"level": "medio", "color": "#eab308", "label": "MEDIO"}
            else: return {"level": "alto", "color": "#ef4444", "label": "RIESGO"}

        def format_pick(p):
            prob = _calc_real_prob(p); risk = _risk_level(prob); dec_odds = odds_to_decimal(p["best_odds"])
            return {"player": p["player"], "market": p["market"], "line": p["line"], "odds": p["best_odds"], "odds_decimal": dec_odds, "book": p["best_book"], "match": p["match"], "time": p["time"], "books_count": p["books_count"], "value_score": p["value_score"], "probability": prob, "risk": risk}

        def calc_combined(picks):
            combined = 1.0
            for p in picks: combined *= p.get("odds_decimal", odds_to_decimal(p.get("odds", -110)))
            return round(combined, 2)

        def calc_parlay_prob(formatted_picks):
            prob = 1.0
            for p in formatted_picks: prob *= (p["probability"] / 100)
            return round(prob * 100, 1)

        def kelly_bet(prob, decimal_odds, bankroll=343):
            p = prob / 100; q = 1 - p; b = decimal_odds - 1
            if b <= 0: return 0
            kelly = (p * b - q) / b; quarter_kelly = max(kelly * 0.25, 0)
            return min(round(quarter_kelly * bankroll, 0), bankroll * 0.1)

        tickets = []
        safe_ticket = diversify(safe_picks, 2)
        medium_ticket = diversify(medium_picks, 3)
        risky_ticket = diversify(risky_picks + medium_picks, 4)

        for name, emoji, desc, ticket_picks in [
            ("SEGURO", "\uD83D\uDFE2", "Props de estrellas vs defensas debiles. Alta probabilidad.", safe_ticket),
            ("VALOR", "\uD83D\uDFE1", "Balance riesgo/recompensa. Momios parejos con buen valor.", medium_ticket),
            ("RIESGO", "\uD83D\uDD34", "Cuota alta. Props con plus money para retorno grande.", risky_ticket),
        ]:
            if ticket_picks:
                formatted = [format_pick(p) for p in ticket_picks]
                combined = calc_combined(formatted); parlay_prob = calc_parlay_prob(formatted)
                suggested = max(kelly_bet(parlay_prob, combined), 10 if name == "RIESGO" else 15 if name == "VALOR" else 20)
                tickets.append({"name": name, "emoji": emoji, "description": desc, "picks": formatted, "combined_odds": combined, "parlay_probability": parlay_prob, "potential_100": round(combined * 100, 2), "suggested_bet": suggested})

        result = {"sport": sport, "tickets": tickets, "total_props_analyzed": len(all_props), "games_analyzed": len(all_events), "generated_at": datetime.now(timezone.utc).isoformat()}
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"error": str(e)}), 500
