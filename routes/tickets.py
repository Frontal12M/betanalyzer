"""Ticket routes — CRUD, auto-generate, auto-resolve."""
from flask import Blueprint, jsonify, request as flask_request
import requests
import shutil
from datetime import datetime, timezone, timedelta
from config import (ODDS_API_KEY, ODDS_API_BASE, SPORTS, FOOTBALL_API_KEY,
                    FOOTBALL_API_BASE, FOOTBALL_LEAGUES, CACHE_TTL_ANALYSIS)
from services.cache import get_cached, set_cache, track_api
from services.football_api import get_team_fixtures, get_h2h
from utils.storage import load_tickets, save_tickets, TICKETS_FILE
from utils.helpers import fuzzy_match, check_pick_result

bp = Blueprint('tickets', __name__)


def _resolve_pick_score(pick, scores_cache):
    """Try to find the score for a pick. Returns (home_score, away_score) or None."""
    home = pick.get("home", "")
    away = pick.get("away", "")
    sport = pick.get("sport", "")

    if sport and sport in SPORTS:
        cache_key = f"scores_{sport}"
        scores_data = scores_cache.get(cache_key)
        if scores_data is None:
            try:
                resp = requests.get(
                    f"{ODDS_API_BASE}/sports/{SPORTS[sport]}/scores",
                    params={"apiKey": ODDS_API_KEY, "daysFrom": 7}, timeout=10)
                track_api("odds_api")
                if resp.status_code == 200:
                    scores_data = resp.json()
                    scores_cache[cache_key] = scores_data
            except:
                scores_data = []
                scores_cache[cache_key] = scores_data

        if scores_data:
            for game in scores_data:
                gh = game.get("home_team", "")
                ga = game.get("away_team", "")
                if (fuzzy_match(gh, home) and fuzzy_match(ga, away)) or (fuzzy_match(gh, away) and fuzzy_match(ga, home)):
                    if game.get("completed"):
                        scores = game.get("scores", [])
                        hs, aws = 0, 0
                        for sc in scores:
                            if fuzzy_match(sc.get("name", ""), home): hs = int(sc.get("score", 0) or 0)
                            elif fuzzy_match(sc.get("name", ""), away): aws = int(sc.get("score", 0) or 0)
                        return (hs, aws)
                    else:
                        return None

    football_leagues = {"laliga", "premier", "seriea", "bundesliga", "ligue1", "ligamx", "champions", "copadelrey", "carabao", "copaitalia", "dfbpokal", "championship", "portugal", "saudi"}
    is_football = sport in football_leagues or sport.lower() in ("futbol", "football", "") or "w" in away.lower()[-2:] or "w" in home.lower()[-2:]
    if is_football:
        cache_key = f"apifootball_scores_{sport}"
        fb_data = scores_cache.get(cache_key)
        if fb_data is None:
            try:
                headers = {"x-apisports-key": FOOTBALL_API_KEY}
                yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
                day3 = (datetime.now(timezone.utc) - timedelta(days=3)).strftime("%Y-%m-%d")
                day7 = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
                today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
                league_id = FOOTBALL_LEAGUES.get(sport)
                # If sport is generic "futbol", try all football leagues
                if not league_id and sport in ("futbol", "football", ""):
                    all_fix = []
                    for d in [yesterday, today, day3, day7]:
                        for lid in FOOTBALL_LEAGUES.values():
                          for seas in [2026, 2025]:
                            try:
                                resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
                                    headers=headers, params={"league": lid, "season": seas, "date": d}, timeout=10)
                                track_api("sports_api")
                                if resp.status_code == 200:
                                    all_fix.extend(resp.json().get("response", []))
                            except:
                                pass
                else:
                    all_fix = []
                if league_id:
                    for d in [yesterday, today, day3, day7]:
                        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
                            headers=headers, params={"league": league_id, "season": 2026, "date": d}, timeout=10)
                        track_api("sports_api")
                        if resp.status_code == 200:
                            all_fix.extend(resp.json().get("response", []))
                    if not all_fix:
                        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
                            headers=headers, params={"league": league_id, "season": 2026, "last": 20}, timeout=10)
                        track_api("sports_api")
                        if resp.status_code == 200:
                            all_fix = resp.json().get("response", [])
                if not all_fix:
                    for d in [yesterday, today]:
                        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
                            headers=headers, params={"date": d}, timeout=15)
                        track_api("sports_api")
                        if resp.status_code == 200:
                            all_fix.extend(resp.json().get("response", []))
                fb_data = all_fix
                scores_cache[cache_key] = fb_data
            except:
                fb_data = []
                scores_cache[cache_key] = fb_data

        if fb_data:
            for fix in fb_data:
                fh = fix.get("teams", {}).get("home", {}).get("name", "")
                fa = fix.get("teams", {}).get("away", {}).get("name", "")
                status = fix.get("fixture", {}).get("status", {}).get("short", "")
                if (fuzzy_match(fh, home) and fuzzy_match(fa, away)) or (fuzzy_match(fh, away) and fuzzy_match(fa, home)):
                    if status in ("FT", "AET", "PEN"):
                        goals = fix.get("goals", {})
                        hs = goals.get("home", 0) or 0
                        aws = goals.get("away", 0) or 0
                        if fuzzy_match(fh, home):
                            return (hs, aws)
                        else:
                            return (aws, hs)
                    elif status in ("NS", "TBD", "PST", "CANC"):
                        return None
    return None


