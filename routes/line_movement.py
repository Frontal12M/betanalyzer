"""Line Movement tracking — detect sharp money by tracking odds changes.

Includes automatic recommendation engine based on:
- Sharp vs public money divergence (Reverse Line Movement)
- Magnitude and speed of line changes
- Spread and total movement correlation
"""
from flask import Blueprint, jsonify, request
import requests
import json
import os
from datetime import datetime, timezone, timedelta
from config import ODDS_API_KEY, ODDS_API_BASE, ODDS_REGIONS, SPORTS, CACHE_TTL_ODDS
from services.cache import get_cached, set_cache, track_api

bp = Blueprint('line_movement', __name__)

# Storage for odds snapshots
ODDS_HISTORY_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "odds_history.json")


def load_odds_history():
    if os.path.exists(ODDS_HISTORY_FILE):
        try:
            with open(ODDS_HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, UnicodeDecodeError):
            pass
    return {"snapshots": {}}


def save_odds_history(data):
    with open(ODDS_HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=True)


def _game_key(home, away):
    """Create a unique key for a game"""
    return f"{home}_vs_{away}".lower().replace(" ", "_")



def _generate_analysis(game_data, last_snapshot, moves):
    """Generate a mini-analysis for each game based on current odds and movements."""
    home = game_data["home"]
    away = game_data["away"]

    h2h_home = last_snapshot.get("h2h_home")
    h2h_away = last_snapshot.get("h2h_away")
    h2h_draw = last_snapshot.get("h2h_draw")
    total_pt = last_snapshot.get("total_point")
    spread_pt = last_snapshot.get("spread_point")

    analysis = []

    # 1. Who is favored?
    if h2h_home and h2h_away:
        if h2h_home < h2h_away:
            prob_home = round(1 / h2h_home * 100, 1)
            analysis.append(f"{home} es FAVORITO con {prob_home}% de probabilidad implicita (momio {h2h_home})")
        elif h2h_away < h2h_home:
            prob_away = round(1 / h2h_away * 100, 1)
            analysis.append(f"{away} es FAVORITO con {prob_away}% de probabilidad implicita (momio {h2h_away})")
        else:
            analysis.append(f"Partido parejo — momios muy similares ({h2h_home} vs {h2h_away})")

        # Draw probability
        if h2h_draw:
            prob_draw = round(1 / h2h_draw * 100, 1)
            if prob_draw >= 28:
                analysis.append(f"Empate con {prob_draw}% de probabilidad — partido cerrado esperado")
            elif prob_draw >= 25:
                analysis.append(f"Empate posible ({prob_draw}%)")

    # 2. Total analysis
    if total_pt:
        analysis.append(f"Linea de total: {total_pt} goles/puntos")
        total_over = last_snapshot.get("total_over")
        total_under = last_snapshot.get("total_under")
        if total_over and total_under:
            if total_over < total_under:
                analysis.append(f"Mercado favorece el Over (momio {total_over} vs Under {total_under})")
            elif total_under < total_over:
                analysis.append(f"Mercado favorece el Under (momio {total_under} vs Over {total_over})")

    # 3. Spread analysis
    if spread_pt is not None:
        if spread_pt < 0:
            analysis.append(f"{home} da {abs(spread_pt)} puntos de ventaja (spread {spread_pt})")
        elif spread_pt > 0:
            analysis.append(f"{away} recibe {spread_pt} puntos de ventaja")

    # 4. Movement signals
    signals = []
    for key, mv in moves.items():
        if mv["direction"] == "down":
            signals.append(f"{mv['label']} bajando {abs(mv['pct_change'])}% — dinero entrando")
        elif abs(mv["pct_change"]) >= 1:
            signals.append(f"{mv['label']} subiendo {abs(mv['pct_change'])}% — dinero saliendo")

    if signals:
        analysis.append("Movimientos: " + "; ".join(signals))

    return " | ".join(analysis) if analysis else None


