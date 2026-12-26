"""Analysis routes — picks, match stats, smart picks, advanced stats."""
from flask import Blueprint, jsonify, request as flask_request
import requests
from datetime import datetime, timezone, timedelta
from config import (ODDS_API_KEY, ODDS_API_BASE, ODDS_REGIONS, SPORTS,
                    FOOTBALL_API_KEY, FOOTBALL_API_BASE, FOOTBALL_LEAGUES,
                    CACHE_TTL_ANALYSIS, CACHE_TTL_ODDS)
from services.cache import get_cached, set_cache, track_api
from services.football_api import (search_team, get_team_fixtures, get_fixture_stats,
                                    get_h2h, extract_stat)
from utils.helpers import calc_streak, fuzzy_match
from utils.storage import load_picks_history, save_picks_history

bp = Blueprint('analysis', __name__)


def _get_team_form_quick(team_name):
    """Quick form lookup for model calibration — returns form stats or None"""
    cache_key = f"form_quick_{team_name}"
    cached = get_cached(cache_key, 3600)
    if cached:
        return cached
    team = search_team(team_name)
    if not team:
        return None
    fixtures = get_team_fixtures(team["id"], 5)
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
        "streak": calc_streak([("W" if s > c else "D" if s == c else "L") for s, c in zip(goals_scored, goals_conceded)]),
    }
    set_cache(cache_key, result)
    return result


def analyze_game(game, sport, min_prob=0):
    """Analyze a single game and return pick data or None."""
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

    football_sports = {"laliga","premier","seriea","ligamx","champions","copadelrey",
                       "bundesliga","copaitalia","ligue1","carabao","dfbpokal","mls"}
    form_bonus = 0
    form_data = None

    if sport in football_sports:
        picked_team = home if pick == home else away if pick == away else None
        opponent_team = away if pick == home else home if pick == away else None

        if picked_team:
            form_data = _get_team_form_quick(picked_team)
            opp_form = _get_team_form_quick(opponent_team) if opponent_team else None

            if form_data:
                wr = form_data["win_rate"]
                if wr >= 80: form_bonus += 10
                elif wr >= 60: form_bonus += 5
                elif wr >= 40: form_bonus += 0
                elif wr >= 20: form_bonus -= 5
                else: form_bonus -= 12

                streak = form_data["streak"]
                if streak.startswith("W"):
                    streak_len = int(streak[1:]) if len(streak) > 1 else 1
                    form_bonus += min(streak_len * 2, 8)
                elif streak.startswith("L"):
                    streak_len = int(streak[1:]) if len(streak) > 1 else 1
                    form_bonus -= min(streak_len * 3, 12)

                if pick == home and form_data["home_games"] > 0:
                    if form_data["home_win_rate"] >= 80: form_bonus += 5
                    elif form_data["home_win_rate"] <= 20: form_bonus -= 5
                elif pick == away and form_data["away_games"] > 0:
                    if form_data["away_win_rate"] >= 60: form_bonus += 3
                    elif form_data["away_win_rate"] <= 20: form_bonus -= 5

                goal_diff = form_data["avg_scored"] - form_data["avg_conceded"]
                if goal_diff >= 1.5: form_bonus += 5
                elif goal_diff >= 0.5: form_bonus += 2
                elif goal_diff <= -0.5: form_bonus -= 5
                elif goal_diff <= -1.0: form_bonus -= 8

            if opp_form:
                opp_wr = opp_form["win_rate"]
                if opp_wr >= 80: form_bonus -= 8
                elif opp_wr >= 60: form_bonus -= 3
                elif opp_wr <= 20: form_bonus += 5

    adjusted_prob = max(min(prob + form_bonus, 95), 10)

    if form_data:
        if adjusted_prob >= 78 and form_bonus >= 5:
            conf = "alta"
        elif adjusted_prob >= 65 and form_bonus >= 0:
            conf = "media"
        else:
            conf = "baja"
    else:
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


@bp.route("/api/analysis/<sport>")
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
    max_future = (now + timedelta(days=2)).isoformat()
    for s in checks:
        try:
            resp = requests.get(f"{ODDS_API_BASE}/sports/{SPORTS[s]}/odds",
                params={"apiKey": ODDS_API_KEY, "regions": ODDS_REGIONS, "markets": "h2h", "oddsFormat": "decimal"}, timeout=10)
            track_api("odds_api")
            if resp.status_code != 200: continue
            for g in resp.json():
                ct = g.get("commence_time", "")
                if ct <= now_iso or ct > max_future: continue
                a = analyze_game(g, s, min_prob=0)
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
                sport_key = pick.get("sport", "")
                if sport_key in ["laliga","premier","seriea","ligamx","champions","copadelrey","bundesliga","copaitalia","ligue1","carabao","dfbpokal","mls"]:
                    pick["category"] = "futbol"
                elif sport_key == "nba": pick["category"] = "nba"
                elif sport_key == "nfl": pick["category"] = "nfl"
                elif sport_key == "nhl": pick["category"] = "nhl"
                elif sport_key == "mlb": pick["category"] = "mlb"
                else: pick["category"] = "otros"
                history["picks"].append(pick)
                existing.add(key)
                added += 1
        if added:
            save_picks_history(history)
    except: pass

    return jsonify(result)


