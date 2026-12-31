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



def _get_football_stats(home, away, sport):
    """Get predicted stats from API-Sports."""
    try:
        football_set = {"premier", "laliga", "ligamx", "champions", "copadelrey", "bundesliga",
                        "seriea", "ligue1", "championship", "portugal", "carabao", "copaitalia", "saudi"}
        if sport not in football_set:
            return None
        from services.football_api import get_fixture_by_teams, get_predictions
        from config import FOOTBALL_LEAGUES
        league_id = FOOTBALL_LEAGUES.get(sport)
        if not league_id:
            return None
        fixture = get_fixture_by_teams(home, away, league_id)
        if not fixture:
            return None
        fix_id = fixture.get("fixture", {}).get("id")
        if not fix_id:
            return None
        preds = get_predictions(fix_id)
        if not preds:
            return None
        pred = preds[0] if isinstance(preds, list) and preds else preds
        stats = {}
        home_goals = pred.get("predictions", {}).get("goals", {}).get("home")
        away_goals = pred.get("predictions", {}).get("goals", {}).get("away")
        if home_goals and away_goals:
            try:
                stats["goals_expected"] = round(float(home_goals) + float(away_goals), 1)
            except:
                pass
        teams_data = pred.get("teams", {})
        for side in ["home", "away"]:
            team = teams_data.get(side, {})
            goals_info = team.get("league", {}).get("goals", {})
            if goals_info:
                for_avg = goals_info.get("for", {}).get("average", {}).get("total")
                if for_avg:
                    stats[f"{side}_goals_avg"] = for_avg
        return stats if stats else None
    except:
        return None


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

        # Add football stats (corners, shots, cards estimates)
        sport_key = game_data.get("sport", "")
        fb_stats = _get_football_stats(game_data["home"], game_data["away"], sport_key)
        if fb_stats:
            entry["football_stats"] = fb_stats
            stats_parts = []
            ge = fb_stats.get("goals_expected")
            if ge:
                stats_parts.append(str(ge) + " goles")
            h_avg = fb_stats.get("home_goals_avg")
            a_avg = fb_stats.get("away_goals_avg")
            if h_avg and a_avg:
                try:
                    total_avg = float(h_avg) + float(a_avg)
                    corners_est = round(total_avg * 4.2, 1)
                    shots_est = round(total_avg * 4.8, 1)
                    cards_est = round(total_avg * 1.6, 1)
                    stats_parts.append(str(corners_est) + " corners")
                    stats_parts.append(str(shots_est) + " tiros")
                    stats_parts.append(str(cards_est) + " tarjetas")
                except:
                    pass
            if stats_parts:
                entry["stats_line"] = " | ".join(stats_parts)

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


