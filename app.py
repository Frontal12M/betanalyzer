"""BetIQ MX — API de analisis de apuestas deportivas.

Modular architecture:
  routes/     — Flask blueprints (endpoints)
  services/   — Business logic (cache, football API)
  utils/      — Helpers (odds conversion, storage, name matching)
"""
from flask import Flask
from flask_cors import CORS
import threading
import time
from datetime import datetime, timezone, timedelta
from config import PORT, AUTO_RESOLVE_INTERVAL

app = Flask(__name__)
CORS(app)

# Register all route blueprints
from routes import register_blueprints
register_blueprints(app)


# =============================================================
# BACKGROUND AUTO-RESOLVER (runs every 2 min)
# =============================================================
def auto_resolve_loop():
    """Background thread that auto-resolves tickets every 2 minutes"""
    from utils.storage import load_tickets, save_tickets
    from utils.helpers import check_pick_result
    from routes.tickets import _resolve_pick_score
    from routes.bot import telegram_broadcast, run_bot_analysis

    while True:
        time.sleep(AUTO_RESOLVE_INTERVAL)
        try:
            with app.app_context():
                data = load_tickets()
                pending = [t for t in data["tickets"] if t["status"] == "pending"]
                if not pending:
                    continue

                scores_cache = {}
                any_changed = False

                for ticket in pending:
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

                    # Try stat-based picks (corners, shots, cards) if normal resolution didn't work
                    if not pick.get("result") and pick.get("pick"):
                        pick_lower = pick.get("pick", "").lower()
                        is_stat_pick = any(kw in pick_lower for kw in ["corner", "tiro", "shot", "tarjeta", "card"])
                        if is_stat_pick:
                            try:
                                from utils.helpers import check_stat_pick, get_match_stats_from_api
                                from config import FOOTBALL_API_KEY
                                stats_cache_key = f"stats_{pick.get('home','')}_{pick.get('away','')}"
                                match_stats = scores_cache.get(stats_cache_key)
                                if match_stats is None:
                                    match_stats = get_match_stats_from_api(pick.get("home",""), pick.get("away",""), FOOTBALL_API_KEY)
                                    scores_cache[stats_cache_key] = match_stats or {}
                                if match_stats:
                                    stat_won = check_stat_pick(pick.get("pick",""), match_stats)
                                    if stat_won is not None:
                                        pick["won"] = stat_won
                                        pick["result"] = f"stats: {match_stats}"
                                        if not stat_won:
                                            all_won = False
                                    else:
                                        all_resolved = False
                                else:
                                    all_resolved = False
                            except Exception as se:
                                print(f"[Stat resolve error] {se}")
                                all_resolved = False

                    if all_resolved and picks:
                        ticket["status"] = "won" if all_won else "lost"
                        if ticket["status"] == "won":
                            ticket["payout"] = round(ticket.get("amount", 100) * ticket.get("combined_odds", 1), 2)
                        else:
                            ticket["payout"] = 0
                        ticket["resolved_at"] = datetime.now(timezone.utc).isoformat()
                        any_changed = True
                        print(f"[Auto-resolve] Ticket #{ticket['id']} -> {ticket['status']}")
                        try:
                            icon = "\u2705" if ticket["status"] == "won" else "\u274C"
                            payout_txt = f" -> <b>${ticket.get('payout',0)}</b>" if ticket["status"] == "won" else ""
                            telegram_broadcast(f"{icon} <b>Ticket #{ticket['id']} {ticket['status'].upper()}</b>{payout_txt}\n{' . '.join(p.get('pick','') for p in ticket.get('picks',[]))}")
                        except:
                            pass

                if any_changed:
                    save_tickets(data)
                    try:
                        run_bot_analysis()
                        print("[BetIQ Bot] Patterns updated")
                    except:
                        pass
                    # === LEARNING: re-analyze after resolving tickets ===
                    try:
                        from routes.learning import analyze_all_tickets
                        analyze_all_tickets()
                        print("[BetIQ Learning] Analysis updated after resolve")
                    except:
                        pass
        except Exception as e:
            print(f"[Auto-resolve error] {e}")


