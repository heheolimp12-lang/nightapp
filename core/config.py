import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
REDIS_URL = os.getenv("REDIS_URL")
REDIS_TOKEN = os.getenv("REDIS_TOKEN")
API_SECRET = os.getenv("API_SECRET")

APP_URL = os.getenv("APP_URL")

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN отсутствует")

if not REDIS_URL or not REDIS_TOKEN:
    raise RuntimeError("Redis не настроен")

if not API_SECRET or len(API_SECRET) < 32:
    raise RuntimeError("API_SECRET должен содержать минимум 32 символа")
