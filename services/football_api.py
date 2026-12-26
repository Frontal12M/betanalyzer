"""API-Sports Football helper functions."""
import requests
from config import FOOTBALL_API_KEY, FOOTBALL_API_BASE, CACHE_TTL_TEAM
from services.cache import get_cached, set_cache, track_api
from utils.helpers import normalize_team_name


def search_team(name):
    cache_key = f"team_search_{name}"
    cached = get_cached(cache_key, CACHE_TTL_TEAM)
    if cached:
        return cached
    search_names = [name]
    normalized = normalize_team_name(name)
    if normalized != name:
        search_names.append(normalized)
    for search_name in search_names:
        try:
            resp = requests.get(f"{FOOTBALL_API_BASE}/teams",
                headers={"x-apisports-key": FOOTBALL_API_KEY},
                params={"search": search_name}, timeout=10)
            track_api("sports_api")
            if resp.status_code == 200:
                teams = resp.json().get("response", [])
                if teams:
                    result = {"id": teams[0]["team"]["id"], "name": teams[0]["team"]["name"], "logo": teams[0]["team"]["logo"]}
                    set_cache(cache_key, result)
                    return result
        except:
            pass
    return None


def get_team_fixtures(team_id, last=5):
    cache_key = f"team_fixtures_{team_id}_{last}"
    cached = get_cached(cache_key, 3600)
    if cached:
        return cached
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"team": team_id, "last": last}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            result = resp.json().get("response", [])
            set_cache(cache_key, result)
            return result
    except:
        pass
    return []


def get_fixture_stats(fixture_id):
    cache_key = f"fixture_stats_{fixture_id}"
    cached = get_cached(cache_key, CACHE_TTL_TEAM)
    if cached:
        return cached
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures/statistics",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"fixture": fixture_id}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            result = resp.json().get("response", [])
            set_cache(cache_key, result)
            return result
    except:
        pass
    return []


def get_h2h(team1_id, team2_id):
    cache_key = f"h2h_{team1_id}_{team2_id}"
    cached = get_cached(cache_key, CACHE_TTL_TEAM)
    if cached:
        return cached
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures/headtohead",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"h2h": f"{team1_id}-{team2_id}", "last": 5}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            result = resp.json().get("response", [])
            set_cache(cache_key, result)
            return result
    except:
        pass
    return []


def extract_stat(stats, stat_name):
    for s in stats:
        if s.get("type") == stat_name:
            return s.get("value", 0)
    return 0


def get_predictions(fixture_id):
    """Get API-Sports predictions for a fixture (6 algorithms)."""
    cache_key = f"predictions_{fixture_id}"
    cached = get_cached(cache_key, 3600)
    if cached:
        return cached
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/predictions",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"fixture": fixture_id}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            data = resp.json().get("response", [])
            if data:
                result = data[0]
                set_cache(cache_key, result)
                return result
    except:
        pass
    return None


def get_injuries(fixture_id=None, team_id=None, season=None):
    """Get injuries for a fixture or team."""
    cache_key = f"injuries_{fixture_id or team_id}"
    cached = get_cached(cache_key, 3600)
    if cached:
        return cached
    params = {}
    if fixture_id:
        params["fixture"] = fixture_id
    elif team_id and season:
        params["team"] = team_id
        params["season"] = season
    else:
        return []
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/injuries",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params=params, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            result = resp.json().get("response", [])
            set_cache(cache_key, result)
            return result
    except:
        pass
    return []


def get_lineups(fixture_id):
    """Get confirmed lineups for a fixture."""
    cache_key = f"lineups_{fixture_id}"
    cached = get_cached(cache_key, 600)
    if cached:
        return cached
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures/lineups",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"fixture": fixture_id}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            result = resp.json().get("response", [])
            set_cache(cache_key, result)
            return result
    except:
        pass
    return []