@bp.route("/api/ticket/generate")
def generate_ticket():
    legs = int(flask_request.args.get("legs", 3))
    min_conf = float(flask_request.args.get("min_confidence", 55))
    sport_filter = flask_request.args.get("sport", "all")
    cache_key = f"analysis_{sport_filter}"
    cached = get_cached(cache_key, CACHE_TTL_ANALYSIS)
    if cached:
        picks = [p for p in cached.get("picks", []) if p["confidence_score"] >= min_conf]
    else:
        picks = []
        now = datetime.now(timezone.utc).isoformat()
        checks = list(SPORTS.keys()) if sport_filter == "all" else [sport_filter] if sport_filter in SPORTS else list(SPORTS.keys())
        for sk in checks:
            try:
                resp = requests.get(f"{ODDS_API_BASE}/sports/{SPORTS[sk]}/odds",
                    params={"apiKey": ODDS_API_KEY, "regions": "us", "markets": "h2h", "oddsFormat": "decimal"}, timeout=10)
                track_api("odds_api")
                if resp.status_code != 200: continue
                from routes.analysis import analyze_game
                for g in resp.json():
                    if g.get("commence_time", "") <= now: continue
                    a = analyze_game(g, sk, min_prob=min_conf)
                    if a: picks.append(a)
            except: continue
    picks.sort(key=lambda x: x["confidence_score"], reverse=True)
    sel = picks[:legs]
    combined = 1.0
    for p in sel: combined *= p["odds_decimal"]
    return jsonify({"ticket":{"type":"parlay","legs":len(sel),"picks":sel,"combined_odds":round(combined,2),"potential_return_per_100":round(combined*100,2)},"generated_at":datetime.now(timezone.utc).isoformat()})


