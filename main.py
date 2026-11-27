import os
import telebot
from dotenv import load_dotenv

from bot.handlers import register_handlers

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN")

if not TOKEN:
    raise RuntimeError("BOT_TOKEN не найден в .env")

bot = telebot.TeleBot(
    TOKEN,
    parse_mode="HTML",
    threaded=True
)

register_handlers(bot)

print("🚀 NC Platform Bot запущен!")
print("Ожидаю сообщения...")

bot.infinity_polling(
    skip_pending=True,
    timeout=30,
    long_polling_timeout=30
)
