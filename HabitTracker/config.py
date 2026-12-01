from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DATABASE_PATH = BASE_DIR / "app.db"

MAX_HABIT_NAME_LENGTH = 50
MIN_LOGIN_LENGTH = 3
MAX_LOGIN_LENGTH = 30
MIN_PASSWORD_LENGTH = 8
MAX_PAST_DAYS = 7