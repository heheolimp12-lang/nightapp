import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

from core.config import BOT_TOKEN
from api.auth import validate_init_data

user = {
    "id": 999999991,
    "first_name": "Test"
}

data = {
    "auth_date": str(int(time.time())),
    "user": json.dumps(user, separators=(",", ":"))
}

check_string = "\n".join(
    f"{key}={value}"
    for key, value in sorted(data.items())
)

secret_key = hmac.new(
    b"WebAppData",
    BOT_TOKEN.encode(),
    hashlib.sha256
).digest()

data_hash = hmac.new(
    secret_key,
    check_string.encode(),
    hashlib.sha256
).hexdigest()

data["hash"] = data_hash
init_data = urlencode(data)

result = validate_init_data(init_data)

assert result["id"] == 999999991
print("Тест авторизации: OK")

try:
    validate_init_data(init_data + "x")
    raise AssertionError("Повреждённые данные не были отклонены")
except ValueError:
    print("Тест неверной подписи: OK")
