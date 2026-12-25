"""Line Movement tracking — detect sharp money by tracking odds changes."""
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
    """Get all games with significant line movement"""
    history = load_odds_history()
    movements = []

    for gk, game_data in history["snapshots"].items():
        odds_list = game_data.get("odds", [])
        if len(odds_list) < 2:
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

        if not moves:
            continue

        # Find the biggest movement
        biggest = max(moves.values(), key=lambda x: abs(x["pct_change"]))

        # Determine if sharp money signal
        is_sharp = abs(biggest["pct_change"]) >= 3  # 3%+ change is significant
        sharp_side = None
        if is_sharp:
            # Odds going DOWN = money coming in on that side
            for key, mv in moves.items():
                if mv["direction"] == "down" and abs(mv["pct_change"]) >= 3:
                    sharp_side = mv["label"]
                    break

        movements.append({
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
        })

    # Sort by biggest movement first
    movements.sort(key=lambda x: abs(x["biggest_move"]["pct_change"]), reverse=True)

    return jsonify({
        "movements": movements,
        "total_games_tracked": len(history["snapshots"]),
        "significant_moves": sum(1 for m in movements if m["is_sharp"]),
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