@bp.route("/api/match/stats/<home_name>/<away_name>")
def get_match_stats(home_name, away_name):
    cache_key = f"match_stats_{home_name}_{away_name}"
    cached = get_cached(cache_key, 3600)
    if cached: return jsonify(cached)

    home_team = search_team(home_name)
    away_team = search_team(away_name)

    if not home_team and not away_team:
        return jsonify({"error": "No se encontraron los equipos", "partial": True,
            "home": {"name": home_name, "logo": None, "form": [], "avg": {"goals":0,"shots":0,"shots_on":0,"corners":0,"fouls":0,"yellow":0,"red":0,"possession":0,"offsides":0}},
            "away": {"name": away_name, "logo": None, "form": [], "avg": {"goals":0,"shots":0,"shots_on":0,"corners":0,"fouls":0,"yellow":0,"red":0,"possession":0,"offsides":0}},
            "h2h": {"home_wins":0,"away_wins":0,"draws":0,"matches":[]}, "games_analyzed": 0}), 200

    home_fixtures = get_team_fixtures(home_team["id"], 5) if home_team else []
    away_fixtures = get_team_fixtures(away_team["id"], 5) if away_team else []

    home_stats_list, away_stats_list = [], []
    for fix in (home_fixtures or [])[:3]:
        fid = fix.get("fixture", {}).get("id")
        if fid:
            stats = get_fixture_stats(fid)
            for s in stats:
                if home_team and s.get("team", {}).get("id") == home_team["id"]:
                    home_stats_list.append(s.get("statistics", []))
    for fix in (away_fixtures or [])[:3]:
        fid = fix.get("fixture", {}).get("id")
        if fid:
            stats = get_fixture_stats(fid)
            for s in stats:
                if away_team and s.get("team", {}).get("id") == away_team["id"]:
                    away_stats_list.append(s.get("statistics", []))

    def avg_stat(stats_list, name):
        vals = [extract_stat(s, name) for s in stats_list]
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

    h2h_data = get_h2h(home_id, away_id) if home_id and away_id else []
    h2h_summary = {"home_wins": 0, "away_wins": 0, "draws": 0, "matches": []}
    for f in h2h_data:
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
# ADVANCED MATCH STATS
# =============================================================
@bp.route("/api/match/advanced/<home_name>/<away_name>")
def get_advanced_match_stats(home_name, away_name):
    cache_key = f"advanced_{home_name}_{away_name}"
    cached = get_cached(cache_key, 3600)
    if cached: return jsonify(cached)
    home_team = search_team(home_name)
    away_team = search_team(away_name)
    if not home_team or not away_team: return jsonify({"error": "Equipos no encontrados"}), 404
    home_fixtures = get_team_fixtures(home_team["id"], 10)
    away_fixtures = get_team_fixtures(away_team["id"], 10)

    def calc_goals_stats(fixtures, team_id):
        stats = {"games": 0, "goals_scored": [], "goals_conceded": [], "totals": [], "over_05": 0, "over_15": 0, "over_25": 0, "over_35": 0, "over_45": 0, "btts": 0, "clean_sheets": 0}
        for f in fixtures:
            g = f.get("goals", {}); t = f.get("teams", {})
            is_home = t.get("home", {}).get("id") == team_id
            scored = g.get("home", 0) if is_home else g.get("away", 0)
            conceded = g.get("away", 0) if is_home else g.get("home", 0)
            if scored is None: scored = 0
            if conceded is None: conceded = 0
            total = scored + conceded; stats["games"] += 1
            stats["goals_scored"].append(scored); stats["goals_conceded"].append(conceded); stats["totals"].append(total)
            if total > 0.5: stats["over_05"] += 1
            if total > 1.5: stats["over_15"] += 1
            if total > 2.5: stats["over_25"] += 1
            if total > 3.5: stats["over_35"] += 1
            if total > 4.5: stats["over_45"] += 1
            if scored > 0 and conceded > 0: stats["btts"] += 1
            if conceded == 0: stats["clean_sheets"] += 1
        return stats

    def calc_detail_stats(fixtures, team_id, stat_name):
        vals = []
        for fix in fixtures[:5]:
            fid = fix.get("fixture", {}).get("id")
            if fid:
                fstats = get_fixture_stats(fid)
                for s in fstats:
                    if s.get("team", {}).get("id") == team_id:
                        v = extract_stat(s.get("statistics", []), stat_name)
                        if isinstance(v, (int, float)): vals.append(v)
        return vals

    def pct(count, total): return round(count / total * 100) if total > 0 else 0
    def avg(lst): return round(sum(lst) / len(lst), 1) if lst else 0

    hg = calc_goals_stats(home_fixtures, home_team["id"])
    ag = calc_goals_stats(away_fixtures, away_team["id"])
    hn, an = hg["games"], ag["games"]

    hc_y = calc_detail_stats(home_fixtures, home_team["id"], "Yellow Cards")
    ac_y = calc_detail_stats(away_fixtures, away_team["id"], "Yellow Cards")
    hc_r = calc_detail_stats(home_fixtures, home_team["id"], "Red Cards")
    ac_r = calc_detail_stats(away_fixtures, away_team["id"], "Red Cards")
    hcr = calc_detail_stats(home_fixtures, home_team["id"], "Corner Kicks")
    acr = calc_detail_stats(away_fixtures, away_team["id"], "Corner Kicks")
    hs_t = calc_detail_stats(home_fixtures, home_team["id"], "Total Shots")
    as_t = calc_detail_stats(away_fixtures, away_team["id"], "Total Shots")
    hs_on = calc_detail_stats(home_fixtures, home_team["id"], "Shots on Goal")
    as_on = calc_detail_stats(away_fixtures, away_team["id"], "Shots on Goal")

    result = {
        "home": {"name": home_team["name"], "logo": home_team.get("logo"), "games": hn},
        "away": {"name": away_team["name"], "logo": away_team.get("logo"), "games": an},
        "goals": {
            "home_avg": avg(hg["goals_scored"]), "away_avg": avg(ag["goals_scored"]),
            "total_expected": round(avg(hg["goals_scored"]) + avg(ag["goals_scored"]), 1),
            "lines": [
                {"line": f"Over {l}", "home_pct": pct(hg[f"over_{k}"], hn), "home_count": f"{hg[f'over_{k}']}/{hn}", "away_pct": pct(ag[f"over_{k}"], an), "away_count": f"{ag[f'over_{k}']}/{an}", "avg_pct": pct(hg[f"over_{k}"]+ag[f"over_{k}"], hn+an)}
                for l, k in [("0.5","05"),("1.5","15"),("2.5","25"),("3.5","35"),("4.5","45")]
            ] + [{"line": "BTTS", "home_pct": pct(hg["btts"], hn), "home_count": f"{hg['btts']}/{hn}", "away_pct": pct(ag["btts"], an), "away_count": f"{ag['btts']}/{an}", "avg_pct": pct(hg["btts"]+ag["btts"], hn+an)}]
        },
        "cards": {"home_yellow_avg": avg(hc_y), "away_yellow_avg": avg(ac_y), "home_red_avg": avg(hc_r), "away_red_avg": avg(ac_r), "total_yellow_expected": round(avg(hc_y) + avg(ac_y), 1)},
        "corners": {"home_avg": avg(hcr), "away_avg": avg(acr), "total_expected": round(avg(hcr) + avg(acr), 1)},
        "shots": {"home_avg": avg(hs_t), "away_avg": avg(as_t), "home_on_avg": avg(hs_on), "away_on_avg": avg(as_on)},
    }
    set_cache(cache_key, result)
    return jsonify(result)


