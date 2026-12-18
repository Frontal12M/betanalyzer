"""Model tracking routes — track picks, resolve, stats."""
from flask import Blueprint, jsonify, request as flask_request
import requests
from datetime import datetime, timezone, timedelta
from config import ODDS_API_KEY, ODDS_API_BASE, SPORTS, CACHE_TTL_ANALYSIS
from services.cache import get_cached, track_api
from utils.storage import load_picks_history, save_picks_history
from utils.helpers import fuzzy_match, check_pick_result
from routes.tickets import _resolve_pick_score

bp = Blueprint('model', __name__)


@bp.route("/api/model/track-pick", methods=["POST"])
def track_pick():
    data = load_picks_history()
    pick = flask_request.json
    pick["tracked_at"] = datetime.now(timezone.utc).isoformat()
    pick["status"] = "pending"
    pick["id"] = len(data["picks"]) + 1
    if "category" not in pick:
        sport = pick.get("sport", "")
        if sport in ["laliga","premier","seriea","ligamx","champions","copadelrey","bundesliga"]:
            pick["category"] = "futbol"
        elif sport == "nba": pick["category"] = "nba"
        elif sport == "nfl": pick["category"] = "nfl"
        elif sport == "nhl": pick["category"] = "nhl"
        else: pick["category"] = "otros"
    data["picks"].append(pick)
    save_picks_history(data)
    return jsonify({"success": True, "pick_id": pick["id"]})


@bp.route("/api/model/auto-track", methods=["POST"])
def auto_track_picks():
    history = load_picks_history()
    existing_matches = set()
    for p in history["picks"]:
        key = f"{p.get('home','')}_{p.get('away','')}_{p.get('start_time','')}"
        existing_matches.add(key)
    now = datetime.now(timezone.utc).isoformat()
    new_picks = []
    for sk in SPORTS:
        try:
            cache_key = f"analysis_{sk}"
            cached = get_cached(cache_key, CACHE_TTL_ANALYSIS)
            if cached:
                for pick in cached.get("picks", []):
                    key = f"{pick.get('home','')}_{pick.get('away','')}_{pick.get('start_time','')}"
                    if key not in existing_matches:
                        pick["tracked_at"] = now
                        pick["status"] = "pending"
                        pick["id"] = len(history["picks"]) + len(new_picks) + 1
                        sport = pick.get("sport", "")
                        if sport in ["laliga","premier","seriea","ligamx","champions","copadelrey","bundesliga"]:
                            pick["category"] = "futbol"
                        elif sport == "nba": pick["category"] = "nba"
                        elif sport == "nfl": pick["category"] = "nfl"
                        else: pick["category"] = "otros"
                        new_picks.append(pick)
                        existing_matches.add(key)
        except: continue
    history["picks"].extend(new_picks)
    if new_picks:
        save_picks_history(history)
    return jsonify({"tracked": len(new_picks), "total": len(history["picks"])})


@bp.route("/api/model/resolve", methods=["POST"])
def resolve_model_picks():
    history = load_picks_history()
    resolved_count = 0
    scores_cache = {}
    now = datetime.now(timezone.utc)
    for pick in history["picks"]:
        if pick["status"] != "pending": continue
        start_time = pick.get("start_time", "")
        if not start_time: continue
        try:
            game_time = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
            if now < game_time + timedelta(minutes=100): continue
        except: continue
        result = _resolve_pick_score(pick, scores_cache)
        if result is None: continue
        home_score, away_score = result
        pick["result"] = f"{home_score}-{away_score}"
        pick_won = check_pick_result(pick.get("pick", ""), pick.get("home", ""), pick.get("away", ""), home_score, away_score)
        pick["status"] = "won" if pick_won else "lost"
        pick["resolved_at"] = now.isoformat()
        resolved_count += 1
    if resolved_count:
        save_picks_history(history)
    return jsonify({"resolved": resolved_count})