@bp.route("/api/tickets", methods=["GET"])
def get_tickets():
    data = load_tickets()
    show_archived = flask_request.args.get("archived") == "true"
    stats = {"total_bet": 0, "total_won": 0, "wins": 0, "losses": 0, "pending": 0, "archived": 0}
    visible = []
    for t in data["tickets"]:
        is_archived = t.get("archived", False)
        if is_archived:
            stats["archived"] += 1
        # Stats include everything (archived or not)
        stats["total_bet"] += t.get("amount", 0)
        if t["status"] == "won":
            stats["wins"] += 1
            stats["total_won"] += t.get("payout", 0)
        elif t["status"] == "lost":
            stats["losses"] += 1
        else:
            stats["pending"] += 1
        # Only show non-archived tickets (unless ?archived=true)
        if not is_archived or show_archived:
            visible.append(t)
    data["tickets"] = visible
    data["stats"] = stats
    profit = stats["total_won"] - stats["total_bet"]
    total_decided = stats["wins"] + stats["losses"]
    data["stats"]["profit"] = round(profit, 2)
    data["stats"]["roi"] = round((profit / stats["total_bet"]) * 100, 1) if stats["total_bet"] > 0 else 0
    data["stats"]["win_rate"] = round((stats["wins"] / total_decided) * 100, 1) if total_decided > 0 else 0
    return jsonify(data)


@bp.route("/api/tickets/archive-lost", methods=["POST"])
def archive_lost():
    data = load_tickets()
    count = 0
    for t in data["tickets"]:
        if t.get("status") == "lost" and not t.get("archived"):
            t["archived"] = True
            count += 1
    save_tickets(data)
    return jsonify({"archived": count})


@bp.route("/api/tickets/save", methods=["POST"])
def save_ticket():
    data = load_tickets()
    ticket = flask_request.json
    ticket["id"] = len(data["tickets"]) + 1
    ticket["created_at"] = datetime.now(timezone.utc).isoformat()
    ticket["status"] = "pending"
    ticket["payout"] = 0
    if "amount" not in ticket:
        ticket["amount"] = 100
    if "combined_odds" not in ticket or not ticket["combined_odds"]:
        picks = ticket.get("picks", [])
        if picks:
            combined = 1
            for p in picks:
                odds = p.get("odds_decimal", 1)
                if odds and odds > 0:
                    combined *= odds
            ticket["combined_odds"] = round(combined, 2)
            ticket["legs"] = len(picks)
    data["tickets"].append(ticket)
    save_tickets(data)
    return jsonify({"ok": True, "success": True, "id": ticket["id"], "ticket_id": ticket["id"], "message": f"Ticket #{ticket['id']} guardado"})


@bp.route("/api/tickets/<int:ticket_id>/result", methods=["POST"])
def update_ticket_result(ticket_id):
    data = load_tickets()
    for t in data["tickets"]:
        if t["id"] == ticket_id:
            result = flask_request.json
            t["status"] = result.get("status", "lost")
            if t["status"] == "won":
                t["payout"] = round(t["amount"] * t.get("combined_odds", 1), 2)
            else:
                t["payout"] = 0
            save_tickets(data)
            return jsonify({"success": True, "ticket": t})
    return jsonify({"error": "Ticket no encontrado"}), 404


@bp.route("/api/tickets/<int:ticket_id>/delete", methods=["POST"])
def delete_ticket(ticket_id):
    data = load_tickets()
    data["tickets"] = [t for t in data["tickets"] if t["id"] != ticket_id]
    save_tickets(data)
    return jsonify({"success": True})


@bp.route("/api/tickets/budget", methods=["POST"])
def update_budget():
    data = load_tickets()
    data["budget"] = flask_request.json.get("budget", 100)
    save_tickets(data)
    return jsonify({"success": True, "budget": data["budget"]})


@bp.route("/api/tickets/reset", methods=["POST"])
def reset_tickets():
    import os
    backup_name = f"tickets_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    backup_path = os.path.join(os.path.dirname(TICKETS_FILE), backup_name)
    shutil.copy2(TICKETS_FILE, backup_path)
    old_data = load_tickets()
    won_tickets = [t for t in old_data["tickets"] if t.get("status") == "won"]
    new_data = {
        "budget": 100, "tickets": [],
        "stats": {"total_bet": 0, "total_won": 0, "wins": 0, "losses": 0, "pending": 0},
        "won_archive": won_tickets,
    }
    save_tickets(new_data)
    return jsonify({"ok": True, "backup": backup_name, "won_archived": len(won_tickets),
                     "message": f"Historial reseteado. Backup guardado como {backup_name}"})


