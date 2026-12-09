import os
from dotenv import load_dotenv
load_dotenv()

# API Keys
ODDS_API_KEY = os.environ.get("ODDS_API_KEY", "")
ODDS_API_BASE = "https://api.the-odds-api.com/v4"
ODDS_REGIONS = "us"
ODDS_MARKETS = "h2h,spreads,totals"

FOOTBALL_API_KEY = os.environ.get("FOOTBALL_API_KEY", "")
FOOTBALL_API_BASE = "https://v3.football.api-sports.io"

FOOTBALL_LEAGUES = {
    "laliga": 140, "premier": 39, "seriea": 135,
    "bundesliga": 78, "ligue1": 61, "ligamx": 262, "champions": 2,
}

# Cache
CACHE_TTL_LIVE = 30
CACHE_TTL_UPCOMING = 300
CACHE_TTL_ODDS = 300

# Server
PORT = int(os.environ.get("PORT", 5000))
FRONTEND_URL = os.environ.get("FRONTEND_URL", "*")

# Sports (The Odds API)
SPORTS = {
    "nfl": "americanfootball_nfl",
    "nba": "basketball_nba",
    "nhl": "icehockey_nhl",
    "mlb": "baseball_mlb",
    "mls": "soccer_usa_mls",
    "ligamx": "soccer_mexico_ligamx",
    "laliga": "soccer_spain_la_liga",
    "premier": "soccer_epl",
    "seriea": "soccer_italy_serie_a",
    "bundesliga": "soccer_germany_bundesliga",
    "champions": "soccer_uefa_champs_league",
}

# Live APIs (API-Sports)
LIVE_APIS = {
    "nba": "https://v2.nba.api-sports.io/games",
    "nhl": "https://v1.hockey.api-sports.io/games",
    "nfl": "https://v1.american-football.api-sports.io/games",
    "football": "https://v3.football.api-sports.io/fixtures",
}
