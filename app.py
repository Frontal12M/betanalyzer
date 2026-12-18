from flask import Flask, jsonify, request, render_template
from flask_cors import CORS
import requests
import time
import json
import os
import threading
from datetime import datetime, timezone, timedelta
from config import *

app = Flask(__name__)
CORS(app)

# =============================================================
# TELEGRAM BOT
# =============================================================
def load_telegram_subs():
    try:
        with open(TELEGRAM_SUBS_FILE, "r") as f:
            return json.load(f)
    except:
        return {"chat_ids": []}

def save_telegram_subs(data):
    with open(TELEGRAM_SUBS_FILE, "w") as f:
        json.dump(data, f)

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

@app.route("/api/telegram/webhook", methods=["POST"])
def telegram_webhook():
    """Receive messages from Telegram"""
    data = request.json or {}
    message = data.get("message", {})
    chat_id = message.get("chat", {}).get("id")
    text = message.get("text", "").strip()
    first_name = message.get("from", {}).get("first_name", "")

    if not chat_id:
        return jsonify({"ok": True})

    # /start — subscribe to picks
    if text == "/start":
        subs = load_telegram_subs()
        if chat_id not in subs["chat_ids"]:
            subs["chat_ids"].append(chat_id)
            save_telegram_subs(subs)
        telegram_send(chat_id, f"\uD83E\uDD16 \u00A1Hola {first_name}! Bienvenido a <b>BetIQ MX Bot</b>\n\n"
            "\u26BD Te enviar\u00E9 picks y resultados autom\u00E1ticamente.\n\n"
            "<b>Comandos:</b>\n"
            "/picks \u2014 Ver picks del d\u00EDa\n"
            "/bot \u2014 Generar parlays con IA\n"
            "/stats \u2014 Tu rendimiento\n"
            "/historial \u2014 \u00DAltimos 5 tickets")
        return jsonify({"ok": True})

    # /picks — today's analysis picks
    if text == "/picks":
        try:
            with app.test_request_context():
                resp = get_analysis("all")
                picks_data = resp.get_json() if hasattr(resp, 'get_json') else {}
            picks = picks_data.get("picks", [])[:8]
            if picks:
                msg = "\uD83C\uDFAF <b>Picks del d\u00EDa</b>\n\n"
                for p in picks:
                    conf_emoji = "\uD83D\uDFE2" if p.get("confidence") == "alta" else "\uD83D\uDFE1" if p.get("confidence") == "media" else "\uD83D\uDD34"
                    msg += f"{conf_emoji} <b>{p['pick']}</b> @ {p['odds_decimal']}\n"
                    msg += f"    {p['match']} \u00B7 {p.get('sport','').upper()}\n"
                    msg += f"    Prob: {p.get('probability',0)}%\n\n"
                telegram_send(chat_id, msg)
            else:
                telegram_send(chat_id, "\u274C No hay picks disponibles ahora. Intenta m\u00E1s tarde.")
        except Exception as e:
            telegram_send(chat_id, f"\u274C Error: {str(e)[:100]}")
        return jsonify({"ok": True})

    # /bot — generate parlays
    if text == "/bot":
        try:
            with app.test_request_context():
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

    # /stats — performance stats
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
            msg = "\uD83D\uDCCA <b>Mi Rendimiento</b>\n\n"
            msg += f"\u2705 Ganados: <b>{won}</b>\n"
            msg += f"\u274C Perdidos: <b>{lost}</b>\n"
            msg += f"\u23F3 Pendientes: <b>{pending}</b>\n"
            msg += f"\uD83C\uDFAF Win Rate: <b>{wr}%</b>\n"
            msg += f"\uD83D\uDCB0 ROI: <b>{'+' if roi >= 0 else ''}{roi}%</b>\n"
            msg += f"\uD83D\uDCB5 Profit: <b>${round(total_payout - total_bet, 2)}</b>"
            telegram_send(chat_id, msg)
        except Exception as e:
            telegram_send(chat_id, f"\u274C Error: {str(e)[:100]}")
        return jsonify({"ok": True})

    # /historial — last 5 tickets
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

    # Unknown command
    telegram_send(chat_id, "\uD83E\uDD16 Comandos disponibles:\n/picks \u2014 Picks del d\u00EDa\n/bot \u2014 Generar parlays\n/stats \u2014 Tu rendimiento\n/historial \u2014 \u00DAltimos tickets")
    return jsonify({"ok": True})


@app.route("/api/telegram/setup", methods=["POST"])
def telegram_setup():
    """Set up Telegram webhook"""
    webhook_url = request.json.get("url", f"https://apuestas.floresdevlab.com/api/telegram/webhook")
    resp = requests.post(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/setWebhook",
        json={"url": webhook_url}, timeout=10)
    return jsonify(resp.json())


# =============================================================
# TICKET TRACKING DATABASE (JSON file)
# =============================================================
TICKETS_FILE = os.path.join(os.path.dirname(__file__), "tickets.json")

def load_tickets():
    if os.path.exists(TICKETS_FILE):
        try:
            with open(TICKETS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, UnicodeDecodeError):
            pass
    return {"budget": 100, "tickets": [], "stats": {"total_bet": 0, "total_won": 0, "wins": 0, "losses": 0, "pending": 0}}

def save_tickets(data):
    with open(TICKETS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=True)

# =============================================================
# SMART CACHE — saves API credits
# =============================================================
cache = {}

def get_cached(key, ttl):
    if key in cache:
        data, ts = cache[key]
        if time.time() - ts < ttl:
            return data
    return None

def set_cache(key, data):
    cache[key] = (data, time.time())

# Track API usage
api_usage = {"odds_api": 0, "sports_api": 0, "last_reset": datetime.now(timezone.utc).isoformat()}

def track_api(api_name):
    api_usage[api_name] = api_usage.get(api_name, 0) + 1

# =============================================================
# FRONTEND
# =============================================================
@app.route("/")
def index():
    return render_template("index.html")

# =============================================================
# LIVE GAMES - ALL SPORTS
# =============================================================
@app.route("/api/live/all")
def get_all_live():
    cache_key = "live_all"
    cached = get_cached(cache_key, CACHE_TTL_LIVE)
    if cached:
        return jsonify(cached)

    headers = {"x-apisports-key": FOOTBALL_API_KEY}
    all_games = []

    # NBA
    try:
        resp = requests.get(LIVE_APIS["nba"], headers=headers, params={"live": "all"}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            for g in resp.json().get("response", []):
                scores = g.get("scores", {})
                teams = g.get("teams", {})
                status = g.get("status", {})
                hs = scores.get("home", {}).get("total") if scores.get("home") else 0
                aws = scores.get("away", {}).get("total") if scores.get("away") else 0
                q = status.get("short", "")
                c = status.get("timer") or ""
                if status.get("long") == "Halftime": q, c = "HT", ""
                all_games.append({"sport":"nba","home":teams.get("home",{}).get("code",""),"away":teams.get("away",{}).get("code",""),"homeFull":teams.get("home",{}).get("name",""),"awayFull":teams.get("away",{}).get("name",""),"homeScore":hs or 0,"awayScore":aws or 0,"period":q,"clock":str(c),"homeLogo":teams.get("home",{}).get("logo",""),"awayLogo":teams.get("away",{}).get("logo","")})
    except: pass

    # NHL
    try:
        resp = requests.get(LIVE_APIS["nhl"], headers=headers, params={"live": "all"}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            for g in resp.json().get("response", []):
                teams = g.get("teams", {})
                scores = g.get("scores", {})
                st = g.get("status", {}).get("short", "")
                all_games.append({"sport":"nhl","home":teams.get("home",{}).get("name","")[:3].upper(),"away":teams.get("away",{}).get("name","")[:3].upper(),"homeFull":teams.get("home",{}).get("name",""),"awayFull":teams.get("away",{}).get("name",""),"homeScore":scores.get("home") or 0,"awayScore":scores.get("away") or 0,"period":st,"clock":"","homeLogo":teams.get("home",{}).get("logo",""),"awayLogo":teams.get("away",{}).get("logo","")})
    except: pass

    # NFL
    try:
        resp = requests.get(LIVE_APIS["nfl"], headers=headers, params={"live": "all"}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            for g in resp.json().get("response", []):
                teams = g.get("teams", {})
                scores = g.get("scores", {})
                game = g.get("game", {})
                st = game.get("status", {})
                all_games.append({"sport":"nfl","home":teams.get("home",{}).get("code",""),"away":teams.get("away",{}).get("code",""),"homeFull":teams.get("home",{}).get("name",""),"awayFull":teams.get("away",{}).get("name",""),"homeScore":scores.get("home",{}).get("total") or 0,"awayScore":scores.get("away",{}).get("total") or 0,"period":st.get("short",""),"clock":str(st.get("timer","")),"homeLogo":teams.get("home",{}).get("logo",""),"awayLogo":teams.get("away",{}).get("logo","")})
    except: pass

    # Football
    try:
        resp = requests.get(LIVE_APIS["football"], headers=headers, params={"live": "all"}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            for fix in resp.json().get("response", []):
                league = fix.get("league", {})
                teams = fix.get("teams", {})
                goals = fix.get("goals", {})
                status = fix.get("fixture", {}).get("status", {})
                elapsed = status.get("elapsed") or ""
                short = status.get("short", "")
                period = "HT" if short == "HT" else f"{elapsed}'"
                all_games.append({"sport":"football","home":teams.get("home",{}).get("name","")[:3].upper(),"away":teams.get("away",{}).get("name","")[:3].upper(),"homeFull":teams.get("home",{}).get("name",""),"awayFull":teams.get("away",{}).get("name",""),"homeScore":goals.get("home") or 0,"awayScore":goals.get("away") or 0,"period":period,"clock":"","league":league.get("name",""),"homeLogo":teams.get("home",{}).get("logo",""),"awayLogo":teams.get("away",{}).get("logo","")})
    except: pass

    result = {"games": all_games, "count": len(all_games)}
    set_cache(cache_key, result)
    return jsonify(result)

# =============================================================
# ODDS — with smart caching
# =============================================================
@app.route("/api/odds/<sport>")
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

@app.route("/api/odds/all")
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

def _best_odds(game):
    best = {"home":None,"away":None,"draw":None}
    for bk in game.get("bookmakers",[]):
        for m in bk.get("markets",[]):
            if m.get("key") == "h2h":
                for o in m.get("outcomes",[]):
                    n, p = o.get("name"), o.get("price")
                    if n == game.get("home_team") and (best["home"] is None or p > best["home"]): best["home"] = p
                    elif n == game.get("away_team") and (best["away"] is None or p > best["away"]): best["away"] = p
                    elif n == "Draw" and (best["draw"] is None or p > best["draw"]): best["draw"] = p
    return best

# =============================================================
# FOOTBALL SPECIFIC
# =============================================================
@app.route("/api/football/live")
def get_football_live():
    cache_key = "football_live"
    cached = get_cached(cache_key, CACHE_TTL_LIVE)
    if cached: return jsonify(cached)
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
            headers={"x-apisports-key": FOOTBALL_API_KEY}, params={"live": "all"}, timeout=10)
        track_api("sports_api")
        resp.raise_for_status()
        games = []
        for fix in resp.json().get("response", []):
            l = fix.get("league",{}); t = fix.get("teams",{}); g = fix.get("goals",{}); s = fix.get("fixture",{}).get("status",{})
            games.append({"id":fix.get("fixture",{}).get("id"),"league":l.get("name"),"home":t.get("home",{}).get("name"),"away":t.get("away",{}).get("name"),"home_goals":g.get("home"),"away_goals":g.get("away"),"status":s.get("short"),"elapsed":s.get("elapsed")})
        result = {"games": games, "count": len(games)}
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/football/upcoming/<league>")
def get_football_upcoming(league):
    if league not in FOOTBALL_LEAGUES:
        return jsonify({"error": f"Liga '{league}' no soportada"}), 400
    cache_key = f"football_upcoming_{league}"
    cached = get_cached(cache_key, CACHE_TTL_UPCOMING)
    if cached: return jsonify(cached)
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"league": FOOTBALL_LEAGUES[league], "season": 2025, "next": 10}, timeout=10)
        track_api("sports_api")
        resp.raise_for_status()
        games = [{"id":f.get("fixture",{}).get("id"),"date":f.get("fixture",{}).get("date"),"home":f.get("teams",{}).get("home",{}).get("name"),"away":f.get("teams",{}).get("away",{}).get("name")} for f in resp.json().get("response",[])]
        result = {"league": league, "games": games, "count": len(games)}
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/football/standings/<league>")
def get_football_standings(league):
    if league not in FOOTBALL_LEAGUES:
        return jsonify({"error": f"Liga '{league}' no soportada"}), 400
    cache_key = f"football_standings_{league}"
    cached = get_cached(cache_key, CACHE_TTL_STANDINGS)
    if cached: return jsonify(cached)
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/standings",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"league": FOOTBALL_LEAGUES[league], "season": 2025}, timeout=10)
        track_api("sports_api")
        resp.raise_for_status()
        standings = []
        for entry in resp.json().get("response",[]):
            for group in entry.get("league",{}).get("standings",[]):
                for team in group:
                    standings.append({"rank":team.get("rank"),"team":team.get("team",{}).get("name"),"points":team.get("points"),"played":team.get("all",{}).get("played"),"won":team.get("all",{}).get("win"),"drawn":team.get("all",{}).get("draw"),"lost":team.get("all",{}).get("lose"),"form":team.get("form")})
        result = {"league": league, "standings": standings}
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# =============================================================
# MATCH DETAIL - All markets for one game
# =============================================================
@app.route("/api/match/<sport>/<match_id>")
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
            if h.get("home"): home_probs.append(_american_to_prob(h["home"]))
            if h.get("away"): away_probs.append(_american_to_prob(h["away"]))
            if h.get("draw"): draw_probs.append(_american_to_prob(h["draw"]))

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
            "id": match_id,
            "sport": sport,
            "home": game["home_team"],
            "away": game["away_team"],
            "start_time": game.get("commence_time"),
            "probabilities": {"home": avg_home, "away": avg_away, "draw": avg_draw},
            "best_odds": {"home": best_home, "away": best_away, "draw": best_draw},
            "h2h": h2h_odds,
            "totals": totals_odds,
            "spreads": spreads_odds,
            "pick": {"team": pick_name, "type": best_pick, "probability": probs[best_pick]},
            "bookmakers_count": len(game.get("bookmakers", [])),
        }
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

def _american_to_prob(odds):
    if odds > 0: return round(100 / (odds + 100) * 100, 1)
    else: return round(abs(odds) / (abs(odds) + 100) * 100, 1)

# =============================================================
# TEAM STATS (API-Football)
# =============================================================
def _normalize_team_name(name):
    """Remove accents and normalize team names for search"""
    import unicodedata
    normalized = unicodedata.normalize('NFD', name)
    ascii_name = ''.join(c for c in normalized if unicodedata.category(c) != 'Mn')
    return ascii_name

def _search_team(name):
    cache_key = f"team_search_{name}"
    cached = get_cached(cache_key, CACHE_TTL_TEAM)
    if cached: return cached
    # Try original name first, then without accents
    search_names = [name]
    normalized = _normalize_team_name(name)
    if normalized != name:
        search_names.append(normalized)
    for search_name in search_names:
        try:
            resp = requests.get(f"{FOOTBALL_API_BASE}/teams", headers={"x-apisports-key": FOOTBALL_API_KEY},
                params={"search": search_name}, timeout=10)
            track_api("sports_api")
            if resp.status_code == 200:
                teams = resp.json().get("response", [])
                if teams:
                    result = {"id": teams[0]["team"]["id"], "name": teams[0]["team"]["name"], "logo": teams[0]["team"]["logo"]}
                    set_cache(cache_key, result)
                    return result
        except: pass
    return None

def _get_team_fixtures(team_id, last=5):
    cache_key = f"team_fixtures_{team_id}_{last}"
    cached = get_cached(cache_key, 3600)
    if cached: return cached
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures", headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"team": team_id, "last": last}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            result = resp.json().get("response", [])
            set_cache(cache_key, result)
            return result
    except: pass
    return []

def _get_fixture_stats(fixture_id):
    cache_key = f"fixture_stats_{fixture_id}"
    cached = get_cached(cache_key, CACHE_TTL_TEAM)
    if cached: return cached
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures/statistics", headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"fixture": fixture_id}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            result = resp.json().get("response", [])
            set_cache(cache_key, result)
            return result
    except: pass
    return []

def _get_h2h(team1_id, team2_id):
    cache_key = f"h2h_{team1_id}_{team2_id}"
    cached = get_cached(cache_key, CACHE_TTL_TEAM)
    if cached: return cached
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures/headtohead", headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"h2h": f"{team1_id}-{team2_id}", "last": 5}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            result = resp.json().get("response", [])
            set_cache(cache_key, result)
            return result
    except: pass
    return []

def _extract_stat(stats, stat_name):
    for s in stats:
        if s.get("type") == stat_name:
            return s.get("value", 0)
    return 0