def _check_team_form(team_name, sport):
    """Check team recent form. Returns dict with wins/draws/losses from last 5, or None."""
    try:
        football_set = {"premier", "laliga", "ligamx", "champions", "copadelrey", "bundesliga", "seriea", "ligue1"}
        if sport not in football_set:
            return None
        from services.football_api import search_team, get_team_fixtures
        teams = search_team(team_name)
        if not teams:
            return None
        team_id = teams[0].get("team", {}).get("id")
        if not team_id:
            return None
        fixtures = get_team_fixtures(team_id, last=5)
        if not fixtures:
            return None
        wins, draws, losses = 0, 0, 0
        for fix in fixtures:
            goals = fix.get("goals", {})
            home_team = fix.get("teams", {}).get("home", {})
            if home_team.get("id") == team_id:
                h, a = goals.get("home", 0) or 0, goals.get("away", 0) or 0
            else:
                a, h = goals.get("home", 0) or 0, goals.get("away", 0) or 0
            if h > a: wins += 1
            elif h == a: draws += 1
            else: losses += 1
        return {"wins": wins, "draws": draws, "losses": losses, "form_score": wins * 3 + draws}
    except:
        return None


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

        # Score each game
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

            # Draw info
            draw_move = g.get("movements", {}).get("h2h_draw", {})
            draw_dropping = draw_move.get("direction") == "down" if draw_move else False
            draw_prob = round(1 / h_draw * 100, 1) if h_draw and h_draw < 99 else 0

            # Total info
            total_pt = g.get("total_point")
            total_over_odds = co.get("total_over") or 99
            total_under_odds = co.get("total_under") or 99
            over_favored = total_over_odds < total_under_odds

            scored.append({
                "game": g,
                "commence_time": g.get("commence_time", ""),
                "total_point": total_pt,
                "total_over_odds": total_over_odds,
                "total_under_odds": total_under_odds,
                "over_favored": over_favored,
                "fav_pick": fav_pick,
                "fav_odds": round(fav_odds, 3),
                "fav_prob": fav_prob,
                "draw_odds": round(h_draw, 3) if h_draw < 99 else None,
                "draw_prob": draw_prob,
                "draw_dropping": draw_dropping,
                "home": g["home"],
                "away": g["away"],
                "h_home": h_home,
                "h_away": h_away,
            })

        # Detect if this is a football sport
        futbol_set = {"premier", "laliga", "ligamx", "champions", "copadelrey", "bundesliga", "seriea", "ligue1", "mls", "carabao", "copaitalia", "dfbpokal", "championship", "portugal"}
        is_futbol = sport in futbol_set

        # Check form for football teams (filter out teams on bad streaks)
        if is_futbol:
            form_cache = {}
            for s in scored:
                fav_name = s["fav_pick"].replace(" ML", "")
                if fav_name not in form_cache:
                    form = _check_team_form(fav_name, sport)
                    form_cache[fav_name] = form
                s["form"] = form_cache.get(fav_name)
                # If team lost 3+ of last 5, mark as bad form
                if s["form"] and s["form"]["losses"] >= bad_form_thresh:
                    s["bad_form"] = True
                else:
                    s["bad_form"] = False

        # === LEARNING: Filter out blacklisted teams ===
        try:
            from routes.learning import is_blacklisted, get_team_adjustment
            before = len(scored)
            scored = [s for s in scored if not is_blacklisted(s["fav_pick"].replace(" ML",""))]
            filtered = before - len(scored)
            if filtered > 0:
                print(f"[Learning] Filtered {filtered} blacklisted teams from {sport}")
            # Adjust probabilities based on historical performance
            for s in scored:
                team = s["fav_pick"].replace(" ML","")
                adj = get_team_adjustment(team)
                if adj != 1.0 and s.get("fav_prob"):
                    original = s["fav_prob"]
                    s["fav_prob"] = round(s["fav_prob"] * adj, 1)
                    s["fav_prob"] = max(10, min(99, s["fav_prob"]))
                    if abs(original - s["fav_prob"]) > 5:
                        print(f"[Learning] {team}: {original}% -> {s['fav_prob']}% (adj={adj})")
        except Exception as le:
            print(f"[Learning filter error] {le}")

        # Sort by favorite probability (strongest first)
        scored.sort(key=lambda x: x["fav_prob"], reverse=True)

        def make_pick(s, pick, odds, extra=""):
            prob = round(1 / odds * 100, 1) if odds and odds > 0 else 0
            return {
                "pick": pick,
                "game": f"{s['home']} vs {s['away']}",
                "match": f"{s['home']} vs {s['away']}",
                "odds": round(odds, 3) if odds else 0,
                "odds_decimal": round(odds, 3) if odds else 0,
                "prob": prob,
                "probability": prob,
                "confidence_score": prob,
                "home": s["home"],
                "away": s["away"],
                "sport": sport,
                "start_time": s["commence_time"],
                "extra": extra
            }

        def make_ticket(name, sport, ttype, desc, picks):
            if len(picks) < 2:
                return None
            combined = 1
            for p in picks:
                if p["odds"] and p["odds"] > 0:
                    combined *= p["odds"]
            return {
                "name": f"{label} {name}",
                "sport": sport,
                "type": ttype,
                "desc": desc,
                "picks": picks,
                "combined_odds": round(combined, 2)
            }

        # --- SMART PARAMS from learning module ---
        try:
            from routes.learning import get_smart_params
            smart = get_smart_params()
            ultra_max = smart.get("ultra_safe_max_odds", 1.50)
            safe_max = smart.get("safe_max_odds", 1.75)
            bad_form_thresh = smart.get("bad_form_threshold", 3)
        except:
            ultra_max, safe_max, bad_form_thresh = 1.50, 1.75, 3

        # --- TICKET 1: 100% SEGURO (uses learning-adjusted threshold) ---
        ultra_safe = [s for s in scored if s["fav_odds"] < ultra_max and not s.get("bad_form")]
        if len(ultra_safe) >= 2:
            picks = []
            for s in ultra_safe[:5]:
                if is_futbol and s["draw_odds"] and s["draw_odds"] < 99:
                    # Double Chance for football: favorite or draw
                    dc_odds = round(1 / (1/s["fav_odds"] + 1/s["draw_odds"]), 3) if s["draw_odds"] else s["fav_odds"]
                    dc_pick = f"{s['fav_pick'].replace(' ML','')} o Empate"
                    picks.append(make_pick(s, dc_pick, dc_odds, f"DC {round(1/dc_odds*100,1)}%"))
                else:
                    picks.append(make_pick(s, s["fav_pick"], s["fav_odds"]))
            t = make_ticket("100% Seguro", sport, "ultra_safe",
                f"Solo los favoritos MAS fuertes de {label} (prob > 65%)" + (" — Double Chance" if is_futbol else ""), picks)
            if t:
                tickets.append(t)

        # --- TICKET 2: SEGURO (odds < 2.0) ---
        safe = [s for s in scored if s["fav_odds"] < safe_max and not s.get("bad_form")]
        if len(safe) >= 2:
            picks = []
            for s in safe[:5]:
                if is_futbol and s["draw_odds"] and s["draw_odds"] < 99:
                    dc_odds = round(1 / (1/s["fav_odds"] + 1/s["draw_odds"]), 3) if s["draw_odds"] else s["fav_odds"]
                    dc_pick = f"{s['fav_pick'].replace(' ML','')} o Empate"
                    picks.append(make_pick(s, dc_pick, dc_odds, f"DC {round(1/dc_odds*100,1)}%"))
                else:
                    picks.append(make_pick(s, s["fav_pick"], s["fav_odds"]))
            t = make_ticket("Seguro", sport, "safe",
                f"Favoritos fuertes de {label}" + (" — Double Chance" if is_futbol else ""), picks)
            if t:
                tickets.append(t)

        # --- TICKET 3: MIX COMBINADO (medium games + goals/BTTS mix) ---
        # Games with odds 1.8 - 3.0 (not super favorites, not underdogs)
        medium_games = [s for s in scored if 1.8 <= s["fav_odds"] <= 3.0]
        if len(medium_games) >= 2:
            mix_picks = []
            for s in medium_games[:4]:
                # For each medium game, pick the best market
                # If Over is favored and low odds, go Over
                if s["over_favored"] and s["total_over_odds"] < 2.0 and s["total_point"]:
                    mix_picks.append(make_pick(s, f"Over {s['total_point']}",
                        s["total_over_odds"], "Mercado favorece goles"))
                # If it's a close game (draw > 27%), pick Double Chance or draw
                elif s["draw_prob"] >= 27 and s["fav_odds"] < 2.5:
                    # Double chance: favorite or draw
                    dc_odds = round(1 / (1/s["fav_odds"] + 1/s["draw_odds"]) if s["draw_odds"] else s["fav_odds"], 3)
                    mix_picks.append(make_pick(s, f"{s['fav_pick'].replace(' ML','')} o Empate",
                        dc_odds, "Doble oportunidad"))
                # Otherwise just the favorite
                else:
                    mix_picks.append(make_pick(s, s["fav_pick"], s["fav_odds"], "Favorito medio"))

            t = make_ticket("Mix Combinado", sport, "mix",
                f"Mezcla de mercados para partidos parejos de {label}", mix_picks)
            if t:
                tickets.append(t)

        # --- TICKET 3B: LIGA COMPLETO (1 pick per game: winner/draw/goals) ---
        liga_picks = []
        for s in scored:
            tp = s.get("total_point")
            to_odds = s.get("total_over_odds", 99)
            tu_odds = s.get("total_under_odds", 99)
            # Pick the BEST market per game
            best_pick = None
            best_odds = 99
            # Option 1: Strong favorite (< 1.9)
            if s["fav_odds"] < 1.9:
                best_pick = make_pick(s, s["fav_pick"], s["fav_odds"], f"Favorito {s['fav_prob']}%")
                best_odds = s["fav_odds"]
            # Option 2: Over favored with good odds
            elif tp and to_odds < tu_odds and to_odds < 2.2:
                best_pick = make_pick(s, f"Over {tp}", to_odds, "Mercado favorece goles")
                best_odds = to_odds
            # Option 3: Draw with high probability
            elif s["draw_prob"] >= 28 and s["draw_odds"] and s["draw_odds"] < 4.0:
                best_pick = make_pick(s, "Empate", s["draw_odds"], f"Empate {s['draw_prob']}%")
                best_odds = s["draw_odds"]
            # Option 4: Favorite anyway
            elif s["fav_odds"] < 2.5:
                best_pick = make_pick(s, s["fav_pick"], s["fav_odds"], f"Favorito {s['fav_prob']}%")
                best_odds = s["fav_odds"]
            # Option 5: Under if favored
            elif tp and tu_odds < to_odds and tu_odds < 2.2:
                best_pick = make_pick(s, f"Under {tp}", tu_odds, "Partido defensivo")
                best_odds = tu_odds
            if best_pick:
                liga_picks.append(best_pick)
        
        if len(liga_picks) >= 2:
            # Split into safe (best 5) and full
            safe_liga = [p for p in liga_picks if p["odds"] < 2.0][:5]
            t_safe = make_ticket("Jornada Segura", sport, "ultra_safe",
                f"Mejor pick por partido de {label} (solo odds < 2.0)", safe_liga)
            if t_safe and len(safe_liga) >= 2:
                tickets.append(t_safe)
            
            t_full = make_ticket("Jornada Completa", sport, "mix",
                f"1 pick por cada partido de {label} (ganador/empate/goles)", liga_picks[:7])
            if t_full:
                tickets.append(t_full)


        # --- TICKET 4: GOLES LIGA (best pick per game - all games) ---
        goles_picks = []
        for s in scored:
            tp = s.get("total_point")
            to_odds = s.get("total_over_odds", 99)
            tu_odds = s.get("total_under_odds", 99)
            # Try Over/Under first (goles focus)
            if tp and to_odds < tu_odds and to_odds < 2.2:
                goles_picks.append(make_pick(s, f"Over {tp}", to_odds, f"Over {round(1/to_odds*100,1)}%"))
            elif tp and tu_odds < to_odds and tu_odds < 2.2:
                goles_picks.append(make_pick(s, f"Under {tp}", tu_odds, f"Under {round(1/tu_odds*100,1)}%"))
            # If no clear Over/Under, use 1X2 favorite
            elif s["fav_odds"] < 2.2:
                goles_picks.append(make_pick(s, s["fav_pick"], s["fav_odds"], f"Favorito {s['fav_prob']}%"))
            # Last resort: draw if likely
            elif s["draw_prob"] >= 28 and s["draw_odds"] and s["draw_odds"] < 4.0:
                goles_picks.append(make_pick(s, "Empate", s["draw_odds"], f"Empate probable {s['draw_prob']}%"))
            if len(goles_picks) >= 7:
                break

        t = make_ticket("Goles Liga", sport, "goles",
            f"Mejor pick por partido de {label} (goles + ganador + empate)", goles_picks)
        if t:
            tickets.append(t)

        # --- TICKET 5: DEFENSIVO (Under where favored) ---
        under_picks = []
        for s in scored:
            tp = s.get("total_point")
            to_odds = s.get("total_over_odds", 99)
            tu_odds = s.get("total_under_odds", 99)
            if tp and tu_odds < to_odds and tu_odds < 2.1 and len(under_picks) < 5:
                under_picks.append(make_pick(s, f"Under {tp}", tu_odds))

        t = make_ticket("Defensivo", sport, "under",
            f"Under en partidos defensivos de {label}", under_picks)
        if t:
            tickets.append(t)

        # --- TICKET 6: RIESGO (underdogs + draws with value) ---
        risk_picks = []
        # Underdogs with odds 2.0-3.5
        for s in scored:
            if s["fav_odds"] >= 2.0 and s["fav_odds"] <= 3.5 and len(risk_picks) < 2:
                risk_picks.append(make_pick(s, s["fav_pick"], s["fav_odds"], "Favorito debil"))
        # Draws with movement
        for s in scored:
            if s["draw_prob"] >= 25 and len(risk_picks) < 4:
                already = any(p["game"] == f"{s['home']} vs {s['away']}" for p in risk_picks)
                if not already and s["draw_odds"]:
                    risk_picks.append(make_pick(s, "Empate", s["draw_odds"],
                        f"Empate {s['draw_prob']}%"))

        t = make_ticket("Riesgo", sport, "risk",
            f"Picks agresivos de {label} — alto pago", risk_picks)
        if t:
            tickets.append(t)

        # --- TICKET 7: SOÑADORA (10 picks: goles + corners + tarjetas — high risk/high reward) ---
        if is_futbol and len(scored) >= 3:
            dream_picks = []
            for s in scored[:6]:
                # Get stats estimates for this match
                try:
                    stats = _get_football_stats(s["home"], s["away"], sport)
                except:
                    stats = None

                if stats:
                    total_avg = stats.get("goals_expected", 2.5)
                    corners_est = round(total_avg * 4.2, 1)
                    cards_est = round(total_avg * 1.6, 1)
                else:
                    total_avg = 2.5
                    corners_est = 10.0
                    cards_est = 4.0

                # Pick 1: Goals (Over/Under based on expected)
                if total_avg >= 2.8 and len(dream_picks) < 10:
                    over_line = 2.5
                    over_odds = s.get("total_over_odds", 1.9)
                    dream_picks.append(make_pick(s, f"Over {over_line}", over_odds, f"Goles esperados: {total_avg}"))
                elif total_avg < 2.2 and len(dream_picks) < 10:
                    under_line = 2.5
                    under_odds = s.get("total_under_odds", 1.9)
                    dream_picks.append(make_pick(s, f"Under {under_line}", under_odds, f"Goles esperados: {total_avg}"))

                # Pick 2: Corners
                if corners_est >= 10 and len(dream_picks) < 10:
                    corner_line = 9.5
                    corner_odds = round(1 + (100 - min(corners_est * 7, 85)) / 100 * 1.5, 2)
                    dream_picks.append(make_pick(s, f"Over {corner_line} Corners", max(corner_odds, 1.15), f"Corners estimados: {corners_est}"))
                elif corners_est < 9 and len(dream_picks) < 10:
                    corner_line = 9.5
                    corner_odds = round(1 + (corners_est * 5) / 100 * 1.5, 2)
                    dream_picks.append(make_pick(s, f"Under {corner_line} Corners", max(corner_odds, 1.15), f"Corners estimados: {corners_est}"))

                # Pick 3: Cards
                if cards_est >= 4.5 and len(dream_picks) < 10:
                    card_line = 3.5
                    card_odds = round(1 + (100 - min(cards_est * 15, 80)) / 100 * 1.3, 2)
                    dream_picks.append(make_pick(s, f"Over {card_line} Tarjetas", max(card_odds, 1.15), f"Tarjetas estimadas: {cards_est}"))

            if len(dream_picks) >= 4:
                t = make_ticket("Sonadora", sport, "dream",
                    f"ALTO RIESGO — Goles + Corners + Tarjetas de {label} — hasta 10 patas", dream_picks[:10])
                if t:
                    tickets.append(t)

    # Sort: futbol first, then by type
    sport_order = ["premier","laliga","champions","copadelrey","ligamx","bundesliga",
                   "seriea","ligue1","nba","nfl","nhl"]
    type_order = ["ultra_safe","safe","mix","goles","under","risk","dream"]
    tickets.sort(key=lambda t: (
        sport_order.index(t["sport"]) if t["sport"] in sport_order else 99,
        type_order.index(t["type"]) if t["type"] in type_order else 99
    ))

    return tickets


