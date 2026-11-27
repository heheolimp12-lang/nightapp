import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

from core.config import BOT_TOKEN
from core.database import get_balance, register_user
from api.app import app


def make_init_data(user):
    data = {
        "auth_date": str(int(time.time())),
        "user": json.dumps(user, separators=(",", ":"))
    }

    check_string = "\n".join(
        f"{key}={value}"
        for key, value in sorted(data.items())
    )

    secret = hmac.new(
        b"WebAppData",
        BOT_TOKEN.encode(),
        hashlib.sha256
    ).digest()

    data["hash"] = hmac.new(
        secret,
        check_string.encode(),
        hashlib.sha256
    ).hexdigest()

    return urlencode(data)


def test_mines_authorized_api():
    uid = 999999993

    user = {
        "id": uid,
        "first_name": "Mines API Test",
        "username": "mines_api_test"
    }

    register_user(uid, user["username"], user["first_name"])

    headers = {
        "Authorization": "tma " + make_init_data(user)
    }

    client = app.test_client()

    response = client.post(
        "/api/mines/start",
        json={"bet": 1000000000, "mines": 5},
        headers=headers
    )

    data = response.get_json()

    print("START:", response.status_code, data)

    assert response.status_code == 400 or not data["success"]
    assert data["error"] == "insufficient_balance"

    response = client.post(
        "/api/mines/open",
        json={"cell": 0},
        headers=headers
    )

    print("OPEN:", response.status_code, response.get_json())
    assert not response.get_json()["success"]

    response = client.post(
        "/api/mines/cashout",
        json={},
        headers=headers
    )

    print("CASHOUT:", response.status_code, response.get_json())
    assert not response.get_json()["success"]

    print("AUTHORIZED MINES API TEST PASSED")