@app.route("/api/match/stats/<home_name>/<away_name>")
def get_match_stats(home_name, away_name):
    cache_key = f"match_stats_{home_name}_{away_name}"
    cached = get_cached(cache_key, 3600)
    if cached: return jsonify(cached)

    home_team = _search_team(home_name)
    away_team = _search_team(away_name)

    # If one team not found, return partial data for the other
    if not home_team and not away_team:
        return jsonify({"error": "No se encontraron los equipos", "partial": True,
            "home": {"name": home_name, "logo": None, "form": [], "avg": {"goals":0,"shots":0,"shots_on":0,"corners":0,"fouls":0,"yellow":0,"red":0,"possession":0,"offsides":0}},
            "away": {"name": away_name, "logo": None, "form": [], "avg": {"goals":0,"shots":0,"shots_on":0,"corners":0,"fouls":0,"yellow":0,"red":0,"possession":0,"offsides":0}},
            "h2h": {"home_wins":0,"away_wins":0,"draws":0,"matches":[]}, "games_analyzed": 0}), 200

    home_fixtures = _get_team_fixtures(home_team["id"], 5) if home_team else []
    away_fixtures = _get_team_fixtures(away_team["id"], 5) if away_team else []

    home_stats_list, away_stats_list = [], []
    for fix in (home_fixtures or [])[:3]:
        fid = fix.get("fixture", {}).get("id")
        if fid:
            stats = _get_fixture_stats(fid)
            for s in stats:
                if home_team and s.get("team", {}).get("id") == home_team["id"]:
                    home_stats_list.append(s.get("statistics", []))
    for fix in (away_fixtures or [])[:3]:
        fid = fix.get("fixture", {}).get("id")
        if fid:
            stats = _get_fixture_stats(fid)
            for s in stats:
                if away_team and s.get("team", {}).get("id") == away_team["id"]:
                    away_stats_list.append(s.get("statistics", []))

    def avg_stat(stats_list, name):
        vals = [_extract_stat(s, name) for s in stats_list]
        vals = [v for v in vals if v is not None and isinstance(v, (int, float))]
        return round(sum(vals)/len(vals), 1) if vals else 0

    home_avg = {
        "goals": avg_stat(home_stats_list, "Goals") if home_stats_list else 0,
        "shots": avg_stat(home_stats_list, "Total Shots"),
        "shots_on": avg_stat(home_stats_list, "Shots on Goal"),
        "corners": avg_stat(home_stats_list, "Corner Kicks"),
        "fouls": avg_stat(home_stats_list, "Fouls"),
        "yellow": avg_stat(home_stats_list, "Yellow Cards"),
        "red": avg_stat(home_stats_list, "Red Cards"),
        "possession": avg_stat(home_stats_list, "Ball Possession"),
        "offsides": avg_stat(home_stats_list, "Offsides"),
    }
    away_avg = {
        "goals": avg_stat(away_stats_list, "Goals") if away_stats_list else 0,
        "shots": avg_stat(away_stats_list, "Total Shots"),
        "shots_on": avg_stat(away_stats_list, "Shots on Goal"),
        "corners": avg_stat(away_stats_list, "Corner Kicks"),
        "fouls": avg_stat(away_stats_list, "Fouls"),
        "yellow": avg_stat(away_stats_list, "Yellow Cards"),
        "red": avg_stat(away_stats_list, "Red Cards"),
        "possession": avg_stat(away_stats_list, "Ball Possession"),
        "offsides": avg_stat(away_stats_list, "Offsides"),
    }

    home_id = home_team["id"] if home_team else None
    away_id = away_team["id"] if away_team else None

    if not home_avg["goals"] and home_fixtures:
        hg = []
        for f in home_fixtures:
            g = f.get("goals", {})
            ht = f.get("teams", {})
            if home_id and ht.get("home", {}).get("id") == home_id: hg.append(g.get("home", 0) or 0)
            else: hg.append(g.get("away", 0) or 0)
        home_avg["goals"] = round(sum(hg)/len(hg), 1) if hg else 0
    if not away_avg["goals"] and away_fixtures:
        ag = []
        for f in away_fixtures:
            g = f.get("goals", {})
            at = f.get("teams", {})
            if away_id and at.get("home", {}).get("id") == away_id: ag.append(g.get("home", 0) or 0)
            else: ag.append(g.get("away", 0) or 0)
        away_avg["goals"] = round(sum(ag)/len(ag), 1) if ag else 0

    def get_form(fixtures, team_id):
        form = []
        if not fixtures or not team_id: return form
        for f in fixtures[:5]:
            g = f.get("goals", {}); t = f.get("teams", {})
            is_home = t.get("home", {}).get("id") == team_id
            scored = g.get("home", 0) if is_home else g.get("away", 0)
            conceded = g.get("away", 0) if is_home else g.get("home", 0)
            if scored is None: scored = 0
            if conceded is None: conceded = 0
            if scored > conceded: form.append("W")
            elif scored == conceded: form.append("D")
            else: form.append("L")
        return form

    home_form = get_form(home_fixtures, home_id)
    away_form = get_form(away_fixtures, away_id)

    h2h = _get_h2h(home_id, away_id) if home_id and away_id else []
    h2h_summary = {"home_wins": 0, "away_wins": 0, "draws": 0, "matches": []}
    for f in h2h:
        g = f.get("goals", {}); t = f.get("teams", {})
        hg, ag = g.get("home", 0) or 0, g.get("away", 0) or 0
        hn, an = t.get("home", {}).get("name", ""), t.get("away", {}).get("name", "")
        if hg > ag:
            if t.get("home", {}).get("id") == home_id: h2h_summary["home_wins"] += 1
            else: h2h_summary["away_wins"] += 1
        elif ag > hg:
            if t.get("away", {}).get("id") == home_id: h2h_summary["home_wins"] += 1
            else: h2h_summary["away_wins"] += 1
        else: h2h_summary["draws"] += 1
        h2h_summary["matches"].append({"home": hn, "away": an, "score": f"{hg}-{ag}", "date": f.get("fixture", {}).get("date", "")[:10]})

    result = {
        "home": {"name": home_team["name"] if home_team else home_name, "logo": home_team.get("logo") if home_team else None, "form": home_form, "avg": home_avg},
        "away": {"name": away_team["name"] if away_team else away_name, "logo": away_team.get("logo") if away_team else None, "form": away_form, "avg": away_avg},
        "h2h": h2h_summary,
        "games_analyzed": len(home_stats_list) + len(away_stats_list),
    }
    set_cache(cache_key, result)
    return jsonify(result)

# =============================================================
# ANALYSIS & TICKETS
# =============================================================
@app.route("/api/analysis/<sport>")
def get_analysis(sport):
    if sport not in SPORTS and sport != "all":
        return jsonify({"error": f"Deporte '{sport}' no soportado"}), 400
    cache_key = f"analysis_{sport}"
    cached = get_cached(cache_key, CACHE_TTL_ANALYSIS)
    if cached: return jsonify(cached)
    checks = list(SPORTS.keys()) if sport == "all" else [sport]
    picks = []
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    max_future = (now + timedelta(days=2)).isoformat()  # Only next 48 hours
    for s in checks:
        try:
            resp = requests.get(f"{ODDS_API_BASE}/sports/{SPORTS[s]}/odds",
                params={"apiKey": ODDS_API_KEY, "regions": ODDS_REGIONS, "markets": "h2h", "oddsFormat": "decimal"}, timeout=10)
            track_api("odds_api")
            if resp.status_code != 200: continue
            for g in resp.json():
                ct = g.get("commence_time", "")
                if ct <= now_iso or ct > max_future: continue
                a = _analyze(g, s, min_prob=0)
                if a: picks.append(a)
        except: continue
    picks.sort(key=lambda x: x["confidence_score"], reverse=True)
    result = {"picks": picks[:30], "generated_at": datetime.now(timezone.utc).isoformat()}
    set_cache(cache_key, result)

    # Auto-track picks to model history
    try:
        history = load_picks_history()
        existing = set()
        for p in history["picks"]:
            existing.add(f"{p.get('home','')}_{p.get('away','')}_{p.get('start_time','')}")
        added = 0
        for pick in picks[:30]:
            key = f"{pick.get('home','')}_{pick.get('away','')}_{pick.get('start_time','')}"
            if key not in existing:
                pick["tracked_at"] = datetime.now(timezone.utc).isoformat()
                pick["status"] = "pending"
                pick["id"] = len(history["picks"]) + added + 1
                sport = pick.get("sport", "")
                if sport in ["laliga","premier","seriea","ligamx","champions","copadelrey","bundesliga","copaitalia","ligue1","carabao","dfbpokal","mls"]:
                    pick["category"] = "futbol"
                elif sport == "nba": pick["category"] = "nba"
                elif sport == "nfl": pick["category"] = "nfl"
                elif sport == "nhl": pick["category"] = "nhl"
                elif sport == "mlb": pick["category"] = "mlb"
                else: pick["category"] = "otros"
                history["picks"].append(pick)
                existing.add(key)
                added += 1
        if added:
            save_picks_history(history)
    except: pass

    return jsonify(result)

def _get_team_form_quick(team_name):
    """Quick form lookup for model calibration — returns form stats or None"""
    cache_key = f"form_quick_{team_name}"
    cached = get_cached(cache_key, 3600)
    if cached:
        return cached
    team = _search_team(team_name)
    if not team:
        return None
    fixtures = _get_team_fixtures(team["id"], 5)
    if not fixtures:
        return None
    team_id = team["id"]
    wins, draws, losses = 0, 0, 0
    goals_scored, goals_conceded = [], []
    home_wins, home_games, away_wins, away_games = 0, 0, 0, 0
    for f in fixtures:
        g = f.get("goals", {})
        t = f.get("teams", {})
        is_home = t.get("home", {}).get("id") == team_id
        scored = (g.get("home", 0) or 0) if is_home else (g.get("away", 0) or 0)
        conceded = (g.get("away", 0) or 0) if is_home else (g.get("home", 0) or 0)
        goals_scored.append(scored)
        goals_conceded.append(conceded)
        if scored > conceded:
            wins += 1
            if is_home: home_wins += 1
        elif scored == conceded:
            draws += 1
        else:
            losses += 1
        if is_home:
            home_games += 1
        else:
            away_games += 1
            if scored > conceded:
                away_wins += 1
    n = len(fixtures)
    result = {
        "team_id": team_id,
        "games": n,
        "wins": wins, "draws": draws, "losses": losses,
        "ppg": round((wins * 3 + draws) / n, 2) if n > 0 else 0,
        "win_rate": round(wins / n * 100) if n > 0 else 0,
        "avg_scored": round(sum(goals_scored) / n, 2) if n > 0 else 0,
        "avg_conceded": round(sum(goals_conceded) / n, 2) if n > 0 else 0,
        "home_win_rate": round(home_wins / home_games * 100) if home_games > 0 else 0,
        "away_win_rate": round(away_wins / away_games * 100) if away_games > 0 else 0,
        "home_games": home_games,
        "away_games": away_games,
        "streak": _calc_streak([("W" if s > c else "D" if s == c else "L") for s, c in zip(goals_scored, goals_conceded)]),
    }
    set_cache(cache_key, result)
    return result


def _calc_streak(form_list):
    """Calculate current streak: W3, L2, D1, etc."""
    if not form_list:
        return "?"
    current = form_list[0]
    count = 0
    for r in form_list:
        if r == current:
            count += 1
        else:
            break
    return f"{current}{count}"


def _analyze(game, sport, min_prob=0):
    home, away = game.get("home_team"), game.get("away_team")
    ho, ao, do_ = [], [], []
    for bk in game.get("bookmakers",[]):
        for m in bk.get("markets",[]):
            if m.get("key") == "h2h":
                for o in m.get("outcomes",[]):
                    if o.get("name") == home: ho.append(o.get("price",0))
                    elif o.get("name") == away: ao.append(o.get("price",0))
                    elif o.get("name") == "Draw": do_.append(o.get("price",0))
    if not ho or not ao: return None
    ah, aa = sum(ho)/len(ho), sum(ao)/len(ao)
    ad = sum(do_)/len(do_) if do_ else 0
    hp, ap = (1/ah)*100 if ah>0 else 0, (1/aa)*100 if aa>0 else 0
    dp = (1/ad)*100 if ad>0 else 0
    if hp > ap and hp > dp: pick, prob, odds = home, hp, ah
    elif ap > hp and ap > dp: pick, prob, odds = away, ap, aa
    elif dp > 0: pick, prob, odds = "Empate", dp, ad
    else: pick, prob, odds = home, hp, ah
    if prob < min_prob: return None

    # === RECALIBRATED CONFIDENCE ===
    # Instead of only using implied probability from odds,
    # cross-reference with real team stats for football leagues
    football_sports = {"laliga","premier","seriea","ligamx","champions","copadelrey",
                       "bundesliga","copaitalia","ligue1","carabao","dfbpokal","mls"}
    form_bonus = 0
    form_data = None

    if sport in football_sports:
        # Try to get real form data for the picked team
        picked_team = home if pick == home else away if pick == away else None
        opponent_team = away if pick == home else home if pick == away else None

        if picked_team:
            form_data = _get_team_form_quick(picked_team)
            opp_form = _get_team_form_quick(opponent_team) if opponent_team else None

            if form_data:
                # Bonus/penalty based on real form
                # Win rate bonus: >70% = +8, >50% = +3, <30% = -10
                wr = form_data["win_rate"]
                if wr >= 80: form_bonus += 10
                elif wr >= 60: form_bonus += 5
                elif wr >= 40: form_bonus += 0
                elif wr >= 20: form_bonus -= 5
                else: form_bonus -= 12

                # Streak bonus
                streak = form_data["streak"]
                if streak.startswith("W"):
                    streak_len = int(streak[1:]) if len(streak) > 1 else 1
                    form_bonus += min(streak_len * 2, 8)
                elif streak.startswith("L"):
                    streak_len = int(streak[1:]) if len(streak) > 1 else 1
                    form_bonus -= min(streak_len * 3, 12)

                # Home/away advantage
                if pick == home and form_data["home_games"] > 0:
                    if form_data["home_win_rate"] >= 80: form_bonus += 5
                    elif form_data["home_win_rate"] <= 20: form_bonus -= 5
                elif pick == away and form_data["away_games"] > 0:
                    if form_data["away_win_rate"] >= 60: form_bonus += 3
                    elif form_data["away_win_rate"] <= 20: form_bonus -= 5

                # Scoring vs conceding balance
                goal_diff = form_data["avg_scored"] - form_data["avg_conceded"]
                if goal_diff >= 1.5: form_bonus += 5
                elif goal_diff >= 0.5: form_bonus += 2
                elif goal_diff <= -0.5: form_bonus -= 5
                elif goal_diff <= -1.0: form_bonus -= 8

            # Opponent form penalty/bonus
            if opp_form:
                opp_wr = opp_form["win_rate"]
                if opp_wr >= 80: form_bonus -= 8  # Facing a hot team
                elif opp_wr >= 60: form_bonus -= 3
                elif opp_wr <= 20: form_bonus += 5  # Facing a cold team

    # Adjusted confidence score
    adjusted_prob = max(min(prob + form_bonus, 95), 10)

    # Stricter thresholds — alta must be backed by strong stats
    if form_data:
        # Football with form data: be strict
        if adjusted_prob >= 78 and form_bonus >= 5:
            conf = "alta"
        elif adjusted_prob >= 65 and form_bonus >= 0:
            conf = "media"
        else:
            conf = "baja"
    else:
        # US sports / no form data: use odds only but stricter
        if prob >= 80:
            conf = "alta"
        elif prob >= 68:
            conf = "media"
        else:
            conf = "baja"

    return {
        "sport": sport, "match": f"{home} vs {away}",
        "home": home, "away": away,
        "start_time": game.get("commence_time"),
        "pick": pick,
        "probability": round(prob, 1),
        "odds_decimal": round(odds, 2),
        "confidence": conf,
        "confidence_score": round(adjusted_prob, 1),
        "home_prob": round(hp, 1),
        "away_prob": round(ap, 1),
        "draw_prob": round(dp, 1),
        "form_bonus": form_bonus,
        "form_streak": form_data["streak"] if form_data else None,
        "form_ppg": form_data["ppg"] if form_data else None,
    }

@app.route("/api/ticket/generate")
def generate_ticket():
    legs = int(request.args.get("legs", 3))
    min_conf = float(request.args.get("min_confidence", 55))
    sport_filter = request.args.get("sport", "all")
    # Use cached analysis instead of making new API calls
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
                    params={"apiKey": ODDS_API_KEY, "regions": ODDS_REGIONS, "markets": "h2h", "oddsFormat": "decimal"}, timeout=10)
                track_api("odds_api")
                if resp.status_code != 200: continue
                for g in resp.json():
                    if g.get("commence_time", "") <= now: continue
                    a = _analyze(g, sk, min_prob=min_conf)
                    if a: picks.append(a)
            except: continue
    picks.sort(key=lambda x: x["confidence_score"], reverse=True)
    sel = picks[:legs]
    combined = 1.0
    for p in sel: combined *= p["odds_decimal"]
    return jsonify({"ticket":{"type":"parlay","legs":len(sel),"picks":sel,"combined_odds":round(combined,2),"potential_return_per_100":round(combined*100,2)},"generated_at":datetime.now(timezone.utc).isoformat()})

# =============================================================
# TICKET TRACKING
# =============================================================
@app.route("/api/tickets", methods=["GET"])
def get_tickets():
    data = load_tickets()
    stats = {"total_bet": 0, "total_won": 0, "wins": 0, "losses": 0, "pending": 0}
    for t in data["tickets"]:
        stats["total_bet"] += t.get("amount", 0)
        if t["status"] == "won":
            stats["wins"] += 1
            stats["total_won"] += t.get("payout", 0)
        elif t["status"] == "lost":
            stats["losses"] += 1
        else:
            stats["pending"] += 1
    data["stats"] = stats
    profit = stats["total_won"] - stats["total_bet"]
    total_decided = stats["wins"] + stats["losses"]
    data["stats"]["profit"] = round(profit, 2)
    data["stats"]["roi"] = round((profit / stats["total_bet"]) * 100, 1) if stats["total_bet"] > 0 else 0
    data["stats"]["win_rate"] = round((stats["wins"] / total_decided) * 100, 1) if total_decided > 0 else 0
    return jsonify(data)

@app.route("/api/tickets/save", methods=["POST"])
def save_ticket():
    data = load_tickets()
    ticket = request.json
    ticket["id"] = len(data["tickets"]) + 1
    ticket["created_at"] = datetime.now(timezone.utc).isoformat()
    ticket["status"] = "pending"
    ticket["payout"] = 0
    if "amount" not in ticket:
        ticket["amount"] = 100
    # Calculate combined_odds if not set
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

@app.route("/api/tickets/<int:ticket_id>/result", methods=["POST"])
def update_ticket_result(ticket_id):
    data = load_tickets()
    for t in data["tickets"]:
        if t["id"] == ticket_id:
            result = request.json
            t["status"] = result.get("status", "lost")
            if t["status"] == "won":
                t["payout"] = round(t["amount"] * t.get("combined_odds", 1), 2)
            else:
                t["payout"] = 0
            save_tickets(data)
            return jsonify({"success": True, "ticket": t})
    return jsonify({"error": "Ticket no encontrado"}), 404

@app.route("/api/tickets/<int:ticket_id>/delete", methods=["POST"])
def delete_ticket(ticket_id):
    data = load_tickets()
    data["tickets"] = [t for t in data["tickets"] if t["id"] != ticket_id]
    save_tickets(data)
    return jsonify({"success": True})

@app.route("/api/tickets/budget", methods=["POST"])
def update_budget():
    data = load_tickets()
    data["budget"] = request.json.get("budget", 100)
    save_tickets(data)
    return jsonify({"success": True, "budget": data["budget"]})

