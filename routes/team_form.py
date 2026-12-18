"""Team form routes — football and US sports form dashboards."""
from flask import Blueprint, jsonify, request as flask_request
import requests
from config import ODDS_API_KEY, ODDS_API_BASE, SPORTS, FOOTBALL_API_KEY, FOOTBALL_API_BASE
from services.cache import get_cached, set_cache, track_api
from services.football_api import search_team, get_team_fixtures, get_fixture_stats, extract_stat
from utils.helpers import normalize_team_name

bp = Blueprint('team_form', __name__)


@bp.route("/api/team/form/<team_name>")
def get_team_form(team_name):
    last_n = int(flask_request.args.get("last", 10))
    cache_key = f"team_form_{team_name}_{last_n}"
    cached = get_cached(cache_key, 1800)
    if cached: return jsonify(cached)

    team = search_team(team_name)
    if not team: return jsonify({"error": f"Equipo '{team_name}' no encontrado"}), 404

    fixtures = get_team_fixtures(team["id"], last_n)
    if not fixtures: return jsonify({"error": "No hay partidos recientes"}), 404

    team_id = team["id"]
    matches, home_matches, away_matches = [], [], []
    form_letters, goals_scored_list, goals_conceded_list, points_list = [], [], [], []

    for f in fixtures:
        g = f.get("goals", {}); t = f.get("teams", {})
        fix_info = f.get("fixture", {}); league_info = f.get("league", {})
        is_home = t.get("home", {}).get("id") == team_id
        scored = (g.get("home", 0) or 0) if is_home else (g.get("away", 0) or 0)
        conceded = (g.get("away", 0) or 0) if is_home else (g.get("home", 0) or 0)
        opponent = t.get("away", {}).get("name", "") if is_home else t.get("home", {}).get("name", "")
        opponent_logo = t.get("away", {}).get("logo", "") if is_home else t.get("home", {}).get("logo", "")
        if scored > conceded: result, pts = "W", 3
        elif scored == conceded: result, pts = "D", 1
        else: result, pts = "L", 0
        match_data = {"date": fix_info.get("date", ""), "opponent": opponent, "opponent_logo": opponent_logo, "home_away": "H" if is_home else "A", "scored": scored, "conceded": conceded, "result": result, "league": league_info.get("name", ""), "league_logo": league_info.get("logo", "")}
        matches.append(match_data); form_letters.append(result); goals_scored_list.append(scored); goals_conceded_list.append(conceded); points_list.append(pts)
        if is_home: home_matches.append(match_data)
        else: away_matches.append(match_data)

    shots_list, shots_on_list, corners_list, possession_list = [], [], [], []
    for fix in fixtures[:5]:
        fid = fix.get("fixture", {}).get("id")
        if fid:
            fstats = get_fixture_stats(fid)
            for s in fstats:
                if s.get("team", {}).get("id") == team_id:
                    stats_data = s.get("statistics", [])
                    sh = extract_stat(stats_data, "Total Shots")
                    so = extract_stat(stats_data, "Shots on Goal")
                    co = extract_stat(stats_data, "Corner Kicks")
                    po = extract_stat(stats_data, "Ball Possession")
                    if isinstance(sh, (int, float)): shots_list.append(sh)
                    if isinstance(so, (int, float)): shots_on_list.append(so)
                    if isinstance(co, (int, float)): corners_list.append(co)
                    if po and isinstance(po, str) and "%" in po:
                        try: possession_list.append(float(po.replace("%", "")))
                        except: pass
                    elif isinstance(po, (int, float)): possession_list.append(po)

    n = len(matches)
    def safe_avg(lst): return round(sum(lst) / len(lst), 2) if lst else 0

    def calc_split(match_list):
        if not match_list: return {"games": 0, "wins": 0, "draws": 0, "losses": 0, "goals_scored": 0, "goals_conceded": 0, "avg_scored": 0, "avg_conceded": 0, "win_pct": 0, "ppg": 0}
        w = sum(1 for m in match_list if m["result"] == "W"); d = sum(1 for m in match_list if m["result"] == "D"); l = sum(1 for m in match_list if m["result"] == "L")
        gs = sum(m["scored"] for m in match_list); gc = sum(m["conceded"] for m in match_list); gn = len(match_list)
        return {"games": gn, "wins": w, "draws": d, "losses": l, "goals_scored": gs, "goals_conceded": gc, "avg_scored": round(gs / gn, 2), "avg_conceded": round(gc / gn, 2), "win_pct": round(w / gn * 100), "ppg": round((w * 3 + d) / gn, 2)}

    recent_5 = points_list[:5] if len(points_list) >= 5 else points_list
    prev_5 = points_list[5:10] if len(points_list) >= 10 else points_list[len(recent_5):]
    recent_ppg = safe_avg(recent_5); prev_ppg = safe_avg(prev_5) if prev_5 else recent_ppg
    if recent_ppg > prev_ppg + 0.3: trend, trend_icon = "subiendo", "\uD83D\uDD25"
    elif recent_ppg < prev_ppg - 0.3: trend, trend_icon = "bajando", "\uD83D\uDCC9"
    else: trend, trend_icon = "estable", "\u27A1\uFE0F"

    over25_count = sum(1 for s, c in zip(goals_scored_list, goals_conceded_list) if s + c > 2.5)
    chart_data = [{"game": i + 1, "opponent": m["opponent"], "result": m["result"], "scored": m["scored"], "conceded": m["conceded"], "points": 3 if m["result"] == "W" else 1 if m["result"] == "D" else 0, "home_away": m["home_away"], "date": m["date"]} for i, m in enumerate(reversed(matches))]

    result = {
        "team": {"name": team["name"], "logo": team.get("logo", ""), "id": team_id},
        "form": "".join(form_letters[:5]), "form_full": "".join(form_letters),
        "matches": matches,
        "stats": {"games": n, "wins": sum(1 for r in form_letters if r == "W"), "draws": sum(1 for r in form_letters if r == "D"), "losses": sum(1 for r in form_letters if r == "L"), "goals_scored": sum(goals_scored_list), "goals_conceded": sum(goals_conceded_list), "avg_scored": safe_avg(goals_scored_list), "avg_conceded": safe_avg(goals_conceded_list), "avg_shots": safe_avg(shots_list), "avg_shots_on": safe_avg(shots_on_list), "avg_corners": safe_avg(corners_list), "avg_possession": safe_avg(possession_list), "over_25_pct": round(over25_count / n * 100) if n > 0 else 0, "clean_sheets": sum(1 for c in goals_conceded_list if c == 0), "failed_to_score": sum(1 for s in goals_scored_list if s == 0), "ppg": round((sum(1 for r in form_letters if r == "W") * 3 + sum(1 for r in form_letters if r == "D")) / n, 2) if n > 0 else 0},
        "splits": {"home": calc_split(home_matches), "away": calc_split(away_matches)},
        "trend": {"direction": trend, "icon": trend_icon, "recent_ppg": recent_ppg, "prev_ppg": prev_ppg, "recent_avg_goals": safe_avg(goals_scored_list[:5]), "prev_avg_goals": safe_avg(goals_scored_list[5:10]) if len(goals_scored_list) >= 10 else None, "recent_avg_conceded": safe_avg(goals_conceded_list[:5]), "prev_avg_conceded": safe_avg(goals_conceded_list[5:10]) if len(goals_conceded_list) >= 10 else None},
        "chart": chart_data,
    }
    set_cache(cache_key, result)
    return jsonify(result)