def _generate_recommendation(game_data, moves, biggest, is_sharp, sharp_side, last_snapshot):
    """Generate an automatic BetIQ recommendation based on line movement analysis.

    Returns a dict with pick, confidence, reasoning, and type.
    """
    home = game_data["home"]
    away = game_data["away"]
    sport = game_data.get("sport", "")
    recommendations = []

    # --- Strategy 1: Reverse Line Movement (RLM) ---
    # When the line moves AGAINST the public side = sharp money signal
    if is_sharp and sharp_side:
        # Determine which side sharps are on
        for key, mv in moves.items():
            if mv["direction"] == "down" and abs(mv["pct_change"]) >= 3:
                confidence = "high" if abs(mv["pct_change"]) >= 5 else "medium"
                pct = abs(mv["pct_change"])

                if key == "h2h_home":
                    pick = f"{home} ML"
                    reasoning = (
                        f"Momios de {home} bajaron {pct}% ({mv['open']} -> {mv['current']}). "
                        f"Dinero sharp entrando fuerte en el local. "
                        f"Movimiento de linea confirma valor en {home}."
                    )
                elif key == "h2h_away":
                    pick = f"{away} ML"
                    reasoning = (
                        f"Momios de {away} bajaron {pct}% ({mv['open']} -> {mv['current']}). "
                        f"Sharp money apoyando al visitante. "
                        f"Cuando el dinero profesional se mueve contra el publico, hay edge."
                    )
                elif key == "total_over":
                    total_pt = last_snapshot.get("total_point", "?")
                    pick = f"Over {total_pt}"
                    reasoning = (
                        f"Over bajo {pct}% ({mv['open']} -> {mv['current']}). "
                        f"Dinero sharp entrando al Over. "
                        f"Linea de total {total_pt} con presion alcista."
                    )
                elif key == "total_under":
                    total_pt = last_snapshot.get("total_point", "?")
                    pick = f"Under {total_pt}"
                    reasoning = (
                        f"Under bajo {pct}% ({mv['open']} -> {mv['current']}). "
                        f"Sharps apostando al Under. "
                        f"Linea de total {total_pt} con presion a la baja."
                    )
                elif key == "h2h_draw":
                    pick = "Empate"
                    reasoning = (
                        f"Empate bajo {pct}% ({mv['open']} -> {mv['current']}). "
                        f"Dinero sharp entrando al empate — senal inusual de value."
                    )
                else:
                    continue

                recommendations.append({
                    "pick": pick,
                    "confidence": confidence,
                    "reasoning": reasoning,
                    "type": "sharp_money",
                    "strength": pct
                })

    # --- Strategy 2: Spread movement analysis ---
    spread_pt = last_snapshot.get("spread_point")
    if spread_pt is not None:
        first_spread = None
        odds_list = game_data.get("odds", [])
        if odds_list:
            first_spread = odds_list[0].get("spread_point")

        if first_spread is not None and first_spread != spread_pt:
            spread_change = spread_pt - first_spread
            if abs(spread_change) >= 1:
                if spread_change < 0:
                    # Spread got more favorable for home
                    pick = f"{home} {spread_pt}"
                    reasoning = (
                        f"Spread movio de {first_spread} a {spread_pt} a favor de {home}. "
                        f"Movimiento de {abs(spread_change)} pts indica dinero fuerte en el local."
                    )
                else:
                    pick = f"{away} +{abs(spread_pt)}" if spread_pt < 0 else f"{away} {spread_pt}"
                    reasoning = (
                        f"Spread movio de {first_spread} a {spread_pt}. "
                        f"Linea se movio a favor de {away}, indicando value en el visitante."
                    )
                recommendations.append({
                    "pick": pick,
                    "confidence": "medium",
                    "reasoning": reasoning,
                    "type": "spread_move",
                    "strength": abs(spread_change)
                })

    # --- Strategy 3: Total line significant move ---
    total_pt = last_snapshot.get("total_point")
    if total_pt is not None and len(game_data.get("odds", [])) > 1:
        first_total = game_data["odds"][0].get("total_point")
        if first_total is not None and first_total != total_pt:
            total_change = total_pt - first_total
            if abs(total_change) >= 1.5:
                if total_change > 0:
                    pick = f"Over {total_pt}"
                    reasoning = (
                        f"Total subio de {first_total} a {total_pt} (+{total_change}). "
                        f"Movimiento grande indica expectativa de juego ofensivo."
                    )
                else:
                    pick = f"Under {total_pt}"
                    reasoning = (
                        f"Total bajo de {first_total} a {total_pt} ({total_change}). "
                        f"Movimiento defensivo fuerte, se espera juego cerrado."
                    )
                recommendations.append({
                    "pick": pick,
                    "confidence": "medium" if abs(total_change) < 3 else "high",
                    "reasoning": reasoning,
                    "type": "total_move",
                    "strength": abs(total_change)
                })

    # Pick the best recommendation (highest strength)
    if not recommendations:
        return None

    recommendations.sort(key=lambda r: r["strength"], reverse=True)
    best = recommendations[0]

    return {
        "pick": best["pick"],
        "confidence": best["confidence"],
        "reasoning": best["reasoning"],
        "type": best["type"],
        "all_signals": len(recommendations),
        "alternatives": [r["pick"] for r in recommendations[1:3]]  # up to 2 alternatives
    }