def get_fixture_by_teams(home_name, away_name, date=None):
    """Find upcoming fixture ID by team names."""
    from datetime import datetime, timezone
    if not date:
        date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cache_key = f"fixture_lookup_{home_name}_{away_name}_{date}"
    cached = get_cached(cache_key, 3600)
    if cached:
        return cached
    home_team = search_team(home_name)
    if not home_team:
        return None
    try:
        # Search next 7 days
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"team": home_team["id"], "next": 5}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            fixtures = resp.json().get("response", [])
            away_lower = away_name.lower()
            for fix in fixtures:
                away_team = fix.get("teams", {}).get("away", {}).get("name", "")
                home_t = fix.get("teams", {}).get("home", {}).get("name", "")
                if away_lower in away_team.lower() or away_lower in home_t.lower():
                    result = fix.get("fixture", {}).get("id")
                    set_cache(cache_key, result)
                    return result
    except:
        pass
    return None


def get_player_stats(team_id, season=None):
    """Get player statistics for a team (goals, assists, cards, minutes)."""
    from datetime import datetime
    if not season:
        now = datetime.now()
        season = now.year if now.month >= 8 else now.year - 1
    cache_key = f"player_stats_{team_id}_{season}"
    cached = get_cached(cache_key, 7200)  # 2 hour cache
    if cached:
        return cached
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/players",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"team": team_id, "season": season}, timeout=15)
        track_api("sports_api")
        if resp.status_code == 200:
            data = resp.json().get("response", [])
            players = []
            for p in data:
                player = p.get("player", {})
                stats_list = p.get("statistics", [])
                if not stats_list:
                    continue
                # Aggregate stats across all competitions
                total_goals = 0
                total_assists = 0
                total_shots = 0
                total_shots_on = 0
                total_minutes = 0
                total_appearances = 0
                total_yellows = 0
                total_reds = 0
                total_passes = 0
                total_key_passes = 0
                position = ""
                for st in stats_list:
                    goals = st.get("goals", {})
                    total_goals += goals.get("total") or 0
                    total_assists += goals.get("assists") or 0
                    games = st.get("games", {})
                    total_minutes += games.get("minutes") or 0
                    total_appearances += games.get("appearences") or 0
                    if not position:
                        position = games.get("position", "")
                    shots = st.get("shots", {})
                    total_shots += shots.get("total") or 0
                    total_shots_on += shots.get("on") or 0
                    cards = st.get("cards", {})
                    total_yellows += cards.get("yellow") or 0
                    total_reds += cards.get("red") or 0
                    passes = st.get("passes", {})
                    total_passes += passes.get("total") or 0
                    total_key_passes += passes.get("key") or 0

                if total_appearances == 0:
                    continue

                # Calculate per-game averages
                per_game = total_appearances
                players.append({
                    "name": player.get("name", ""),
                    "firstname": player.get("firstname", ""),
                    "lastname": player.get("lastname", ""),
                    "age": player.get("age"),
                    "photo": player.get("photo", ""),
                    "position": position,
                    "appearances": total_appearances,
                    "minutes": total_minutes,
                    "goals": total_goals,
                    "assists": total_assists,
                    "shots": total_shots,
                    "shots_on_target": total_shots_on,
                    "yellow_cards": total_yellows,
                    "red_cards": total_reds,
                    "passes": total_passes,
                    "key_passes": total_key_passes,
                    "goals_per_game": round(total_goals / per_game, 2) if per_game else 0,
                    "shots_per_game": round(total_shots / per_game, 1) if per_game else 0,
                    "goal_probability": min(round(total_goals / per_game * 100, 1), 95) if per_game else 0,
                })
            # Sort by goals descending
            players.sort(key=lambda x: x["goals"], reverse=True)
            set_cache(cache_key, players)
            return players
    except Exception as e:
        print(f"[Player Stats] Error: {e}")
    return []


def get_fixture_events(fixture_id):
    """Get events (goals, cards, subs) for a fixture."""
    cache_key = f"fixture_events_{fixture_id}"
    cached = get_cached(cache_key, 3600)
    if cached:
        return cached
    try:
        resp = requests.get(f"{FOOTBALL_API_BASE}/fixtures/events",
            headers={"x-apisports-key": FOOTBALL_API_KEY},
            params={"fixture": fixture_id}, timeout=10)
        track_api("sports_api")
        if resp.status_code == 200:
            result = resp.json().get("response", [])
            set_cache(cache_key, result)
            return result
    except:
        pass
    return []
