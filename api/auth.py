import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl

from core.config import BOT_TOKEN


def validate_init_data(init_data: str, max_age: int = 86400) -> dict:
    if not init_data or not isinstance(init_data, str):
        raise ValueError("missing_init_data")

    try:
        pairs = parse_qsl(
            init_data,
            keep_blank_values=True,
            strict_parsing=True
        )
    except ValueError:
        raise ValueError("invalid_init_data")

    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError("duplicate_parameter")
        data[key] = value

    received_hash = data.pop("hash", None)
    if not received_hash:
        raise ValueError("missing_hash")

    check_string = "\n".join(
        f"{key}={value}"
        for key, value in sorted(data.items())
    )

    secret_key = hmac.new(
        key=b"WebAppData",
        msg=BOT_TOKEN.encode(),
        digestmod=hashlib.sha256
    ).digest()

    calculated_hash = hmac.new(
        key=secret_key,
        msg=check_string.encode(),
        digestmod=hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(calculated_hash, received_hash):
        raise ValueError("invalid_signature")

    try:
        auth_date = int(data["auth_date"])
        user = json.loads(data["user"])
    except (KeyError, ValueError, TypeError, json.JSONDecodeError):
        raise ValueError("invalid_user_data")

    now = int(time.time())

    if auth_date > now + 60:
        raise ValueError("auth_date_in_future")

    if now - auth_date > max_age:
        raise ValueError("init_data_expired")

    if not isinstance(user, dict) or not user.get("id"):
        raise ValueError("invalid_telegram_user")

    return user