"""Combo tickets — ML + Player Props in one parlay."""


"""Play Boosts style combo tickets — ML + Player Props with specific player names."""


@bp.route("/api/line-movement/combo-tickets")
def get_combo_tickets():
    """Generate Play Boosts style combo tickets: ML + Player Props for upcoming games."""
    from routes.props import PROP_MARKETS, PROP_MARKETS_FUTBOL, FUTBOL_ODDS_SPORTS

    sport_filter = request.args.get("sport", "all")
    history = load_odds_history()
    now = datetime.now(timezone.utc)
    combos = []

    # Get games from odds history that haven't started yet
    upcoming_games = []
    for gk, game_data in history["snapshots"].items():
        if sport_filter != "all" and game_data.get("sport", "") != sport_filter:
            continue
        try:
            ct = datetime.fromisoformat(game_data["commence_time"].replace("Z", "+00:00"))
            if ct > now:
                odds_list = game_data.get("odds", [])
                if odds_list:
                    last = odds_list[-1]
                    upcoming_games.append({
                        "game_key": gk,
                        "home": game_data["home"],
                        "away": game_data["away"],
                        "sport": game_data["sport"],
                        "commence_time": game_data["commence_time"],
                        "h2h_home": last.get("h2h_home"),
                        "h2h_away": last.get("h2h_away"),
                        "h2h_draw": last.get("h2h_draw"),
                        "total_point": last.get("total_point"),
                    })
        except:
            continue

    upcoming_games.sort(key=lambda x: x["commence_time"])
    upcoming_games = upcoming_games[:8]

    if not upcoming_games:
        return jsonify({"combos": [], "message": "No hay juegos proximos con datos"})

    sport_labels = {
        "premier": "Premier League", "laliga": "La Liga", "ligamx": "Liga MX",
        "champions": "Champions League", "copadelrey": "Copa del Rey",
        "bundesliga": "Bundesliga", "seriea": "Serie A", "ligue1": "Ligue 1",
        "nba": "NBA", "nfl": "NFL", "nhl": "NHL"
    }

    for game in upcoming_games:
        sport = game["sport"]
        sport_label = sport_labels.get(sport, sport.upper())

        # Determine favorite and underdog
        h_home = game.get("h2h_home") or 99
        h_away = game.get("h2h_away") or 99
        h_draw = game.get("h2h_draw") or 99

        if h_home < h_away:
            fav_name = game["home"]
            fav_odds = h_home
            dog_name = game["away"]
            dog_odds = h_away
        else:
            fav_name = game["away"]
            fav_odds = h_away
            dog_name = game["home"]
            dog_odds = h_home

        fav_prob = round(1 / fav_odds * 100, 1) if fav_odds > 0 else 0

        # Get the sport key for the odds API
        odds_sport_key = SPORTS.get(sport)
        if not odds_sport_key:
            continue

        # Fetch events to find the event_id
        try:
            cache_key_ev = f"events_{sport}"
            cached_events = get_cached(cache_key_ev, 300)
            if cached_events:
                events_list = cached_events
            else:
                resp = requests.get(
                    f"{ODDS_API_BASE}/sports/{odds_sport_key}/events",
                    params={"apiKey": ODDS_API_KEY},
                    timeout=10
                )
                track_api("odds_api")
                if resp.status_code != 200:
                    continue
                events_list = resp.json()
                set_cache(cache_key_ev, events_list)

            event_id = None
            for ev in events_list:
                eh = ev.get("home_team", "").lower()
                ea = ev.get("away_team", "").lower()
                gh = game["home"].lower()
                ga = game["away"].lower()
                if (gh in eh or eh in gh) and (ga in ea or ea in ga):
                    event_id = ev["id"]
                    break

            if not event_id:
                continue

            # Fetch player props
            futbol_sports = {"premier", "laliga", "ligamx", "champions", "copadelrey", "bundesliga", "seriea", "ligue1", "mls", "championship", "portugal"}
            if sport == "futbol" or sport in futbol_sports:
                markets_dict = PROP_MARKETS_FUTBOL
            else:
                markets_dict = PROP_MARKETS.get(sport, {})

            if not markets_dict:
                continue

            # Cache props per event
            cache_key_props = f"combo_props_{event_id}"
            cached_props = get_cached(cache_key_props, 300)

            if cached_props:
                all_props = cached_props
            else:
                market_keys = ",".join(markets_dict.keys())
                resp = requests.get(
                    f"{ODDS_API_BASE}/sports/{odds_sport_key}/events/{event_id}/odds",
                    params={
                        "apiKey": ODDS_API_KEY,
                        "regions": "us",
                        "markets": market_keys,
                        "oddsFormat": "decimal"
                    },
                    timeout=15
                )
                track_api("odds_api")
                if resp.status_code != 200:
                    continue

                data = resp.json()
                bookmakers = data.get("bookmakers", [])

                # Collect all props
                all_props = []
                for bk in bookmakers:
                    for mkt in bk.get("markets", []):
                        mkt_key = mkt.get("key", "")
                        mkt_label = markets_dict.get(mkt_key, mkt_key)
                        for outcome in mkt.get("outcomes", []):
                            if outcome.get("name") not in ("Over", "Yes"):
                                continue
                            player = outcome.get("description", "")
                            price = outcome.get("price", 0)
                            point = outcome.get("point")
                            if not player or price <= 1:
                                continue

                            # Check if already exists, keep best odds
                            prop_id = f"{player}_{mkt_key}_{point}"
                            existing = None
                            for p in all_props:
                                if p["id"] == prop_id:
                                    existing = p
                                    break
                            if existing:
                                if price > existing["odds"]:
                                    existing["odds"] = round(price, 3)
                            else:
                                all_props.append({
                                    "id": prop_id,
                                    "player": player,
                                    "market": mkt_label,
                                    "market_key": mkt_key,
                                    "line": point,
                                    "odds": round(price, 3),
                                    "prob": round(1 / price * 100, 1) if price > 0 else 0,
                                })

                set_cache(cache_key_props, all_props)

            if not all_props:
                continue

            # Sort by probability (safest first)
            all_props.sort(key=lambda x: x["odds"])

            # ===== BUILD PLAY BOOSTS STYLE COMBOS =====

            match_label = f"{game['home']} vs {game['away']}"
            base_info = {
                "sport": sport,
                "sport_label": sport_label,
                "home": game["home"],
                "away": game["away"],
                "start_time": game["commence_time"],
            }

            # --- BOOST 1: Fav Gana + Best Player Stat (safest combo) ---
            safe_props = [p for p in all_props if p["odds"] < 1.6 and p["prob"] >= 60]
            if safe_props and fav_prob >= 50:
                best_prop = safe_props[0]
                line_str = f" {best_prop['line']}+" if best_prop['line'] else ""
                combo_odds = round(fav_odds * best_prop["odds"], 2)
                combos.append({
                    **base_info,
                    "name": f"{fav_name} Gana + {best_prop['player']} {best_prop['market']}{line_str}",
                    "type": "boost_safe",
                    "desc": f"{sport_label} · {match_label}",
                    "picks": [
                        {"pick": f"{fav_name} Gana", "odds": round(fav_odds, 3), "type": "ML", "prob": fav_prob},
                        {"pick": f"{best_prop['player']} {best_prop['market']}{line_str}", "odds": best_prop["odds"], "type": "prop", "prob": best_prop["prob"]},
                    ],
                    "combined_odds": combo_odds,
                    "boost_style": True,
                })

            # --- BOOST 2: Fav Gana + 2 Player Props (medium risk) ---
            medium_props = [p for p in all_props if 1.3 <= p["odds"] <= 2.5]
            # Pick props from different markets for variety
            used_markets = set()
            selected_props = []
            for p in medium_props:
                if p["market_key"] not in used_markets and len(selected_props) < 2:
                    selected_props.append(p)
                    used_markets.add(p["market_key"])

            if len(selected_props) >= 2 and fav_prob >= 45:
                picks = [{"pick": f"{fav_name} Gana", "odds": round(fav_odds, 3), "type": "ML", "prob": fav_prob}]
                name_parts = [f"{fav_name} Gana"]
                for sp in selected_props:
                    line_str = f" {sp['line']}+" if sp['line'] else ""
                    picks.append({"pick": f"{sp['player']} {sp['market']}{line_str}", "odds": sp["odds"], "type": "prop", "prob": sp["prob"]})
                    name_parts.append(f"{sp['player']} {sp['market']}{line_str}")

                combo_odds = round(fav_odds * selected_props[0]["odds"] * selected_props[1]["odds"], 2)
                combos.append({
                    **base_info,
                    "name": " + ".join(name_parts),
                    "type": "boost_value",
                    "desc": f"{sport_label} · {match_label}",
                    "picks": picks,
                    "combined_odds": combo_odds,
                    "boost_style": True,
                })

            # --- BOOST 3: Star Players combo (only safe props, prob > 65%) ---
            star_props = [p for p in all_props if p["odds"] < 1.55 and p["prob"] >= 64]
            # Sort by lowest odds (safest first)
            star_props.sort(key=lambda x: x["odds"])
            used_players = set()
            star_picks = []
            for p in star_props:
                if p["player"] not in used_players and len(star_picks) < 3:
                    star_picks.append(p)
                    used_players.add(p["player"])

            if len(star_picks) >= 2:
                picks = []
                name_parts = []
                for sp in star_picks:
                    line_str = f" {sp['line']}+" if sp['line'] else ""
                    picks.append({"pick": f"{sp['player']} {sp['market']}{line_str}", "odds": sp["odds"], "type": "prop", "prob": sp["prob"]})
                    name_parts.append(f"{sp['player']} {sp['market']}{line_str}")

                combo_odds = 1
                for pk in picks:
                    combo_odds *= pk["odds"]
                combo_odds = round(combo_odds, 2)

                combos.append({
                    **base_info,
                    "name": " + ".join(name_parts),
                    "type": "boost_stars",
                    "desc": f"{sport_label} · Solo estrellas (>64% cada uno) · {match_label}",
                    "picks": picks,
                    "combined_odds": combo_odds,
                    "boost_style": True,
                })

            # --- BOOST 4: Upset combo (underdog + props, high payout) ---
            if dog_odds <= 4.0:
                upset_props = [p for p in all_props if 1.3 <= p["odds"] <= 2.0]
                if upset_props:
                    best_upset = upset_props[0]
                    line_str = f" {best_upset['line']}+" if best_upset['line'] else ""
                    combo_odds = round(dog_odds * best_upset["odds"], 2)
                    combos.append({
                        **base_info,
                        "name": f"{dog_name} Gana + {best_upset['player']} {best_upset['market']}{line_str}",
                        "type": "boost_upset",
                        "desc": f"{sport_label} · Upset · {match_label}",
                        "picks": [
                            {"pick": f"{dog_name} Gana", "odds": round(dog_odds, 3), "type": "ML", "prob": round(1/dog_odds*100,1)},
                            {"pick": f"{best_upset['player']} {best_upset['market']}{line_str}", "odds": best_upset["odds"], "type": "prop", "prob": best_upset["prob"]},
                        ],
                        "combined_odds": combo_odds,
                        "boost_style": True,
                    })

        except Exception as e:
            print(f"[Combo Boost] Error {game['home']} vs {game['away']}: {e}")
            continue

    # Sort: safe first, then value, stars, upset
    type_order = ["boost_safe", "boost_value", "boost_stars", "boost_upset"]
    combos.sort(key=lambda c: type_order.index(c["type"]) if c["type"] in type_order else 99)

    return jsonify({
        "combos": combos,
        "total_games_checked": len(upcoming_games),
        "generated_at": datetime.now(timezone.utc).isoformat()
    })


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