@bp.route("/api/line-movement/snapshot", methods=["POST"])
def take_snapshot():
    """Take a snapshot of current odds for all sports. Called periodically."""
    history = load_odds_history()
    now = datetime.now(timezone.utc)
    timestamp = now.isoformat()
    today = now.strftime("%Y-%m-%d")

    new_snapshots = 0

    for sport_key, odds_key in SPORTS.items():
        try:
            resp = requests.get(f"{ODDS_API_BASE}/sports/{odds_key}/odds",
                params={"apiKey": ODDS_API_KEY, "regions": ODDS_REGIONS,
                        "markets": "h2h,totals,spreads", "oddsFormat": "decimal"},
                timeout=10)
            track_api("odds_api")
            if resp.status_code != 200:
                continue

            for game in resp.json():
                home = game.get("home_team", "")
                away = game.get("away_team", "")
                commence = game.get("commence_time", "")
                gk = _game_key(home, away)

                # Only track games in the next 48 hours
                try:
                    game_time = datetime.fromisoformat(commence.replace("Z", "+00:00"))
                    if game_time < now or game_time > now + timedelta(hours=48):
                        continue
                except:
                    continue

                # Extract consensus odds (average of first 3 bookmakers)
                h2h_home, h2h_away, h2h_draw = [], [], []
                totals_over, totals_under, totals_point = [], [], None
                spreads_home, spreads_away, spreads_point = [], [], None

                for bk in game.get("bookmakers", [])[:5]:
                    for mkt in bk.get("markets", []):
                        if mkt["key"] == "h2h":
                            for o in mkt["outcomes"]:
                                if o["name"] == home: h2h_home.append(o["price"])
                                elif o["name"] == away: h2h_away.append(o["price"])
                                elif o["name"] == "Draw": h2h_draw.append(o["price"])
                        elif mkt["key"] == "totals":
                            for o in mkt["outcomes"]:
                                if o["name"] == "Over":
                                    totals_over.append(o["price"])
                                    if totals_point is None: totals_point = o.get("point")
                                elif o["name"] == "Under":
                                    totals_under.append(o["price"])
                        elif mkt["key"] == "spreads":
                            for o in mkt["outcomes"]:
                                if o["name"] == home:
                                    spreads_home.append(o["price"])
                                    if spreads_point is None: spreads_point = o.get("point")
                                elif o["name"] == away:
                                    spreads_away.append(o["price"])

                avg = lambda lst: round(sum(lst)/len(lst), 3) if lst else None

                snapshot = {
                    "timestamp": timestamp,
                    "h2h_home": avg(h2h_home),
                    "h2h_away": avg(h2h_away),
                    "h2h_draw": avg(h2h_draw),
                    "total_over": avg(totals_over),
                    "total_under": avg(totals_under),
                    "total_point": totals_point,
                    "spread_home": avg(spreads_home),
                    "spread_away": avg(spreads_away),
                    "spread_point": spreads_point,
                }

                if gk not in history["snapshots"]:
                    history["snapshots"][gk] = {
                        "home": home, "away": away, "sport": sport_key,
                        "commence_time": commence, "odds": []
                    }

                # Don't add duplicate if last snapshot is < 30 min old
                existing = history["snapshots"][gk]["odds"]
                if existing:
                    last_ts = existing[-1].get("timestamp", "")
                    try:
                        last_time = datetime.fromisoformat(last_ts.replace("Z", "+00:00"))
                        if now - last_time < timedelta(minutes=30):
                            continue
                    except:
                        pass

                history["snapshots"][gk]["odds"].append(snapshot)
                new_snapshots += 1

                # Keep max 48 snapshots per game (24 hours at 30min intervals)
                if len(history["snapshots"][gk]["odds"]) > 48:
                    history["snapshots"][gk]["odds"] = history["snapshots"][gk]["odds"][-48:]

        except Exception as e:
            print(f"[Line Movement] Error {sport_key}: {e}")
            continue

    # Clean up old games (commenced > 6 hours ago)
    keys_to_remove = []
    for gk, game_data in history["snapshots"].items():
        try:
            ct = datetime.fromisoformat(game_data["commence_time"].replace("Z", "+00:00"))
            if ct < now - timedelta(hours=6):
                keys_to_remove.append(gk)
        except:
            pass
    for k in keys_to_remove:
        del history["snapshots"][k]

    save_odds_history(history)
    return jsonify({"new_snapshots": new_snapshots, "total_games": len(history["snapshots"]),
                    "cleaned": len(keys_to_remove)})


