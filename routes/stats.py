"""Stats routes — tracker, NBA rankings."""
from flask import Blueprint, jsonify
import requests
from config import ODDS_API_KEY, ODDS_API_BASE, CACHE_TTL_STANDINGS
from services.cache import get_cached, set_cache, track_api
from utils.storage import load_tickets

bp = Blueprint('stats', __name__)


@bp.route("/api/stats/tracker")
def stats_tracker():
    data = load_tickets()
    tickets = data.get("tickets", [])
    if not tickets:
        return jsonify({"error": "No hay tickets en el historial"})
    total = len(tickets)
    won = [t for t in tickets if t.get("status") == "won"]
    lost = [t for t in tickets if t.get("status") == "lost"]
    pending = [t for t in tickets if t.get("status") == "pending"]
    all_picks = []
    for t in tickets:
        for p in t.get("picks", []):
            all_picks.append({"sport": p.get("sport", ""), "pick": p.get("pick", ""), "match": p.get("match", ""), "odds": p.get("odds_decimal", 0), "probability": p.get("probability", p.get("confidence_score", 0)), "confidence": p.get("confidence", ""), "ticket_status": t.get("status", "pending"), "ticket_id": t.get("id"), "strategy": t.get("strategy", "manual")})
    by_sport = {}
    for p in all_picks:
        s = p["sport"] or "otro"
        if s not in by_sport: by_sport[s] = {"total": 0, "won": 0, "lost": 0, "pending": 0, "total_odds": 0}
        by_sport[s]["total"] += 1; by_sport[s]["total_odds"] += p["odds"]
        if p["ticket_status"] == "won": by_sport[s]["won"] += 1
        elif p["ticket_status"] == "lost": by_sport[s]["lost"] += 1
        else: by_sport[s]["pending"] += 1
    for s in by_sport:
        d = by_sport[s]; resolved = d["won"] + d["lost"]
        d["hit_rate"] = round(d["won"] / resolved * 100, 1) if resolved else 0
        d["avg_odds"] = round(d["total_odds"] / d["total"], 2) if d["total"] else 0
    by_confidence = {}
    for p in all_picks:
        c = p["confidence"] or "sin_conf"
        if c not in by_confidence: by_confidence[c] = {"total": 0, "won": 0, "lost": 0, "pending": 0}
        by_confidence[c]["total"] += 1
        if p["ticket_status"] == "won": by_confidence[c]["won"] += 1
        elif p["ticket_status"] == "lost": by_confidence[c]["lost"] += 1
        else: by_confidence[c]["pending"] += 1
    for c in by_confidence:
        d = by_confidence[c]; resolved = d["won"] + d["lost"]
        d["hit_rate"] = round(d["won"] / resolved * 100, 1) if resolved else 0
    by_strategy = {}
    for t in tickets:
        st = t.get("strategy", "MANUAL")
        if st not in by_strategy: by_strategy[st] = {"total": 0, "won": 0, "lost": 0, "pending": 0, "total_bet": 0, "total_payout": 0}
        by_strategy[st]["total"] += 1; by_strategy[st]["total_bet"] += t.get("amount", 100)
        if t.get("status") == "won": by_strategy[st]["won"] += 1; by_strategy[st]["total_payout"] += t.get("payout", 0)
        elif t.get("status") == "lost": by_strategy[st]["lost"] += 1
    for st in by_strategy:
        d = by_strategy[st]; resolved = d["won"] + d["lost"]
        d["hit_rate"] = round(d["won"] / resolved * 100, 1) if resolved else 0
        d["roi"] = round((d["total_payout"] - d["total_bet"]) / d["total_bet"] * 100, 1) if d["total_bet"] else 0
    total_bet = sum(t.get("amount", 100) for t in tickets if t.get("status") in ("won", "lost"))
    total_payout = sum(t.get("payout", 0) for t in tickets if t.get("status") == "won")
    roi = round((total_payout - total_bet) / total_bet * 100, 1) if total_bet else 0
    resolved_tickets = [t for t in tickets if t.get("status") in ("won", "lost")]
    win_rate = len(won) / len(resolved_tickets) if resolved_tickets else 0.5
    avg_odds = sum(t.get("combined_odds", 1) for t in tickets) / len(tickets) if tickets else 1.5
    b = avg_odds - 1
    kelly_pct = round(max(0, (b * win_rate - (1 - win_rate)) / b) * 100, 1) if b > 0 else 0
    return jsonify({
        "overview": {"total_tickets": total, "won": len(won), "lost": len(lost), "pending": len(pending), "hit_rate": round(len(won) / (len(won) + len(lost)) * 100, 1) if (len(won) + len(lost)) else 0, "total_picks": len(all_picks), "total_bet": total_bet, "total_payout": total_payout, "roi": roi, "net_profit": round(total_payout - total_bet, 2)},
        "by_sport": by_sport, "by_confidence": by_confidence, "by_strategy": by_strategy,
        "kelly": {"win_rate": round(win_rate * 100, 1), "avg_odds": round(avg_odds, 2), "kelly_pct": kelly_pct, "recommended_bet": round(kelly_pct / 100 * data.get("budget", 100), 2), "note": "Kelly sugiere apostar este % de tu bankroll por ticket"},
    })