@bp.route("/api/model/stats")
def get_model_stats():
    history = load_picks_history()
    picks = history.get("picks", [])
    total = len(picks)
    resolved = [p for p in picks if p["status"] in ("won", "lost")]
    pending = [p for p in picks if p["status"] == "pending"]
    won = [p for p in picks if p["status"] == "won"]
    lost = [p for p in picks if p["status"] == "lost"]
    total_resolved = len(resolved)
    win_rate = round(len(won) / total_resolved * 100, 1) if total_resolved else 0
    profit_units = 0
    for p in resolved:
        odds = p.get("odds_decimal", 1)
        if p["status"] == "won": profit_units += (odds - 1)
        else: profit_units -= 1
    profit_units = round(profit_units, 2)
    roi = round((profit_units / total_resolved) * 100, 2) if total_resolved else 0
    categories = {}
    for p in resolved:
        cat = p.get("category", "otros")
        if cat not in categories:
            categories[cat] = {"won": 0, "lost": 0, "profit": 0, "total": 0}
        categories[cat]["total"] += 1
        odds = p.get("odds_decimal", 1)
        if p["status"] == "won": categories[cat]["won"] += 1; categories[cat]["profit"] += (odds - 1)
        else: categories[cat]["lost"] += 1; categories[cat]["profit"] -= 1
    cat_stats = []
    for cat, data in categories.items():
        cat_stats.append({
            "category": cat, "won": data["won"], "lost": data["lost"], "total": data["total"],
            "win_rate": round(data["won"] / data["total"] * 100, 1) if data["total"] else 0,
            "profit": round(data["profit"], 2),
            "roi": round((data["profit"] / data["total"]) * 100, 2) if data["total"] else 0,
            "avg_odds": round(sum(p.get("odds_decimal", 1) for p in resolved if p.get("category") == cat) / data["total"], 2) if data["total"] else 0,
        })
    conf_stats = {}
    for p in resolved:
        conf = p.get("confidence", "baja")
        if conf not in conf_stats: conf_stats[conf] = {"won": 0, "lost": 0, "total": 0, "profit": 0}
        conf_stats[conf]["total"] += 1
        odds = p.get("odds_decimal", 1)
        if p["status"] == "won": conf_stats[conf]["won"] += 1; conf_stats[conf]["profit"] += (odds - 1)
        else: conf_stats[conf]["lost"] += 1; conf_stats[conf]["profit"] -= 1
    conf_data = [{
        "confidence": conf, "won": data["won"], "lost": data["lost"], "total": data["total"],
        "win_rate": round(data["won"] / data["total"] * 100, 1) if data["total"] else 0,
        "profit": round(data["profit"], 2),
    } for conf, data in conf_stats.items()]
    recent = sorted(picks, key=lambda x: x.get("tracked_at", ""), reverse=True)[:20]
    return jsonify({
        "overview": {"total_picks": total, "resolved": total_resolved, "pending": len(pending), "won": len(won), "lost": len(lost), "win_rate": win_rate, "profit_units": profit_units, "roi": roi},
        "by_category": cat_stats, "by_confidence": conf_data, "recent": recent,
    })


@bp.route("/api/model/stats/v2")
def get_model_stats_v2():
    history = load_picks_history()
    picks = history.get("picks", [])
    period = flask_request.args.get("period", "all")
    now = datetime.now(timezone.utc)
    today_str = now.strftime("%Y-%m-%d")
    month_str = now.strftime("%Y-%m")
    if period == "today": filtered = [p for p in picks if p.get("tracked_at","")[:10] == today_str]
    elif period == "month": filtered = [p for p in picks if p.get("tracked_at","")[:7] == month_str]
    else: filtered = picks
    resolved = [p for p in filtered if p["status"] in ("won","lost")]
    pending = [p for p in filtered if p["status"] == "pending"]
    won = [p for p in filtered if p["status"] == "won"]
    lost = [p for p in filtered if p["status"] == "lost"]
    total_resolved = len(resolved)
    win_rate = round(len(won)/total_resolved*100,1) if total_resolved else 0
    profit = 0
    for p in resolved:
        odds = p.get("odds_decimal",1)
        if p["status"] == "won": profit += (odds-1)
        else: profit -= 1
    profit = round(profit,2)
    roi = round((profit/total_resolved)*100,2) if total_resolved else 0
    avg_odds = round(sum(p.get("odds_decimal",1) for p in resolved)/total_resolved,2) if total_resolved else 0
    categories = {}
    for p in resolved:
        cat = p.get("category","otros")
        if cat not in categories: categories[cat] = {"won":0,"lost":0,"total":0,"profit":0,"odds_sum":0}
        categories[cat]["total"] += 1
        odds = p.get("odds_decimal",1)
        categories[cat]["odds_sum"] += odds
        if p["status"] == "won": categories[cat]["won"] += 1; categories[cat]["profit"] += (odds-1)
        else: categories[cat]["lost"] += 1; categories[cat]["profit"] -= 1
    cat_stats = []
    cat_order = ["goles","btts","corners","tarjetas","ganador","futbol","nba","nfl","otros"]
    for cat in cat_order:
        if cat not in categories: continue
        d = categories[cat]
        cat_stats.append({"category": cat, "won": d["won"], "lost": d["lost"], "total": d["total"],
            "win_rate": round(d["won"]/d["total"]*100,1) if d["total"] else 0,
            "profit": round(d["profit"],2), "roi": round((d["profit"]/d["total"])*100,2) if d["total"] else 0,
            "avg_odds": round(d["odds_sum"]/d["total"],2) if d["total"] else 0})
    recent = sorted([p for p in filtered], key=lambda x: x.get("tracked_at",""), reverse=True)[:25]
    conf_stats = {}
    for p in resolved:
        c = p.get("confidence","baja")
        if c not in conf_stats: conf_stats[c] = {"won":0,"lost":0,"total":0,"profit":0}
        conf_stats[c]["total"] += 1
        odds = p.get("odds_decimal",1)
        if p["status"]=="won": conf_stats[c]["won"]+=1; conf_stats[c]["profit"]+=(odds-1)
        else: conf_stats[c]["lost"]+=1; conf_stats[c]["profit"]-=1
    return jsonify({
        "period": period,
        "overview": {"total_picks": len(filtered), "resolved": total_resolved, "pending": len(pending), "won": len(won), "lost": len(lost), "win_rate": win_rate, "profit_units": profit, "roi": roi, "avg_odds": avg_odds},
        "by_category": cat_stats,
        "by_confidence": [{"confidence": c, "won": d["won"], "lost": d["lost"], "total": d["total"], "win_rate": round(d["won"]/d["total"]*100,1) if d["total"] else 0, "profit": round(d["profit"],2)} for c,d in conf_stats.items()],
        "recent": recent,
    })