# =============================================================
# SMART PICKS
# =============================================================
@bp.route("/api/picks/smart")
def get_smart_picks():
    from config import FOOTBALL_LEAGUES
    cache_key = "smart_picks"
    cached = get_cached(cache_key, CACHE_TTL_ANALYSIS)
    if cached: return jsonify(cached)
    headers = {"x-apisports-key": FOOTBALL_API_KEY}
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    picks_by_cat = {"goles": [], "btts": [], "corners": [], "tarjetas": [], "ganador": []}
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures", headers=headers, params={"date": today}, timeout=15)
        track_api("sports_api")
        if resp.status_code != 200: return jsonify({"error": "No se pudieron obtener fixtures"}), 500
        fixtures = resp.json().get("response", [])
        upcoming = [f for f in fixtures if f.get("fixture",{}).get("status",{}).get("short") in ("NS","TBD","")]
        top_leagues = set(FOOTBALL_LEAGUES.values())
        upcoming_sorted = [f for f in upcoming if f.get("league",{}).get("id") in top_leagues]
        for fix in upcoming_sorted[:12]:
            home_id = fix.get("teams",{}).get("home",{}).get("id"); away_id = fix.get("teams",{}).get("away",{}).get("id")
            home_name = fix.get("teams",{}).get("home",{}).get("name",""); away_name = fix.get("teams",{}).get("away",{}).get("name","")
            home_logo = fix.get("teams",{}).get("home",{}).get("logo",""); away_logo = fix.get("teams",{}).get("away",{}).get("logo","")
            league_name = fix.get("league",{}).get("name",""); match_time = fix.get("fixture",{}).get("date","")
            if not home_id or not away_id: continue
            hfix = get_team_fixtures(home_id, 5); afix = get_team_fixtures(away_id, 5)
            if not hfix or not afix: continue
            h_goals, a_goals, h_conceded, a_conceded = [], [], [], []
            h_btts, a_btts = 0, 0; hn, an = len(hfix), len(afix)
            for f in hfix:
                g = f.get("goals",{}); t = f.get("teams",{})
                is_home = t.get("home",{}).get("id") == home_id
                scored = (g.get("home",0) or 0) if is_home else (g.get("away",0) or 0)
                conc = (g.get("away",0) or 0) if is_home else (g.get("home",0) or 0)
                h_goals.append(scored); h_conceded.append(conc)
                if scored > 0 and conc > 0: h_btts += 1
            for f in afix:
                g = f.get("goals",{}); t = f.get("teams",{})
                is_home = t.get("home",{}).get("id") == away_id
                scored = (g.get("home",0) or 0) if is_home else (g.get("away",0) or 0)
                conc = (g.get("away",0) or 0) if is_home else (g.get("home",0) or 0)
                a_goals.append(scored); a_conceded.append(conc)
                if scored > 0 and conc > 0: a_btts += 1
            h_avg = sum(h_goals)/len(h_goals) if h_goals else 0; a_avg = sum(a_goals)/len(a_goals) if a_goals else 0
            total_expected = h_avg + a_avg
            h_over25 = sum(1 for s,c in zip(h_goals,h_conceded) if s+c > 2.5); a_over25 = sum(1 for s,c in zip(a_goals,a_conceded) if s+c > 2.5)
            over25_pct = round((h_over25 + a_over25) / (hn + an) * 100) if (hn+an) > 0 else 0
            if over25_pct >= 60 and total_expected >= 2.5:
                picks_by_cat["goles"].append({"match": f"{home_name} vs {away_name}", "home": home_name, "away": away_name, "home_logo": home_logo, "away_logo": away_logo, "league": league_name, "time": match_time, "pick": "Over 2.5", "model_pct": over25_pct, "expected": round(total_expected, 1), "home_avg": round(h_avg, 1), "away_avg": round(a_avg, 1), "confidence": "alta" if over25_pct >= 75 else "media", "category": "goles"})
            if over25_pct <= 35 and total_expected < 2.3:
                picks_by_cat["goles"].append({"match": f"{home_name} vs {away_name}", "home": home_name, "away": away_name, "home_logo": home_logo, "away_logo": away_logo, "league": league_name, "time": match_time, "pick": "Under 2.5", "model_pct": 100 - over25_pct, "expected": round(total_expected, 1), "home_avg": round(h_avg, 1), "away_avg": round(a_avg, 1), "confidence": "alta" if over25_pct <= 20 else "media", "category": "goles"})
            btts_pct = round((h_btts + a_btts) / (hn + an) * 100) if (hn+an) > 0 else 0
            if btts_pct >= 60 and h_avg >= 1.0 and a_avg >= 0.8:
                picks_by_cat["btts"].append({"match": f"{home_name} vs {away_name}", "home": home_name, "away": away_name, "home_logo": home_logo, "away_logo": away_logo, "league": league_name, "time": match_time, "pick": "BTTS Si", "model_pct": btts_pct, "expected": round(total_expected, 1), "home_avg": round(h_avg, 1), "away_avg": round(a_avg, 1), "confidence": "alta" if btts_pct >= 75 else "media", "category": "btts"})
            # Corners and cards
            h_corners, a_corners, h_yellow, a_yellow = [], [], [], []
            for fx in hfix[:3]:
                fid = fx.get("fixture",{}).get("id")
                if fid:
                    fstats = get_fixture_stats(fid)
                    for st in fstats:
                        if st.get("team",{}).get("id") == home_id:
                            c = extract_stat(st.get("statistics",[]), "Corner Kicks"); y = extract_stat(st.get("statistics",[]), "Yellow Cards")
                            if isinstance(c,(int,float)): h_corners.append(c)
                            if isinstance(y,(int,float)): h_yellow.append(y)
            for fx in afix[:3]:
                fid = fx.get("fixture",{}).get("id")
                if fid:
                    fstats = get_fixture_stats(fid)
                    for st in fstats:
                        if st.get("team",{}).get("id") == away_id:
                            c = extract_stat(st.get("statistics",[]), "Corner Kicks"); y = extract_stat(st.get("statistics",[]), "Yellow Cards")
                            if isinstance(c,(int,float)): a_corners.append(c)
                            if isinstance(y,(int,float)): a_yellow.append(y)
            h_corner_avg = sum(h_corners)/len(h_corners) if h_corners else 0; a_corner_avg = sum(a_corners)/len(a_corners) if a_corners else 0
            total_corners = h_corner_avg + a_corner_avg
            if total_corners >= 10:
                picks_by_cat["corners"].append({"match": f"{home_name} vs {away_name}", "home": home_name, "away": away_name, "home_logo": home_logo, "away_logo": away_logo, "league": league_name, "time": match_time, "pick": f"Over 9.5 Corners", "model_pct": min(round(total_corners / 12 * 100), 95), "expected": round(total_corners, 1), "home_avg": round(h_corner_avg, 1), "away_avg": round(a_corner_avg, 1), "confidence": "alta" if total_corners >= 12 else "media", "category": "corners"})
            h_yellow_avg = sum(h_yellow)/len(h_yellow) if h_yellow else 0; a_yellow_avg = sum(a_yellow)/len(a_yellow) if a_yellow else 0
            total_yellow = h_yellow_avg + a_yellow_avg
            if total_yellow >= 4:
                picks_by_cat["tarjetas"].append({"match": f"{home_name} vs {away_name}", "home": home_name, "away": away_name, "home_logo": home_logo, "away_logo": away_logo, "league": league_name, "time": match_time, "pick": f"Over 3.5 Tarjetas", "model_pct": min(round(total_yellow / 6 * 100), 95), "expected": round(total_yellow, 1), "home_avg": round(h_yellow_avg, 1), "away_avg": round(a_yellow_avg, 1), "confidence": "alta" if total_yellow >= 5 else "media", "category": "tarjetas"})
            if h_avg > a_avg * 1.5 and h_avg >= 1.5:
                win_pct = min(round(h_avg / (h_avg + a_avg) * 100), 90)
                picks_by_cat["ganador"].append({"match": f"{home_name} vs {away_name}", "home": home_name, "away": away_name, "home_logo": home_logo, "away_logo": away_logo, "league": league_name, "time": match_time, "pick": f"Gana {home_name}", "model_pct": win_pct, "expected": round(total_expected, 1), "home_avg": round(h_avg, 1), "away_avg": round(a_avg, 1), "confidence": "alta" if win_pct >= 70 else "media", "category": "ganador"})
            elif a_avg > h_avg * 1.5 and a_avg >= 1.5:
                win_pct = min(round(a_avg / (h_avg + a_avg) * 100), 90)
                picks_by_cat["ganador"].append({"match": f"{home_name} vs {away_name}", "home": home_name, "away": away_name, "home_logo": home_logo, "away_logo": away_logo, "league": league_name, "time": match_time, "pick": f"Gana {away_name}", "model_pct": win_pct, "expected": round(total_expected, 1), "home_avg": round(h_avg, 1), "away_avg": round(a_avg, 1), "confidence": "alta" if win_pct >= 70 else "media", "category": "ganador"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    for cat in picks_by_cat: picks_by_cat[cat].sort(key=lambda x: x["model_pct"], reverse=True)
    total = sum(len(v) for v in picks_by_cat.values())
    result = {"picks": picks_by_cat, "summary": {k: len(v) for k, v in picks_by_cat.items()}, "date": today}
    result["summary"]["total"] = total
    set_cache(cache_key, result)
    return jsonify(result)


# =============================================================
# MULTI-MARKET TICKET GENERATOR (Ticket Completo)
# =============================================================
@bp.route("/api/match/full-ticket/<home_name>/<away_name>")
def generate_full_ticket(home_name, away_name):
    """Analyze a match across ALL markets and generate a multi-market ticket:
    Over/Under, BTTS, Corners, Shots, Cards, Handicap, Winner"""
    from config import FOOTBALL_API_KEY, FOOTBALL_API_BASE
    from services.football_api import get_predictions, get_injuries, get_lineups, get_fixture_by_teams

    home_team = search_team(home_name)
    away_team = search_team(away_name)
    if not home_team or not away_team:
        return jsonify({"error": "Equipos no encontrados"}), 404

    home_fixtures = get_team_fixtures(home_team["id"], 10)
    away_fixtures = get_team_fixtures(away_team["id"], 10)
    h2h_data = get_h2h(home_team["id"], away_team["id"])

    # --- NEW: Get fixture ID, predictions, injuries, lineups ---
    fixture_id = get_fixture_by_teams(home_name, away_name)
    api_predictions = None
    injuries_data = []
    lineups_data = []
    if fixture_id:
        api_predictions = get_predictions(fixture_id)
        injuries_data = get_injuries(fixture_id=fixture_id)
        lineups_data = get_lineups(fixture_id)

    def calc_team_stats(fixtures, team_id):
        s = {"games": 0, "goals_scored": [], "goals_conceded": [], "totals": [],
             "over25": 0, "over15": 0, "over35": 0, "btts": 0, "clean_sheets": 0,
             "wins": 0, "draws": 0, "losses": 0}
        for f in fixtures:
            g = f.get("goals", {}); t = f.get("teams", {})
            is_home = t.get("home", {}).get("id") == team_id
            scored = (g.get("home", 0) or 0) if is_home else (g.get("away", 0) or 0)
            conceded = (g.get("away", 0) or 0) if is_home else (g.get("home", 0) or 0)
            total = scored + conceded
            s["games"] += 1; s["goals_scored"].append(scored); s["goals_conceded"].append(conceded); s["totals"].append(total)
            if total > 2.5: s["over25"] += 1
            if total > 1.5: s["over15"] += 1
            if total > 3.5: s["over35"] += 1
            if scored > 0 and conceded > 0: s["btts"] += 1
            if conceded == 0: s["clean_sheets"] += 1
            if scored > conceded: s["wins"] += 1
            elif scored == conceded: s["draws"] += 1
            else: s["losses"] += 1
        return s

    def get_detail_stats(fixtures, team_id, stat_name):
        vals = []
        for fix in fixtures[:5]:
            fid = fix.get("fixture", {}).get("id")
            if fid:
                fstats = get_fixture_stats(fid)
                for st in fstats:
                    if st.get("team", {}).get("id") == team_id:
                        v = extract_stat(st.get("statistics", []), stat_name)
                        if isinstance(v, (int, float)): vals.append(v)
        return vals

    def avg(lst): return round(sum(lst) / len(lst), 1) if lst else 0
    def pct(count, total): return round(count / total * 100) if total > 0 else 0

    hs = calc_team_stats(home_fixtures, home_team["id"])
    aws = calc_team_stats(away_fixtures, away_team["id"])
    hn, an = hs["games"], aws["games"]

    h_corners = get_detail_stats(home_fixtures, home_team["id"], "Corner Kicks")
    a_corners = get_detail_stats(away_fixtures, away_team["id"], "Corner Kicks")
    h_shots = get_detail_stats(home_fixtures, home_team["id"], "Shots on Goal")
    a_shots = get_detail_stats(away_fixtures, away_team["id"], "Shots on Goal")
    h_yellow = get_detail_stats(home_fixtures, home_team["id"], "Yellow Cards")
    a_yellow = get_detail_stats(away_fixtures, away_team["id"], "Yellow Cards")

    h2h_over25 = 0; h2h_btts = 0; h2h_total = len(h2h_data)
    for h in h2h_data:
        g = h.get("goals", {}); hg = g.get("home", 0) or 0; ag = g.get("away", 0) or 0
        if hg + ag > 2.5: h2h_over25 += 1
        if hg > 0 and ag > 0: h2h_btts += 1

    picks = []
    goals_expected = round(avg(hs["goals_scored"]) + avg(aws["goals_scored"]), 1)

    # 1. OVER/UNDER
    over25_pct = pct(hs["over25"] + aws["over25"], hn + an)
    h2h_over_pct = pct(h2h_over25, h2h_total) if h2h_total else over25_pct
    combined_over = round(over25_pct * 0.6 + h2h_over_pct * 0.4)
    if combined_over >= 55:
        picks.append({"market": "Goles", "icon": "⚽", "pick": "Over 2.5 Goles", "probability": combined_over,
            "reasoning": f"Goles esperados: {goals_expected}. Form: {over25_pct}%. H2H: {h2h_over_pct}%.",
            "confidence": "alta" if combined_over >= 70 else "media"})
    elif combined_over <= 35:
        picks.append({"market": "Goles", "icon": "⚽", "pick": "Under 2.5 Goles", "probability": 100 - combined_over,
            "reasoning": f"Solo {combined_over}% Over en forma+H2H.", "confidence": "alta" if combined_over <= 25 else "media"})

    over15_pct = pct(hs["over15"] + aws["over15"], hn + an)
    if over15_pct >= 80:
        picks.append({"market": "Goles", "icon": "⚽", "pick": "Over 1.5 Goles", "probability": over15_pct,
            "reasoning": f"{over15_pct}% de partidos con Over 1.5.", "confidence": "alta"})

    # 2. BTTS
    btts_pct = pct(hs["btts"] + aws["btts"], hn + an)
    h2h_btts_pct = pct(h2h_btts, h2h_total) if h2h_total else btts_pct
    combined_btts = round(btts_pct * 0.6 + h2h_btts_pct * 0.4)
    if combined_btts >= 60:
        picks.append({"market": "BTTS", "icon": "🤝", "pick": "Ambos Anotan - Sí", "probability": combined_btts,
            "reasoning": f"BTTS form: {btts_pct}%. H2H: {h2h_btts_pct}%.", "confidence": "alta" if combined_btts >= 75 else "media"})
    elif combined_btts <= 30:
        picks.append({"market": "BTTS", "icon": "🤝", "pick": "Ambos Anotan - No", "probability": 100 - combined_btts,
            "reasoning": f"Solo {combined_btts}% BTTS.", "confidence": "alta" if combined_btts <= 20 else "media"})

    # 3. CORNERS
    h_corn_avg = avg(h_corners); a_corn_avg = avg(a_corners); total_corners = round(h_corn_avg + a_corn_avg, 1)
    if total_corners >= 11:
        picks.append({"market": "Corners", "icon": "🚩", "pick": "Over 9.5 Corners", "probability": min(85, round(total_corners / 13 * 100)),
            "reasoning": f"{h_corn_avg} + {a_corn_avg} = {total_corners} esperados.", "confidence": "alta" if total_corners >= 12 else "media"})
    elif total_corners >= 9:
        picks.append({"market": "Corners", "icon": "🚩", "pick": "Over 8.5 Corners", "probability": min(80, round(total_corners / 11 * 100)),
            "reasoning": f"{h_corn_avg} + {a_corn_avg} = {total_corners} esperados.", "confidence": "media"})

    # 4. TIROS A PUERTA
    h_shots_avg = avg(h_shots); a_shots_avg = avg(a_shots); total_shots = round(h_shots_avg + a_shots_avg, 1)
    if total_shots >= 10:
        picks.append({"market": "Tiros", "icon": "🎯", "pick": "Over 8.5 Tiros a Puerta", "probability": min(80, round(total_shots / 12 * 100)),
            "reasoning": f"{h_shots_avg} + {a_shots_avg} = {total_shots} tiros.", "confidence": "alta" if total_shots >= 12 else "media"})

    # 5. TARJETAS
    h_yel_avg = avg(h_yellow); a_yel_avg = avg(a_yellow); total_cards = round(h_yel_avg + a_yel_avg, 1)
    if total_cards >= 5:
        picks.append({"market": "Tarjetas", "icon": "🟨", "pick": "Over 3.5 Tarjetas", "probability": min(85, round(total_cards / 6 * 100)),
            "reasoning": f"{h_yel_avg} + {a_yel_avg} = {total_cards} tarjetas.", "confidence": "alta" if total_cards >= 6 else "media"})

    # 6. GANADOR / HANDICAP
    h_win_pct = pct(hs["wins"], hn); a_win_pct = pct(aws["wins"], an)
    h_goal_diff = avg(hs["goals_scored"]) - avg(hs["goals_conceded"])
    a_goal_diff = avg(aws["goals_scored"]) - avg(aws["goals_conceded"])
    if h_win_pct >= 70 and h_goal_diff >= 1.0:
        picks.append({"market": "Ganador", "icon": "🏆", "pick": f"Gana {home_team['name']}", "probability": h_win_pct,
            "reasoning": f"Gana {h_win_pct}%. Dif goles: +{round(h_goal_diff,1)}.", "confidence": "alta" if h_win_pct >= 80 else "media"})
        if h_goal_diff >= 1.5:
            picks.append({"market": "Handicap", "icon": "📊", "pick": f"{home_team['name']} -1.5", "probability": min(70, round(h_win_pct * 0.7)),
                "reasoning": f"Dif gol +{round(h_goal_diff,1)}.", "confidence": "media"})
    elif a_win_pct >= 70 and a_goal_diff >= 1.0:
        picks.append({"market": "Ganador", "icon": "🏆", "pick": f"Gana {away_team['name']}", "probability": a_win_pct,
            "reasoning": f"Gana {a_win_pct}%. Dif goles: +{round(a_goal_diff,1)}.", "confidence": "alta" if a_win_pct >= 80 else "media"})

    picks.sort(key=lambda x: x["probability"], reverse=True)

    # Sort picks by probability descending, take best ones
    picks.sort(key=lambda x: x["probability"], reverse=True)
    
    combined_prob = 1
    for p in picks[:4]:
        combined_prob *= (p["probability"] / 100)
    combined_prob = round(combined_prob * 100, 1) if picks else 0
    combined_odds = round(1 / (combined_prob / 100) * 0.92, 2) if combined_prob > 0 else 1

    # --- Process API predictions ---
    api_pred_data = {}
    if api_predictions:
        pred = api_predictions.get("predictions", {})
        api_pred_data = {
            "advice": pred.get("advice", ""),
            "winner": pred.get("winner", {}).get("name", ""),
            "win_or_draw": pred.get("win_or_draw", False),
            "under_over": pred.get("under_over", ""),
            "goals_home": pred.get("goals", {}).get("home", ""),
            "goals_away": pred.get("goals", {}).get("away", ""),
            "percent": api_predictions.get("predictions", {}).get("percent", {}),
        }
        # Merge API prediction with our model
        api_over = pred.get("under_over", "")
        if api_over and "Over" in str(api_over) and combined_over < 60:
            combined_over = min(combined_over + 10, 75)  # Boost if API agrees

    # --- Process injuries ---
    injuries_list = []
    for inj in injuries_data[:10]:
        player = inj.get("player", {})
        team = inj.get("team", {})
        injuries_list.append({
            "player": player.get("name", ""),
            "team": team.get("name", ""),
            "type": player.get("type", ""),
            "reason": player.get("reason", ""),
        })

    # --- Process lineups ---
    lineups_info = []
    for lineup in lineups_data[:2]:
        team_name = lineup.get("team", {}).get("name", "")
        formation = lineup.get("formation", "")
        coach = lineup.get("coach", {}).get("name", "")
        starters = [p.get("player", {}).get("name", "") for p in lineup.get("startXI", [])]
        lineups_info.append({
            "team": team_name,
            "formation": formation,
            "coach": coach,
            "starters": starters[:11],
        })

    # Adjust picks if key players injured
    key_injured = len([i for i in injuries_list if i.get("type") in ("Missing Fixture", "Questionable")])
    if key_injured >= 3 and combined_over >= 60:
        # Many injuries = less goals likely
        for p in picks:
            if "Over" in p["pick"] and "2.5" in p["pick"]:
                p["probability"] = max(p["probability"] - 5, 40)
                p["reasoning"] += f" ⚠️ {key_injured} lesionados."

    # --- BUILD FULL PARLAY ---
    def _build_full_parlay(match_picks, p_picks):
        """Build a comprehensive parlay combining match picks + player picks."""
        parlays = []
        
        # Sort match picks by probability
        sorted_match = sorted(match_picks, key=lambda x: x["probability"], reverse=True)
        # Sort player picks by probability
        sorted_player = sorted(p_picks, key=lambda x: x["probability"], reverse=True) if p_picks else []
        
        # PARLAY 1: SEGURO (best 2 match picks + best player pick)
        safe_picks = []
        for p in sorted_match[:2]:
            if p["probability"] >= 60:
                safe_picks.append({"pick": p["pick"], "probability": p["probability"], "market": p.get("market", ""), "icon": p.get("icon", "")})
        if sorted_player:
            best_player = sorted_player[0]
            if best_player["probability"] >= 40:
                safe_picks.append({"pick": best_player["pick"], "probability": best_player["probability"], "market": best_player.get("market", "jugador"), "icon": "\u26bd"})
        
        if len(safe_picks) >= 2:
            cp = 1
            for sp in safe_picks:
                cp *= sp["probability"] / 100
            cp = round(cp * 100, 1)
            co = round(1 / (cp / 100) * 0.92, 2) if cp > 0 else 1
            parlays.append({
                "name": "Seguro",
                "type": "safe",
                "picks": safe_picks,
                "combined_probability": cp,
                "combined_odds": co,
                "stake": 100,
                "potential_return": round(100 * co, 2)
            })
        
        # PARLAY 2: COMPLETO (match + multiple players)
        full_picks = []
        for p in sorted_match[:2]:
            if p["probability"] >= 50:
                full_picks.append({"pick": p["pick"], "probability": p["probability"], "market": p.get("market", ""), "icon": p.get("icon", "")})
        for pp in sorted_player[:2]:
            if pp["probability"] >= 25:
                full_picks.append({"pick": pp["pick"], "probability": pp["probability"], "market": pp.get("market", "jugador"), "icon": "\u{1f3af}"})
        
        if len(full_picks) >= 3:
            cp = 1
            for sp in full_picks:
                cp *= sp["probability"] / 100
            cp = round(cp * 100, 1)
            co = round(1 / (cp / 100) * 0.92, 2) if cp > 0 else 1
            parlays.append({
                "name": "Completo",
                "type": "full",
                "picks": full_picks,
                "combined_probability": cp,
                "combined_odds": co,
                "stake": 75,
                "potential_return": round(75 * co, 2)
            })
        
        # PARLAY 3: AGRESIVO (all player picks)
        if len(sorted_player) >= 2:
            agg_picks = []
            for pp in sorted_player[:3]:
                agg_picks.append({"pick": pp["pick"], "probability": pp["probability"], "market": pp.get("market", "jugador"), "icon": "\u{1f525}"})
            cp = 1
            for sp in agg_picks:
                cp *= sp["probability"] / 100
            cp = round(cp * 100, 1)
            co = round(1 / (cp / 100) * 0.92, 2) if cp > 0 else 1
            parlays.append({
                "name": "Solo Jugadores",
                "type": "players",
                "picks": agg_picks,
                "combined_probability": cp,
                "combined_odds": co,
                "stake": 50,
                "potential_return": round(50 * co, 2)
            })
        
        return parlays

    # --- PLAYER ANALYSIS ---
    from services.football_api import get_player_stats
    home_players = get_player_stats(home_team["id"])
    away_players = get_player_stats(away_team["id"])

    def analyze_players(players, team_name, max_players=8):
        """Analyze players and return scorers, assist makers, card risks."""
        scorers = []
        assisters = []
        card_risks = []
        shot_takers = []

        for p in players[:25]:  # Check top 25 players
            if p["appearances"] < 3:
                continue
            # Goal scorers
            if p["goals"] > 0 or p["position"] in ("Attacker", "Midfielder"):
                prob = p["goal_probability"]
                if p["position"] == "Attacker" and prob < 15:
                    prob = max(prob, 15)  # Attackers minimum 15%
                scorers.append({
                    "name": p["name"],
                    "position": p["position"],
                    "goals": p["goals"],
                    "appearances": p["appearances"],
                    "goals_per_game": p["goals_per_game"],
                    "probability": prob,
                    "photo": p.get("photo", ""),
                })
            # Assist makers
            if p["assists"] > 0:
                assisters.append({
                    "name": p["name"],
                    "assists": p["assists"],
                    "key_passes": p["key_passes"],
                    "probability": min(round(p["assists"] / p["appearances"] * 100, 1), 80),
                })
            # Card risks
            if p["yellow_cards"] >= 2:
                card_prob = min(round(p["yellow_cards"] / p["appearances"] * 100, 1), 70)
                card_risks.append({
                    "name": p["name"],
                    "yellows": p["yellow_cards"],
                    "reds": p["red_cards"],
                    "probability": card_prob,
                })
            # Shot takers
            if p["shots_per_game"] >= 1.0:
                shot_takers.append({
                    "name": p["name"],
                    "shots_per_game": p["shots_per_game"],
                    "shots_on_target": p["shots_on_target"],
                })

        scorers.sort(key=lambda x: x["probability"], reverse=True)
        assisters.sort(key=lambda x: x["assists"], reverse=True)
        card_risks.sort(key=lambda x: x["probability"], reverse=True)
        shot_takers.sort(key=lambda x: x["shots_per_game"], reverse=True)

        return {
            "team": team_name,
            "top_scorers": scorers[:5],
            "top_assisters": assisters[:3],
            "card_risks": card_risks[:3],
            "shot_takers": shot_takers[:3],
        }

    player_analysis = {
        "home": analyze_players(home_players, home_team["name"]),
        "away": analyze_players(away_players, away_team["name"]),
    }

    # Generate player-based picks
    player_picks = []
    all_scorers = []
    for side in ["home", "away"]:
        for s in player_analysis[side]["top_scorers"][:3]:
            all_scorers.append({**s, "team": player_analysis[side]["team"]})

    # Best scorer pick
    if all_scorers:
        best = max(all_scorers, key=lambda x: x["probability"])
        player_picks.append({
            "pick": f"{best['name']} Anota Gol",
            "probability": round(best["probability"]),
            "reasoning": f"{best['goals']} goles en {best['appearances']} partidos ({best['goals_per_game']} por juego)",
            "market": "anytime_scorer",
        })

    # Both team scorers combo
    home_best = player_analysis["home"]["top_scorers"][:1]
    away_best = player_analysis["away"]["top_scorers"][:1]
    if home_best and away_best:
        combo_prob = round(home_best[0]["probability"] * away_best[0]["probability"] / 100, 1)
        player_picks.append({
            "pick": f"{home_best[0]['name']} + {away_best[0]['name']} Ambos Anotan",
            "probability": round(combo_prob),
            "reasoning": f"Mejores goleadores de cada equipo",
            "market": "both_score",
        })

    # Card pick
    all_cards = []
    for side in ["home", "away"]:
        for c in player_analysis[side]["card_risks"][:2]:
            all_cards.append({**c, "team": player_analysis[side]["team"]})
    if all_cards:
        worst = max(all_cards, key=lambda x: x["probability"])
        player_picks.append({
            "pick": f"{worst['name']} Recibe Tarjeta",
            "probability": round(worst["probability"]),
            "reasoning": f"{worst['yellows']} amarillas en la temporada",
            "market": "player_card",
        })

    return jsonify({
        "home": {"name": home_team["name"], "logo": home_team.get("logo")},
        "away": {"name": away_team["name"], "logo": away_team.get("logo")},
        "picks": picks,
        "player_picks": player_picks,
        "player_analysis": player_analysis,
        "ticket": {
            "picks_count": min(len(picks), 4),
            "combined_probability": combined_prob,
            "combined_odds": combined_odds,
            "recommended_stake": 75 if combined_prob >= 30 else 50,
            "potential_return": round((75 if combined_prob >= 30 else 50) * combined_odds, 2)
        },
        "full_parlay": _build_full_parlay(picks, player_picks),
        "stats_summary": {
            "goals_expected": goals_expected, "corners_expected": total_corners,
            "shots_expected": total_shots, "cards_expected": total_cards,
            "btts_pct": combined_btts, "over25_pct": combined_over
        },
        "api_prediction": api_pred_data,
        "injuries": injuries_list,
        "lineups": lineups_info,
        "fixture_id": fixture_id,
    })