def odds_snapshot_loop():
    """Background thread that takes odds snapshots every 30 minutes for line movement tracking"""
    import time as _time
    while True:
        _time.sleep(1800)  # 30 minutes
        try:
            with app.app_context():
                from routes.line_movement import take_snapshot
                with app.test_request_context():
                    result = take_snapshot()
                    print(f"[Line Movement] Snapshot taken")
        except Exception as e:
            print(f"[Line Movement error] {e}")


def auto_generate_loop():
    """Background thread that auto-generates tickets once a day at 10am UTC"""
    import time as _time
    while True:
        _time.sleep(3600)  # check every hour
        try:
            now = datetime.now(timezone.utc)
            # Run at 10am UTC (4am Mexico) — before the day's games
            if now.hour == 10:
                with app.app_context():
                    with app.test_request_context():
                        # Take fresh snapshot first
                        try:
                            from routes.line_movement import take_snapshot
                            take_snapshot()
                            print("[Auto-gen] Fresh snapshot taken")
                        except:
                            pass
                        # Run learning analysis to update params
                        try:
                            from routes.learning import analyze_all_tickets
                            analyze_all_tickets()
                            print("[Auto-gen] Learning updated")
                        except:
                            pass
                        # Generate auto tickets and send 100% Seguro via Telegram
                        try:
                            from routes.line_movement import take_snapshot
                            # Take snapshot for all sports to get fresh data
                            with app.test_request_context():
                                take_snapshot()
                            
                            # Get auto tickets
                            from routes.line_movement import load_odds_history
                            import requests as req
                            with app.test_client() as client:
                                resp = client.get("/api/line-movement/auto-tickets")
                                if resp.status_code == 200:
                                    tickets_data = resp.get_json()
                                    safe_tickets = [t for t in tickets_data.get("tickets", []) 
                                                   if t.get("type") in ("ultra_safe", "safe")]
                                    if safe_tickets:
                                        from routes.bot import telegram_broadcast
                                        for tk in safe_tickets[:3]:  # max 3 tickets
                                            picks_text = ""
                                            for p in tk.get("picks", []):
                                                picks_text += f"  {p.get('pick','')} @ {p.get('odds','')}\n  {p.get('game','')}\n\n"
                                            msg = (
                                                f"🎯 <b>{tk.get('name','Ticket')} [{tk.get('type','').upper()}]</b>\n\n"
                                                f"{picks_text}"
                                                f"💰 Momio combinado: <b>@ {tk.get('combined_odds','')}</b>\n"
                                                f"📊 $100 → <b>${round(100 * tk.get('combined_odds', 1))}</b>"
                                            )
                                            telegram_broadcast(msg)
                                        print(f"[Auto-gen] Sent {len(safe_tickets[:3])} safe tickets via Telegram")
                        except Exception as tge:
                            print(f"[Auto-gen Telegram error] {tge}")
                        print("[Auto-gen] Daily auto-generate complete")
        except Exception as e:
            print(f"[Auto-gen error] {e}")


if __name__ == "__main__":
    resolver = threading.Thread(target=auto_resolve_loop, daemon=True)
    resolver.start()
    print("[BetIQ MX v7.0] Auto-resolver iniciado (cada 2 min)")

    odds_tracker = threading.Thread(target=odds_snapshot_loop, daemon=True)
    odds_tracker.start()
    print("[BetIQ MX v7.0] Line Movement tracker iniciado (cada 30 min)")

    auto_gen = threading.Thread(target=auto_generate_loop, daemon=True)
    auto_gen.start()
    print("[BetIQ MX v7.0] Auto-generate iniciado (diario 10am UTC)")
    print("[BetIQ MX v7.0] Learning module loaded")
    print("[BetIQ MX v7.0] Modular architecture loaded")
    app.run(host="0.0.0.0", port=PORT, debug=True)