@app.route("/api/tickets/reset", methods=["POST"])
def reset_tickets():
    """Reset ticket history — saves backup first"""
    import shutil
    backup_name = f"tickets_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    backup_path = os.path.join(os.path.dirname(__file__), backup_name)
    shutil.copy2(TICKETS_FILE, backup_path)
    # Keep won tickets for reference, clear everything else
    old_data = load_tickets()
    won_tickets = [t for t in old_data["tickets"] if t.get("status") == "won"]
    new_data = {
        "budget": 100,
        "tickets": [],
        "stats": {"total_bet": 0, "total_won": 0, "wins": 0, "losses": 0, "pending": 0},
        "won_archive": won_tickets,
    }
    save_tickets(new_data)
    return jsonify({"ok": True, "backup": backup_name, "won_archived": len(won_tickets),
                     "message": f"Historial reseteado. Backup guardado como {backup_name}"})


# =============================================================
# AUTO-RESOLVE TICKETS — checks results automatically
# =============================================================
def _fuzzy_match(name1, name2):
    """Compare team names ignoring accents and case"""
    import unicodedata
    def norm(s):
        s = unicodedata.normalize("NFD", s)
        s = "".join(c for c in s if unicodedata.category(c) != "Mn")
        return s.lower().strip()
    return norm(name1) == norm(name2) or norm(name1) in norm(name2) or norm(name2) in norm(name1)

def _check_pick_result(pick_text, home_name, away_name, home_score, away_score):
    """Check if a pick won given the final score. Handles Ganador, Over/Under, BTTS."""
    total = home_score + away_score
    pick_lower = pick_text.lower().strip()

    # Over/Under picks
    if "over" in pick_lower:
        try:
            line = float(pick_lower.replace("over", "").strip())
            return total > line
        except:
            return total > 2.5
    if "under" in pick_lower:
        try:
            line = float(pick_lower.replace("under", "").strip())
            return total < line
        except:
            return total < 2.5

    # BTTS (Both Teams To Score)
    if "btts" in pick_lower and ("si" in pick_lower or "yes" in pick_lower):
        return home_score > 0 and away_score > 0
    if "btts" in pick_lower and ("no" in pick_lower):
        return home_score == 0 or away_score == 0

    # Empate / Draw
    if pick_lower in ("empate", "draw", "x"):
        return home_score == away_score

    # Ganador — check if picked team name matches winner
    if home_score > away_score:
        winner = home_name
    elif away_score > home_score:
        winner = away_name
    else:
        winner = "Empate"

    # Check if pick contains the winner name
    if _fuzzy_match(pick_text, winner):
        return True
    if "gana" in pick_lower:
        team_name = pick_lower.replace("gana", "").strip()
        return _fuzzy_match(team_name, winner)

    return pick_text == winner

def _resolve_pick_score(pick, scores_cache):
    """Try to find the score for a pick. Returns (home_score, away_score) or None."""
    home = pick.get("home", "")
    away = pick.get("away", "")
    sport = pick.get("sport", "")

    # 1. Try The Odds API scores
    if sport and sport in SPORTS:
        cache_key = f"scores_{sport}"
        scores_data = scores_cache.get(cache_key)
        if scores_data is None:
            try:
                resp = requests.get(
                    f"{ODDS_API_BASE}/sports/{SPORTS[sport]}/scores",
                    params={"apiKey": ODDS_API_KEY, "daysFrom": 3},
                    timeout=10
                )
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
                if (_fuzzy_match(gh, home) and _fuzzy_match(ga, away)) or (_fuzzy_match(gh, away) and _fuzzy_match(ga, home)):
                    if game.get("completed"):
                        scores = game.get("scores", [])
                        hs, aws = 0, 0
                        for sc in scores:
                            if _fuzzy_match(sc.get("name", ""), home): hs = int(sc.get("score", 0) or 0)
                            elif _fuzzy_match(sc.get("name", ""), away): aws = int(sc.get("score", 0) or 0)
                        return (hs, aws)
                    else:
                        return None  # Game found but not completed

    # 2. Fallback: API-Football (for Copa del Rey, Women's, etc.)
    football_leagues = {"laliga", "premier", "seriea", "bundesliga", "ligue1", "ligamx", "champions", "copadelrey", "carabao", "copaitalia", "dfbpokal"}
    # Also try for generic "futbol" or "FUTBOL" or any unrecognized football sport
    is_football = sport in football_leagues or sport.lower() in ("futbol", "football", "") or "w" in away.lower()[-2:] or "w" in home.lower()[-2:]
    if is_football:
        cache_key = f"apifootball_scores_{sport}"
        fb_data = scores_cache.get(cache_key)
        if fb_data is None:
            try:
                headers = {"x-apisports-key": FOOTBALL_API_KEY}
                # Search fixtures from last 2 days
                yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
                today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
                league_id = FOOTBALL_LEAGUES.get(sport)
                all_fix = []
                if league_id:
                    for d in [yesterday, today]:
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
                # If no league_id or no results, search ALL fixtures by date (for Women's, etc.)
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
                if (_fuzzy_match(fh, home) and _fuzzy_match(fa, away)) or (_fuzzy_match(fh, away) and _fuzzy_match(fa, home)):
                    if status in ("FT", "AET", "PEN"):
                        goals = fix.get("goals", {})
                        hs = goals.get("home", 0) or 0
                        aws = goals.get("away", 0) or 0
                        # Make sure home/away match correctly
                        if _fuzzy_match(fh, home):
                            return (hs, aws)
                        else:
                            return (aws, hs)
                    elif status in ("NS", "TBD", "PST", "CANC"):
                        return None  # Not started yet

    return None  # Score not found

@app.route("/api/tickets/auto-resolve", methods=["POST"])
def auto_resolve_tickets():
    """Check finished games and resolve pending tickets automatically"""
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
            pick_won = _check_pick_result(pick.get("pick", ""), pick.get("home", ""), pick.get("away", ""), home_score, away_score)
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

# =============================================================
# API USAGE TRACKER
# =============================================================
@app.route("/api/usage")
def get_usage():
    return jsonify(api_usage)

# =============================================================
# HEALTH
# =============================================================
@app.route("/api/health")
def health():
    return jsonify({"status":"ok","version":"5.0.0","name":"BetIQ MX API"})

# =============================================================
# BACKGROUND AUTO-RESOLVER (runs every 5 min)
# =============================================================
def auto_resolve_loop():
    """Background thread that auto-resolves tickets every 5 minutes using shared resolver logic"""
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
                        pick_won = _check_pick_result(pick.get("pick", ""), pick.get("home", ""), pick.get("away", ""), home_score, away_score)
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
                        any_changed = True
                        print(f"[Auto-resolve] Ticket #{ticket['id']} -> {ticket['status']}")
                        # Notify Telegram
                        try:
                            icon = "\u2705" if ticket["status"] == "won" else "\u274C"
                            payout_txt = f" \u2192 <b>${ticket.get('payout',0)}</b>" if ticket["status"] == "won" else ""
                            telegram_broadcast(f"{icon} <b>Ticket #{ticket['id']} {ticket['status'].upper()}</b>{payout_txt}\n{' \u00B7 '.join(p.get('pick','') for p in ticket.get('picks',[]))}")
                        except:
                            pass

                if any_changed:
                    save_tickets(data)
                    # Bot learns from new results
                    try:
                        run_bot_analysis()
                        print("[BetIQ Bot] Patterns updated")
                    except:
                        pass
        except Exception as e:
            print(f"[Auto-resolve error] {e}")


# =============================================================
# BETIQ BOT — Pattern analyzer that learns from history
# =============================================================
BOT_FILE = os.path.join(os.path.dirname(__file__), "bot_brain.json")

def load_bot_brain():
    try:
        with open(BOT_FILE, "r") as f:
            return json.load(f)
    except:
        return {"learned_at": None, "patterns": [], "rules": [], "stats": {}}

def save_bot_brain(brain):
    try:
        with open(BOT_FILE, "w") as f:
            json.dump(brain, f, indent=2, ensure_ascii=True)
    except:
        pass

def run_bot_analysis():
    """Analyze ticket history and learn patterns"""
    data = load_tickets()
    tickets = data.get("tickets", [])
    resolved = [t for t in tickets if t.get("status") in ("won", "lost")]
    if len(resolved) < 3:
        return None

    brain = {"learned_at": datetime.now(timezone.utc).isoformat(), "patterns": [], "rules": [], "stats": {}}

    # Analyze ALL individual picks
    all_picks = []
    for t in resolved:
        for p in t.get("picks", []):
            pick_text = p.get("pick", "").lower()
            is_over = "over" in pick_text
            is_under = "under" in pick_text
            is_btts = "btts" in pick_text
            is_ganador = not is_over and not is_under and not is_btts
            market = "over" if is_over else "under" if is_under else "btts" if is_btts else "ganador"
            all_picks.append({
                "market": market,
                "sport": p.get("sport", "futbol"),
                "odds": p.get("odds_decimal", 1.5),
                "confidence": p.get("confidence_score", p.get("probability", 50)),
                "won": p.get("won", t.get("status") == "won"),
                "result": p.get("result", ""),
            })

    # Pattern 1: Hit rate by market type
    markets = {}
    for p in all_picks:
        m = p["market"]
        if m not in markets:
            markets[m] = {"total": 0, "won": 0, "avg_odds": []}
        markets[m]["total"] += 1
        markets[m]["avg_odds"].append(p["odds"])
        if p["won"]:
            markets[m]["won"] += 1

    best_market = None
    best_hr = 0
    for m, d in markets.items():
        d["hit_rate"] = round(d["won"] / d["total"] * 100, 1) if d["total"] else 0
        d["avg_odds"] = round(sum(d["avg_odds"]) / len(d["avg_odds"]), 2) if d["avg_odds"] else 0
        d["ev"] = round((d["hit_rate"] / 100) * d["avg_odds"] - 1, 3)
        if d["hit_rate"] > best_hr and d["total"] >= 3:
            best_hr = d["hit_rate"]
            best_market = m

    brain["stats"]["by_market"] = markets

    # Pattern 2: Hit rate by sport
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

    # Pattern 3: Hit rate by odds range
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

    # Pattern 4: Hit rate by number of legs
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

    # Pattern 5: Confidence calibration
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

    # Generate learned rules
    rules = []
    if best_market:
        rules.append({"rule": f"PRIORIZAR {best_market.upper()}", "reason": f"{best_hr}% hit rate — mejor mercado", "impact": "alto"})
    if markets.get("btts", {}).get("hit_rate", 0) == 0 and markets.get("btts", {}).get("total", 0) >= 3:
        rules.append({"rule": "EVITAR BTTS", "reason": f"0% hit rate en {markets['btts']['total']} picks", "impact": "alto"})
    if markets.get("ganador", {}).get("hit_rate", 0) < 20 and markets.get("ganador", {}).get("total", 0) >= 5:
        rules.append({"rule": "LIMITAR GANADOR a singles o 2 patas", "reason": f"Solo {markets['ganador']['hit_rate']}% en parlays", "impact": "alto"})

    # Legs analysis
    for legs, d in by_legs.items():
        if d["total"] >= 3 and d["hit_rate"] > 50:
            rules.append({"rule": f"PREFERIR {legs} patas", "reason": f"{d['hit_rate']}% hit rate con {legs} patas", "impact": "medio"})
        if d["total"] >= 3 and d["hit_rate"] == 0:
            rules.append({"rule": f"EVITAR {legs}+ patas", "reason": f"0% hit rate con {legs} patas ({d['total']} tickets)", "impact": "alto"})

    # Odds range recommendations
    best_odds_range = max(odds_ranges.items(), key=lambda x: x[1]["hit_rate"] if x[1]["total"] >= 2 else 0)
    if best_odds_range[1]["total"] >= 2 and best_odds_range[1]["hit_rate"] > 0:
        rules.append({"rule": f"ODDS SWEET SPOT: {best_odds_range[0]}", "reason": f"{best_odds_range[1]['hit_rate']}% hit rate en ese rango", "impact": "medio"})

    brain["rules"] = rules
    brain["total_analyzed"] = len(resolved)
    brain["total_picks_analyzed"] = len(all_picks)

    # Confidence adjustment multiplier for future picks
    brain["adjustments"] = {
        "over_boost": 1.3 if markets.get("over", {}).get("hit_rate", 0) >= 60 else 1.0,
        "ganador_penalty": 0.7 if markets.get("ganador", {}).get("hit_rate", 0) < 25 else 1.0,
        "btts_penalty": 0.3 if markets.get("btts", {}).get("hit_rate", 0) < 10 else 1.0,
        "max_legs": 2 if by_legs.get(3, {}).get("hit_rate", 0) < 20 else 3,
    }

    save_bot_brain(brain)
    return brain


@app.route("/api/bot/brain")
def get_bot_brain():
    brain = load_bot_brain()
    if not brain.get("learned_at"):
        brain = run_bot_analysis()
        if not brain:
            return jsonify({"error": "No hay suficientes tickets resueltos para analizar"})
    return jsonify(brain)


@app.route("/api/bot/learn", methods=["POST"])
def bot_learn():
    brain = run_bot_analysis()
    if not brain:
        return jsonify({"error": "No hay suficientes tickets resueltos"})
    return jsonify({"status": "ok", "rules": len(brain["rules"]), "picks_analyzed": brain["total_picks_analyzed"]})


@app.route("/api/bot/generate", methods=["POST"])
def bot_generate_parlays():
    """Bot generates smart parlays — no fixed limit, analyzes stats, validates favorites"""
    brain = load_bot_brain()
    if not brain.get("rules"):
        brain = run_bot_analysis()
    if not brain:
        return jsonify({"error": "Bot no ha aprendido aun — necesita tickets resueltos"})

    adj = brain.get("adjustments", {})
    over_boost = adj.get("over_boost", 1.0)
    ganador_penalty = adj.get("ganador_penalty", 1.0)

    # Get smart picks (stats-based: goles, corners, etc.)
    smart_cache = get_cached("smart_picks", CACHE_TTL_ANALYSIS)
    if not smart_cache:
        try:
            with app.test_request_context():
                get_smart_picks()
            smart_cache = get_cached("smart_picks", CACHE_TTL_ANALYSIS)
        except:
            pass

    # Get odds-based analysis picks (all sports)
    analysis_cache = get_cached("analysis_all", CACHE_TTL_ANALYSIS)
    if not analysis_cache:
        try:
            with app.test_request_context():
                get_analysis("all")
            analysis_cache = get_cached("analysis_all", CACHE_TTL_ANALYSIS)
        except:
            pass

    data = load_tickets()
    now = datetime.now(timezone.utc)
    generated = []
    next_id = len(data["tickets"]) + 1

    # ===== COLLECT ALL VALID OVER 2.5 PICKS (best market: 85% hit rate) =====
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

    # Generate Over 2.5 parlays in pairs (best performing combo)
    for i in range(0, len(over_picks) - 1, 2):
        pair = over_picks[i:i+2]
        if len(pair) < 2:
            break
        combined = pair[0]["odds_decimal"] * pair[1]["odds_decimal"]
        t = {
            "id": next_id,
            "strategy": "BOT OVER x2",
            "strategy_desc": "Bot: Over 2.5 x2 — 85% hit rate historico",
            "picks": pair,
            "combined_odds": round(combined, 2),
            "legs": 2,
            "amount": 100,
            "created_at": now.isoformat(),
            "status": "pending",
            "payout": 0,
            "auto_generated": True,
            "bot_generated": True,
        }
        data["tickets"].append(t)
        generated.append(t)
        next_id += 1

    # If 3+ over picks, also make one triple
    if len(over_picks) >= 3:
        picks_3 = over_picks[:3]
        combined = 1.0
        for p in picks_3: combined *= p["odds_decimal"]
        t = {
            "id": next_id,
            "strategy": "BOT OVER x3",
            "strategy_desc": "Bot: Over 2.5 x3 — mayor pago, stats respaldados",
            "picks": picks_3,
            "combined_odds": round(combined, 2),
            "legs": 3,
            "amount": 75,
            "created_at": now.isoformat(),
            "status": "pending",
            "payout": 0,
            "auto_generated": True,
            "bot_generated": True,
        }
        data["tickets"].append(t)
        generated.append(t)
        next_id += 1

    # ===== COLLECT VALIDATED FAVORITES (stats-backed, not just odds) =====
    if analysis_cache and analysis_cache.get("picks"):
        # Only favorites with REAL edge: prob >= 85% AND stats validation
        validated_favorites = []
        headers_fb = {"x-apisports-key": FOOTBALL_API_KEY}
        for p in analysis_cache["picks"]:
            prob = p.get("confidence_score", 0)
            odds = p.get("odds_decimal", 0)
            if prob < 82 or odds < 1.05:
                continue

            # Validate with stats if football
            sport = p.get("sport", "")
            football_sports = ["laliga","premier","seriea","ligamx","champions","copadelrey","bundesliga","copaitalia","ligue1","carabao","dfbpokal"]
            stats_valid = False
            analysis_note = ""

            if sport in football_sports:
                # Check if team has real stats advantage
                try:
                    home_id_data = _search_team(p.get("home", ""))
                    away_id_data = _search_team(p.get("away", ""))
                    if home_id_data and away_id_data:
                        hfix = _get_team_fixtures(home_id_data, 5)
                        afix = _get_team_fixtures(away_id_data, 5)
                        if hfix and afix:
                            # Calculate real goals/game
                            h_goals = []
                            a_goals = []
                            for f in hfix:
                                g = f.get("goals", {})
                                t_data = f.get("teams", {})
                                is_home = t_data.get("home", {}).get("id") == home_id_data
                                scored = (g.get("home", 0) or 0) if is_home else (g.get("away", 0) or 0)
                                h_goals.append(scored)
                            for f in afix:
                                g = f.get("goals", {})
                                t_data = f.get("teams", {})
                                is_home = t_data.get("home", {}).get("id") == away_id_data
                                scored = (g.get("home", 0) or 0) if is_home else (g.get("away", 0) or 0)
                                a_goals.append(scored)

                            h_avg = sum(h_goals) / len(h_goals) if h_goals else 0
                            a_avg = sum(a_goals) / len(a_goals) if a_goals else 0

                            # Favorite is valid if they score significantly more
                            if p["pick"] == p["home"]:
                                stats_valid = h_avg > a_avg * 1.3  # Home scores 30%+ more
                                analysis_note = f"{p['home']} promedia {h_avg:.1f} goles vs {p['away']} {a_avg:.1f}"
                            else:
                                stats_valid = a_avg > h_avg * 1.3
                                analysis_note = f"{p['away']} promedia {a_avg:.1f} goles vs {p['home']} {h_avg:.1f}"
                except:
                    pass
            else:
                # For non-football, trust odds probability if very high (88%+)
                stats_valid = prob >= 88
                analysis_note = f"Probabilidad implicita: {prob}%"

            if stats_valid:
                validated_favorites.append({
                    "pick": "Gana " + p["pick"] if "Gana" not in p["pick"] else p["pick"],
                    "match": p["match"],
                    "home": p["home"],
                    "away": p["away"],
                    "sport": sport,
                    "odds_decimal": odds,
                    "confidence_score": round(prob * ganador_penalty, 1),
                    "confidence": "alta",
                    "start_time": p.get("start_time", ""),
                    "probability": prob,
                    "analysis": analysis_note,
                })

        # Generate SINGLE tickets for each validated favorite
        for fav in validated_favorites:
            t = {
                "id": next_id,
                "strategy": "BOT SINGLE",
                "strategy_desc": f"Bot: {fav['analysis']}",
                "picks": [fav],
                "combined_odds": round(fav["odds_decimal"], 2),
                "legs": 1,
                "amount": 150,
                "created_at": now.isoformat(),
                "status": "pending",
                "payout": 0,
                "auto_generated": True,
                "bot_generated": True,
            }
            data["tickets"].append(t)
            generated.append(t)
            next_id += 1

        # If 2+ validated favorites, make one parlay of 2
        if len(validated_favorites) >= 2:
            pair = validated_favorites[:2]
            combined = pair[0]["odds_decimal"] * pair[1]["odds_decimal"]
            t = {
                "id": next_id,
                "strategy": "BOT PARLAY 2",
                "strategy_desc": "Bot: 2 favoritos validados con stats",
                "picks": pair,
                "combined_odds": round(combined, 2),
                "legs": 2,
                "amount": 100,
                "created_at": now.isoformat(),
                "status": "pending",
                "payout": 0,
                "auto_generated": True,
                "bot_generated": True,
            }
            data["tickets"].append(t)
            generated.append(t)
            next_id += 1

    if generated:
        save_tickets(data)

    return jsonify({
        "generated": len(generated),
        "tickets": generated,
        "brain_rules": len(brain.get("rules", [])),
        "adjustments": adj,
        "validated_favorites": len([t for t in generated if "SINGLE" in t.get("strategy","")]),
        "over_parlays": len([t for t in generated if "OVER" in t.get("strategy","")]),
    })


