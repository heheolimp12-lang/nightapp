
import telebot
from telebot import types

from core.database import (
    register_user,
    get_user,
    get_balance,
    format_balance,
    get_leaders
)

import os
from dotenv import load_dotenv

load_dotenv()

APP_URL = os.getenv("APP_URL", "https://nightapp.vercel.app")


def register_handlers(bot):
    @bot.message_handler(
        func=lambda m: m.chat.type in ["group", "supergroup"],
        content_types=["text"]
    )
    def track_group_users(message):
        if not message.from_user or message.from_user.is_bot:
            return

        user = message.from_user

        register_user(
            user.id,
            user.username,
            user.first_name
        )

        from core.database import execute_one

        execute_one([
            "SADD",
            f"nc:chat:{message.chat.id}:members",
            str(user.id)
        ])

    @bot.message_handler(commands=["start"], chat_types=["private"])
    def start(message):
        user = message.from_user

        register_user(
            user.id,
            user.username,
            user.first_name
        )

        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton(
                "🎮 Открыть приложение",
                web_app=types.WebAppInfo(url=APP_URL)
            )
        )

        markup.add(
            types.InlineKeyboardButton(
                "🕹️ Меню",
                callback_data="menu"
            ),
            types.InlineKeyboardButton(
                "ℹ️ Информация",
                callback_data="info"
            )
        )

        markup.add(
            types.InlineKeyboardButton(
                "💬 Чат игроков",
                url="https://t.me/nightcoinschat"
            ),
            types.InlineKeyboardButton(
                "📢 Наш канал",
                url="https://t.me/nightcoincahnnel"
            )
        )

        markup.add(
            types.InlineKeyboardButton(
                "👥 Создать сквад",
                callback_data="squad"
            )
        )

        markup.add(
            types.InlineKeyboardButton(
                "👨‍💻 Разработчикам",
                callback_data="developers"
            )
        )

        markup.add(
            types.InlineKeyboardButton(
                "🛠️ Поддержка",
                url="https://t.me/hightcoinsupport"
            )
        )

        markup.add(
            types.InlineKeyboardButton(
                "📜 Правила",
                url="https://bytecoin.space/rules/"
            ),
            types.InlineKeyboardButton(
                "📄 Соглашение",
                url="https://bytecoin.space/terms/"
            )
        )

        markup.add(
            types.InlineKeyboardButton(
                "🔒 Политика конфиденциальности",
                url="https://bytecoin.space/privacy/"
            )
        )

        bot.send_message(
            message.chat.id,
            "🚀 Салам, майнер!\n\n"
            "NC ждет: кликай, собирай, топай в рейтинге.\n"
            "Апгрейд → доход ↑ → крипто-царь.\n\n"
            "Погнали? 🎮",
            reply_markup=markup
        )

    @bot.message_handler(
        func=lambda m: m.text and m.text.lower().strip() == "бал",
        chat_types=["group", "supergroup"]
    )
    def balance(message):
        user = message.from_user

        register_user(
            user.id,
            user.username,
            user.first_name
        )

        amount = get_balance(user.id)

        bot.reply_to(
            message,
            f"💰 Ваш баланс: *{format_balance(amount)} NC*",
            parse_mode="Markdown",
            reply_markup=types.InlineKeyboardMarkup().add(
                types.InlineKeyboardButton(
                    "🎮 Открыть приложение",
                    web_app=types.WebAppInfo(url=APP_URL)
                )
            )
        )

    @bot.message_handler(
        func=lambda m: m.text and m.text.lower().strip() == "топ",
        chat_types=["group", "supergroup"]
    )
    def top(message):
        members = set()
        offset = None

        try:
            while True:
                result = bot.get_chat_members_count(message.chat.id)
                break

            # Telegram Bot API не предоставляет полный список
            # участников группы. Поэтому используем только
            # пользователей, зарегистрированных ботом в группе.
            from core.database import execute_one

            ids = execute_one([
                "SMEMBERS",
                f"nc:chat:{message.chat.id}:members"
            ])

            members = set(ids or [])

        except Exception:
            members = set()

        if not members:
            bot.reply_to(
                message,
                "🏆 Пока нет игроков в рейтинге этой беседы."
            )
            return

        leaders = get_leaders(100)
        leaders = [
            item for item in leaders
            if str(item["user_id"]) in members
        ][:30]

        if not leaders:
            bot.reply_to(message, "🏆 Рейтинг пока пуст.")
            return

        text = "🏆 *Рейтинг игроков в чате по количеству коинов:*\n\n"

        medals = ["🥇", "🥈", "🥉"]

        for index, player in enumerate(leaders):
            name = player["first_name"] or player["username"] or "Игрок"
            user_id = player["user_id"]

            if index < 3:
                prefix = medals[index]
            else:
                prefix = f"{index + 1}."

            text += (
                f'{prefix} [{name}](tg://user?id={user_id}) '
                f'*{format_balance(player["balance"])} NC*\n'
            )

        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton(
                "🎮 Открыть приложение",
                web_app=types.WebAppInfo(url=APP_URL)
            )
        )

        bot.send_message(
            message.chat.id,
            text,
            parse_mode="Markdown",
            reply_markup=markup
        )