@bp.route("/api/tickets/auto-resolve", methods=["POST"])
def auto_resolve_tickets():
    data = load_tickets()
    resolved = []
    scores_cache = {}

    for ticket in data["tickets"]:
        if ticket["status"] != "pending":
            continue
        picks = ticket.get("picks", [])
        if not picks:
            continue

        all_resolved = True
        all_won = True

        for pick in picks:
            start_time = pick.get("start_time", "")
            if not start_time:
                all_resolved = False
                continue
            try:
                game_time = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
                now = datetime.now(timezone.utc)
                if now < game_time + timedelta(minutes=100):
                    all_resolved = False
                    continue
            except:
                all_resolved = False
                continue

            result = _resolve_pick_score(pick, scores_cache)
            if result is None:
                all_resolved = False
                continue

            home_score, away_score = result
            pick["result"] = f"{home_score}-{away_score}"
            pick_won = check_pick_result(pick.get("pick", ""), pick.get("home", ""), pick.get("away", ""), home_score, away_score)
            pick["won"] = pick_won
            if not pick_won:
                all_won = False

        if all_resolved and picks:
            ticket["status"] = "won" if all_won else "lost"
            if ticket["status"] == "won":
                ticket["payout"] = round(ticket.get("amount", 100) * ticket.get("combined_odds", 1), 2)
            else:
                ticket["payout"] = 0
            ticket["resolved_at"] = datetime.now(timezone.utc).isoformat()
            resolved.append({"id": ticket["id"], "status": ticket["status"], "payout": ticket["payout"]})

    if resolved:
        save_tickets(data)

    return jsonify({"resolved": resolved, "count": len(resolved)})