# =============================================================
# CALENDAR — Today's games by league (like FutIQ)
# =============================================================
@app.route("/api/calendar/today")
def get_today_games():
    cache_key = "calendar_today"
    cached = get_cached(cache_key, CACHE_TTL_UPCOMING)
    if cached: return jsonify(cached)

    headers = {"x-apisports-key": FOOTBALL_API_KEY}
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    leagues_data = []

    # Football — today's fixtures across all leagues
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
            headers=headers, params={"date": today}, timeout=15)
        track_api("sports_api")
        if resp.status_code == 200:
            by_league = {}
            for fix in resp.json().get("response", []):
                league = fix.get("league", {})
                lid = league.get("id")
                lname = league.get("name", "")
                country = league.get("country", "")
                logo = league.get("logo", "")
                flag = league.get("flag", "")
                teams = fix.get("teams", {})
                goals = fix.get("goals", {})
                status = fix.get("fixture", {}).get("status", {})
                fdate = fix.get("fixture", {}).get("date", "")

                if lid not in by_league:
                    by_league[lid] = {
                        "id": lid, "name": lname, "country": country,
                        "logo": logo, "flag": flag, "games": []
                    }
                by_league[lid]["games"].append({
                    "id": fix.get("fixture", {}).get("id"),
                    "home": teams.get("home", {}).get("name", ""),
                    "away": teams.get("away", {}).get("name", ""),
                    "home_logo": teams.get("home", {}).get("logo", ""),
                    "away_logo": teams.get("away", {}).get("logo", ""),
                    "home_goals": goals.get("home"),
                    "away_goals": goals.get("away"),
                    "status": status.get("short", "NS"),
                    "elapsed": status.get("elapsed"),
                    "time": fdate,
                })

            # Priority leagues first, then the rest
            PRIORITY_LEAGUES = set(FOOTBALL_LEAGUES.values())
            leagues_data = sorted(by_league.values(), key=lambda x: (0 if x["id"] in PRIORITY_LEAGUES else 1, -len(x["games"])))
    except Exception as e:
        print(f"[Calendar error] {e}")

    result = {"date": today, "leagues": leagues_data, "total_games": sum(len(l["games"]) for l in leagues_data)}
    set_cache(cache_key, result)
    return jsonify(result)

# Map API-Football league IDs to The Odds API sport keys
LEAGUE_TO_ODDS = {
    140: "soccer_spain_la_liga", 39: "soccer_epl", 135: "soccer_italy_serie_a",
    78: "soccer_germany_bundesliga", 61: "soccer_france_ligue_one", 262: "soccer_mexico_ligamx",
    2: "soccer_uefa_champs_league", 143: "soccer_spain_copa_del_rey",
    48: "soccer_england_league_cup", 137: "soccer_italy_coppa_italia",
}

@app.route("/api/odds/by-league/<int:league_id>")
def get_odds_by_league(league_id):
    """Get odds for a specific league from The Odds API"""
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

        # Index odds by team names for easy lookup
        odds_map = {}
        for game in resp.json():
            home = game.get("home_team", "")
            away = game.get("away_team", "")
            key = f"{home}_vs_{away}"

            best_odds = {"home": None, "draw": None, "away": None, "over": None, "under": None}
            for bk in game.get("bookmakers", [])[:1]:  # First bookmaker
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
            # Also index by partial team names for fuzzy matching
            odds_map[home.lower()] = {**best_odds, "home_team": home, "away_team": away}
            odds_map[away.lower()] = {**best_odds, "home_team": home, "away_team": away}

        result = {"odds": odds_map, "league_id": league_id}
        set_cache(cache_key, result)
        return jsonify(result)
    except:
        return jsonify({"odds": {}})

@app.route("/api/calendar/<date>")
def get_calendar_date(date):
    cache_key = f"calendar_{date}"
    cached = get_cached(cache_key, CACHE_TTL_UPCOMING)
    if cached: return jsonify(cached)

    headers = {"x-apisports-key": FOOTBALL_API_KEY}
    leagues_data = []

    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
            headers=headers, params={"date": date}, timeout=15)
        track_api("sports_api")
        if resp.status_code == 200:
            by_league = {}
            for fix in resp.json().get("response", []):
                league = fix.get("league", {})
                lid = league.get("id")
                lname = league.get("name", "")
                country = league.get("country", "")
                logo = league.get("logo", "")
                flag = league.get("flag", "")
                teams = fix.get("teams", {})
                goals = fix.get("goals", {})
                status = fix.get("fixture", {}).get("status", {})
                fdate = fix.get("fixture", {}).get("date", "")

                if lid not in by_league:
                    by_league[lid] = {
                        "id": lid, "name": lname, "country": country,
                        "logo": logo, "flag": flag, "games": []
                    }
                by_league[lid]["games"].append({
                    "id": fix.get("fixture", {}).get("id"),
                    "home": teams.get("home", {}).get("name", ""),
                    "away": teams.get("away", {}).get("name", ""),
                    "home_logo": teams.get("home", {}).get("logo", ""),
                    "away_logo": teams.get("away", {}).get("logo", ""),
                    "home_goals": goals.get("home"),
                    "away_goals": goals.get("away"),
                    "status": status.get("short", "NS"),
                    "elapsed": status.get("elapsed"),
                    "time": fdate,
                })

            # Priority leagues first, then the rest
            PRIORITY_LEAGUES = set(FOOTBALL_LEAGUES.values())
            leagues_data = sorted(by_league.values(), key=lambda x: (0 if x["id"] in PRIORITY_LEAGUES else 1, -len(x["games"])))
    except Exception as e:
        print(f"[Calendar error] {e}")

    result = {"date": date, "leagues": leagues_data, "total_games": sum(len(l["games"]) for l in leagues_data)}
    set_cache(cache_key, result)
    return jsonify(result)


# =============================================================
# MODEL TRACKING — Tracks all AI picks and their results
# =============================================================
PICKS_HISTORY_FILE = os.path.join(os.path.dirname(__file__), "picks_history.json")

def load_picks_history():
    if os.path.exists(PICKS_HISTORY_FILE):
        try:
            with open(PICKS_HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, UnicodeDecodeError):
            pass
    return {"picks": []}

def save_picks_history(data):
    with open(PICKS_HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=True)

@app.route("/api/model/track-pick", methods=["POST"])
def track_pick():
    """Save a pick to the model history for tracking"""
    data = load_picks_history()
    pick = request.json
    pick["tracked_at"] = datetime.now(timezone.utc).isoformat()
    pick["status"] = "pending"  # pending, won, lost
    pick["id"] = len(data["picks"]) + 1
    if "category" not in pick:
        # Auto-categorize
        sport = pick.get("sport", "")
        if sport in ["laliga","premier","seriea","ligamx","champions","copadelrey","bundesliga"]:
            pick["category"] = "futbol"
        elif sport == "nba":
            pick["category"] = "nba"
        elif sport == "nfl":
            pick["category"] = "nfl"
        elif sport == "nhl":
            pick["category"] = "nhl"
        else:
            pick["category"] = "otros"
    data["picks"].append(pick)
    save_picks_history(data)
    return jsonify({"success": True, "pick_id": pick["id"]})

@app.route("/api/model/auto-track", methods=["POST"])
def auto_track_picks():
    """Auto-track all current AI picks (batch)"""
    history = load_picks_history()
    existing_matches = set()
    for p in history["picks"]:
        key = f"{p.get('home','')}_{p.get('away','')}_{p.get('start_time','')}"
        existing_matches.add(key)

    # Get current analysis picks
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
                        elif sport == "nba":
                            pick["category"] = "nba"
                        elif sport == "nfl":
                            pick["category"] = "nfl"
                        else:
                            pick["category"] = "otros"
                        new_picks.append(pick)
                        existing_matches.add(key)
        except:
            continue

    history["picks"].extend(new_picks)
    if new_picks:
        save_picks_history(history)

    return jsonify({"tracked": len(new_picks), "total": len(history["picks"])})

@app.route("/api/model/resolve", methods=["POST"])
def resolve_model_picks():
    """Auto-resolve pending model picks using shared resolver (Odds API + API-Football fallback)"""
    history = load_picks_history()
    resolved_count = 0
    scores_cache = {}
    now = datetime.now(timezone.utc)

    for pick in history["picks"]:
        if pick["status"] != "pending":
            continue

        start_time = pick.get("start_time", "")
        if not start_time:
            continue

        try:
            game_time = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
            if now < game_time + timedelta(minutes=100):
                continue
        except:
            continue

        result = _resolve_pick_score(pick, scores_cache)
        if result is None:
            continue

        home_score, away_score = result
        pick["result"] = f"{home_score}-{away_score}"
        pick_won = _check_pick_result(pick.get("pick", ""), pick.get("home", ""), pick.get("away", ""), home_score, away_score)
        pick["status"] = "won" if pick_won else "lost"
        pick["resolved_at"] = now.isoformat()
        resolved_count += 1

    if resolved_count:
        save_picks_history(history)

    return jsonify({"resolved": resolved_count})

@app.route("/api/model/stats")
def get_model_stats():
    """Get model performance dashboard data"""
    history = load_picks_history()
    picks = history.get("picks", [])

    # Overall stats
    total = len(picks)
    resolved = [p for p in picks if p["status"] in ("won", "lost")]
    pending = [p for p in picks if p["status"] == "pending"]
    won = [p for p in picks if p["status"] == "won"]
    lost = [p for p in picks if p["status"] == "lost"]

    total_resolved = len(resolved)
    win_rate = round(len(won) / total_resolved * 100, 1) if total_resolved else 0

    # Profit in units (1 unit = 1 bet, win = odds - 1, loss = -1)
    profit_units = 0
    for p in resolved:
        odds = p.get("odds_decimal", 1)
        if p["status"] == "won":
            profit_units += (odds - 1)
        else:
            profit_units -= 1
    profit_units = round(profit_units, 2)

    # ROI
    roi = round((profit_units / total_resolved) * 100, 2) if total_resolved else 0

    # By category
    categories = {}
    for p in resolved:
        cat = p.get("category", "otros")
        if cat not in categories:
            categories[cat] = {"won": 0, "lost": 0, "profit": 0, "total": 0}
        categories[cat]["total"] += 1
        odds = p.get("odds_decimal", 1)
        if p["status"] == "won":
            categories[cat]["won"] += 1
            categories[cat]["profit"] += (odds - 1)
        else:
            categories[cat]["lost"] += 1
            categories[cat]["profit"] -= 1

    cat_stats = []
    for cat, data in categories.items():
        cat_stats.append({
            "category": cat,
            "won": data["won"],
            "lost": data["lost"],
            "total": data["total"],
            "win_rate": round(data["won"] / data["total"] * 100, 1) if data["total"] else 0,
            "profit": round(data["profit"], 2),
            "roi": round((data["profit"] / data["total"]) * 100, 2) if data["total"] else 0,
            "avg_odds": round(sum(p.get("odds_decimal", 1) for p in resolved if p.get("category") == cat) / data["total"], 2) if data["total"] else 0,
        })

    # By confidence level
    conf_stats = {}
    for p in resolved:
        conf = p.get("confidence", "baja")
        if conf not in conf_stats:
            conf_stats[conf] = {"won": 0, "lost": 0, "total": 0, "profit": 0}
        conf_stats[conf]["total"] += 1
        odds = p.get("odds_decimal", 1)
        if p["status"] == "won":
            conf_stats[conf]["won"] += 1
            conf_stats[conf]["profit"] += (odds - 1)
        else:
            conf_stats[conf]["lost"] += 1
            conf_stats[conf]["profit"] -= 1

    conf_data = []
    for conf, data in conf_stats.items():
        conf_data.append({
            "confidence": conf,
            "won": data["won"],
            "lost": data["lost"],
            "total": data["total"],
            "win_rate": round(data["won"] / data["total"] * 100, 1) if data["total"] else 0,
            "profit": round(data["profit"], 2),
        })

    # Recent picks (last 20)
    recent = sorted(picks, key=lambda x: x.get("tracked_at", ""), reverse=True)[:20]

    return jsonify({
        "overview": {
            "total_picks": total,
            "resolved": total_resolved,
            "pending": len(pending),
            "won": len(won),
            "lost": len(lost),
            "win_rate": win_rate,
            "profit_units": profit_units,
            "roi": roi,
        },
        "by_category": cat_stats,
        "by_confidence": conf_data,
        "recent": recent,
    })


