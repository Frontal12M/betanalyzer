"""JSON file storage for tickets, picks history, bot brain, telegram subs."""
import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(__file__))

TICKETS_FILE = os.path.join(BASE_DIR, "tickets.json")
PICKS_HISTORY_FILE = os.path.join(BASE_DIR, "picks_history.json")
BOT_FILE = os.path.join(BASE_DIR, "bot_brain.json")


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


def load_telegram_subs():
    from config import TELEGRAM_SUBS_FILE
    try:
        with open(TELEGRAM_SUBS_FILE, "r") as f:
            return json.load(f)
    except:
        return {"chat_ids": []}


def save_telegram_subs(data):
    from config import TELEGRAM_SUBS_FILE
    with open(TELEGRAM_SUBS_FILE, "w") as f:
        json.dump(data, f)
