
import os
import re

from flask import Flask, request, jsonify
from flask_cors import CORS

from api.auth import validate_init_data
from core.database import (
    register_user,
    get_user,
    get_balance,
    format_balance
)
from core.transactions import transfer, get_transactions

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

allowed_origin = os.getenv("APP_ORIGIN", "")

if allowed_origin:
    CORS(app, origins=[allowed_origin])
else:
    CORS(app)


def response(data, status=200):
    return jsonify(data), status


def authenticated_user():
    header = request.headers.get("Authorization", "")

    if not header.startswith("tma "):
        return None

    init_data = header[4:]

    try:
        return validate_init_data(init_data, max_age=3600)
    except (ValueError, TypeError):
        return None


def require_user():
    user = authenticated_user()

    if not user:
        return None, response({
            "success": False,
            "error": "unauthorized"
        }, 401)

    user_id = str(user["id"])

    register_user(
        user_id,
        user.get("username", ""),
        user.get("first_name", "")
    )

    return user, None


@app.get("/api/health")
def health():
    return response({
        "success": True,
        "service": "NC API",
        "status": "online"
    })


@app.get("/api/me")
def me():
    user, error = require_user()

    if error:
        return error

    profile = get_user(user["id"])

    return response({
        "success": True,
        "user": {
            "id": str(user["id"]),
            "username": user.get("username"),
            "first_name": user.get("first_name"),
            "balance": int(profile["balance"]),
            "balance_formatted": format_balance(
                profile["balance"]
            ),
            "currency": "NC",
            "reputation": int(profile.get("reputation", 0))
        }
    })


@app.get("/api/balance")
def balance():
    user, error = require_user()

    if error:
        return error

    amount = get_balance(user["id"])

    return response({
        "success": True,
        "balance": amount,
        "formatted": format_balance(amount),
        "currency": "NC"
    })


@app.post("/api/transfer")
def make_transfer():
    user, error = require_user()

    if error:
        return error

    data = request.get_json(silent=True) or {}

    receiver_id = data.get("receiver_id")
    amount = data.get("amount")
    request_id = data.get("request_id")

    try:
        receiver_id = str(int(receiver_id))
        amount = int(amount)
    except (ValueError, TypeError):
        return response({
            "success": False,
            "error": "invalid_parameters"
        }, 400)

    if amount <= 0 or amount > 10**15:
        return response({
            "success": False,
            "error": "invalid_amount"
        }, 400)

    if not isinstance(request_id, str) or not re.fullmatch(
        r"[a-zA-Z0-9_-]{16,64}", request_id
    ):
        return response({
            "success": False,
            "error": "invalid_request_id"
        }, 400)

    result = transfer(
        user["id"],
        receiver_id,
        amount,
        request_id=request_id
    )

    if not result["success"]:
        return response(result, 400)

    return response({
        "success": True,
        "amount": amount,
        "formatted": format_balance(amount),
        "currency": "NC",
        "transaction_id": result["transaction_id"]
    })

@app.get("/api/leaderboard")
def leaderboard():
    user, error = require_user()

    if error:
        return error

    from core.database import get_leaders

    leaders = get_leaders(30)

    result = []

    for index, player in enumerate(leaders):
        result.append({
            "rank": index + 1,
            "id": str(player["user_id"]),
            "username": player.get("username"),
            "first_name": player.get("first_name"),
            "balance": int(player["balance"]),
            "formatted_balance": format_balance(
                player["balance"]
            ),
            "currency": "NC"
        })

    return response({
        "success": True,
        "players": result
    })


@app.get("/api/profile/<int:player_id>")
def player_profile(player_id):
    user, error = require_user()
    if error:
        return error

    player = get_user(player_id)

    if not player:
        return response({
            "success": False,
            "error": "player_not_found"
        }, 404)

    return response({
        "success": True,
        "player": {
            "id": str(player_id),
            "username": player.get("username"),
            "first_name": player.get("first_name"),
            "balance": int(player.get("balance", 0)),
            "formatted_balance": format_balance(
                player.get("balance", 0)
            ),
            "reputation": int(player.get("reputation", 0)),
            "currency": "NC"
        }
    })


@app.get("/api/search")
def search_players():
    user, error = require_user()
    if error:
        return error

    query = request.args.get("q", "").strip().lstrip("@").lower()

    if len(query) < 2 or len(query) > 32:
        return response({
            "success": False,
            "error": "invalid_query"
        }, 400)

    players = get_leaders(1000)
    found = []

    for player in players:
        username = str(player.get("username") or "").lower()
        first_name = str(player.get("first_name") or "").lower()

        if query in username or query in first_name:
            found.append({
                "id": str(player["user_id"]),
                "username": player.get("username"),
                "first_name": player.get("first_name"),
                "balance": int(player.get("balance", 0)),
                "formatted_balance": format_balance(
                    player.get("balance", 0)
                )
            })

        if len(found) >= 20:
            break

    return response({
        "success": True,
        "players": found
    })


@app.get("/api/transactions")
def transactions():
    user, error = require_user()

    if error:
        return error

    try:
        limit = int(request.args.get("limit", 20))
    except ValueError:
        limit = 20

    limit = max(1, min(limit, 100))

    items = get_transactions(user["id"], limit)

    return response({
        "success": True,
        "transactions": items,
        "currency": "NC"
    })

from games.mines import start_game, open_cell, cashout


@app.post("/api/mines/start")
def mines_start():
    user, error = require_user()
    if error:
        return error

    data = request.get_json(silent=True) or {}

    result = start_game(
        user["id"],
        data.get("bet", 100),
        data.get("mines", 5)
    )

    return response(result)


@app.post("/api/mines/open")
def mines_open():
    user, error = require_user()
    if error:
        return error

    data = request.get_json(silent=True) or {}

    result = open_cell(
        user["id"],
        data.get("cell", -1)
    )

    return response(result)


@app.post("/api/mines/cashout")
def mines_cashout():
    user, error = require_user()
    if error:
        return error

    result = cashout(user["id"])

    return response(result)