# =============================================================
# ADVANCED MATCH STATS — Over/Under, BTTS, Corners, Cards
# =============================================================
@app.route("/api/match/advanced/<home_name>/<away_name>")
def get_advanced_match_stats(home_name, away_name):
    cache_key = f"advanced_{home_name}_{away_name}"
    cached = get_cached(cache_key, 3600)
    if cached: return jsonify(cached)

    home_team = _search_team(home_name)
    away_team = _search_team(away_name)
    if not home_team or not away_team:
        return jsonify({"error": "Equipos no encontrados"}), 404

    # Get last 10 fixtures per team for better stats
    home_fixtures = _get_team_fixtures(home_team["id"], 10)
    away_fixtures = _get_team_fixtures(away_team["id"], 10)

    def calc_goals_stats(fixtures, team_id):
        stats = {"games": 0, "goals_scored": [], "goals_conceded": [], "totals": [],
                 "over_05": 0, "over_15": 0, "over_25": 0, "over_35": 0, "over_45": 0, "btts": 0,
                 "clean_sheets": 0}
        for f in fixtures:
            g = f.get("goals", {})
            t = f.get("teams", {})
            is_home = t.get("home", {}).get("id") == team_id
            scored = g.get("home", 0) if is_home else g.get("away", 0)
            conceded = g.get("away", 0) if is_home else g.get("home", 0)
            if scored is None: scored = 0
            if conceded is None: conceded = 0
            total = scored + conceded
            stats["games"] += 1
            stats["goals_scored"].append(scored)
            stats["goals_conceded"].append(conceded)
            stats["totals"].append(total)
            if total > 0.5: stats["over_05"] += 1
            if total > 1.5: stats["over_15"] += 1
            if total > 2.5: stats["over_25"] += 1
            if total > 3.5: stats["over_35"] += 1
            if total > 4.5: stats["over_45"] += 1
            if scored > 0 and conceded > 0: stats["btts"] += 1
            if conceded == 0: stats["clean_sheets"] += 1
        return stats

    def calc_card_stats(fixtures, team_id):
        stats = {"games": 0, "yellows": [], "reds": []}
        for fix in fixtures[:5]:
            fid = fix.get("fixture", {}).get("id")
            if fid:
                fstats = _get_fixture_stats(fid)
                for s in fstats:
                    if s.get("team", {}).get("id") == team_id:
                        y = _extract_stat(s.get("statistics", []), "Yellow Cards")
                        r = _extract_stat(s.get("statistics", []), "Red Cards")
                        stats["games"] += 1
                        stats["yellows"].append(y if isinstance(y, (int, float)) else 0)
                        stats["reds"].append(r if isinstance(r, (int, float)) else 0)
        return stats

    def calc_corner_stats(fixtures, team_id):
        stats = {"games": 0, "corners": []}
        for fix in fixtures[:5]:
            fid = fix.get("fixture", {}).get("id")
            if fid:
                fstats = _get_fixture_stats(fid)
                for s in fstats:
                    if s.get("team", {}).get("id") == team_id:
                        c = _extract_stat(s.get("statistics", []), "Corner Kicks")
                        stats["games"] += 1
                        stats["corners"].append(c if isinstance(c, (int, float)) else 0)
        return stats

    def calc_shots_stats(fixtures, team_id):
        stats = {"games": 0, "shots": [], "shots_on": []}
        for fix in fixtures[:5]:
            fid = fix.get("fixture", {}).get("id")
            if fid:
                fstats = _get_fixture_stats(fid)
                for s in fstats:
                    if s.get("team", {}).get("id") == team_id:
                        sh = _extract_stat(s.get("statistics", []), "Total Shots")
                        so = _extract_stat(s.get("statistics", []), "Shots on Goal")
                        stats["games"] += 1
                        stats["shots"].append(sh if isinstance(sh, (int, float)) else 0)
                        stats["shots_on"].append(so if isinstance(so, (int, float)) else 0)
        return stats

    def pct(count, total):
        return round(count / total * 100) if total > 0 else 0

    def avg(lst):
        return round(sum(lst) / len(lst), 1) if lst else 0

    hg = calc_goals_stats(home_fixtures, home_team["id"])
    ag = calc_goals_stats(away_fixtures, away_team["id"])
    hc = calc_card_stats(home_fixtures, home_team["id"])
    ac = calc_card_stats(away_fixtures, away_team["id"])
    hcr = calc_corner_stats(home_fixtures, home_team["id"])
    acr = calc_corner_stats(away_fixtures, away_team["id"])
    hs = calc_shots_stats(home_fixtures, home_team["id"])
    as_ = calc_shots_stats(away_fixtures, away_team["id"])

    hn, an = hg["games"], ag["games"]

    result = {
        "home": {"name": home_team["name"], "logo": home_team.get("logo"), "games": hn},
        "away": {"name": away_team["name"], "logo": away_team.get("logo"), "games": an},
        "goals": {
            "home_avg": avg(hg["goals_scored"]),
            "away_avg": avg(ag["goals_scored"]),
            "total_expected": round(avg(hg["goals_scored"]) + avg(ag["goals_scored"]), 1),
            "lines": [
                {"line": "Over 0.5", "home_pct": pct(hg["over_05"], hn), "home_count": f"{hg['over_05']}/{hn}",
                 "away_pct": pct(ag["over_05"], an), "away_count": f"{ag['over_05']}/{an}",
                 "avg_pct": pct(hg["over_05"]+ag["over_05"], hn+an)},
                {"line": "Over 1.5", "home_pct": pct(hg["over_15"], hn), "home_count": f"{hg['over_15']}/{hn}",
                 "away_pct": pct(ag["over_15"], an), "away_count": f"{ag['over_15']}/{an}",
                 "avg_pct": pct(hg["over_15"]+ag["over_15"], hn+an)},
                {"line": "Over 2.5", "home_pct": pct(hg["over_25"], hn), "home_count": f"{hg['over_25']}/{hn}",
                 "away_pct": pct(ag["over_25"], an), "away_count": f"{ag['over_25']}/{an}",
                 "avg_pct": pct(hg["over_25"]+ag["over_25"], hn+an)},
                {"line": "Over 3.5", "home_pct": pct(hg["over_35"], hn), "home_count": f"{hg['over_35']}/{hn}",
                 "away_pct": pct(ag["over_35"], an), "away_count": f"{ag['over_35']}/{an}",
                 "avg_pct": pct(hg["over_35"]+ag["over_35"], hn+an)},
                {"line": "Over 4.5", "home_pct": pct(hg["over_45"], hn), "home_count": f"{hg['over_45']}/{hn}",
                 "away_pct": pct(ag["over_45"], an), "away_count": f"{ag['over_45']}/{an}",
                 "avg_pct": pct(hg["over_45"]+ag["over_45"], hn+an)},
                {"line": "BTTS", "home_pct": pct(hg["btts"], hn), "home_count": f"{hg['btts']}/{hn}",
                 "away_pct": pct(ag["btts"], an), "away_count": f"{ag['btts']}/{an}",
                 "avg_pct": pct(hg["btts"]+ag["btts"], hn+an)},
            ]
        },
        "cards": {
            "home_yellow_avg": avg(hc["yellows"]),
            "away_yellow_avg": avg(ac["yellows"]),
            "home_red_avg": avg(hc["reds"]),
            "away_red_avg": avg(ac["reds"]),
            "total_yellow_expected": round(avg(hc["yellows"]) + avg(ac["yellows"]), 1),
        },
        "corners": {
            "home_avg": avg(hcr["corners"]),
            "away_avg": avg(acr["corners"]),
            "total_expected": round(avg(hcr["corners"]) + avg(acr["corners"]), 1),
        },
        "shots": {
            "home_avg": avg(hs["shots"]),
            "away_avg": avg(as_["shots"]),
            "home_on_avg": avg(hs["shots_on"]),
            "away_on_avg": avg(as_["shots_on"]),
        },
    }
    set_cache(cache_key, result)
    return jsonify(result)


# =============================================================
# SMART PICKS BY CATEGORY — Over/Under, BTTS, Corners, Cards
# =============================================================
@app.route("/api/picks/smart")
def get_smart_picks():
    """Generate picks by category using historical stats"""
    cache_key = "smart_picks"
    cached = get_cached(cache_key, CACHE_TTL_ANALYSIS)
    if cached: return jsonify(cached)

    headers = {"x-apisports-key": FOOTBALL_API_KEY}
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    picks_by_cat = {"goles": [], "btts": [], "corners": [], "tarjetas": [], "ganador": []}

    # Get today and upcoming football fixtures
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
            headers=headers, params={"date": today}, timeout=15)
        track_api("sports_api")
        if resp.status_code != 200:
            return jsonify({"error": "No se pudieron obtener fixtures"}), 500

        fixtures = resp.json().get("response", [])
        # Filter only upcoming (not started)
        upcoming = [f for f in fixtures if f.get("fixture",{}).get("status",{}).get("short") in ("NS","TBD","")]

        # SOLO ligas top reconocidas — no ligas menores
        top_leagues = set(FOOTBALL_LEAGUES.values())  # La Liga, Premier, Serie A, Bundesliga, Ligue 1, Liga MX, Champions, Copa del Rey, Carabao, Copa Italia, DFB Pokal
        upcoming_sorted = [f for f in upcoming if f.get("league",{}).get("id") in top_leagues]

        for fix in upcoming_sorted[:12]:  # Limit to 12 to save API calls
            home_id = fix.get("teams",{}).get("home",{}).get("id")
            away_id = fix.get("teams",{}).get("away",{}).get("id")
            home_name = fix.get("teams",{}).get("home",{}).get("name","")
            away_name = fix.get("teams",{}).get("away",{}).get("name","")
            home_logo = fix.get("teams",{}).get("home",{}).get("logo","")
            away_logo = fix.get("teams",{}).get("away",{}).get("logo","")
            league_name = fix.get("league",{}).get("name","")
            match_time = fix.get("fixture",{}).get("date","")

            if not home_id or not away_id:
                continue

            # Get last 5 fixtures for each team
            hfix = _get_team_fixtures(home_id, 5)
            afix = _get_team_fixtures(away_id, 5)

            if not hfix or not afix:
                continue

            # Calculate goals stats
            h_goals, a_goals, h_conceded, a_conceded = [], [], [], []
            h_btts, a_btts = 0, 0
            hn, an = len(hfix), len(afix)

            for f in hfix:
                g = f.get("goals",{})
                t = f.get("teams",{})
                is_home = t.get("home",{}).get("id") == home_id
                scored = (g.get("home",0) or 0) if is_home else (g.get("away",0) or 0)
                conc = (g.get("away",0) or 0) if is_home else (g.get("home",0) or 0)
                h_goals.append(scored)
                h_conceded.append(conc)
                if scored > 0 and conc > 0: h_btts += 1

            for f in afix:
                g = f.get("goals",{})
                t = f.get("teams",{})
                is_home = t.get("home",{}).get("id") == away_id
                scored = (g.get("home",0) or 0) if is_home else (g.get("away",0) or 0)
                conc = (g.get("away",0) or 0) if is_home else (g.get("home",0) or 0)
                a_goals.append(scored)
                a_conceded.append(conc)
                if scored > 0 and conc > 0: a_btts += 1

            h_avg = sum(h_goals)/len(h_goals) if h_goals else 0
            a_avg = sum(a_goals)/len(a_goals) if a_goals else 0
            total_expected = h_avg + a_avg

            # Over 2.5 pick
            h_over25 = sum(1 for s,c in zip(h_goals,h_conceded) if s+c > 2.5)
            a_over25 = sum(1 for s,c in zip(a_goals,a_conceded) if s+c > 2.5)
            over25_pct = round((h_over25 + a_over25) / (hn + an) * 100) if (hn+an) > 0 else 0

            if over25_pct >= 60 and total_expected >= 2.5:
                picks_by_cat["goles"].append({
                    "match": f"{home_name} vs {away_name}",
                    "home": home_name, "away": away_name,
                    "home_logo": home_logo, "away_logo": away_logo,
                    "league": league_name, "time": match_time,
                    "pick": "Over 2.5",
                    "model_pct": over25_pct,
                    "expected": round(total_expected, 1),
                    "home_avg": round(h_avg, 1), "away_avg": round(a_avg, 1),
                    "confidence": "alta" if over25_pct >= 75 else "media",
                    "category": "goles",
                })

            # Under 2.5 pick (opposite)
            if over25_pct <= 35 and total_expected < 2.3:
                picks_by_cat["goles"].append({
                    "match": f"{home_name} vs {away_name}",
                    "home": home_name, "away": away_name,
                    "home_logo": home_logo, "away_logo": away_logo,
                    "league": league_name, "time": match_time,
                    "pick": "Under 2.5",
                    "model_pct": 100 - over25_pct,
                    "expected": round(total_expected, 1),
                    "home_avg": round(h_avg, 1), "away_avg": round(a_avg, 1),
                    "confidence": "alta" if over25_pct <= 20 else "media",
                    "category": "goles",
                })

            # BTTS pick
            btts_pct = round((h_btts + a_btts) / (hn + an) * 100) if (hn+an) > 0 else 0
            if btts_pct >= 60 and h_avg >= 1.0 and a_avg >= 0.8:
                picks_by_cat["btts"].append({
                    "match": f"{home_name} vs {away_name}",
                    "home": home_name, "away": away_name,
                    "home_logo": home_logo, "away_logo": away_logo,
                    "league": league_name, "time": match_time,
                    "pick": "BTTS Sí",
                    "model_pct": btts_pct,
                    "expected": round(total_expected, 1),
                    "home_avg": round(h_avg, 1), "away_avg": round(a_avg, 1),
                    "confidence": "alta" if btts_pct >= 75 else "media",
                    "category": "btts",
                })

            # Get corners and cards from fixture stats (only first 3 to save API calls)
            h_corners, a_corners = [], []
            h_yellow, a_yellow = [], []
            for fx in hfix[:3]:
                fid = fx.get("fixture",{}).get("id")
                if fid:
                    fstats = _get_fixture_stats(fid)
                    for st in fstats:
                        if st.get("team",{}).get("id") == home_id:
                            c = _extract_stat(st.get("statistics",[]), "Corner Kicks")
                            y = _extract_stat(st.get("statistics",[]), "Yellow Cards")
                            if isinstance(c,(int,float)): h_corners.append(c)
                            if isinstance(y,(int,float)): h_yellow.append(y)
            for fx in afix[:3]:
                fid = fx.get("fixture",{}).get("id")
                if fid:
                    fstats = _get_fixture_stats(fid)
                    for st in fstats:
                        if st.get("team",{}).get("id") == away_id:
                            c = _extract_stat(st.get("statistics",[]), "Corner Kicks")
                            y = _extract_stat(st.get("statistics",[]), "Yellow Cards")
                            if isinstance(c,(int,float)): a_corners.append(c)
                            if isinstance(y,(int,float)): a_yellow.append(y)

            # Corners pick
            h_corner_avg = sum(h_corners)/len(h_corners) if h_corners else 0
            a_corner_avg = sum(a_corners)/len(a_corners) if a_corners else 0
            total_corners = h_corner_avg + a_corner_avg
            if total_corners >= 10:
                picks_by_cat["corners"].append({
                    "match": f"{home_name} vs {away_name}",
                    "home": home_name, "away": away_name,
                    "home_logo": home_logo, "away_logo": away_logo,
                    "league": league_name, "time": match_time,
                    "pick": f"Over 9.5 Córners",
                    "model_pct": min(round(total_corners / 12 * 100), 95),
                    "expected": round(total_corners, 1),
                    "home_avg": round(h_corner_avg, 1), "away_avg": round(a_corner_avg, 1),
                    "confidence": "alta" if total_corners >= 12 else "media",
                    "category": "corners",
                })

            # Cards pick
            h_yellow_avg = sum(h_yellow)/len(h_yellow) if h_yellow else 0
            a_yellow_avg = sum(a_yellow)/len(a_yellow) if a_yellow else 0
            total_yellow = h_yellow_avg + a_yellow_avg
            if total_yellow >= 4:
                picks_by_cat["tarjetas"].append({
                    "match": f"{home_name} vs {away_name}",
                    "home": home_name, "away": away_name,
                    "home_logo": home_logo, "away_logo": away_logo,
                    "league": league_name, "time": match_time,
                    "pick": f"Over 3.5 Tarjetas",
                    "model_pct": min(round(total_yellow / 6 * 100), 95),
                    "expected": round(total_yellow, 1),
                    "home_avg": round(h_yellow_avg, 1), "away_avg": round(a_yellow_avg, 1),
                    "confidence": "alta" if total_yellow >= 5 else "media",
                    "category": "tarjetas",
                })

            # Ganador pick (only clear favorites)
            if h_avg > a_avg * 1.5 and h_avg >= 1.5:
                win_pct = min(round(h_avg / (h_avg + a_avg) * 100), 90)
                picks_by_cat["ganador"].append({
                    "match": f"{home_name} vs {away_name}",
                    "home": home_name, "away": away_name,
                    "home_logo": home_logo, "away_logo": away_logo,
                    "league": league_name, "time": match_time,
                    "pick": f"Gana {home_name}",
                    "model_pct": win_pct,
                    "expected": round(total_expected, 1),
                    "home_avg": round(h_avg, 1), "away_avg": round(a_avg, 1),
                    "confidence": "alta" if win_pct >= 70 else "media",
                    "category": "ganador",
                })
            elif a_avg > h_avg * 1.5 and a_avg >= 1.5:
                win_pct = min(round(a_avg / (h_avg + a_avg) * 100), 90)
                picks_by_cat["ganador"].append({
                    "match": f"{home_name} vs {away_name}",
                    "home": home_name, "away": away_name,
                    "home_logo": home_logo, "away_logo": away_logo,
                    "league": league_name, "time": match_time,
                    "pick": f"Gana {away_name}",
                    "model_pct": win_pct,
                    "expected": round(total_expected, 1),
                    "home_avg": round(h_avg, 1), "away_avg": round(a_avg, 1),
                    "confidence": "alta" if win_pct >= 70 else "media",
                    "category": "ganador",
                })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    # Sort each category by model_pct
    for cat in picks_by_cat:
        picks_by_cat[cat].sort(key=lambda x: x["model_pct"], reverse=True)

    total = sum(len(v) for v in picks_by_cat.values())
    result = {
        "picks": picks_by_cat,
        "summary": {
            "goles": len(picks_by_cat["goles"]),
            "btts": len(picks_by_cat["btts"]),
            "corners": len(picks_by_cat["corners"]),
            "tarjetas": len(picks_by_cat["tarjetas"]),
            "ganador": len(picks_by_cat["ganador"]),
            "total": total,
        },
        "date": today,
    }
    set_cache(cache_key, result)
    return jsonify(result)


# =============================================================
# MODEL STATS V2 — By period (today, month, all) like FutIQ
# =============================================================
@app.route("/api/model/stats/v2")
def get_model_stats_v2():
    history = load_picks_history()
    picks = history.get("picks", [])
    period = request.args.get("period", "all")  # all, today, month
    now = datetime.now(timezone.utc)
    today_str = now.strftime("%Y-%m-%d")
    month_str = now.strftime("%Y-%m")

    # Filter by period
    if period == "today":
        filtered = [p for p in picks if p.get("tracked_at","")[:10] == today_str]
    elif period == "month":
        filtered = [p for p in picks if p.get("tracked_at","")[:7] == month_str]
    else:
        filtered = picks

    resolved = [p for p in filtered if p["status"] in ("won","lost")]
    pending = [p for p in filtered if p["status"] == "pending"]
    won = [p for p in filtered if p["status"] == "won"]
    lost = [p for p in filtered if p["status"] == "lost"]
    total_resolved = len(resolved)
    win_rate = round(len(won)/total_resolved*100,1) if total_resolved else 0

    # Profit in units
    profit = 0
    for p in resolved:
        odds = p.get("odds_decimal",1)
        if p["status"] == "won": profit += (odds-1)
        else: profit -= 1
    profit = round(profit,2)
    roi = round((profit/total_resolved)*100,2) if total_resolved else 0

    # Average odds
    avg_odds = round(sum(p.get("odds_decimal",1) for p in resolved)/total_resolved,2) if total_resolved else 0

    # By category
    categories = {}
    for p in resolved:
        cat = p.get("category","otros")
        if cat not in categories:
            categories[cat] = {"won":0,"lost":0,"total":0,"profit":0,"odds_sum":0}
        categories[cat]["total"] += 1
        odds = p.get("odds_decimal",1)
        categories[cat]["odds_sum"] += odds
        if p["status"] == "won":
            categories[cat]["won"] += 1
            categories[cat]["profit"] += (odds-1)
        else:
            categories[cat]["lost"] += 1
            categories[cat]["profit"] -= 1

    cat_stats = []
    cat_order = ["goles","btts","corners","tarjetas","ganador","futbol","nba","nfl","otros"]
    for cat in cat_order:
        if cat not in categories: continue
        d = categories[cat]
        cat_stats.append({
            "category": cat,
            "won": d["won"], "lost": d["lost"], "total": d["total"],
            "win_rate": round(d["won"]/d["total"]*100,1) if d["total"] else 0,
            "profit": round(d["profit"],2),
            "roi": round((d["profit"]/d["total"])*100,2) if d["total"] else 0,
            "avg_odds": round(d["odds_sum"]/d["total"],2) if d["total"] else 0,
        })

    # Recent resolved picks (last 25)
    recent = sorted([p for p in filtered], key=lambda x: x.get("tracked_at",""), reverse=True)[:25]

    # By confidence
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
        "overview": {
            "total_picks": len(filtered),
            "resolved": total_resolved,
            "pending": len(pending),
            "won": len(won),
            "lost": len(lost),
            "win_rate": win_rate,
            "profit_units": profit,
            "roi": roi,
            "avg_odds": avg_odds,
        },
        "by_category": cat_stats,
        "by_confidence": [{
            "confidence": c,
            "won": d["won"], "lost": d["lost"], "total": d["total"],
            "win_rate": round(d["won"]/d["total"]*100,1) if d["total"] else 0,
            "profit": round(d["profit"],2),
        } for c,d in conf_stats.items()],
        "recent": recent,
    })