@bp.route("/api/line-movement")
def get_line_movements():
    """Get all games with significant line movement, now with auto recommendations."""
    history = load_odds_history()
    sport_filter = request.args.get("sport", "all")
    movements = []

    for gk, game_data in history["snapshots"].items():
        # Apply sport filter
        if sport_filter != "all" and game_data.get("sport", "") != sport_filter:
            continue

        odds_list = game_data.get("odds", [])
        if not odds_list:
            continue

        first = odds_list[0]
        last = odds_list[-1]

        # Calculate movements
        moves = {}
        for key, label in [("h2h_home", "Local"), ("h2h_away", "Visitante"),
                           ("h2h_draw", "Empate"), ("total_over", "Over"),
                           ("total_under", "Under")]:
            v1 = first.get(key)
            v2 = last.get(key)
            if v1 and v2 and v1 != v2:
                change = round(v2 - v1, 3)
                pct_change = round((v2 - v1) / v1 * 100, 1)
                # Negative change in odds = more money coming in (sharps)
                direction = "down" if change < 0 else "up"
                moves[key] = {
                    "label": label, "open": v1, "current": v2,
                    "change": change, "pct_change": pct_change,
                    "direction": direction, "snapshots": len(odds_list)
                }

        # Find the biggest movement (even if no moves, include game with current odds)
        if moves:
            biggest = max(moves.values(), key=lambda x: abs(x["pct_change"]))
        else:
            biggest = {"label": "-", "open": 0, "current": 0, "pct_change": 0, "direction": "flat"}

        # Determine if sharp money signal
        is_sharp = bool(moves) and abs(biggest["pct_change"]) >= 3
        sharp_side = None
        if is_sharp:
            for key, mv in moves.items():
                if mv["direction"] == "down" and abs(mv["pct_change"]) >= 3:
                    sharp_side = mv["label"]
                    break

        # Generate automatic recommendation
        recommendation = None
        if moves:
            recommendation = _generate_recommendation(game_data, moves, biggest, is_sharp, sharp_side, last)

        entry = {
            "game_key": gk,
            "home": game_data["home"],
            "away": game_data["away"],
            "sport": game_data["sport"],
            "commence_time": game_data["commence_time"],
            "total_snapshots": len(odds_list),
            "first_snapshot": first["timestamp"],
            "last_snapshot": last["timestamp"],
            "movements": moves,
            "biggest_move": biggest,
            "is_sharp": is_sharp,
            "sharp_side": sharp_side,
            "total_point": last.get("total_point"),
            "spread_point": last.get("spread_point"),
            "current_odds": {
                "h2h_home": last.get("h2h_home"),
                "h2h_away": last.get("h2h_away"),
                "h2h_draw": last.get("h2h_draw"),
                "total_over": last.get("total_over"),
                "total_under": last.get("total_under"),
            },
        }
        # Add mini-analysis
        mini_analysis = _generate_analysis(game_data, last, moves)
        if mini_analysis:
            entry["analysis"] = mini_analysis
        if recommendation:
            entry["recommendation"] = recommendation

        movements.append(entry)

    # Sort: sharp moves first, then by biggest movement
    movements.sort(key=lambda x: (not x["is_sharp"], -abs(x["biggest_move"]["pct_change"])))

    # Gather recommended picks for quick ticket building
    recommended_picks = []
    for m in movements:
        rec = m.get("recommendation")
        if rec and rec.get("confidence") in ("high", "medium"):
            recommended_picks.append({
                "game_key": m["game_key"],
                "home": m["home"],
                "away": m["away"],
                "sport": m["sport"],
                "commence_time": m["commence_time"],
                "pick": rec["pick"],
                "confidence": rec["confidence"],
                "reasoning": rec["reasoning"],
                "type": rec["type"],
            })

    # ===== AUTO-GENERATE TICKETS BY SPORT =====
    auto_tickets = _build_auto_tickets(movements)

    return jsonify({
        "movements": movements,
        "total_games_tracked": len(history["snapshots"]),
        "significant_moves": sum(1 for m in movements if m["is_sharp"]),
        "recommendations": recommended_picks,
        "auto_tickets": auto_tickets,
        "generated_at": datetime.now(timezone.utc).isoformat()
    })


