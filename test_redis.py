import os
import requests
from dotenv import load_dotenv

load_dotenv()

url = os.getenv("REDIS_URL")
token = os.getenv("REDIS_TOKEN")

if not url or not token:
    print("❌ Не найдены настройки Redis в .env")
    raise SystemExit(1)

headers = {
    "Authorization": f"Bearer {token}",
    "Content-Type": "application/json"
}

try:
    response = requests.post(
        url.rstrip("/") + "/pipeline",
        headers=headers,
        json=[
            ["SET", "nightapp_test", "connected"],
            ["GET", "nightapp_test"]
        ],
        timeout=15
    )

    response.raise_for_status()
    result = response.json()

    if result[0].get("result") == "OK" and result[1].get("result") == "connected":
        print("✅ Redis успешно подключён!")
        print("✅ Запись данных работает!")
        print("✅ Чтение данных работает!")
    else:
        print("❌ Redis ответил, но проверка не пройдена.")
        print(result)

except Exception as e:
    print("❌ Ошибка подключения:", type(e).__name__)