# =============================================================
# AUTO TICKETS — Generate multiple strategy tickets daily
# =============================================================
@app.route("/api/tickets/auto-generate", methods=["POST"])
def auto_generate_tickets():
    """REGLAS GANADORAS: Analiza TODAS las ligas top, calcula prob real Over 2.5, genera tickets max 2 patas"""
    headers = {"x-apisports-key": FOOTBALL_API_KEY}
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    data = load_tickets()

    # Top leagues only
    top_leagues = {
        "La Liga": 140, "Premier League": 39, "Serie A": 135,
        "Bundesliga": 78, "Ligue 1": 61, "Liga MX": 262,
        "Champions League": 2, "Copa del Rey": 143,
        "Copa Italia": 137, "Carabao Cup": 48,
    }

    # Step 1: Get all upcoming fixtures from top leagues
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

    # Remove duplicates by fixture id
    seen_ids = set()
    unique = []
    for f in all_fixtures:
        fid = f.get("fixture",{}).get("id")
        if fid and fid not in seen_ids:
            seen_ids.add(fid)
            unique.append(f)
    all_fixtures = unique

    # Step 2: Analyze each fixture for Over 2.5
    analyzed = []
    for fix in all_fixtures[:15]:  # Max 15 to save API calls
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

        hfix = _get_team_fixtures(home_id, 7)
        afix = _get_team_fixtures(away_id, 7)
        if not hfix or not afix:
            continue

        # Calculate Over 2.5 stats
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

        # Over 2.5 rate from each team's matches
        h_over25 = sum(1 for s,c in zip(h_goals,h_conceded) if s+c > 2.5)
        a_over25 = sum(1 for s,c in zip(a_goals,a_conceded) if s+c > 2.5)
        over25_pct = round((h_over25 + a_over25) / (hn + an) * 100) if (hn+an) > 0 else 0

        # H2H check
        h2h_data = _get_h2h(home_id, away_id)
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

        # Combined probability — weighted: form 60%, H2H 40%
        if h2h_total >= 2:
            combined_prob = round(over25_pct * 0.6 + h2h_over25_pct * 0.4)
        else:
            combined_prob = over25_pct

        # Risk assessment
        if combined_prob >= 75:
            risk = "bajo"
            risk_color = "#22c55e"
            risk_label = "SEGURO"
        elif combined_prob >= 55:
            risk = "medio"
            risk_color = "#eab308"
            risk_label = "MEDIO"
        else:
            risk = "alto"
            risk_color = "#ef4444"
            risk_label = "RIESGO"

        # Estimated decimal odds for Over 2.5 based on probability
        est_odds = round(1 / (combined_prob / 100) * 0.92, 2) if combined_prob > 0 else 2.0  # 8% margin
        est_odds = max(est_odds, 1.10)

        analyzed.append({
            "match": f"{home_name} vs {away_name}",
            "home": home_name, "away": away_name,
            "home_logo": home_logo, "away_logo": away_logo,
            "league": league_name,
            "time": match_time,
            "over25_pct": over25_pct,
            "h2h_over25_pct": h2h_over25_pct,
            "h2h_games": h2h_total,
            "h2h_avg_goals": h2h_avg_goals,
            "combined_prob": combined_prob,
            "total_expected": round(total_expected, 2),
            "h_avg": round(h_avg, 2), "a_avg": round(a_avg, 2),
            "h_conc_avg": round(h_conc_avg, 2), "a_conc_avg": round(a_conc_avg, 2),
            "risk": risk, "risk_color": risk_color, "risk_label": risk_label,
            "est_odds": est_odds,
            "reasoning": f"Goles esperados: {round(total_expected,1)} ({round(h_avg,1)}+{round(a_avg,1)}). "
                         f"Over 2.5 en {over25_pct}% de partidos recientes. "
                         f"{'H2H: ' + str(h2h_over25) + '/' + str(h2h_total) + ' Over 2.5 (' + str(h2h_over25_pct) + '%). ' if h2h_total > 0 else ''}"
                         f"Prob combinada: {combined_prob}%.",
        })

    # Sort by combined probability
    analyzed.sort(key=lambda x: x["combined_prob"], reverse=True)

    # Only keep matches with Over 2.5 probability >= 55%
    strong_picks = [m for m in analyzed if m["combined_prob"] >= 55]

    generated = []

    # Ticket 1: SINGLE SEGURO — el mejor Over 2.5
    if strong_picks:
        best = strong_picks[0]
        pick_data = {
            "pick": f"Over 2.5 - {best['match']}",
            "match": best["match"], "home": best["home"], "away": best["away"],
            "sport": "futbol", "odds_decimal": best["est_odds"],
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

    # Ticket 2: PARLAY 2 — los 2 mejores Over 2.5 de DIFERENTES ligas
    if len(strong_picks) >= 2:
        # Diversify by league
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
                "sport": "futbol", "odds_decimal": best["est_odds"],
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

    # Save tickets
    for t in generated:
        t["id"] = len(data["tickets"]) + 1
        data["tickets"].append(t)
    save_tickets(data)

    return jsonify({
        "generated": len(generated),
        "tickets": generated,
        "analysis": analyzed[:8],
        "matches_analyzed": len(analyzed),
        "strong_picks": len(strong_picks),
    })


@app.route("/api/tickets/auto-generate-league", methods=["POST"])
def auto_generate_league_tickets():
    """Generate tickets for a specific league's games today"""
    league_id = request.json.get("league_id") if request.json else None
    league_name = request.json.get("league_name", "Liga") if request.json else "Liga"
    max_legs = int(request.json.get("max_legs", 4)) if request.json else 4
    
    if not league_id:
        return jsonify({"error": "Falta league_id"}), 400
    
    headers = {"x-apisports-key": FOOTBALL_API_KEY}
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    day_after = (now + timedelta(days=2)).strftime("%Y-%m-%d")
    data = load_tickets()

    # Get fixtures for today, tomorrow and day after for this league
    # Try both season 2025 and 2026 since Copa del Rey etc use calendar year
    try:
        fixtures = []
        for check_date in [today, tomorrow, day_after]:
            for season in [2025, 2026]:
                resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
                    headers=headers, params={"date": check_date, "league": league_id, "season": season}, timeout=15)
                track_api("sports_api")
                if resp.status_code == 200:
                    new_fixes = resp.json().get("response", [])
                    # Avoid duplicates by fixture id
                    existing_ids = {f.get("fixture",{}).get("id") for f in fixtures}
                    for f in new_fixes:
                        if f.get("fixture",{}).get("id") not in existing_ids:
                            fixtures.append(f)
                # Count only upcoming (not started) fixtures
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
    
    # Analyze each fixture
    analyzed = []
    for fix in upcoming[:10]:
        home_id = fix.get("teams",{}).get("home",{}).get("id")
        away_id = fix.get("teams",{}).get("away",{}).get("id")
        home_name = fix.get("teams",{}).get("home",{}).get("name","")
        away_name = fix.get("teams",{}).get("away",{}).get("name","")
        match_time = fix.get("fixture",{}).get("date","")
        
        if not home_id or not away_id:
            continue
        
        hfix = _get_team_fixtures(home_id, 5)
        afix = _get_team_fixtures(away_id, 5)
        if not hfix or not afix:
            continue
        
        # Calculate stats
        h_goals, a_goals, h_conceded, a_conceded = [], [], [], []
        h_btts, a_btts = 0, 0
        
        for f in hfix:
            g = f.get("goals",{})
            t = f.get("teams",{})
            is_home = t.get("home",{}).get("id") == home_id
            scored = (g.get("home",0) or 0) if is_home else (g.get("away",0) or 0)
            conc = (g.get("away",0) or 0) if is_home else (g.get("home",0) or 0)
            h_goals.append(scored)
            h_conceded.append(conc)
            if scored > 0 and conc > 0: h_btts += 1
        
        for f in afix:
            g = f.get("goals",{})
            t = f.get("teams",{})
            is_home = t.get("home",{}).get("id") == away_id
            scored = (g.get("home",0) or 0) if is_home else (g.get("away",0) or 0)
            conc = (g.get("away",0) or 0) if is_home else (g.get("home",0) or 0)
            a_goals.append(scored)
            a_conceded.append(conc)
            if scored > 0 and conc > 0: a_btts += 1
        
        hn, an = len(hfix), len(afix)
        h_avg = sum(h_goals)/hn if h_goals else 0
        a_avg = sum(a_goals)/an if a_goals else 0
        total_expected = h_avg + a_avg
        
        h_over25 = sum(1 for s,c in zip(h_goals,h_conceded) if s+c > 2.5)
        a_over25 = sum(1 for s,c in zip(a_goals,a_conceded) if s+c > 2.5)
        over25_pct = round((h_over25 + a_over25) / (hn + an) * 100) if (hn+an) > 0 else 0
        
        btts_pct = round((h_btts + a_btts) / (hn + an) * 100) if (hn+an) > 0 else 0
        
        # Determine best pick for this match
        # Ganador
        h_wins = sum(1 for f in hfix if f.get("teams",{}).get("home" if f.get("teams",{}).get("home",{}).get("id") == home_id else "away",{}).get("winner"))
        a_wins = sum(1 for f in afix if f.get("teams",{}).get("home" if f.get("teams",{}).get("home",{}).get("id") == away_id else "away",{}).get("winner"))
        h_win_pct = round(h_wins / hn * 100) if hn > 0 else 0
        a_win_pct = round(a_wins / an * 100) if an > 0 else 0
        
        analyzed.append({
            "match": f"{home_name} vs {away_name}",
            "home": home_name,
            "away": away_name,
            "time": match_time,
            "over25_pct": over25_pct,
            "btts_pct": btts_pct,
            "total_expected": round(total_expected, 2),
            "h_avg": round(h_avg, 2),
            "a_avg": round(a_avg, 2),
            "h_win_pct": h_win_pct,
            "a_win_pct": a_win_pct,
        })
    
    if len(analyzed) < 2:
        return jsonify({"error": f"No se pudieron analizar suficientes partidos de {league_name}"}), 400
    
    generated = []

    # ===== REGLAS GANADORAS (basadas en historial real) =====
    # Over 2.5: 100% hit rate en Copa del Rey, 66.7% en Liga — UNICO MERCADO
    # BTTS: 0% hit rate — ELIMINADO
    # Ganador parlay: 0% hit rate — ELIMINADO
    # MIX: 0% hit rate — ELIMINADO
    # Max 2 patas por ticket — parlays 3+ no pegan
    # Stakes: $50-75 por ticket (Kelly 3.6%)

    # Solo Over 2.5 Goles
    goles_picks = []
    for m in analyzed:
        if m["over25_pct"] >= 65 and m["total_expected"] >= 2.5:
            goles_picks.append({
                "pick": f"Over 2.5 - {m['match']}",
                "match": m["match"], "home": m["home"], "away": m["away"],
                "sport": "futbol", "odds_decimal": round(1 + (100 - m["over25_pct"]) / 100 * 2, 2),
                "confidence_score": m["over25_pct"], "confidence": "alta" if m["over25_pct"] >= 75 else "media",
                "start_time": m["time"], "category": "goles",
                "detail": f"Expected {m['total_expected']} goles ({m['h_avg']} + {m['a_avg']}), Over 2.5 en {m['over25_pct']}% de partidos",
            })

    goles_picks.sort(key=lambda x: x["confidence_score"], reverse=True)

    # Ticket 1: SINGLE OVER — el mejor Over 2.5 solo (mayor probabilidad)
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

    # Ticket 2: PARLAY 2 OVER — los 2 mejores Over 2.5 (max 2 patas)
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

    # NO SE GENERA: BTTS (0% hit rate), Ganador parlay (0%), MIX (0%)
    
    if not generated:
        return jsonify({"error": f"No se pudieron generar tickets para {league_name}. Datos insuficientes."}), 400
    
    for t in generated:
        t["id"] = len(data["tickets"]) + 1
        data["tickets"].append(t)
    
    save_tickets(data)
    return jsonify({"generated": len(generated), "league": league_name, "tickets": generated})


# =============================================================
# TRACKER DE ACIERTOS + ROI + KELLY
# =============================================================
@app.route("/api/stats/tracker")
def stats_tracker():
    """Analyze ticket history for hit rates by sport, confidence, strategy"""
    data = load_tickets()
    tickets = data.get("tickets", [])
    if not tickets:
        return jsonify({"error": "No hay tickets en el historial"})

    # Overall stats
    total = len(tickets)
    won = [t for t in tickets if t.get("status") == "won"]
    lost = [t for t in tickets if t.get("status") == "lost"]
    pending = [t for t in tickets if t.get("status") == "pending"]

    # Analyze individual picks across all tickets
    all_picks = []
    for t in tickets:
        for p in t.get("picks", []):
            all_picks.append({
                "sport": p.get("sport", ""),
                "pick": p.get("pick", ""),
                "match": p.get("match", ""),
                "odds": p.get("odds_decimal", 0),
                "probability": p.get("probability", p.get("confidence_score", 0)),
                "confidence": p.get("confidence", ""),
                "ticket_status": t.get("status", "pending"),
                "ticket_id": t.get("id"),
                "strategy": t.get("strategy", "manual")
            })

    # Hit rate by sport
    by_sport = {}
    for p in all_picks:
        s = p["sport"] or "otro"
        if s not in by_sport:
            by_sport[s] = {"total": 0, "won": 0, "lost": 0, "pending": 0, "total_odds": 0}
        by_sport[s]["total"] += 1
        by_sport[s]["total_odds"] += p["odds"]
        if p["ticket_status"] == "won":
            by_sport[s]["won"] += 1
        elif p["ticket_status"] == "lost":
            by_sport[s]["lost"] += 1
        else:
            by_sport[s]["pending"] += 1

    for s in by_sport:
        d = by_sport[s]
        resolved = d["won"] + d["lost"]
        d["hit_rate"] = round(d["won"] / resolved * 100, 1) if resolved else 0
        d["avg_odds"] = round(d["total_odds"] / d["total"], 2) if d["total"] else 0

    # Hit rate by confidence level
    by_confidence = {}
    for p in all_picks:
        c = p["confidence"] or "sin_conf"
        if c not in by_confidence:
            by_confidence[c] = {"total": 0, "won": 0, "lost": 0, "pending": 0}
        by_confidence[c]["total"] += 1
        if p["ticket_status"] == "won":
            by_confidence[c]["won"] += 1
        elif p["ticket_status"] == "lost":
            by_confidence[c]["lost"] += 1
        else:
            by_confidence[c]["pending"] += 1
    for c in by_confidence:
        d = by_confidence[c]
        resolved = d["won"] + d["lost"]
        d["hit_rate"] = round(d["won"] / resolved * 100, 1) if resolved else 0

    # Hit rate by strategy
    by_strategy = {}
    for t in tickets:
        st = t.get("strategy", "MANUAL")
        if st not in by_strategy:
            by_strategy[st] = {"total": 0, "won": 0, "lost": 0, "pending": 0, "total_bet": 0, "total_payout": 0}
        by_strategy[st]["total"] += 1
        by_strategy[st]["total_bet"] += t.get("amount", 100)
        if t.get("status") == "won":
            by_strategy[st]["won"] += 1
            by_strategy[st]["total_payout"] += t.get("payout", 0)
        elif t.get("status") == "lost":
            by_strategy[st]["lost"] += 1
    for st in by_strategy:
        d = by_strategy[st]
        resolved = d["won"] + d["lost"]
        d["hit_rate"] = round(d["won"] / resolved * 100, 1) if resolved else 0
        d["roi"] = round((d["total_payout"] - d["total_bet"]) / d["total_bet"] * 100, 1) if d["total_bet"] else 0

    # ROI calculation
    total_bet = sum(t.get("amount", 100) for t in tickets if t.get("status") in ("won", "lost"))
    total_payout = sum(t.get("payout", 0) for t in tickets if t.get("status") == "won")
    roi = round((total_payout - total_bet) / total_bet * 100, 1) if total_bet else 0

    # Kelly Criterion for next bets — based on historical hit rate
    resolved_tickets = [t for t in tickets if t.get("status") in ("won", "lost")]
    win_rate = len(won) / len(resolved_tickets) if resolved_tickets else 0.5
    avg_odds = sum(t.get("combined_odds", 1) for t in tickets) / len(tickets) if tickets else 1.5
    # Kelly = (bp - q) / b where b = odds-1, p = win_rate, q = 1-p
    b = avg_odds - 1
    kelly_pct = round(max(0, (b * win_rate - (1 - win_rate)) / b) * 100, 1) if b > 0 else 0

    return jsonify({
        "overview": {
            "total_tickets": total,
            "won": len(won),
            "lost": len(lost),
            "pending": len(pending),
            "hit_rate": round(len(won) / (len(won) + len(lost)) * 100, 1) if (len(won) + len(lost)) else 0,
            "total_picks": len(all_picks),
            "total_bet": total_bet,
            "total_payout": total_payout,
            "roi": roi,
            "net_profit": round(total_payout - total_bet, 2)
        },
        "by_sport": by_sport,
        "by_confidence": by_confidence,
        "by_strategy": by_strategy,
        "kelly": {
            "win_rate": round(win_rate * 100, 1),
            "avg_odds": round(avg_odds, 2),
            "kelly_pct": kelly_pct,
            "recommended_bet": round(kelly_pct / 100 * data.get("budget", 100), 2),
            "note": "Kelly sugiere apostar este % de tu bankroll por ticket"
        }
    })


