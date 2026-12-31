"""Bot routes — Telegram bot, brain, parlay generation."""
from flask import Blueprint, jsonify, request as flask_request, current_app
import requests
from datetime import datetime, timezone
from config import TELEGRAM_BOT_TOKEN, CACHE_TTL_ANALYSIS
from services.cache import get_cached
from utils.storage import (load_tickets, save_tickets, load_bot_brain, save_bot_brain,
                            load_telegram_subs, save_telegram_subs)

bp = Blueprint('bot', __name__)


def telegram_send(chat_id, text):
    try:
        requests.post(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"}, timeout=10)
    except:
        pass


def telegram_broadcast(text):
    subs = load_telegram_subs()
    for cid in subs.get("chat_ids", []):
        telegram_send(cid, text)


def format_ticket_telegram(ticket):
    picks = ticket.get("picks", [])
    sport_icons = {"futbol":"\u26BD","nba":"\uD83C\uDFC0","nfl":"\uD83C\uDFC8","nhl":"\uD83C\uDFD2","copadelrey":"\uD83D\uDC51","laliga":"\uD83C\uDDEA\uD83C\uDDF8","premier":"\uD83C\uDFF4","champions":"\u2B50"}
    text = f"\uD83C\uDFAB <b>BetIQ Bot \u2014 {ticket.get('strategy','Parlay')}</b> ({len(picks)} patas)\n\n"
    for p in picks:
        icon = sport_icons.get(p.get("sport",""), "\u26BD")
        text += f"{icon} <b>{p.get('pick','')}</b>\n"
        text += f"    {p.get('match', p.get('home','') + ' vs ' + p.get('away',''))}\n"
        if p.get("start_time"):
            try:
                dt = datetime.fromisoformat(p["start_time"].replace("Z","+00:00"))
                text += f"    \u23F0 {dt.strftime('%d/%m %H:%M')} UTC\n"
            except:
                pass
        text += "\n"
    text += f"\uD83D\uDCCA Momio: <b>@{ticket.get('combined_odds','-')}</b>\n"
    text += f"\uD83D\uDCB0 Apuesta: ${ticket.get('amount',100)} \u2192 Retorno: <b>${round(ticket.get('amount',100) * ticket.get('combined_odds',1))}</b>\n"
    text += f"\n\uD83E\uDD16 <i>BetIQ MX \u2014 apuestas.floresdevlab.com</i>"
    return text


def run_bot_analysis():
    """Analyze ticket history and learn patterns"""
    data = load_tickets()
    tickets = data.get("tickets", [])
    resolved = [t for t in tickets if t.get("status") in ("won", "lost")]
    if len(resolved) < 3:
        return None

    brain = {"learned_at": datetime.now(timezone.utc).isoformat(), "patterns": [], "rules": [], "stats": {}}

    all_picks = []
    for t in resolved:
        for p in t.get("picks", []):
            pick_text = p.get("pick", "").lower()
            is_over = "over" in pick_text
            is_under = "under" in pick_text
            is_btts = "btts" in pick_text
            market = "over" if is_over else "under" if is_under else "btts" if is_btts else "ganador"
            all_picks.append({
                "market": market, "sport": p.get("sport", "futbol"),
                "odds": p.get("odds_decimal", 1.5),
                "confidence": p.get("confidence_score", p.get("probability", 50)),
                "won": p.get("won", t.get("status") == "won"),
                "result": p.get("result", ""),
            })

    markets = {}
    for p in all_picks:
        m = p["market"]
        if m not in markets:
            markets[m] = {"total": 0, "won": 0, "avg_odds": []}
        markets[m]["total"] += 1
        markets[m]["avg_odds"].append(p["odds"])
        if p["won"]:
            markets[m]["won"] += 1

    best_market, best_hr = None, 0
    for m, d in markets.items():
        d["hit_rate"] = round(d["won"] / d["total"] * 100, 1) if d["total"] else 0
        d["avg_odds"] = round(sum(d["avg_odds"]) / len(d["avg_odds"]), 2) if d["avg_odds"] else 0
        d["ev"] = round((d["hit_rate"] / 100) * d["avg_odds"] - 1, 3)
        if d["hit_rate"] > best_hr and d["total"] >= 3:
            best_hr = d["hit_rate"]
            best_market = m
    brain["stats"]["by_market"] = markets

    sports = {}
    for p in all_picks:
        s = p["sport"]
        if s not in sports:
            sports[s] = {"total": 0, "won": 0}
        sports[s]["total"] += 1
        if p["won"]:
            sports[s]["won"] += 1
    for s, d in sports.items():
        d["hit_rate"] = round(d["won"] / d["total"] * 100, 1) if d["total"] else 0
    brain["stats"]["by_sport"] = sports

    odds_ranges = {"1.0-1.3": {"total": 0, "won": 0}, "1.3-1.6": {"total": 0, "won": 0}, "1.6-2.0": {"total": 0, "won": 0}, "2.0+": {"total": 0, "won": 0}}
    for p in all_picks:
        o = p["odds"]
        if o < 1.3: k = "1.0-1.3"
        elif o < 1.6: k = "1.3-1.6"
        elif o < 2.0: k = "1.6-2.0"
        else: k = "2.0+"
        odds_ranges[k]["total"] += 1
        if p["won"]:
            odds_ranges[k]["won"] += 1
    for k, d in odds_ranges.items():
        d["hit_rate"] = round(d["won"] / d["total"] * 100, 1) if d["total"] else 0
    brain["stats"]["by_odds_range"] = odds_ranges

    by_legs = {}
    for t in resolved:
        legs = len(t.get("picks", []))
        if legs not in by_legs:
            by_legs[legs] = {"total": 0, "won": 0}
        by_legs[legs]["total"] += 1
        if t.get("status") == "won":
            by_legs[legs]["won"] += 1
    for k, d in by_legs.items():
        d["hit_rate"] = round(d["won"] / d["total"] * 100, 1) if d["total"] else 0
    brain["stats"]["by_legs"] = {str(k): v for k, v in sorted(by_legs.items())}

    conf_buckets = {"50-60": {"total": 0, "won": 0}, "60-70": {"total": 0, "won": 0}, "70-80": {"total": 0, "won": 0}, "80-90": {"total": 0, "won": 0}, "90+": {"total": 0, "won": 0}}
    for p in all_picks:
        c = p["confidence"]
        if c < 60: k = "50-60"
        elif c < 70: k = "60-70"
        elif c < 80: k = "70-80"
        elif c < 90: k = "80-90"
        else: k = "90+"
        conf_buckets[k]["total"] += 1
        if p["won"]:
            conf_buckets[k]["won"] += 1
    for k, d in conf_buckets.items():
        d["hit_rate"] = round(d["won"] / d["total"] * 100, 1) if d["total"] else 0
    brain["stats"]["confidence_calibration"] = conf_buckets

    rules = []
    if best_market:
        rules.append({"rule": f"PRIORIZAR {best_market.upper()}", "reason": f"{best_hr}% hit rate — mejor mercado", "impact": "alto"})
    if markets.get("btts", {}).get("hit_rate", 0) == 0 and markets.get("btts", {}).get("total", 0) >= 3:
        rules.append({"rule": "EVITAR BTTS", "reason": f"0% hit rate en {markets['btts']['total']} picks", "impact": "alto"})
    if markets.get("ganador", {}).get("hit_rate", 0) < 20 and markets.get("ganador", {}).get("total", 0) >= 5:
        rules.append({"rule": "LIMITAR GANADOR a singles o 2 patas", "reason": f"Solo {markets['ganador']['hit_rate']}% en parlays", "impact": "alto"})
    for legs, d in by_legs.items():
        if d["total"] >= 3 and d["hit_rate"] > 50:
            rules.append({"rule": f"PREFERIR {legs} patas", "reason": f"{d['hit_rate']}% hit rate con {legs} patas", "impact": "medio"})
        if d["total"] >= 3 and d["hit_rate"] == 0:
            rules.append({"rule": f"EVITAR {legs}+ patas", "reason": f"0% hit rate con {legs} patas ({d['total']} tickets)", "impact": "alto"})
    best_odds_range = max(odds_ranges.items(), key=lambda x: x[1]["hit_rate"] if x[1]["total"] >= 2 else 0)
    if best_odds_range[1]["total"] >= 2 and best_odds_range[1]["hit_rate"] > 0:
        rules.append({"rule": f"ODDS SWEET SPOT: {best_odds_range[0]}", "reason": f"{best_odds_range[1]['hit_rate']}% hit rate en ese rango", "impact": "medio"})

    brain["rules"] = rules
    brain["total_analyzed"] = len(resolved)
    brain["total_picks_analyzed"] = len(all_picks)
    brain["adjustments"] = {
        "over_boost": 1.3 if markets.get("over", {}).get("hit_rate", 0) >= 60 else 1.0,
        "ganador_penalty": 0.7 if markets.get("ganador", {}).get("hit_rate", 0) < 25 else 1.0,
        "btts_penalty": 0.3 if markets.get("btts", {}).get("hit_rate", 0) < 10 else 1.0,
        "max_legs": 2 if by_legs.get(3, {}).get("hit_rate", 0) < 20 else 3,
    }
    save_bot_brain(brain)
    return brain


@bp.route("/api/telegram/webhook", methods=["POST"])
def telegram_webhook():
    data = flask_request.json or {}
    message = data.get("message", {})
    chat_id = message.get("chat", {}).get("id")
    text = message.get("text", "").strip()
    first_name = message.get("from", {}).get("first_name", "")
    if not chat_id:
        return jsonify({"ok": True})

    if text == "/start":
        subs = load_telegram_subs()
        if chat_id not in subs["chat_ids"]:
            subs["chat_ids"].append(chat_id)
            save_telegram_subs(subs)
        telegram_send(chat_id, f"\uD83E\uDD16 \u00A1Hola {first_name}! Bienvenido a <b>BetIQ MX Bot</b>\n\n\u26BD Te enviar\u00E9 picks y resultados autom\u00E1ticamente.\n\n<b>Comandos:</b>\n/picks \u2014 Ver picks del d\u00EDa\n/bot \u2014 Generar parlays con IA\n/stats \u2014 Tu rendimiento\n/historial \u2014 \u00DAltimos 5 tickets")
        return jsonify({"ok": True})

    if text == "/picks":
        try:
            from routes.analysis import get_analysis
            with current_app.test_request_context():
                resp = get_analysis("all")
                picks_data = resp.get_json() if hasattr(resp, 'get_json') else {}
            picks = picks_data.get("picks", [])[:8]
            if picks:
                msg = "\uD83C\uDFAF <b>Picks del d\u00EDa</b>\n\n"
                for p in picks:
                    conf_emoji = "\uD83D\uDFE2" if p.get("confidence") == "alta" else "\uD83D\uDFE1" if p.get("confidence") == "media" else "\uD83D\uDD34"
                    msg += f"{conf_emoji} <b>{p['pick']}</b> @ {p['odds_decimal']}\n    {p['match']} \u00B7 {p.get('sport','').upper()}\n    Prob: {p.get('probability',0)}%\n\n"
                telegram_send(chat_id, msg)
            else:
                telegram_send(chat_id, "\u274C No hay picks disponibles ahora. Intenta m\u00E1s tarde.")
        except Exception as e:
            telegram_send(chat_id, f"\u274C Error: {str(e)[:100]}")
        return jsonify({"ok": True})

    if text == "/bot":
        try:
            with current_app.test_request_context():
                resp = bot_generate_parlays()
                result = resp.get_json() if hasattr(resp, 'get_json') else {}
            generated = result.get("generated", 0)
            tickets = result.get("tickets", [])
            if generated > 0:
                telegram_send(chat_id, f"\uD83E\uDD16 <b>Bot gener\u00F3 {generated} parlays</b>\n")
                for t in tickets[:5]:
                    telegram_send(chat_id, format_ticket_telegram(t))
            else:
                telegram_send(chat_id, "\u274C No hay suficientes picks para generar parlays ahora.")
        except Exception as e:
            telegram_send(chat_id, f"\u274C Error: {str(e)[:100]}")
        return jsonify({"ok": True})

    if text == "/stats":
        try:
            data_t = load_tickets()
            tickets = data_t.get("tickets", [])
            won = len([t for t in tickets if t.get("status") == "won"])
            lost = len([t for t in tickets if t.get("status") == "lost"])
            pending = len([t for t in tickets if t.get("status") == "pending"])
            total_bet = sum(t.get("amount", 100) for t in tickets if t.get("status") in ("won","lost"))
            total_payout = sum(t.get("payout", 0) for t in tickets if t.get("status") == "won")
            roi = round((total_payout - total_bet) / total_bet * 100, 1) if total_bet else 0
            wr = round(won / (won + lost) * 100, 1) if (won + lost) else 0
            msg = f"\uD83D\uDCCA <b>Mi Rendimiento</b>\n\n\u2705 Ganados: <b>{won}</b>\n\u274C Perdidos: <b>{lost}</b>\n\u23F3 Pendientes: <b>{pending}</b>\n\uD83C\uDFAF Win Rate: <b>{wr}%</b>\n\uD83D\uDCB0 ROI: <b>{'+' if roi >= 0 else ''}{roi}%</b>\n\uD83D\uDCB5 Profit: <b>${round(total_payout - total_bet, 2)}</b>"
            telegram_send(chat_id, msg)
        except Exception as e:
            telegram_send(chat_id, f"\u274C Error: {str(e)[:100]}")
        return jsonify({"ok": True})

    if text == "/historial":
        try:
            data_t = load_tickets()
            tickets = sorted(data_t.get("tickets", []), key=lambda x: x.get("id", 0), reverse=True)[:5]
            if tickets:
                for t in tickets:
                    status_icon = "\u2705" if t.get("status") == "won" else "\u274C" if t.get("status") == "lost" else "\u23F3"
                    msg = f"{status_icon} <b>Ticket #{t['id']}</b> {t.get('strategy','')}\n"
                    for p in t.get("picks", []):
                        result_txt = f" \u2192 {p['result']}" if p.get("result") else ""
                        msg += f"  \u2022 {p.get('pick','')}{result_txt}\n"
                    msg += f"Momio: @{t.get('combined_odds','-')} \u00B7 ${t.get('amount',100)} \u2192 ${t.get('payout',0)}"
                    telegram_send(chat_id, msg)
            else:
                telegram_send(chat_id, "No hay tickets en el historial.")
        except Exception as e:
            telegram_send(chat_id, f"\u274C Error: {str(e)[:100]}")
        return jsonify({"ok": True})

    telegram_send(chat_id, "\uD83E\uDD16 Comandos disponibles:\n/picks \u2014 Picks del d\u00EDa\n/bot \u2014 Generar parlays\n/stats \u2014 Tu rendimiento\n/historial \u2014 \u00DAltimos tickets")
    return jsonify({"ok": True})


@bp.route("/api/telegram/setup", methods=["POST"])
def telegram_setup():
    webhook_url = flask_request.json.get("url", f"https://apuestas.floresdevlab.com/api/telegram/webhook")
    resp = requests.post(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/setWebhook",
        json={"url": webhook_url}, timeout=10)
    return jsonify(resp.json())


@bp.route("/api/bot/brain")
def get_bot_brain():
    brain = load_bot_brain()
    if not brain.get("learned_at"):
        brain = run_bot_analysis()
        if not brain:
            return jsonify({"error": "No hay suficientes tickets resueltos para analizar"})
    # Merge learning module data into brain stats
    try:
        from routes.learning import _load_learning
        learning = _load_learning()
        if learning.get("last_analysis"):
            if not brain.get("stats"):
                brain["stats"] = {}
            brain["stats"]["confidence_calibration"] = learning.get("confidence_calibration", {})
            brain["stats"]["sport_stats"] = learning.get("sport_stats", {})
            brain["stats"]["strategy_stats"] = learning.get("strategy_stats", {})
            # Add blacklist as rules
            for bl in learning.get("blacklist", []):
                brain.setdefault("rules", []).append({
                    "rule": f"EVITAR {bl['team']}",
                    "reason": f"Hit rate {bl['hit_rate']}% con prediccion {bl['predicted']}% en {bl['sample']} picks",
                    "impact": "alto"
                })
            # Add warning teams
            for w in learning.get("warnings", []):
                if w.get("team") not in [bl.get("team") for bl in learning.get("blacklist", [])]:
                    brain.setdefault("rules", []).append({
                        "rule": f"LIMITAR {w['team']}",
                        "reason": f"Prediccion {w['predicted']}% pero real {w['actual']}% (gap {w['gap']}%)",
                        "impact": "medio"
                    })
            # Add patterns
            for pat in learning.get("patterns", []):
                brain.setdefault("patterns", []).append(pat)
            # Add team scores for display
            brain["stats"]["team_scores"] = learning.get("team_scores", {})
    except Exception as le:
        print(f"[Bot brain learning merge error] {le}")
    return jsonify(brain)


@bp.route("/api/bot/learn", methods=["POST"])
def bot_learn():
    brain = run_bot_analysis()
    if not brain:
        return jsonify({"error": "No hay suficientes tickets resueltos"})
    return jsonify({"status": "ok", "rules": len(brain["rules"]), "picks_analyzed": brain["total_picks_analyzed"]})


@bp.route("/api/bot/generate", methods=["POST"])
def bot_generate_parlays():
    brain = load_bot_brain()
    if not brain.get("rules"):
        brain = run_bot_analysis()
    if not brain:
        return jsonify({"error": "Bot no ha aprendido aun — necesita tickets resueltos"})

    adj = brain.get("adjustments", {})
    over_boost = adj.get("over_boost", 1.0)

    smart_cache = get_cached("smart_picks", CACHE_TTL_ANALYSIS)
    if not smart_cache:
        try:
            from routes.analysis import get_analysis
            with current_app.test_request_context():
                from routes.analysis import get_analysis
        except:
            pass
        smart_cache = get_cached("smart_picks", CACHE_TTL_ANALYSIS)

    data = load_tickets()
    now = datetime.now(timezone.utc)
    generated = []
    next_id = len(data["tickets"]) + 1

    over_picks = []
    if smart_cache and smart_cache.get("picks"):
        goles = smart_cache["picks"].get("goles", [])
        for p in goles:
            if "Over" in p.get("pick", "") and p.get("model_pct", 0) >= 65:
                over_picks.append({
                    "pick": "Over 2.5",
                    "match": p["match"],
                    "home": p.get("home", p["match"].split(" vs ")[0] if " vs " in p["match"] else ""),
                    "away": p.get("away", p["match"].split(" vs ")[1] if " vs " in p["match"] else ""),
                    "sport": "futbol",
                    "odds_decimal": round(1 + (100 - p["model_pct"]) / 100 * 2, 2),
                    "confidence_score": round(p["model_pct"] * over_boost, 1),
                    "confidence": p.get("confidence", "alta"),
                    "start_time": p.get("time", ""),
                    "league": p.get("league", ""),
                    "expected_goals": p.get("expected", 0),
                    "analysis": f"Promedio goles esperados: {p.get('expected',0)} — modelo {p.get('model_pct',0)}%"
                })

    if over_picks:
        best = over_picks[0]
        t = {
            "id": next_id, "strategy": "BOT OVER SEGURO",
            "strategy_desc": f"Bot: Over 2.5 single — {best.get('league','')} — {best['analysis']}",
            "picks": [best], "combined_odds": round(best["odds_decimal"], 2),
            "legs": 1, "amount": 75,
            "created_at": now.isoformat(), "status": "pending", "payout": 0,
            "auto_generated": True, "bot_generated": True,
        }
        data["tickets"].append(t)
        generated.append(t)
        next_id += 1

    for i in range(0, len(over_picks) - 1, 2):
        pair = over_picks[i:i+2]
        if len(pair) < 2:
            break
        combined = pair[0]["odds_decimal"] * pair[1]["odds_decimal"]
        t = {
            "id": next_id, "strategy": "BOT OVER x2",
            "strategy_desc": "Bot: Over 2.5 x2 — 85% hit rate historico",
            "picks": pair, "combined_odds": round(combined, 2),
            "legs": 2, "amount": 100,
            "created_at": now.isoformat(), "status": "pending", "payout": 0,
            "auto_generated": True, "bot_generated": True,
        }
        data["tickets"].append(t)
        generated.append(t)
        next_id += 1

    if generated:
        save_tickets(data)

    return jsonify({
        "generated": len(generated), "tickets": generated,
        "brain_rules": len(brain.get("rules", [])),
        "adjustments": adj,
        "validated_favorites": len([t for t in generated if "SINGLE" in t.get("strategy","")]),
        "over_parlays": len([t for t in generated if "OVER" in t.get("strategy","")]),
    })
