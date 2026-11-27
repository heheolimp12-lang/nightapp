
import os
import requests

BOT_TOKEN = os.getenv("BOT_TOKEN")


def get_avatar(user_id):
    if not BOT_TOKEN:
        return None

    try:
        url = (
            f"https://api.telegram.org/bot{BOT_TOKEN}"
            f"/getUserProfilePhotos"
        )

        response = requests.get(
            url,
            params={
                "user_id": int(user_id),
                "limit": 1
            },
            timeout=5
        )

        data = response.json()

        if not data.get("ok"):
            return None

        photos = data["result"].get("photos", [])

        if not photos:
            return None

        photo = photos[0][-1]

        return photo.get("file_id")

    except Exception:
        return None

