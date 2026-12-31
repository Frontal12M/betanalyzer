"""BetIQ MX — Learning Module.

Analiza tickets resueltos para:
1. Tracking de acierto por estrategia (SEGURO, MODERADO, MIX, VALUE, etc.)
2. Score de confiabilidad por equipo
3. Calibracion de probabilidades (predicho vs real)
4. Deteccion de patrones de perdida
5. Ajuste automatico de recomendaciones
"""
from flask import Blueprint, jsonify, request
import json
import os
from datetime import datetime, timezone
from collections import defaultdict

bp = Blueprint("learning", __name__)

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
LEARNING_FILE = os.path.join(BASE_DIR, "learning_data.json")


def _load_learning():
    try:
        with open(LEARNING_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {
            "last_analysis": None,
            "total_tickets_analyzed": 0,
            "strategy_stats": {},
            "team_scores": {},
            "sport_stats": {},
            "confidence_calibration": {},
            "patterns": [],
            "sharp_accuracy": {"correct": 0, "total": 0, "pct": 0},
            "dc_stats": {"saved": 0, "total": 0, "pct": 0},
            "blacklist": [],
            "warnings": []
        }


def _save_learning(data):
    with open(LEARNING_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def analyze_all_tickets():
    """Analyze ALL resolved tickets and build the learning database."""
    from utils.storage import load_tickets

    data = load_tickets()
    tickets = data.get("tickets", [])

    resolved = [t for t in tickets if t.get("status") in ("won", "lost")]
    if not resolved:
        return {"message": "No hay tickets resueltos para analizar", "total": 0}

    learning = _load_learning()

    strategy_stats = defaultdict(lambda: {"wins": 0, "losses": 0, "total": 0, "profit": 0, "invested": 0})
    team_stats = defaultdict(lambda: {"wins": 0, "losses": 0, "total": 0, "avg_confidence": 0, "confidences": []})
    sport_stats = defaultdict(lambda: {"wins": 0, "losses": 0, "total": 0})
    confidence_buckets = defaultdict(lambda: {"wins": 0, "total": 0})
    dc_stats = {"saved": 0, "total": 0}

    for ticket in resolved:
        strategy = ticket.get("strategy", "MANUAL")
        status = ticket.get("status")
        amount = ticket.get("amount", 0)
        payout = ticket.get("payout", 0)

        strategy_stats[strategy]["total"] += 1
        strategy_stats[strategy]["invested"] += amount
        if status == "won":
            strategy_stats[strategy]["wins"] += 1
            strategy_stats[strategy]["profit"] += (payout - amount)
        else:
            strategy_stats[strategy]["losses"] += 1
            strategy_stats[strategy]["profit"] -= amount

        for pick in ticket.get("picks", []):
            pick_text = pick.get("pick", "")
            sport = pick.get("sport", "unknown")
            # Try multiple fields for confidence
            confidence = pick.get("confidence_score") or pick.get("probability") or 0
            if not confidence and pick.get("odds_decimal") and pick.get("odds_decimal") > 0:
                confidence = round(1 / pick["odds_decimal"] * 100, 1)
            if not confidence:
                confidence = pick.get("home_prob") or pick.get("away_prob") or 50
            won = pick.get("won")

            pick_lower = pick_text.lower()
            # Exclude: Over/Under, BTTS, draws, AND player props (yds, td, puntos, asistencias, gol, etc.)
            prop_keywords = ["over", "under", "btts", "empate", "draw", "yds", "td", "puntos", "asistencias", "gol ", "anota", "carrera", "recepcion", "pase"]
            is_team_pick = not any(x in pick_lower for x in prop_keywords)

            if is_team_pick and won is not None:
                team_name = pick_text.replace(" o Empate", "").replace(" ML", "").replace(" Gana", "").strip()
                team_stats[team_name]["total"] += 1
                team_stats[team_name]["confidences"].append(confidence)
                if won:
                    team_stats[team_name]["wins"] += 1
                else:
                    team_stats[team_name]["losses"] += 1

                if "o empate" in pick_lower or "o Empate" in pick_text:
                    dc_stats["total"] += 1
                    if won:
                        dc_stats["saved"] += 1

            if won is not None:
                sport_stats[sport]["total"] += 1
                if won:
                    sport_stats[sport]["wins"] += 1
                else:
                    sport_stats[sport]["losses"] += 1

            if won is not None and confidence:
                bucket = f"{int(confidence // 10) * 10}-{int(confidence // 10) * 10 + 10}"
                confidence_buckets[bucket]["total"] += 1
                if won:
                    confidence_buckets[bucket]["wins"] += 1

    final_strategy = {}
    for strat, s in strategy_stats.items():
        pct = round(s["wins"] / s["total"] * 100, 1) if s["total"] > 0 else 0
        roi = round(s["profit"] / s["invested"] * 100, 1) if s["invested"] > 0 else 0
        final_strategy[strat] = {
            "wins": s["wins"], "losses": s["losses"], "total": s["total"],
            "hit_rate": pct, "profit": round(s["profit"], 2),
            "invested": s["invested"], "roi": roi
        }

    final_teams = {}
    blacklist = []
    warnings = []
    for team, t in team_stats.items():
        pct = round(t["wins"] / t["total"] * 100, 1) if t["total"] > 0 else 0
        avg_conf = round(sum(t["confidences"]) / len(t["confidences"]), 1) if t["confidences"] else 0
        gap = round(avg_conf - pct, 1)
        final_teams[team] = {
            "wins": t["wins"], "losses": t["losses"], "total": t["total"],
            "hit_rate": pct, "avg_predicted_confidence": avg_conf,
            "confidence_gap": gap,
            "reliability": "alta" if pct >= 70 else ("media" if pct >= 50 else "baja")
        }
        if t["total"] >= 3 and pct < 40 and avg_conf > 60:
            blacklist.append({"team": team, "hit_rate": pct, "predicted": avg_conf, "sample": t["total"]})
        if t["total"] >= 2 and gap > 20:
            warnings.append({"team": team, "gap": gap, "predicted": avg_conf, "actual": pct, "sample": t["total"]})

    final_sports = {}
    for sport, s in sport_stats.items():
        pct = round(s["wins"] / s["total"] * 100, 1) if s["total"] > 0 else 0
        final_sports[sport] = {"wins": s["wins"], "losses": s["losses"], "total": s["total"], "hit_rate": pct}

    final_calibration = {}
    for bucket, c in sorted(confidence_buckets.items()):
        actual = round(c["wins"] / c["total"] * 100, 1) if c["total"] > 0 else 0
        final_calibration[bucket] = {"wins": c["wins"], "total": c["total"], "actual_hit_rate": actual}

    patterns = []
    for strat, s in final_strategy.items():
        if s["total"] >= 3 and s["hit_rate"] < 40:
            patterns.append(f"Estrategia {strat} tiene solo {s['hit_rate']}% de acierto en {s['total']} tickets")
        if s["total"] >= 3 and s["hit_rate"] >= 70:
            patterns.append(f"Estrategia {strat} funciona bien: {s['hit_rate']}% en {s['total']} tickets")
    for sport, s in final_sports.items():
        if s["total"] >= 5 and s["hit_rate"] < 40:
            patterns.append(f"Picks de {sport} solo pegan {s['hit_rate']}% — revisar modelo")
        if s["total"] >= 5 and s["hit_rate"] >= 65:
            patterns.append(f"Picks de {sport} van bien: {s['hit_rate']}% de acierto")
    for cal_bucket, c in final_calibration.items():
        if c["total"] >= 5:
            predicted_mid = int(cal_bucket.split("-")[0]) + 5
            if c["actual_hit_rate"] < predicted_mid - 15:
                patterns.append(f"Picks con {cal_bucket}% confianza solo pegan {c['actual_hit_rate']}% — modelo sobreestima")

    dc_pct = round(dc_stats["saved"] / dc_stats["total"] * 100, 1) if dc_stats["total"] > 0 else 0

    learning = {
        "last_analysis": datetime.now(timezone.utc).isoformat(),
        "total_tickets_analyzed": len(resolved),
        "strategy_stats": final_strategy,
        "team_scores": final_teams,
        "sport_stats": final_sports,
        "confidence_calibration": final_calibration,
        "patterns": patterns,
        "sharp_accuracy": learning.get("sharp_accuracy", {"correct": 0, "total": 0, "pct": 0}),
        "dc_stats": {"saved": dc_stats["saved"], "total": dc_stats["total"], "pct": dc_pct},
        "blacklist": blacklist,
        "warnings": warnings
    }
    _save_learning(learning)
    return learning


def get_team_adjustment(team_name):
    learning = _load_learning()
    teams = learning.get("team_scores", {})
    team_data = teams.get(team_name)
    if not team_data:
        for t, d in teams.items():
            if team_name.lower() in t.lower() or t.lower() in team_name.lower():
                team_data = d
                break
    if not team_data or team_data.get("total", 0) < 2:
        return 1.0
    predicted = team_data.get("avg_predicted_confidence", 50)
    actual = team_data.get("hit_rate", 50)
    if predicted == 0:
        return 1.0
    return round(actual / predicted, 3)


def is_blacklisted(team_name):
    learning = _load_learning()
    for entry in learning.get("blacklist", []):
        if team_name.lower() in entry["team"].lower() or entry["team"].lower() in team_name.lower():
            return True
    return False


def get_calibrated_confidence(raw_confidence):
    learning = _load_learning()
    cal = learning.get("confidence_calibration", {})
    bucket = f"{int(raw_confidence // 10) * 10}-{int(raw_confidence // 10) * 10 + 10}"
    bucket_data = cal.get(bucket)
    if not bucket_data or bucket_data.get("total", 0) < 5:
        return raw_confidence
    actual_rate = bucket_data["actual_hit_rate"]
    adjusted = round(raw_confidence * 0.6 + actual_rate * 0.4, 1)
    return adjusted


@bp.route("/api/learning/analyze", methods=["POST"])
def run_analysis():
    result = analyze_all_tickets()
    return jsonify(result)


@bp.route("/api/learning/stats", methods=["GET"])
def get_learning_stats():
    learning = _load_learning()
    if not learning.get("last_analysis"):
        learning = analyze_all_tickets()
    return jsonify(learning)


@bp.route("/api/learning/team/<team_name>", methods=["GET"])
def get_team_stats(team_name):
    learning = _load_learning()
    teams = learning.get("team_scores", {})
    team_data = teams.get(team_name)
    if not team_data:
        for t, d in teams.items():
            if team_name.lower() in t.lower() or t.lower() in team_name.lower():
                team_data = d
                team_name = t
                break
    if not team_data:
        return jsonify({"error": f"No hay datos para {team_name}"}), 404
    adjustment = get_team_adjustment(team_name)
    blacklisted = is_blacklisted(team_name)
    return jsonify({"team": team_name, "stats": team_data, "adjustment_factor": adjustment, "blacklisted": blacklisted})


@bp.route("/api/learning/check", methods=["POST"])
def check_pick_intelligence():
    body = request.get_json(silent=True) or {}
    team = body.get("team", "")
    raw_conf = body.get("confidence", 50)
    sport = body.get("sport", "")

    result = {
        "team": team, "raw_confidence": raw_conf, "adjusted_confidence": raw_conf,
        "blacklisted": False, "warnings": [], "recommendation": "ok"
    }

    if is_blacklisted(team):
        result["blacklisted"] = True
        result["warnings"].append(f"{team} esta en la lista negra")
        result["recommendation"] = "evitar"

    adjusted = get_calibrated_confidence(raw_conf)
    team_adj = get_team_adjustment(team)
    final = max(10, min(99, round(adjusted * team_adj, 1)))
    result["adjusted_confidence"] = final

    if final < raw_conf - 10:
        result["warnings"].append(f"Confianza ajustada de {raw_conf}% a {final}% basado en historial")

    learning = _load_learning()
    sport_data = learning.get("sport_stats", {}).get(sport)
    if sport_data and sport_data.get("total", 0) >= 5 and sport_data.get("hit_rate", 100) < 45:
        result["warnings"].append(f"Picks de {sport} tienen solo {sport_data['hit_rate']}% de acierto historico")

    for w in learning.get("warnings", []):
        if team.lower() in w.get("team", "").lower():
            result["warnings"].append(f"{team}: prediccion {w['predicted']}% pero real {w['actual']}%")

    if result["adjusted_confidence"] < 55:
        result["recommendation"] = "riesgoso"
    elif result["adjusted_confidence"] < 65:
        result["recommendation"] = "moderado"
    else:
        result["recommendation"] = "ok"

    return jsonify(result)


@bp.route("/api/learning/dashboard", methods=["GET"])
def learning_dashboard():
    learning = _load_learning()
    if not learning.get("last_analysis"):
        learning = analyze_all_tickets()

    strategies = learning.get("strategy_stats", {})
    best_strat = max(strategies.items(), key=lambda x: x[1].get("hit_rate", 0)) if strategies else None
    worst_strat = min(strategies.items(), key=lambda x: x[1].get("hit_rate", 100)) if strategies else None

    sports = learning.get("sport_stats", {})
    best_sport = max(sports.items(), key=lambda x: x[1].get("hit_rate", 0)) if sports else None

    total_won = sum(s.get("wins", 0) for s in strategies.values())
    total_lost = sum(s.get("losses", 0) for s in strategies.values())
    total = total_won + total_lost
    overall_rate = round(total_won / total * 100, 1) if total > 0 else 0

    total_profit = sum(s.get("profit", 0) for s in strategies.values())
    total_invested = sum(s.get("invested", 0) for s in strategies.values())
    overall_roi = round(total_profit / total_invested * 100, 1) if total_invested > 0 else 0

    dashboard = {
        "overall": {
            "tickets_analyzed": learning.get("total_tickets_analyzed", 0),
            "wins": total_won, "losses": total_lost, "hit_rate": overall_rate,
            "profit": round(total_profit, 2), "invested": total_invested, "roi": overall_roi
        },
        "best_strategy": {"name": best_strat[0], **best_strat[1]} if best_strat else None,
        "worst_strategy": {"name": worst_strat[0], **worst_strat[1]} if worst_strat else None,
        "best_sport": {"name": best_sport[0], **best_sport[1]} if best_sport else None,
        "blacklisted_teams": learning.get("blacklist", []),
        "patterns": learning.get("patterns", []),
        "dc_stats": learning.get("dc_stats", {}),
        "confidence_calibration": learning.get("confidence_calibration", {}),
        "last_analysis": learning.get("last_analysis")
    }
    return jsonify(dashboard)


def get_smart_params():
    """Return recommended thresholds based on historical learning data.
    The ticket generator uses these instead of hardcoded values."""
    learning = _load_learning()
    
    params = {
        "ultra_safe_max_odds": 1.50,  # default
        "safe_max_odds": 1.75,        # default
        "min_confidence": 55,          # default
        "max_legs_safe": 4,            # default
        "max_legs_risk": 6,            # default
        "over25_min_prob": 50,         # default
        "bad_form_threshold": 3,       # losses in last 5
    }
    
    strategies = learning.get("strategy_stats", {})
    calibration = learning.get("confidence_calibration", {})
    
    # If SEGURO/ultra_safe strategies are losing, tighten the threshold
    for strat_name, strat_data in strategies.items():
        if strat_data.get("total", 0) < 3:
            continue
        name_lower = strat_name.lower()
        
        if "100% seguro" in name_lower or "ultra" in name_lower:
            if strat_data.get("hit_rate", 100) < 50:
                # Tighten ultra safe — lower max odds means stronger favorites only
                params["ultra_safe_max_odds"] = max(1.30, params["ultra_safe_max_odds"] - 0.10)
                
        if "seguro" in name_lower and "100%" not in name_lower:
            if strat_data.get("hit_rate", 100) < 40:
                params["safe_max_odds"] = max(1.40, params["safe_max_odds"] - 0.15)
    
    # Calibration: if high-confidence picks underperform, raise minimum confidence
    for bucket, bdata in calibration.items():
        if bdata.get("total", 0) < 5:
            continue
        predicted_mid = int(bucket.split("-")[0]) + 5
        actual = bdata.get("actual_hit_rate", predicted_mid)
        # If 60-70% picks only hit 47%, we need higher confidence threshold
        if predicted_mid >= 60 and actual < 45:
            params["min_confidence"] = max(params["min_confidence"], predicted_mid + 5)
    
    # If OVER strategies work well, keep/lower the threshold; if not, raise it
    over_stats = strategies.get("OVER SEGURO", {})
    if over_stats.get("total", 0) >= 3:
        if over_stats.get("hit_rate", 0) >= 70:
            params["over25_min_prob"] = 45  # Can be more aggressive
        elif over_stats.get("hit_rate", 0) < 40:
            params["over25_min_prob"] = 65  # Need higher prob
    
    # Sport-specific adjustments
    sports = learning.get("sport_stats", {})
    params["avoid_sports"] = []
    for sport, sdata in sports.items():
        if sdata.get("total", 0) >= 5 and sdata.get("hit_rate", 100) < 30:
            params["avoid_sports"].append(sport)
    
    params["_source"] = "learning"
    params["_tickets_analyzed"] = learning.get("total_tickets_analyzed", 0)
    
    return params


@bp.route("/api/learning/params", methods=["GET"])
def get_params():
    """Get current smart parameters."""
    return jsonify(get_smart_params())