# =============================================================
# NBA RANKINGS DEFENSIVOS
# =============================================================
@app.route("/api/nba/rankings/defensive")
def nba_defensive_rankings():
    cache_key = "nba_def_rankings"
    cached = get_cached(cache_key, CACHE_TTL_STANDINGS)
    if cached:
        return jsonify(cached)
    try:
        # Use The Odds API scores (completed games) to calculate PPG
        resp = requests.get(f"{ODDS_API_BASE}/sports/basketball_nba/scores",
            params={"apiKey": ODDS_API_KEY, "daysFrom": 3}, timeout=15)
        track_api("odds_api")
        if resp.status_code != 200:
            return jsonify({"error": "No se pudo obtener scores NBA"}), 500
        games = resp.json()
        # Aggregate points per team
        team_stats = {}
        for g in games:
            if not g.get("completed"):
                continue
            scores = g.get("scores", [])
            if not scores or len(scores) < 2:
                continue
            # scores is a list of {name, score}
            home_name = g.get("home_team", "")
            away_name = g.get("away_team", "")
            home_score = None
            away_score = None
            for sc in scores:
                if sc.get("name") == home_name:
                    home_score = int(sc.get("score", 0) or 0)
                elif sc.get("name") == away_name:
                    away_score = int(sc.get("score", 0) or 0)
            if home_score is None or away_score is None or home_score == 0:
                continue
            # Home team stats
            if home_name not in team_stats:
                team_stats[home_name] = {"scored": [], "allowed": [], "wins": 0, "losses": 0}
            team_stats[home_name]["scored"].append(home_score)
            team_stats[home_name]["allowed"].append(away_score)
            if home_score > away_score:
                team_stats[home_name]["wins"] += 1
            else:
                team_stats[home_name]["losses"] += 1
            # Away team stats
            if away_name not in team_stats:
                team_stats[away_name] = {"scored": [], "allowed": [], "wins": 0, "losses": 0}
            team_stats[away_name]["scored"].append(away_score)
            team_stats[away_name]["allowed"].append(home_score)
            if away_score > home_score:
                team_stats[away_name]["wins"] += 1
            else:
                team_stats[away_name]["losses"] += 1
        if not team_stats:
            return jsonify({"error": "No hay resultados recientes de NBA"})
        teams = []
        total_pts_allowed = 0
        for name, st in team_stats.items():
            gp = len(st["scored"])
            ppg_scored = round(sum(st["scored"]) / gp, 1) if gp else 0
            ppg_allowed = round(sum(st["allowed"]) / gp, 1) if gp else 0
            teams.append({
                "name": name,
                "logo": "",
                "games": gp,
                "wins": st["wins"],
                "losses": st["losses"],
                "ppg_scored": ppg_scored,
                "ppg_allowed": ppg_allowed,
                "pts_diff": round(ppg_scored - ppg_allowed, 1)
            })
            total_pts_allowed += ppg_allowed
        count = len(teams)
        teams.sort(key=lambda x: x["ppg_allowed"])
        for i, t in enumerate(teams):
            t["rank"] = i + 1
        league_avg = round(total_pts_allowed / count, 1) if count else 0
        best = teams[0] if teams else None
        worst = teams[-1] if teams else None
        result = {
            "teams": teams,
            "league_avg": league_avg,
            "best": best,
            "worst": worst,
            "count": count,
            "source": "The Odds API (últimos 3 días)"
        }
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =============================================================
# PLAYER PROPS — Goleador, Puntos, Asistencias, etc.
# =============================================================
PROP_MARKETS = {
    "nba": {
        "player_points": "Puntos",
        "player_rebounds": "Rebotes",
        "player_assists": "Asistencias",
        "player_threes": "Triples",
    },
    "nfl": {
        "player_pass_tds": "TDs Pase",
        "player_rush_yds": "Yds Carrera",
        "player_reception_yds": "Yds Recepcion",
        "player_anytime_td": "Anota TD",
    },
    "nhl": {
        "player_points": "Puntos",
        "player_shots_on_goal": "Tiros a Gol",
        "player_assists": "Asistencias",
    },
}
PROP_MARKETS_FUTBOL = {
    "player_goal_scorer_anytime": "Anota Gol",
    "player_shots_on_target": "Tiros a Puerta",
    "player_assists": "Asistencias",
}
FUTBOL_ODDS_SPORTS = ["soccer_epl", "soccer_spain_la_liga", "soccer_italy_serie_a",
    "soccer_germany_bundesliga", "soccer_france_ligue_one", "soccer_usa_mls", "soccer_mexico_ligamx",
    "soccer_uefa_champs_league", "soccer_spain_copa_del_rey"]


@app.route("/api/props/events/<sport>")
def get_props_events(sport):
    """Get upcoming events that have player props available"""
    cache_key = f"props_events_{sport}"
    cached = get_cached(cache_key, CACHE_TTL_ODDS)
    if cached:
        return jsonify(cached)

    try:
        if sport == "futbol":
            # Get events from multiple soccer leagues
            all_events = []
            for sk in FUTBOL_ODDS_SPORTS[:4]:  # Limit to save API calls
                resp = requests.get(f"{ODDS_API_BASE}/sports/{sk}/events",
                    params={"apiKey": ODDS_API_KEY}, timeout=10)
                track_api("odds_api")
                if resp.status_code == 200:
                    events = resp.json()
                    for e in events:
                        e["sport_key"] = sk
                    all_events.extend(events[:5])
            events = all_events
        else:
            odds_sport = SPORTS.get(sport)
            if not odds_sport:
                return jsonify({"error": f"Deporte '{sport}' no soportado"}), 400
            resp = requests.get(f"{ODDS_API_BASE}/sports/{odds_sport}/events",
                params={"apiKey": ODDS_API_KEY}, timeout=10)
            track_api("odds_api")
            if resp.status_code != 200:
                return jsonify({"error": "No se pudieron obtener eventos"}), 500
            events = resp.json()

        # Filter only future events
        now = datetime.now(timezone.utc).isoformat()
        upcoming = [e for e in events if e.get("commence_time", "") > now]
        upcoming.sort(key=lambda x: x.get("commence_time", ""))

        result = [{
            "id": e["id"],
            "home": e.get("home_team", ""),
            "away": e.get("away_team", ""),
            "time": e.get("commence_time", ""),
            "sport_key": e.get("sport_key", SPORTS.get(sport, "")),
            "sport_title": e.get("sport_title", sport.upper()),
        } for e in upcoming[:15]]

        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/props/event/<sport>/<event_id>")