@bp.route("/api/tickets/auto-generate", methods=["POST"])
def auto_generate_tickets():
    """REGLAS GANADORAS: Analiza TODAS las ligas top, calcula prob real Over 2.5, genera tickets max 2 patas"""
    headers = {"x-apisports-key": FOOTBALL_API_KEY}
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    data = load_tickets()

    # ONLY leagues we can resolve scores for (match FOOTBALL_LEAGUES in config.py)
    top_leagues = {
        "La Liga": 140, "Premier League": 39, "Serie A": 135,
        "Bundesliga": 78, "Ligue 1": 61, "Liga MX": 262,
        "Copa del Rey": 143, "Copa Italia": 137, "Carabao Cup": 48,
        "DFB Pokal": 529,
        "Champions League": 2,
        "Championship": 40, "Primeira Liga": 94, "Saudi Pro League": 307,
    }
    # Map league_id -> sport key for resolver
    league_to_sport = {140:"laliga", 39:"premier", 135:"seriea", 78:"bundesliga",
        61:"ligue1", 262:"ligamx", 143:"copadelrey", 137:"copaitalia", 48:"carabao",
        529:"dfbpokal", 2:"champions", 40:"championship", 94:"portugal", 307:"saudi"}

    all_fixtures = []
    for league_name, league_id in top_leagues.items():
        for check_date in [today, tomorrow]:
            for season in [2025, 2026]:
                try:
                    resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
                        headers=headers, params={"date": check_date, "league": league_id, "season": season}, timeout=12)
                    track_api("sports_api")
                    if resp.status_code == 200:
                        fixes = resp.json().get("response", [])
                        for f in fixes:
                            if f.get("fixture",{}).get("status",{}).get("short") in ("NS","TBD",""):
                                f["_league_name"] = league_name
                                all_fixtures.append(f)
                except:
                    continue

    if not all_fixtures:
        return jsonify({"error": "No hay partidos proximos en ligas top"}), 404

    seen_ids = set()
    unique = []
    for f in all_fixtures:
        fid = f.get("fixture",{}).get("id")
        if fid and fid not in seen_ids:
            seen_ids.add(fid)
            unique.append(f)
    all_fixtures = unique

    analyzed = []
    for fix in all_fixtures[:15]:
        home_id = fix.get("teams",{}).get("home",{}).get("id")
        away_id = fix.get("teams",{}).get("away",{}).get("id")
        home_name = fix.get("teams",{}).get("home",{}).get("name","")
        away_name = fix.get("teams",{}).get("away",{}).get("name","")
        home_logo = fix.get("teams",{}).get("home",{}).get("logo","")
        away_logo = fix.get("teams",{}).get("away",{}).get("logo","")
        league_name = fix.get("_league_name", fix.get("league",{}).get("name",""))
        match_time = fix.get("fixture",{}).get("date","")

        if not home_id or not away_id:
            continue

        hfix = get_team_fixtures(home_id, 7)
        afix = get_team_fixtures(away_id, 7)
        if not hfix or not afix:
            continue

        h_goals, a_goals, h_conceded, a_conceded = [], [], [], []
        for f in hfix:
            g = f.get("goals",{})
            t = f.get("teams",{})
            is_home = t.get("home",{}).get("id") == home_id
            scored = (g.get("home",0) or 0) if is_home else (g.get("away",0) or 0)
            conc = (g.get("away",0) or 0) if is_home else (g.get("home",0) or 0)
            h_goals.append(scored)
            h_conceded.append(conc)

        for f in afix:
            g = f.get("goals",{})
            t = f.get("teams",{})
            is_home = t.get("home",{}).get("id") == away_id
            scored = (g.get("home",0) or 0) if is_home else (g.get("away",0) or 0)
            conc = (g.get("away",0) or 0) if is_home else (g.get("home",0) or 0)
            a_goals.append(scored)
            a_conceded.append(conc)

        hn, an = len(hfix), len(afix)
        h_avg = sum(h_goals)/hn if h_goals else 0
        a_avg = sum(a_goals)/an if a_goals else 0
        h_conc_avg = sum(h_conceded)/hn if h_conceded else 0
        a_conc_avg = sum(a_conceded)/an if a_conceded else 0
        total_expected = h_avg + a_avg

        h_over25 = sum(1 for s,c in zip(h_goals,h_conceded) if s+c > 2.5)
        a_over25 = sum(1 for s,c in zip(a_goals,a_conceded) if s+c > 2.5)
        over25_pct = round((h_over25 + a_over25) / (hn + an) * 100) if (hn+an) > 0 else 0

        h2h_data = get_h2h(home_id, away_id)
        h2h_over25 = 0
        h2h_total = 0
        h2h_avg_goals = 0
        if h2h_data:
            for h in h2h_data:
                hg = (h.get("goals",{}).get("home",0) or 0)
                ag = (h.get("goals",{}).get("away",0) or 0)
                if hg + ag > 2.5:
                    h2h_over25 += 1
                h2h_total += 1
                h2h_avg_goals += hg + ag
            h2h_avg_goals = round(h2h_avg_goals / h2h_total, 1) if h2h_total > 0 else 0

        h2h_over25_pct = round(h2h_over25 / h2h_total * 100) if h2h_total > 0 else 50

        if h2h_total >= 2:
            combined_prob = round(over25_pct * 0.6 + h2h_over25_pct * 0.4)
        else:
            combined_prob = over25_pct

        if combined_prob >= 75:
            risk, risk_color, risk_label = "bajo", "#22c55e", "SEGURO"
        elif combined_prob >= 55:
            risk, risk_color, risk_label = "medio", "#eab308", "MEDIO"
        else:
            risk, risk_color, risk_label = "alto", "#ef4444", "RIESGO"

        est_odds = round(1 / (combined_prob / 100) * 0.92, 2) if combined_prob > 0 else 2.0
        est_odds = max(est_odds, 1.10)

        analyzed.append({
            "match": f"{home_name} vs {away_name}",
            "home": home_name, "away": away_name,
            "home_logo": home_logo, "away_logo": away_logo,
            "league": league_name, "time": match_time,
            "over25_pct": over25_pct, "h2h_over25_pct": h2h_over25_pct,
            "h2h_games": h2h_total, "h2h_avg_goals": h2h_avg_goals,
            "combined_prob": combined_prob, "total_expected": round(total_expected, 2),
            "h_avg": round(h_avg, 2), "a_avg": round(a_avg, 2),
            "h_conc_avg": round(h_conc_avg, 2), "a_conc_avg": round(a_conc_avg, 2),
            "risk": risk, "risk_color": risk_color, "risk_label": risk_label,
            "est_odds": est_odds,
            "league_id": fix.get("league",{}).get("id", 0),
            "reasoning": f"Goles esperados: {round(total_expected,1)} ({round(h_avg,1)}+{round(a_avg,1)}). "
                         f"Over 2.5 en {over25_pct}% de partidos recientes. "
                         f"{'H2H: ' + str(h2h_over25) + '/' + str(h2h_total) + ' Over 2.5 (' + str(h2h_over25_pct) + '%). ' if h2h_total > 0 else ''}"
                         f"Prob combinada: {combined_prob}%.",
        })

    # === LEARNING: Filter blacklisted teams and adjust probabilities ===
    try:
        from routes.learning import is_blacklisted, get_calibrated_confidence
        filtered = []
        for m in analyzed:
            # Check if either team is blacklisted
            if is_blacklisted(m["home"]) or is_blacklisted(m["away"]):
                print(f"[Learning] Skipping {m['match']} — blacklisted team")
                continue
            # Calibrate confidence based on historical accuracy
            m["combined_prob"] = round(get_calibrated_confidence(m["combined_prob"]), 1)
            filtered.append(m)
        analyzed = filtered
    except Exception as le:
        print(f"[Learning filter auto-gen error] {le}")

    analyzed.sort(key=lambda x: x["combined_prob"], reverse=True)
    strong_picks = [m for m in analyzed if m["combined_prob"] >= 50]

    generated = []

    if strong_picks:
        best = strong_picks[0]
        pick_data = {
            "pick": f"Over 2.5 - {best['match']}",
            "match": best["match"], "home": best["home"], "away": best["away"],
            "sport": league_to_sport.get(best.get("league_id", 0), "futbol"), "odds_decimal": best["est_odds"],
            "confidence_score": best["combined_prob"], "confidence": best["risk_label"],
            "start_time": best["time"], "category": "goles",
            "probability": best["combined_prob"], "risk": best["risk"],
            "reasoning": best["reasoning"], "league": best["league"],
        }
        t = {
            "id": len(data["tickets"]) + len(generated) + 1,
            "strategy": "OVER SEGURO",
            "strategy_desc": f"Over 2.5 mas probable — {best['league']} — Prob: {best['combined_prob']}%",
            "picks": [pick_data],
            "combined_odds": best["est_odds"],
            "parlay_probability": best["combined_prob"],
            "legs": 1, "amount": 75,
            "created_at": now.isoformat(), "status": "pending", "payout": 0,
            "auto_generated": True,
        }
        generated.append(t)

    if len(strong_picks) >= 2:
        pick1 = strong_picks[0]
        pick2 = None
        for p in strong_picks[1:]:
            if p["league"] != pick1["league"]:
                pick2 = p
                break
        if not pick2:
            pick2 = strong_picks[1]

        picks_data = []
        for best in [pick1, pick2]:
            picks_data.append({
                "pick": f"Over 2.5 - {best['match']}",
                "match": best["match"], "home": best["home"], "away": best["away"],
                "sport": league_to_sport.get(best.get("league_id", 0), "futbol"), "odds_decimal": best["est_odds"],
                "confidence_score": best["combined_prob"], "confidence": best["risk_label"],
                "start_time": best["time"], "category": "goles",
                "probability": best["combined_prob"], "risk": best["risk"],
                "reasoning": best["reasoning"], "league": best["league"],
            })
        combined = picks_data[0]["odds_decimal"] * picks_data[1]["odds_decimal"]
        parlay_prob = round(picks_data[0]["probability"] * picks_data[1]["probability"] / 100, 1)

        t = {
            "id": len(data["tickets"]) + len(generated) + 1,
            "strategy": "OVER x2",
            "strategy_desc": f"Over 2.5 x2 patas — Prob combinada: {parlay_prob}%",
            "picks": picks_data,
            "combined_odds": round(combined, 2),
            "parlay_probability": parlay_prob,
            "legs": 2, "amount": 50,
            "created_at": now.isoformat(), "status": "pending", "payout": 0,
            "auto_generated": True,
        }
        generated.append(t)

    if not generated:
        return jsonify({"error": "No hay partidos con Over 2.5 probable hoy", "analyzed": analyzed[:5]}), 400

    for t in generated:
        t["id"] = len(data["tickets"]) + 1
        data["tickets"].append(t)
    save_tickets(data)

    return jsonify({
        "generated": len(generated), "tickets": generated,
        "analysis": analyzed[:8], "matches_analyzed": len(analyzed),
        "strong_picks": len(strong_picks),
    })