def _build_auto_tickets(movements):
    """Auto-generate ready-made tickets grouped by sport from current odds."""
    # Group games by sport
    by_sport = {}
    for m in movements:
        sport = m.get("sport", "otro")
        if sport not in by_sport:
            by_sport[sport] = []
        by_sport[sport].append(m)

    sport_labels = {
        "premier": "Premier League", "laliga": "La Liga", "ligamx": "Liga MX",
        "champions": "Champions", "copadelrey": "Copa del Rey", "bundesliga": "Bundesliga",
        "seriea": "Serie A", "ligue1": "Ligue 1", "nba": "NBA", "nfl": "NFL", "nhl": "NHL"
    }

    tickets = []

    for sport, games in by_sport.items():
        label = sport_labels.get(sport, sport.upper())
        if len(games) < 2:
            continue

        # Score each game by favorite strength
        scored = []
        for g in games:
            co = g.get("current_odds", {})
            h_home = co.get("h2h_home") or 99
            h_away = co.get("h2h_away") or 99
            h_draw = co.get("h2h_draw") or 99

            # Determine favorite
            if h_home < h_away and h_home < h_draw:
                fav_pick = g["home"] + " ML"
                fav_odds = h_home
                fav_prob = round(1 / h_home * 100, 1) if h_home > 0 else 0
            elif h_away < h_home and h_away < h_draw:
                fav_pick = g["away"] + " ML"
                fav_odds = h_away
                fav_prob = round(1 / h_away * 100, 1) if h_away > 0 else 0
            else:
                fav_pick = g["home"] + " ML"
                fav_odds = min(h_home, h_away)
                fav_prob = round(1 / fav_odds * 100, 1) if fav_odds > 0 else 0

            # Check draw value
            draw_move = g.get("movements", {}).get("h2h_draw", {})
            draw_dropping = draw_move.get("direction") == "down" if draw_move else False
            draw_prob = round(1 / h_draw * 100, 1) if h_draw and h_draw < 99 else 0

            # Total (over/under) data
            total_pt = last_snapshot.get("total_point")
            total_over_odds = co.get("h2h_home") and last_snapshot.get("total_over")  # just check it exists
            total_over_odds = last_snapshot.get("total_over") or 99
            total_under_odds = last_snapshot.get("total_under") or 99

            scored.append({
                "game": g,
                "commence_time": g.get("commence_time", ""),
                "total_point": total_pt,
                "total_over_odds": total_over_odds,
                "total_under_odds": total_under_odds,
                "fav_pick": fav_pick,
                "fav_odds": round(fav_odds, 3),
                "fav_prob": fav_prob,
                "draw_odds": round(h_draw, 3) if h_draw < 99 else None,
                "draw_prob": draw_prob,
                "draw_dropping": draw_dropping,
                "home": g["home"],
                "away": g["away"],
            })

        # Sort by favorite probability (strongest first)
        scored.sort(key=lambda x: x["fav_prob"], reverse=True)

        # --- TICKET 1: SEGURO (top 3-4 strongest favorites) ---
        safe_picks = [s for s in scored if s["fav_odds"] < 2.0][:4]
        if len(safe_picks) >= 2:
            combined = 1
            for p in safe_picks:
                combined *= p["fav_odds"]
            tickets.append({
                "name": f"{label} Seguro",
                "sport": sport,
                "type": "safe",
                "desc": f"Los {len(safe_picks)} favoritos mas fuertes de {label}",
                "picks": [{
                    "pick": p["fav_pick"],
                    "game": f"{p['home']} vs {p['away']}",
                    "odds": p["fav_odds"],
                    "prob": p["fav_prob"],
                    "home": p["home"],
                    "away": p["away"],
                    "start_time": p["commence_time"]
                } for p in safe_picks],
                "combined_odds": round(combined, 2)
            })

        # --- TICKET 2: VALUE (mix of medium favorites + draw with movement) ---
        value_picks = []
        # Add medium favorites (odds 1.5 - 2.5)
        for s in scored:
            if 1.4 <= s["fav_odds"] <= 2.5 and len(value_picks) < 3:
                value_picks.append({
                    "pick": s["fav_pick"],
                    "game": f"{s['home']} vs {s['away']}",
                    "odds": s["fav_odds"],
                    "prob": s["fav_prob"],
                    "home": s["home"],
                    "away": s["away"],
                    "start_time": s["commence_time"]
                })
        # Add best draw if money coming in
        draw_candidates = [s for s in scored if s["draw_dropping"] and s["draw_prob"] >= 25]
        if draw_candidates and len(value_picks) < 4:
            d = draw_candidates[0]
            value_picks.append({
                "pick": "Empate",
                "game": f"{d['home']} vs {d['away']}",
                "odds": d["draw_odds"],
                "prob": d["draw_prob"],
                "home": d["home"],
                "away": d["away"],
                "start_time": d["commence_time"]
            })

        if len(value_picks) >= 2:
            combined = 1
            for p in value_picks:
                combined *= p["odds"]
            tickets.append({
                "name": f"{label} Value",
                "sport": sport,
                "type": "value",
                "desc": f"Favoritos medios + empate con movimiento en {label}",
                "picks": value_picks,
                "combined_odds": round(combined, 2)
            })

        # --- TICKET 3: RIESGO (underdogs + high-odds picks) ---
        risk_picks = []
        for s in scored:
            if s["fav_odds"] >= 2.0 and len(risk_picks) < 2:
                risk_picks.append({
                    "pick": s["fav_pick"],
                    "game": f"{s['home']} vs {s['away']}",
                    "odds": s["fav_odds"],
                    "prob": s["fav_prob"],
                    "home": s["home"],
                    "away": s["away"],
                    "start_time": s["commence_time"]
                })
        # Add draws with value
        for s in scored:
            if s["draw_prob"] >= 26 and len(risk_picks) < 4:
                already = any(p["game"] == f"{s['home']} vs {s['away']}" for p in risk_picks)
                if not already:
                    risk_picks.append({
                        "pick": "Empate",
                        "game": f"{s['home']} vs {s['away']}",
                        "odds": s["draw_odds"],
                        "prob": s["draw_prob"],
                        "home": s["home"],
                        "away": s["away"],
                        "start_time": s["commence_time"]
                    })

        if len(risk_picks) >= 3:
            combined = 1
            for p in risk_picks:
                if p["odds"]:
                    combined *= p["odds"]
            tickets.append({
                "name": f"{label} Riesgo",
                "sport": sport,
                "type": "risk",
                "desc": f"Picks agresivos de {label} — alto pago",
                "picks": risk_picks,
                "combined_odds": round(combined, 2)
            })

        # --- TICKET 4: GOLES (Over 2.5 where Over is favored) ---
        goles_picks = []
        for s in scored:
            tp = s.get("total_point")
            to_odds = s.get("total_over_odds", 99)
            tu_odds = s.get("total_under_odds", 99)
            if tp and to_odds < tu_odds and to_odds < 2.1 and len(goles_picks) < 4:
                goles_picks.append({
                    "pick": f"Over {tp}",
                    "game": f"{s['home']} vs {s['away']}",
                    "odds": round(to_odds, 3),
                    "prob": round(1 / to_odds * 100, 1) if to_odds > 0 else 0,
                    "home": s["home"],
                    "away": s["away"],
                    "start_time": s["commence_time"]
                })

        if len(goles_picks) >= 2:
            combined = 1
            for p in goles_picks:
                combined *= p["odds"]
            tickets.append({
                "name": f"{label} Goles",
                "sport": sport,
                "type": "goles",
                "desc": f"Over en partidos donde el mercado favorece goles en {label}",
                "picks": goles_picks,
                "combined_odds": round(combined, 2)
            })

        # --- TICKET 5: UNDER (Under where Under is favored — defensive games) ---
        under_picks = []
        for s in scored:
            tp = s.get("total_point")
            to_odds = s.get("total_over_odds", 99)
            tu_odds = s.get("total_under_odds", 99)
            if tp and tu_odds < to_odds and tu_odds < 2.1 and len(under_picks) < 4:
                under_picks.append({
                    "pick": f"Under {tp}",
                    "game": f"{s['home']} vs {s['away']}",
                    "odds": round(tu_odds, 3),
                    "prob": round(1 / tu_odds * 100, 1) if tu_odds > 0 else 0,
                    "home": s["home"],
                    "away": s["away"],
                    "start_time": s["commence_time"]
                })

        if len(under_picks) >= 2:
            combined = 1
            for p in under_picks:
                combined *= p["odds"]
            tickets.append({
                "name": f"{label} Defensivo",
                "sport": sport,
                "type": "under",
                "desc": f"Under en partidos defensivos de {label}",
                "picks": under_picks,
                "combined_odds": round(combined, 2)
            })

    # Sort: futbol first
    sport_order = ["premier","laliga","champions","copadelrey","ligamx","bundesliga","seriea","ligue1","nba","nfl","nhl"]
    type_order = ["safe","value","goles","under","risk"]
    tickets.sort(key=lambda t: (sport_order.index(t["sport"]) if t["sport"] in sport_order else 99, type_order.index(t["type"]) if t["type"] in type_order else 99))

    return tickets


@bp.route("/api/line-movement/<game_key>")
def get_game_line_history(game_key):
    """Get detailed line history for a specific game"""
    history = load_odds_history()
    game_data = history["snapshots"].get(game_key)

    if not game_data:
        return jsonify({"error": "Game not found in tracking"}), 404

    odds_list = game_data.get("odds", [])

    # Build timeline for charting
    timeline = {
        "timestamps": [],
        "h2h_home": [], "h2h_away": [], "h2h_draw": [],
        "total_over": [], "total_under": [],
    }

    for snap in odds_list:
        timeline["timestamps"].append(snap["timestamp"])
        timeline["h2h_home"].append(snap.get("h2h_home"))
        timeline["h2h_away"].append(snap.get("h2h_away"))
        timeline["h2h_draw"].append(snap.get("h2h_draw"))
        timeline["total_over"].append(snap.get("total_over"))
        timeline["total_under"].append(snap.get("total_under"))

    return jsonify({
        "home": game_data["home"],
        "away": game_data["away"],
        "sport": game_data["sport"],
        "commence_time": game_data["commence_time"],
        "timeline": timeline,
        "total_snapshots": len(odds_list),
    })