@bp.route("/api/team/search/<query>")
def search_teams(query):
    cache_key = f"team_search_list_{query}"
    cached = get_cached(cache_key, 3600)
    if cached: return jsonify(cached)
    try:
        search_names = [query]
        normalized = normalize_team_name(query)
        if normalized != query: search_names.append(normalized)
        results = []; seen = set()
        for sn in search_names:
            resp = requests.get(f"{FOOTBALL_API_BASE}/teams", headers={"x-apisports-key": FOOTBALL_API_KEY}, params={"search": sn}, timeout=10)
            track_api("sports_api")
            if resp.status_code == 200:
                for t in resp.json().get("response", [])[:8]:
                    tid = t["team"]["id"]
                    if tid not in seen:
                        seen.add(tid)
                        results.append({"id": tid, "name": t["team"]["name"], "logo": t["team"].get("logo", ""), "country": t["team"].get("country", "")})
        set_cache(cache_key, results)
        return jsonify(results)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route("/api/team/form-us/<sport>/<team_name>")
def get_us_team_form(sport, team_name):
    if sport not in SPORTS: return jsonify({"error": f"Deporte '{sport}' no soportado"}), 400
    cache_key = f"us_form_{sport}_{team_name}"
    cached = get_cached(cache_key, 1800)
    if cached: return jsonify(cached)
    try:
        resp = requests.get(f"{ODDS_API_BASE}/sports/{SPORTS[sport]}/scores", params={"apiKey": ODDS_API_KEY, "daysFrom": 3}, timeout=15)
        track_api("odds_api")
        if resp.status_code != 200: return jsonify({"error": "No se pudieron obtener scores"}), 500
        games = resp.json()
        team_lower = team_name.lower().strip(); team_words = team_lower.split()
        matches = []
        for g in games:
            if not g.get("completed"): continue
            home = g.get("home_team", ""); away = g.get("away_team", "")
            is_home, is_away = False, False
            home_lower, away_lower = home.lower(), away.lower()
            if home_lower == team_lower: is_home = True
            elif away_lower == team_lower: is_away = True
            elif team_lower in home_lower or home_lower in team_lower: is_home = True
            elif team_lower in away_lower or away_lower in team_lower: is_away = True
            elif any(w in home_lower.split() for w in team_words if len(w) > 3): is_home = True
            elif any(w in away_lower.split() for w in team_words if len(w) > 3): is_away = True
            else: continue
            scores = g.get("scores", [])
            if not scores or len(scores) < 2: continue
            home_score, away_score = None, None
            for sc in scores:
                if sc.get("name") == home: home_score = int(sc.get("score", 0) or 0)
                elif sc.get("name") == away: away_score = int(sc.get("score", 0) or 0)
            if home_score is None or away_score is None: continue
            team_scored = home_score if is_home else away_score
            team_conceded = away_score if is_home else home_score
            opponent = away if is_home else home
            if team_scored > team_conceded: result = "W"
            elif team_scored == team_conceded: result = "D"
            else: result = "L"
            matches.append({"date": g.get("commence_time", ""), "opponent": opponent, "opponent_logo": "", "home_away": "H" if is_home else "A", "scored": team_scored, "conceded": team_conceded, "result": result, "league": sport.upper(), "league_logo": ""})
        if not matches: return jsonify({"error": f"No se encontraron partidos de '{team_name}'"}), 404
        matches.sort(key=lambda x: x["date"], reverse=True); matches = matches[:10]
        n = len(matches)
        form_letters = [m["result"] for m in matches]; goals_scored = [m["scored"] for m in matches]; goals_conceded = [m["conceded"] for m in matches]
        home_matches = [m for m in matches if m["home_away"] == "H"]; away_matches = [m for m in matches if m["home_away"] == "A"]
        def safe_avg(lst): return round(sum(lst) / len(lst), 2) if lst else 0
        def calc_split(ml):
            if not ml: return {"games": 0, "wins": 0, "draws": 0, "losses": 0, "goals_scored": 0, "goals_conceded": 0, "avg_scored": 0, "avg_conceded": 0, "win_pct": 0, "ppg": 0}
            w = sum(1 for m in ml if m["result"] == "W"); d = sum(1 for m in ml if m["result"] == "D"); l = sum(1 for m in ml if m["result"] == "L")
            gs = sum(m["scored"] for m in ml); gc = sum(m["conceded"] for m in ml); gn = len(ml)
            return {"games": gn, "wins": w, "draws": d, "losses": l, "goals_scored": gs, "goals_conceded": gc, "avg_scored": round(gs / gn, 2), "avg_conceded": round(gc / gn, 2), "win_pct": round(w / gn * 100), "ppg": round((w * 3 + d) / gn, 2)}
        wins = sum(1 for r in form_letters if r == "W"); draws = sum(1 for r in form_letters if r == "D"); losses = sum(1 for r in form_letters if r == "L")
        points = [3 if r == "W" else 1 if r == "D" else 0 for r in form_letters]
        recent_5 = points[:5]; prev_5 = points[5:10] if len(points) >= 10 else points[len(recent_5):]
        recent_ppg = safe_avg(recent_5); prev_ppg = safe_avg(prev_5) if prev_5 else recent_ppg
        if recent_ppg > prev_ppg + 0.3: trend_dir, trend_icon = "subiendo", "\uD83D\uDD25"
        elif recent_ppg < prev_ppg - 0.3: trend_dir, trend_icon = "bajando", "\uD83D\uDCC9"
        else: trend_dir, trend_icon = "estable", "\u27A1\uFE0F"
        streak_char = form_letters[0] if form_letters else "?"; streak_count = 0
        for r in form_letters:
            if r == streak_char: streak_count += 1
            else: break
        chart_data = [{"game": i + 1, "opponent": m["opponent"], "result": m["result"], "scored": m["scored"], "conceded": m["conceded"], "points": 3 if m["result"] == "W" else 1 if m["result"] == "D" else 0, "home_away": m["home_away"], "date": m["date"]} for i, m in enumerate(reversed(matches))]
        actual_name = team_name
        for g in games:
            if g.get("home_team", "").lower() == team_lower or team_lower in g.get("home_team", "").lower(): actual_name = g["home_team"]; break
            if g.get("away_team", "").lower() == team_lower or team_lower in g.get("away_team", "").lower(): actual_name = g["away_team"]; break
        result = {
            "team": {"name": actual_name, "logo": "", "id": 0}, "sport": sport,
            "form": "".join(form_letters[:5]), "form_full": "".join(form_letters), "matches": matches,
            "stats": {"games": n, "wins": wins, "draws": draws, "losses": losses, "goals_scored": sum(goals_scored), "goals_conceded": sum(goals_conceded), "avg_scored": safe_avg(goals_scored), "avg_conceded": safe_avg(goals_conceded), "avg_shots": 0, "avg_shots_on": 0, "avg_corners": 0, "avg_possession": 0, "over_25_pct": 0, "clean_sheets": sum(1 for c in goals_conceded if c == 0), "failed_to_score": sum(1 for s in goals_scored if s == 0), "ppg": round((wins * 3 + draws) / n, 2) if n > 0 else 0},
            "splits": {"home": calc_split(home_matches), "away": calc_split(away_matches)},
            "trend": {"direction": trend_dir, "icon": trend_icon, "recent_ppg": recent_ppg, "prev_ppg": prev_ppg, "recent_avg_goals": safe_avg(goals_scored[:5]), "prev_avg_goals": safe_avg(goals_scored[5:10]) if len(goals_scored) >= 10 else None, "recent_avg_conceded": safe_avg(goals_conceded[:5]), "prev_avg_conceded": safe_avg(goals_conceded[5:10]) if len(goals_conceded) >= 10 else None},
            "chart": chart_data,
        }
        set_cache(cache_key, result)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500
