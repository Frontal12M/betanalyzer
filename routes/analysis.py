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
