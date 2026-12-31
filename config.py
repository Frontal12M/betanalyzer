import os, json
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
    "bundesliga": 78, "ligue1": 61, "ligamx": 262,
    "champions": 2, "copadelrey": 143, "carabao": 48,
    "copaitalia": 137, "dfbpokal": 529,
    "championship": 40, "portugal": 94, "saudi": 307,
}

# Cache TTL (optimizado para estirar planes gratis)
CACHE_TTL_LIVE = 60          # 60s en vez de 30 — ahorra 50% de requests en vivo
CACHE_TTL_UPCOMING = 600     # 10 min — los próximos partidos no cambian seguido
CACHE_TTL_ODDS = 600         # 10 min — odds no cambian cada segundo
CACHE_TTL_ANALYSIS = 900     # 15 min — picks no necesitan refrescarse tan seguido
CACHE_TTL_STANDINGS = 3600   # 1 hora — standings cambian 1 vez al día
CACHE_TTL_RESULTS = 300      # 5 min — resultados recientes
CACHE_TTL_TEAM = 86400       # 24h — info de equipos casi nunca cambia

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
    "copadelrey": "soccer_spain_copa_del_rey",
    "championship": "soccer_efl_champ",
    "portugal": "soccer_portugal_primeira_liga",
    "ligue1": "soccer_france_ligue_one",
    "carabao": "soccer_england_efl_cup",
    "saudi": "soccer_saudi_arabia_pro_league",
}

# Live APIs (API-Sports)
LIVE_APIS = {
    "nba": "https://v2.nba.api-sports.io/games",
    "nhl": "https://v1.hockey.api-sports.io/games",
    "nfl": "https://v1.american-football.api-sports.io/games",
    "football": "https://v3.football.api-sports.io/fixtures",
}

# Auto-resolve: check every 2 minutes for finished games
AUTO_RESOLVE_INTERVAL = 120

# Telegram Bot
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "8611997266:AAFH5Gn4lOqTZQPtzVNskGL83AL7pZc9JpQ")
TELEGRAM_SUBS_FILE = os.path.join(os.path.dirname(__file__), "telegram_subs.json")