def get_event_props(sport, event_id):
    """Get player props for a specific event"""
    cache_key = f"props_{sport}_{event_id}"
    cached = get_cached(cache_key, CACHE_TTL_ODDS)
    if cached:
        return jsonify(cached)

    try:
        if sport == "futbol":
            markets_dict = PROP_MARKETS_FUTBOL
            # Need to find which sport_key this event belongs to
            sport_key = request.args.get("sport_key", "soccer_epl")
        else:
            markets_dict = PROP_MARKETS.get(sport, {})
            sport_key = SPORTS.get(sport)

        if not markets_dict or not sport_key:
            return jsonify({"error": "Deporte no soportado para props"}), 400

        market_keys = ",".join(markets_dict.keys())
        resp = requests.get(f"{ODDS_API_BASE}/sports/{sport_key}/events/{event_id}/odds",
            params={"apiKey": ODDS_API_KEY, "regions": "us", "markets": market_keys,
                     "oddsFormat": "american"}, timeout=15)
        track_api("odds_api")

        if resp.status_code != 200:
            return jsonify({"error": "No hay props disponibles"}), 404

        data = resp.json()
        bookmakers = data.get("bookmakers", [])

        # Aggregate best odds per player per market
        props_by_market = {}
        for bk in bookmakers:
            bk_name = bk.get("title", bk.get("key", ""))
            for mkt in bk.get("markets", []):
                mkt_key = mkt.get("key", "")
                mkt_label = markets_dict.get(mkt_key, mkt_key)
                if mkt_key not in props_by_market:
                    props_by_market[mkt_key] = {"label": mkt_label, "players": {}}

                for outcome in mkt.get("outcomes", []):
                    player = outcome.get("description", "Unknown")
                    name = outcome.get("name", "")  # Over/Under or Yes/No
                    price = outcome.get("price", 0)
                    point = outcome.get("point")

                    player_key = f"{player}_{name}_{point}"
                    if player_key not in props_by_market[mkt_key]["players"]:
                        props_by_market[mkt_key]["players"][player_key] = {
                            "player": player,
                            "type": name,
                            "line": point,
                            "best_odds": price,
                            "best_book": bk_name,
                            "odds_count": 1,
                        }
                    else:
                        existing = props_by_market[mkt_key]["players"][player_key]
                        existing["odds_count"] += 1
                        # Keep best odds (highest for Over/Yes, lowest absolute for Under)
                        if name in ("Over", "Yes"):
                            if price > existing["best_odds"]:
                                existing["best_odds"] = price
                                existing["best_book"] = bk_name
                        else:
                            if price > existing["best_odds"]:
                                existing["best_odds"] = price
                                existing["best_book"] = bk_name

        # Format response
        result_markets = []
        for mkt_key, mkt_data in props_by_market.items():
            players_list = sorted(mkt_data["players"].values(),
                key=lambda x: (x["player"], x["type"]))
            # Group by player
            grouped = {}
            for p in players_list:
                if p["player"] not in grouped:
                    grouped[p["player"]] = {"player": p["player"], "lines": []}
                grouped[p["player"]]["lines"].append({
                    "type": p["type"],
                    "line": p["line"],
                    "odds": p["best_odds"],
                    "book": p["best_book"],
                    "books_count": p["odds_count"],
                })

            result_markets.append({
                "market": mkt_key,
                "label": mkt_data["label"],
                "players": list(grouped.values()),
            })

        result = {
            "event": {
                "id": event_id,
                "home": data.get("home_team", ""),
                "away": data.get("away_team", ""),
                "time": data.get("commence_time", ""),
            },
            "markets": result_markets,
            "bookmakers_count": len(bookmakers),
        }
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =============================================================
# AUTO-GENERATE PLAYER PROP TICKETS
# =============================================================
@app.route("/api/props/auto-ticket/<sport>")
def auto_generate_prop_tickets(sport):
    """Analyze all props and generate 3 tickets: safe, medium, risky"""
    cache_key = f"prop_tickets_{sport}"
    cached = get_cached(cache_key, CACHE_TTL_ANALYSIS)
    if cached:
        return jsonify(cached)

    try:
        if sport == "futbol":
            markets_dict = PROP_MARKETS_FUTBOL
            odds_sports = FUTBOL_ODDS_SPORTS[:3]
        else:
            markets_dict = PROP_MARKETS.get(sport, {})
            odds_sport = SPORTS.get(sport)
            if not odds_sport:
                return jsonify({"error": f"Deporte '{sport}' no soportado"}), 400
            odds_sports = [odds_sport]

        # Step 1: Get upcoming events
        all_events = []
        for sk in odds_sports:
            resp = requests.get(f"{ODDS_API_BASE}/sports/{sk}/events",
                params={"apiKey": ODDS_API_KEY}, timeout=10)
            track_api("odds_api")
            if resp.status_code == 200:
                events = resp.json()
                now = datetime.now(timezone.utc).isoformat()
                for e in events:
                    if e.get("commence_time", "") > now:
                        e["sport_key"] = sk
                        all_events.append(e)

        all_events.sort(key=lambda x: x.get("commence_time", ""))
        all_events = all_events[:8]  # Max 8 games to save API calls

        if not all_events:
            return jsonify({"error": "No hay eventos disponibles"}), 404

        # Step 2: Get props for each event, find best value
        all_props = []
        for event in all_events:
            eid = event["id"]
            sk = event.get("sport_key", odds_sports[0])
            market_keys = ",".join(markets_dict.keys())

            resp = requests.get(f"{ODDS_API_BASE}/sports/{sk}/events/{eid}/odds",
                params={"apiKey": ODDS_API_KEY, "regions": "us",
                         "markets": market_keys, "oddsFormat": "american"}, timeout=15)
            track_api("odds_api")

            if resp.status_code != 200:
                continue

            data = resp.json()
            bookmakers = data.get("bookmakers", [])
            home = data.get("home_team", event.get("home_team", ""))
            away = data.get("away_team", event.get("away_team", ""))
            match_time = data.get("commence_time", event.get("commence_time", ""))

            # Collect all Over props with their consensus
            for bk in bookmakers:
                bk_name = bk.get("title", bk.get("key", ""))
                for mkt in bk.get("markets", []):
                    mkt_key = mkt.get("key", "")
                    mkt_label = markets_dict.get(mkt_key, mkt_key)

                    for outcome in mkt.get("outcomes", []):
                        if outcome.get("name") not in ("Over", "Yes"):
                            continue

                        player = outcome.get("description", "")
                        price = outcome.get("price", 0)
                        point = outcome.get("point")

                        if not player or price == 0:
                            continue

                        # Find this prop in our collection
                        prop_id = f"{player}_{mkt_key}_{point}"
                        existing = None
                        for p in all_props:
                            if p["id"] == prop_id:
                                existing = p
                                break

                        if existing:
                            existing["books"].append({"book": bk_name, "odds": price})
                            if price > existing["best_odds"]:
                                existing["best_odds"] = price
                                existing["best_book"] = bk_name
                        else:
                            all_props.append({
                                "id": prop_id,
                                "player": player,
                                "market": mkt_label,
                                "market_key": mkt_key,
                                "line": point,
                                "best_odds": price,
                                "best_book": bk_name,
                                "match": f"{home} vs {away}",
                                "home": home,
                                "away": away,
                                "time": match_time,
                                "books": [{"book": bk_name, "odds": price}],
                            })

        if not all_props:
            return jsonify({"error": "No hay props disponibles"}), 404

        # Step 3: Score each prop for ticket selection
        for p in all_props:
            books_count = len(p["books"])
            odds = p["best_odds"]

            # Value score: more books = more consensus, slight minus odds = good value
            # Sweet spot: odds between -150 and +110 with 3+ books
            if -130 <= odds <= -100:
                odds_score = 90  # Sweet spot — slight favorite
            elif -150 <= odds < -130:
                odds_score = 75  # Still good
            elif 100 <= odds <= 120:
                odds_score = 80  # Plus money but reasonable
            elif 120 < odds <= 150:
                odds_score = 65  # Risky but value
            elif odds < -150:
                odds_score = 50  # Too juiced
            else:
                odds_score = 40  # Long shot

            consensus_score = min(books_count * 15, 60)  # More books = better
            p["value_score"] = odds_score + consensus_score
            p["books_count"] = books_count

            # Classify
            if odds <= -110 and books_count >= 3:
                p["tier"] = "seguro"
            elif -150 <= odds <= 120 and books_count >= 2:
                p["tier"] = "medio"
            else:
                p["tier"] = "riesgo"

        # Step 4: Build 3 tickets
        # Sort by value score
        all_props.sort(key=lambda x: x["value_score"], reverse=True)

        safe_picks = [p for p in all_props if p["tier"] == "seguro"][:3]
        medium_picks = sorted([p for p in all_props if p["value_score"] >= 70],
            key=lambda x: x["value_score"], reverse=True)
        risky_picks = sorted([p for p in all_props if 100 <= p["best_odds"] <= 200],
            key=lambda x: x["best_odds"], reverse=True)

        # Ensure variety — no two picks from same game in safe ticket
        def diversify(picks, max_picks=3):
            result = []
            seen_matches = set()
            for p in picks:
                if p["match"] not in seen_matches and len(result) < max_picks:
                    result.append(p)
                    seen_matches.add(p["match"])
            # Fill remaining from same matches if needed
            if len(result) < max_picks:
                for p in picks:
                    if p not in result and len(result) < max_picks:
                        result.append(p)
            return result

        safe_ticket = diversify(safe_picks, 2)
        medium_ticket = diversify(medium_picks, 3)
        risky_ticket = diversify(risky_picks + medium_picks, 4)

        def _odds_to_prob(american_odds):
            """Convert American odds to implied probability %"""
            if american_odds < 0:
                return round(abs(american_odds) / (abs(american_odds) + 100) * 100, 1)
            else:
                return round(100 / (american_odds + 100) * 100, 1)

        def _odds_to_decimal(american_odds):
            if american_odds > 0:
                return round((american_odds / 100) + 1, 2)
            return round((100 / abs(american_odds)) + 1, 2)

        def _calc_real_prob(p):
            """Estimate real probability using consensus across books + margin removal"""
            odds = p["best_odds"]
            books = p["books"]
            # Implied probability from best odds
            implied = _odds_to_prob(odds)
            # Average implied probability across all books (removes some margin)
            all_implied = []
            for b in books:
                all_implied.append(_odds_to_prob(b["odds"]))
            avg_implied = sum(all_implied) / len(all_implied) if all_implied else implied
            # Books have ~5-8% margin built in, so real prob is slightly lower
            # More books agreeing = higher confidence in the line
            margin_adj = 4.5  # Average vig removal
            real_prob = min(max(avg_implied - margin_adj, 10), 90)
            # Consensus bonus: if many books offer similar odds, the line is sharp
            if len(books) >= 6:
                real_prob += 2
            elif len(books) >= 4:
                real_prob += 1
            return round(min(real_prob, 90), 1)

        def _risk_level(prob):
            if prob >= 55:
                return {"level": "bajo", "color": "#22c55e", "label": "SEGURO"}
            elif prob >= 45:
                return {"level": "medio", "color": "#eab308", "label": "MEDIO"}
            else:
                return {"level": "alto", "color": "#ef4444", "label": "RIESGO"}

        def format_pick(p):
            prob = _calc_real_prob(p)
            risk = _risk_level(prob)
            dec_odds = _odds_to_decimal(p["best_odds"])
            return {
                "player": p["player"],
                "market": p["market"],
                "line": p["line"],
                "odds": p["best_odds"],
                "odds_decimal": dec_odds,
                "book": p["best_book"],
                "match": p["match"],
                "time": p["time"],
                "books_count": p["books_count"],
                "value_score": p["value_score"],
                "probability": prob,
                "risk": risk,
            }

        def calc_combined(picks):
            combined = 1.0
            for p in picks:
                combined *= p.get("odds_decimal", _odds_to_decimal(p.get("odds", -110)))
            return round(combined, 2)

        def calc_parlay_prob(formatted_picks):
            prob = 1.0
            for p in formatted_picks:
                prob *= (p["probability"] / 100)
            return round(prob * 100, 1)

        def kelly_bet(prob, decimal_odds, bankroll=343):
            """Kelly criterion: optimal bet size"""
            p = prob / 100
            q = 1 - p
            b = decimal_odds - 1
            if b <= 0:
                return 0
            kelly = (p * b - q) / b
            # Use quarter Kelly for safety
            quarter_kelly = max(kelly * 0.25, 0)
            return min(round(quarter_kelly * bankroll, 0), bankroll * 0.1)

        tickets = []

        if safe_ticket:
            formatted = [format_pick(p) for p in safe_ticket]
            combined = calc_combined(formatted)
            parlay_prob = calc_parlay_prob(formatted)
            suggested = max(kelly_bet(parlay_prob, combined), 20)
            tickets.append({
                "name": "SEGURO",
                "emoji": "🟢",
                "description": "Props de estrellas vs defensas debiles. Alta probabilidad.",
                "picks": formatted,
                "combined_odds": combined,
                "parlay_probability": parlay_prob,
                "potential_100": round(combined * 100, 2),
                "suggested_bet": suggested,
            })

        if medium_ticket:
            formatted = [format_pick(p) for p in medium_ticket]
            combined = calc_combined(formatted)
            parlay_prob = calc_parlay_prob(formatted)
            suggested = max(kelly_bet(parlay_prob, combined), 15)
            tickets.append({
                "name": "VALOR",
                "emoji": "🟡",
                "description": "Balance riesgo/recompensa. Momios parejos con buen valor.",
                "picks": formatted,
                "combined_odds": combined,
                "parlay_probability": parlay_prob,
                "potential_100": round(combined * 100, 2),
                "suggested_bet": suggested,
            })

        if risky_ticket:
            formatted = [format_pick(p) for p in risky_ticket]
            combined = calc_combined(formatted)
            parlay_prob = calc_parlay_prob(formatted)
            suggested = max(kelly_bet(parlay_prob, combined), 10)
            tickets.append({
                "name": "RIESGO",
                "emoji": "🔴",
                "description": "Cuota alta. Props con plus money para retorno grande.",
                "picks": formatted,
                "combined_odds": combined,
                "parlay_probability": parlay_prob,
                "potential_100": round(combined * 100, 2),
                "suggested_bet": suggested,
            })

        result = {
            "sport": sport,
            "tickets": tickets,
            "total_props_analyzed": len(all_props),
            "games_analyzed": len(all_events),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        set_cache(cache_key, result)
        return jsonify(result)

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# =============================================================
# NBA/NFL/NHL TEAM FORM — using The Odds API scores
# =============================================================
@app.route("/api/team/form-us/<sport>/<team_name>")
def get_us_team_form(sport, team_name):
    """Form dashboard for NBA/NFL/NHL teams using The Odds API"""
    if sport not in SPORTS:
        return jsonify({"error": f"Deporte '{sport}' no soportado"}), 400

    cache_key = f"us_form_{sport}_{team_name}"
    cached = get_cached(cache_key, 1800)
    if cached:
        return jsonify(cached)

    try:
        # daysFrom max is 3 on current plan
        resp = requests.get(f"{ODDS_API_BASE}/sports/{SPORTS[sport]}/scores",
            params={"apiKey": ODDS_API_KEY, "daysFrom": 3}, timeout=15)
        track_api("odds_api")
        if resp.status_code != 200:
            return jsonify({"error": "No se pudieron obtener scores"}), 500

        games = resp.json()
        team_lower = team_name.lower().strip()
        matches = []

        # Build common abbreviations/aliases for matching
        team_words = team_lower.split()

        for g in games:
            if not g.get("completed"):
                continue
            home = g.get("home_team", "")
            away = g.get("away_team", "")

            # Check if this team played — multiple matching strategies
            is_home = False
            is_away = False

            home_lower = home.lower()
            away_lower = away.lower()

            # Exact match
            if home_lower == team_lower:
                is_home = True
            elif away_lower == team_lower:
                is_away = True
            # Contains match (e.g. "Pacers" matches "Indiana Pacers")
            elif team_lower in home_lower or home_lower in team_lower:
                is_home = True
            elif team_lower in away_lower or away_lower in team_lower:
                is_away = True
            # Last word match (e.g. "Pacers" in "Indiana Pacers")
            elif any(w in home_lower.split() for w in team_words if len(w) > 3):
                is_home = True
            elif any(w in away_lower.split() for w in team_words if len(w) > 3):
                is_away = True
            else:
                continue

            scores = g.get("scores", [])
            if not scores or len(scores) < 2:
                continue

            home_score, away_score = None, None
            for sc in scores:
                if sc.get("name") == home:
                    home_score = int(sc.get("score", 0) or 0)
                elif sc.get("name") == away:
                    away_score = int(sc.get("score", 0) or 0)

            if home_score is None or away_score is None:
                continue

            team_scored = home_score if is_home else away_score
            team_conceded = away_score if is_home else home_score
            opponent = away if is_home else home

            if team_scored > team_conceded:
                result = "W"
            elif team_scored == team_conceded:
                result = "D"
            else:
                result = "L"

            matches.append({
                "date": g.get("commence_time", ""),
                "opponent": opponent,
                "opponent_logo": "",
                "home_away": "H" if is_home else "A",
                "scored": team_scored,
                "conceded": team_conceded,
                "result": result,
                "league": sport.upper(),
                "league_logo": "",
            })

        if not matches:
            return jsonify({"error": f"No se encontraron partidos de '{team_name}'"}), 404

        # Sort by date descending
        matches.sort(key=lambda x: x["date"], reverse=True)
        matches = matches[:10]

        # Calculate stats
        n = len(matches)
        form_letters = [m["result"] for m in matches]
        goals_scored = [m["scored"] for m in matches]
        goals_conceded = [m["conceded"] for m in matches]
        home_matches = [m for m in matches if m["home_away"] == "H"]
        away_matches = [m for m in matches if m["home_away"] == "A"]

        def safe_avg(lst):
            return round(sum(lst) / len(lst), 2) if lst else 0

        def calc_split(ml):
            if not ml:
                return {"games": 0, "wins": 0, "draws": 0, "losses": 0, "goals_scored": 0,
                        "goals_conceded": 0, "avg_scored": 0, "avg_conceded": 0, "win_pct": 0, "ppg": 0}
            w = sum(1 for m in ml if m["result"] == "W")
            d = sum(1 for m in ml if m["result"] == "D")
            l = sum(1 for m in ml if m["result"] == "L")
            gs = sum(m["scored"] for m in ml)
            gc = sum(m["conceded"] for m in ml)
            gn = len(ml)
            return {
                "games": gn, "wins": w, "draws": d, "losses": l,
                "goals_scored": gs, "goals_conceded": gc,
                "avg_scored": round(gs / gn, 2), "avg_conceded": round(gc / gn, 2),
                "win_pct": round(w / gn * 100), "ppg": round((w * 3 + d) / gn, 2),
            }

        wins = sum(1 for r in form_letters if r == "W")
        draws = sum(1 for r in form_letters if r == "D")
        losses = sum(1 for r in form_letters if r == "L")

        # Trend
        points = [3 if r == "W" else 1 if r == "D" else 0 for r in form_letters]
        recent_5 = points[:5]
        prev_5 = points[5:10] if len(points) >= 10 else points[len(recent_5):]
        recent_ppg = safe_avg(recent_5)
        prev_ppg = safe_avg(prev_5) if prev_5 else recent_ppg

        if recent_ppg > prev_ppg + 0.3:
            trend_dir, trend_icon = "subiendo", "🔥"
        elif recent_ppg < prev_ppg - 0.3:
            trend_dir, trend_icon = "bajando", "📉"
        else:
            trend_dir, trend_icon = "estable", "➡️"

        # Streak
        streak_char = form_letters[0] if form_letters else "?"
        streak_count = 0
        for r in form_letters:
            if r == streak_char:
                streak_count += 1
            else:
                break

        # Chart data (chronological)
        chart_data = []
        for i, m in enumerate(reversed(matches)):
            chart_data.append({
                "game": i + 1,
                "opponent": m["opponent"],
                "result": m["result"],
                "scored": m["scored"],
                "conceded": m["conceded"],
                "points": 3 if m["result"] == "W" else 1 if m["result"] == "D" else 0,
                "home_away": m["home_away"],
                "date": m["date"],
            })

        # Use first match team name for display
        actual_name = team_name
        for g in games:
            if g.get("home_team", "").lower() == team_lower or team_lower in g.get("home_team", "").lower():
                actual_name = g["home_team"]
                break
            if g.get("away_team", "").lower() == team_lower or team_lower in g.get("away_team", "").lower():
                actual_name = g["away_team"]
                break

        result = {
            "team": {"name": actual_name, "logo": "", "id": 0},
            "sport": sport,
            "form": "".join(form_letters[:5]),
            "form_full": "".join(form_letters),
            "matches": matches,
            "stats": {
                "games": n, "wins": wins, "draws": draws, "losses": losses,
                "goals_scored": sum(goals_scored), "goals_conceded": sum(goals_conceded),
                "avg_scored": safe_avg(goals_scored), "avg_conceded": safe_avg(goals_conceded),
                "avg_shots": 0, "avg_shots_on": 0, "avg_corners": 0, "avg_possession": 0,
                "over_25_pct": 0, "clean_sheets": sum(1 for c in goals_conceded if c == 0),
                "failed_to_score": sum(1 for s in goals_scored if s == 0),
                "ppg": round((wins * 3 + draws) / n, 2) if n > 0 else 0,
            },
            "splits": {"home": calc_split(home_matches), "away": calc_split(away_matches)},
            "trend": {
                "direction": trend_dir, "icon": trend_icon,
                "recent_ppg": recent_ppg, "prev_ppg": prev_ppg,
                "recent_avg_goals": safe_avg(goals_scored[:5]),
                "prev_avg_goals": safe_avg(goals_scored[5:10]) if len(goals_scored) >= 10 else None,
                "recent_avg_conceded": safe_avg(goals_conceded[:5]),
                "prev_avg_conceded": safe_avg(goals_conceded[5:10]) if len(goals_conceded) >= 10 else None,
            },
            "chart": chart_data,
        }
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =============================================================
# FOOTBALL TEAM FORM DASHBOARD — Forma, tendencias, home/away splits
# =============================================================
@app.route("/api/team/form/<team_name>")
def get_team_form(team_name):
    """Dashboard completo de forma de un equipo"""
    last_n = int(request.args.get("last", 10))
    cache_key = f"team_form_{team_name}_{last_n}"
    cached = get_cached(cache_key, 1800)  # 30 min cache
    if cached:
        return jsonify(cached)

    team = _search_team(team_name)
    if not team:
        return jsonify({"error": f"Equipo '{team_name}' no encontrado"}), 404

    fixtures = _get_team_fixtures(team["id"], last_n)
    if not fixtures:
        return jsonify({"error": "No hay partidos recientes"}), 404

    team_id = team["id"]
    matches = []
    home_matches = []
    away_matches = []
    form_letters = []
    goals_scored_list = []
    goals_conceded_list = []
    points_list = []  # 3=W, 1=D, 0=L for trend

    for f in fixtures:
        g = f.get("goals", {})
        t = f.get("teams", {})
        fix_info = f.get("fixture", {})
        league_info = f.get("league", {})
        is_home = t.get("home", {}).get("id") == team_id
        scored = (g.get("home", 0) or 0) if is_home else (g.get("away", 0) or 0)
        conceded = (g.get("away", 0) or 0) if is_home else (g.get("home", 0) or 0)
        opponent = t.get("away", {}).get("name", "") if is_home else t.get("home", {}).get("name", "")
        opponent_logo = t.get("away", {}).get("logo", "") if is_home else t.get("home", {}).get("logo", "")

        if scored > conceded:
            result = "W"
            pts = 3
        elif scored == conceded:
            result = "D"
            pts = 1
        else:
            result = "L"
            pts = 0

        match_data = {
            "date": fix_info.get("date", ""),
            "opponent": opponent,
            "opponent_logo": opponent_logo,
            "home_away": "H" if is_home else "A",
            "scored": scored,
            "conceded": conceded,
            "result": result,
            "league": league_info.get("name", ""),
            "league_logo": league_info.get("logo", ""),
        }
        matches.append(match_data)
        form_letters.append(result)
        goals_scored_list.append(scored)
        goals_conceded_list.append(conceded)
        points_list.append(pts)

        if is_home:
            home_matches.append(match_data)
        else:
            away_matches.append(match_data)

    # Get fixture stats for the most recent 5 matches (save API calls)
    shots_list = []
    shots_on_list = []
    corners_list = []
    possession_list = []
    for fix in fixtures[:5]:
        fid = fix.get("fixture", {}).get("id")
        if fid:
            fstats = _get_fixture_stats(fid)
            for s in fstats:
                if s.get("team", {}).get("id") == team_id:
                    stats_data = s.get("statistics", [])
                    sh = _extract_stat(stats_data, "Total Shots")
                    so = _extract_stat(stats_data, "Shots on Goal")
                    co = _extract_stat(stats_data, "Corner Kicks")
                    po = _extract_stat(stats_data, "Ball Possession")
                    if isinstance(sh, (int, float)):
                        shots_list.append(sh)
                    if isinstance(so, (int, float)):
                        shots_on_list.append(so)
                    if isinstance(co, (int, float)):
                        corners_list.append(co)
                    if po and isinstance(po, str) and "%" in po:
                        try:
                            possession_list.append(float(po.replace("%", "")))
                        except:
                            pass
                    elif isinstance(po, (int, float)):
                        possession_list.append(po)

    n = len(matches)

    def safe_avg(lst):
        return round(sum(lst) / len(lst), 2) if lst else 0

    # Home/Away splits
    def calc_split(match_list):
        if not match_list:
            return {"games": 0, "wins": 0, "draws": 0, "losses": 0, "goals_scored": 0,
                    "goals_conceded": 0, "avg_scored": 0, "avg_conceded": 0, "win_pct": 0, "ppg": 0}
        w = sum(1 for m in match_list if m["result"] == "W")
        d = sum(1 for m in match_list if m["result"] == "D")
        l = sum(1 for m in match_list if m["result"] == "L")
        gs = sum(m["scored"] for m in match_list)
        gc = sum(m["conceded"] for m in match_list)
        gn = len(match_list)
        return {
            "games": gn, "wins": w, "draws": d, "losses": l,
            "goals_scored": gs, "goals_conceded": gc,
            "avg_scored": round(gs / gn, 2), "avg_conceded": round(gc / gn, 2),
            "win_pct": round(w / gn * 100), "ppg": round((w * 3 + d) / gn, 2),
        }

    # Trend calculation — compare last 5 vs previous 5
    recent_5 = points_list[:5] if len(points_list) >= 5 else points_list
    prev_5 = points_list[5:10] if len(points_list) >= 10 else points_list[len(recent_5):]
    recent_ppg = safe_avg(recent_5)
    prev_ppg = safe_avg(prev_5) if prev_5 else recent_ppg

    if recent_ppg > prev_ppg + 0.3:
        trend = "subiendo"
        trend_icon = "🔥"
    elif recent_ppg < prev_ppg - 0.3:
        trend = "bajando"
        trend_icon = "📉"
    else:
        trend = "estable"
        trend_icon = "➡️"

    # Goals trend
    recent_goals = goals_scored_list[:5] if len(goals_scored_list) >= 5 else goals_scored_list
    prev_goals = goals_scored_list[5:10] if len(goals_scored_list) >= 10 else []
    recent_conceded = goals_conceded_list[:5] if len(goals_conceded_list) >= 5 else goals_conceded_list
    prev_conceded = goals_conceded_list[5:10] if len(goals_conceded_list) >= 10 else []

    # Over 2.5 rate
    over25_count = sum(1 for s, c in zip(goals_scored_list, goals_conceded_list) if s + c > 2.5)
    over25_pct = round(over25_count / n * 100) if n > 0 else 0

    # Clean sheets
    clean_sheets = sum(1 for c in goals_conceded_list if c == 0)

    # Failed to score
    failed_to_score = sum(1 for s in goals_scored_list if s == 0)

    # Points per game chart data (for trend graph)
    # We want most recent first → reversed for chronological display
    chart_data = []
    for i, m in enumerate(reversed(matches)):
        pts = 3 if m["result"] == "W" else 1 if m["result"] == "D" else 0
        chart_data.append({
            "game": i + 1,
            "opponent": m["opponent"],
            "result": m["result"],
            "scored": m["scored"],
            "conceded": m["conceded"],
            "points": pts,
            "home_away": m["home_away"],
            "date": m["date"],
        })

    result = {
        "team": {
            "name": team["name"],
            "logo": team.get("logo", ""),
            "id": team_id,
        },
        "form": "".join(form_letters[:5]),  # Last 5 as WDLWW
        "form_full": "".join(form_letters),  # All matches
        "matches": matches,
        "stats": {
            "games": n,
            "wins": sum(1 for r in form_letters if r == "W"),
            "draws": sum(1 for r in form_letters if r == "D"),
            "losses": sum(1 for r in form_letters if r == "L"),
            "goals_scored": sum(goals_scored_list),
            "goals_conceded": sum(goals_conceded_list),
            "avg_scored": safe_avg(goals_scored_list),
            "avg_conceded": safe_avg(goals_conceded_list),
            "avg_shots": safe_avg(shots_list),
            "avg_shots_on": safe_avg(shots_on_list),
            "avg_corners": safe_avg(corners_list),
            "avg_possession": safe_avg(possession_list),
            "over_25_pct": over25_pct,
            "clean_sheets": clean_sheets,
            "failed_to_score": failed_to_score,
            "ppg": round((sum(1 for r in form_letters if r == "W") * 3 +
                          sum(1 for r in form_letters if r == "D")) / n, 2) if n > 0 else 0,
        },
        "splits": {
            "home": calc_split(home_matches),
            "away": calc_split(away_matches),
        },
        "trend": {
            "direction": trend,
            "icon": trend_icon,
            "recent_ppg": recent_ppg,
            "prev_ppg": prev_ppg,
            "recent_avg_goals": safe_avg(recent_goals),
            "prev_avg_goals": safe_avg(prev_goals) if prev_goals else None,
            "recent_avg_conceded": safe_avg(recent_conceded),
            "prev_avg_conceded": safe_avg(prev_conceded) if prev_conceded else None,
        },
        "chart": chart_data,
    }

    set_cache(cache_key, result)
    return jsonify(result)


@app.route("/api/team/search/<query>")
def search_teams(query):
    """Search teams by name for the form dashboard"""
    cache_key = f"team_search_list_{query}"
    cached = get_cached(cache_key, 3600)
    if cached:
        return jsonify(cached)

    try:
        search_names = [query]
        normalized = _normalize_team_name(query)
        if normalized != query:
            search_names.append(normalized)

        results = []
        seen = set()
        for sn in search_names:
            resp = requests.get(f"{FOOTBALL_API_BASE}/teams",
                headers={"x-apisports-key": FOOTBALL_API_KEY},
                params={"search": sn}, timeout=10)
            track_api("sports_api")
            if resp.status_code == 200:
                for t in resp.json().get("response", [])[:8]:
                    tid = t["team"]["id"]
                    if tid not in seen:
                        seen.add(tid)
                        results.append({
                            "id": tid,
                            "name": t["team"]["name"],
                            "logo": t["team"].get("logo", ""),
                            "country": t["team"].get("country", ""),
                        })
        set_cache(cache_key, results)
        return jsonify(results)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    # Start background auto-resolver
    resolver = threading.Thread(target=auto_resolve_loop, daemon=True)
    resolver.start()
    print("[BetIQ MX] Auto-resolver iniciado (cada 5 min)")
    app.run(host="0.0.0.0", port=PORT, debug=True)