@bp.route("/api/nba/rankings/defensive")
def nba_defensive_rankings():
    cache_key = "nba_def_rankings"
    cached = get_cached(cache_key, CACHE_TTL_STANDINGS)
    if cached: return jsonify(cached)
    try:
        resp = requests.get(f"{ODDS_API_BASE}/sports/basketball_nba/scores", params={"apiKey": ODDS_API_KEY, "daysFrom": 3}, timeout=15)
        track_api("odds_api")
        if resp.status_code != 200: return jsonify({"error": "No se pudo obtener scores NBA"}), 500
        games = resp.json()
        team_stats = {}
        for g in games:
            if not g.get("completed"): continue
            scores = g.get("scores", [])
            if not scores or len(scores) < 2: continue
            home_name = g.get("home_team", ""); away_name = g.get("away_team", "")
            home_score, away_score = None, None
            for sc in scores:
                if sc.get("name") == home_name: home_score = int(sc.get("score", 0) or 0)
                elif sc.get("name") == away_name: away_score = int(sc.get("score", 0) or 0)
            if home_score is None or away_score is None or home_score == 0: continue
            if home_name not in team_stats: team_stats[home_name] = {"scored": [], "allowed": [], "wins": 0, "losses": 0}
            team_stats[home_name]["scored"].append(home_score); team_stats[home_name]["allowed"].append(away_score)
            if home_score > away_score: team_stats[home_name]["wins"] += 1
            else: team_stats[home_name]["losses"] += 1
            if away_name not in team_stats: team_stats[away_name] = {"scored": [], "allowed": [], "wins": 0, "losses": 0}
            team_stats[away_name]["scored"].append(away_score); team_stats[away_name]["allowed"].append(home_score)
            if away_score > home_score: team_stats[away_name]["wins"] += 1
            else: team_stats[away_name]["losses"] += 1
        if not team_stats: return jsonify({"error": "No hay resultados recientes de NBA"})
        teams = []
        total_pts_allowed = 0
        for name, st in team_stats.items():
            gp = len(st["scored"])
            ppg_scored = round(sum(st["scored"]) / gp, 1) if gp else 0
            ppg_allowed = round(sum(st["allowed"]) / gp, 1) if gp else 0
            teams.append({"name": name, "logo": "", "games": gp, "wins": st["wins"], "losses": st["losses"], "ppg_scored": ppg_scored, "ppg_allowed": ppg_allowed, "pts_diff": round(ppg_scored - ppg_allowed, 1)})
            total_pts_allowed += ppg_allowed
        count = len(teams); teams.sort(key=lambda x: x["ppg_allowed"])
        for i, t in enumerate(teams): t["rank"] = i + 1
        league_avg = round(total_pts_allowed / count, 1) if count else 0
        result = {"teams": teams, "league_avg": league_avg, "best": teams[0] if teams else None, "worst": teams[-1] if teams else None, "count": count, "source": "The Odds API (últimos 3 días)"}
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500