@bp.route("/api/tickets/auto-generate-league", methods=["POST"])
def auto_generate_league_tickets():
    """Generate Over 2.5 tickets for a specific league"""
    league_id = flask_request.json.get("league_id") if flask_request.json else None
    league_name = flask_request.json.get("league_name", "Liga") if flask_request.json else "Liga"

    if not league_id:
        return jsonify({"error": "Falta league_id"}), 400

    headers = {"x-apisports-key": FOOTBALL_API_KEY}
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    day_after = (now + timedelta(days=2)).strftime("%Y-%m-%d")
    data = load_tickets()

    try:
        fixtures = []
        for check_date in [today, tomorrow, day_after]:
            for season in [2025, 2026]:
                resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
                    headers=headers, params={"date": check_date, "league": league_id, "season": season}, timeout=15)
                track_api("sports_api")
                if resp.status_code == 200:
                    new_fixes = resp.json().get("response", [])
                    existing_ids = {f.get("fixture",{}).get("id") for f in fixtures}
                    for f in new_fixes:
                        if f.get("fixture",{}).get("id") not in existing_ids:
                            fixtures.append(f)
                ns_count = sum(1 for f in fixtures if f.get("fixture",{}).get("status",{}).get("short") in ("NS","TBD",""))
                if ns_count >= 4:
                    break
            ns_count = sum(1 for f in fixtures if f.get("fixture",{}).get("status",{}).get("short") in ("NS","TBD",""))
            if ns_count >= 4:
                break

        upcoming = [f for f in fixtures if f.get("fixture",{}).get("status",{}).get("short") in ("NS","TBD","")]
        if len(upcoming) < 2:
            return jsonify({"error": f"Solo hay {len(upcoming)} partido(s) proximos en {league_name}. Se necesitan al menos 2."}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    analyzed = []
    for fix in upcoming[:10]:
        home_id = fix.get("teams",{}).get("home",{}).get("id")
        away_id = fix.get("teams",{}).get("away",{}).get("id")
        home_name = fix.get("teams",{}).get("home",{}).get("name","")
        away_name = fix.get("teams",{}).get("away",{}).get("name","")
        match_time = fix.get("fixture",{}).get("date","")

        if not home_id or not away_id:
            continue
        hfix = get_team_fixtures(home_id, 5)
        afix = get_team_fixtures(away_id, 5)
        if not hfix or not afix:
            continue

        h_goals, a_goals, h_conceded, a_conceded = [], [], [], []
        for f in hfix:
            g = f.get("goals",{})
            t = f.get("teams",{})
            is_home = t.get("home",{}).get("id") == home_id
            scored = (g.get("home",0) or 0) if is_home else (g.get("away",0) or 0)
            conc = (g.get("away",0) or 0) if is_home else (g.get("home",0) or 0)
            h_goals.append(scored)
            h_conceded.append(conc)
        for f in afix:
            g = f.get("goals",{})
            t = f.get("teams",{})
            is_home = t.get("home",{}).get("id") == away_id
            scored = (g.get("home",0) or 0) if is_home else (g.get("away",0) or 0)
            conc = (g.get("away",0) or 0) if is_home else (g.get("home",0) or 0)
            a_goals.append(scored)
            a_conceded.append(conc)

        hn, an = len(hfix), len(afix)
        h_avg = sum(h_goals)/hn if h_goals else 0
        a_avg = sum(a_goals)/an if a_goals else 0
        total_expected = h_avg + a_avg

        h_over25 = sum(1 for s,c in zip(h_goals,h_conceded) if s+c > 2.5)
        a_over25 = sum(1 for s,c in zip(a_goals,a_conceded) if s+c > 2.5)
        over25_pct = round((h_over25 + a_over25) / (hn + an) * 100) if (hn+an) > 0 else 0

        analyzed.append({
            "match": f"{home_name} vs {away_name}",
            "home": home_name, "away": away_name,
            "time": match_time, "over25_pct": over25_pct,
            "total_expected": round(total_expected, 2),
            "h_avg": round(h_avg, 2), "a_avg": round(a_avg, 2),
        })

    if len(analyzed) < 2:
        return jsonify({"error": f"No se pudieron analizar suficientes partidos de {league_name}"}), 400

    generated = []
    goles_picks = []
    for m in analyzed:
        if m["over25_pct"] >= 65 and m["total_expected"] >= 2.5:
            goles_picks.append({
                "pick": f"Over 2.5 - {m['match']}",
                "match": m["match"], "home": m["home"], "away": m["away"],
                "sport": league_to_sport.get(league_id, "futbol"), "odds_decimal": round(1 + (100 - m["over25_pct"]) / 100 * 2, 2),
                "confidence_score": m["over25_pct"], "confidence": "alta" if m["over25_pct"] >= 75 else "media",
                "start_time": m["time"], "category": "goles",
                "detail": f"Expected {m['total_expected']} goles ({m['h_avg']} + {m['a_avg']}), Over 2.5 en {m['over25_pct']}% de partidos",
            })
    goles_picks.sort(key=lambda x: x["confidence_score"], reverse=True)

    if goles_picks:
        best = goles_picks[0]
        t = {
            "id": len(data["tickets"]) + len(generated) + 1,
            "strategy": f"OVER SEGURO {league_name.upper()}",
            "strategy_desc": f"Over 2.5 mas probable de {league_name} — single = mayor chance",
            "picks": [best], "combined_odds": best["odds_decimal"],
            "legs": 1, "amount": 75,
            "created_at": now.isoformat(), "status": "pending", "payout": 0,
            "auto_generated": True, "league_id": league_id,
        }
        generated.append(t)

    if len(goles_picks) >= 2:
        top2 = goles_picks[:2]
        combined = top2[0]["odds_decimal"] * top2[1]["odds_decimal"]
        t = {
            "id": len(data["tickets"]) + len(generated) + 1,
            "strategy": f"GOLES {league_name.upper()}",
            "strategy_desc": f"Over 2.5 x2 en {league_name} — max 2 patas, basado en datos",
            "picks": top2, "combined_odds": round(combined, 2),
            "legs": 2, "amount": 50,
            "created_at": now.isoformat(), "status": "pending", "payout": 0,
            "auto_generated": True, "league_id": league_id,
        }
        generated.append(t)

    if not generated:
        return jsonify({"error": f"No se pudieron generar tickets para {league_name}. Datos insuficientes."}), 400

    for t in generated:
        t["id"] = len(data["tickets"]) + 1
        data["tickets"].append(t)
    save_tickets(data)
    return jsonify({"generated": len(generated), "league": league_name, "tickets": generated})
