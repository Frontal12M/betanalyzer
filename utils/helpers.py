"""Utility helper functions — odds conversion, name matching, etc."""
import unicodedata


def american_to_prob(odds):
    """Convert American odds to implied probability percentage"""
    if odds > 0:
        return round(100 / (odds + 100) * 100, 1)
    else:
        return round(abs(odds) / (abs(odds) + 100) * 100, 1)


def odds_to_prob(american_odds):
    """Convert American odds to implied probability % (alias)"""
    if american_odds < 0:
        return round(abs(american_odds) / (abs(american_odds) + 100) * 100, 1)
    else:
        return round(100 / (american_odds + 100) * 100, 1)


def odds_to_decimal(american_odds):
    """Convert American odds to decimal odds"""
    if american_odds > 0:
        return round((american_odds / 100) + 1, 2)
    return round((100 / abs(american_odds)) + 1, 2)


def normalize_team_name(name):
    """Remove accents and normalize team names for search"""
    normalized = unicodedata.normalize('NFD', name)
    ascii_name = ''.join(c for c in normalized if unicodedata.category(c) != 'Mn')
    return ascii_name


def fuzzy_match(name1, name2):
    """Compare team names ignoring accents and case"""
    def norm(s):
        s = unicodedata.normalize("NFD", s)
        s = "".join(c for c in s if unicodedata.category(c) != "Mn")
        return s.lower().strip()
    return norm(name1) == norm(name2) or norm(name1) in norm(name2) or norm(name2) in norm(name1)


def calc_streak(form_list):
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


def check_pick_result(pick_text, home_name, away_name, home_score, away_score):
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

    # Double Chance: "Team o Empate" / "Team Gana o Empate" — wins if team wins OR draw
    if "o empate" in pick_lower:
        dc_team = pick_lower.replace("o empate", "").replace("gana", "").strip()
        is_draw = (home_score == away_score)
        if is_draw:
            return True  # Draw always wins DC
        if home_score > away_score:
            return fuzzy_match(dc_team, home_name)
        else:
            return fuzzy_match(dc_team, away_name)

    # Double Chance format: "1X" or "X2" (home/draw or draw/away)
    if pick_lower in ("1x", "x1"):
        return home_score >= away_score  # home wins or draw
    if pick_lower in ("x2", "2x"):
        return away_score >= home_score  # away wins or draw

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
    if fuzzy_match(pick_text, winner):
        return True
    if "gana" in pick_lower:
        team_name = pick_lower.replace("gana", "").strip()
        return fuzzy_match(team_name, winner)

    return pick_text == winner


def check_stat_pick(pick_text, match_stats):
    """Check if a corners/shots/cards pick won given match statistics.
    match_stats = {"corners": {"home": 5, "away": 5}, "shots": {...}, "cards": {...}}
    Returns True/False or None if can't determine."""
    if not match_stats:
        return None
    
    pl = pick_text.lower().strip()
    
    # Corners
    if "corner" in pl:
        corners = match_stats.get("corners", {})
        total_corners = (corners.get("home", 0) or 0) + (corners.get("away", 0) or 0)
        if "over" in pl:
            try:
                line = float(pl.split("over")[1].split("corner")[0].strip())
                return total_corners > line
            except:
                return None
        if "under" in pl:
            try:
                line = float(pl.split("under")[1].split("corner")[0].strip())
                return total_corners < line
            except:
                return None
    
    # Shots on target / Tiros
    if "tiro" in pl or "shot" in pl:
        shots = match_stats.get("shots_on_target", {})
        total_shots = (shots.get("home", 0) or 0) + (shots.get("away", 0) or 0)
        if "over" in pl:
            try:
                line = float(''.join(c for c in pl.split("over")[1] if c.isdigit() or c == '.'))
                return total_shots > line
            except:
                return None
        if "under" in pl:
            try:
                line = float(''.join(c for c in pl.split("under")[1] if c.isdigit() or c == '.'))
                return total_shots < line
            except:
                return None
    
    # Cards / Tarjetas
    if "tarjeta" in pl or "card" in pl:
        cards = match_stats.get("cards", {})
        total_cards = (cards.get("home", 0) or 0) + (cards.get("away", 0) or 0)
        if "over" in pl:
            try:
                line = float(''.join(c for c in pl.split("over")[1] if c.isdigit() or c == '.'))
                return total_cards > line
            except:
                return None
        if "under" in pl:
            try:
                line = float(''.join(c for c in pl.split("under")[1] if c.isdigit() or c == '.'))
                return total_cards < line
            except:
                return None
    
    return None


def get_match_stats_from_api(home, away, football_api_key):
    """Fetch match statistics (corners, shots, cards) from API-Sports."""
    import requests
    from datetime import datetime, timezone, timedelta
    
    headers = {"x-apisports-key": football_api_key}
    base = "https://v3.football.api-sports.io"
    leagues = [39, 40, 94, 61, 140, 135, 78, 2, 143, 48, 137, 529]
    
    for days_back in range(0, 8):
        d = (datetime.now(timezone.utc) - timedelta(days=days_back)).strftime("%Y-%m-%d")
        for lid in leagues:
            for seas in [2026, 2025]:
                try:
                    resp = requests.get(f"{base}/fixtures",
                        headers=headers, params={"league": lid, "season": seas, "date": d}, timeout=10)
                    if resp.status_code != 200:
                        continue
                    for fix in resp.json().get("response", []):
                        fh = fix.get("teams", {}).get("home", {}).get("name", "")
                        fa = fix.get("teams", {}).get("away", {}).get("name", "")
                        status = fix.get("fixture", {}).get("status", {}).get("short", "")
                        if status in ("FT", "AET", "PEN") and fuzzy_match(fh, home) and fuzzy_match(fa, away):
                            fix_id = fix.get("fixture", {}).get("id")
                            if not fix_id:
                                continue
                            # Get statistics
                            stats_resp = requests.get(f"{base}/fixtures/statistics",
                                headers=headers, params={"fixture": fix_id}, timeout=10)
                            if stats_resp.status_code != 200:
                                continue
                            stats_data = stats_resp.json().get("response", [])
                            result = {"corners": {}, "shots_on_target": {}, "cards": {}}
                            for team_stats in stats_data:
                                team_name = team_stats.get("team", {}).get("name", "")
                                side = "home" if fuzzy_match(team_name, fh) else "away"
                                for stat in team_stats.get("statistics", []):
                                    stype = stat.get("type", "")
                                    val = stat.get("value") or 0
                                    if isinstance(val, str):
                                        try: val = int(val.replace("%",""))
                                        except: val = 0
                                    if "corner" in stype.lower():
                                        result["corners"][side] = val
                                    elif "shots on goal" in stype.lower() or "on target" in stype.lower():
                                        result["shots_on_target"][side] = val
                                    elif "yellow" in stype.lower():
                                        result["cards"][side] = result["cards"].get(side, 0) + val
                                    elif "red" in stype.lower():
                                        result["cards"][side] = result["cards"].get(side, 0) + val
                            return result
                except:
                    continue
    return None

