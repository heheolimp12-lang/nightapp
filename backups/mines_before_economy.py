
import json
import secrets
import time
import uuid
import math

from core.database import execute_one


def start_game(user_id, bet, mines_count=5):
    user_id = str(int(user_id))
    bet = int(bet)
    mines_count = int(mines_count)

    if bet <= 0 or bet > 1_000_000_000:
        return {"success": False, "error": "invalid_bet"}

    if not 1 <= mines_count <= 24:
        return {"success": False, "error": "invalid_mines_count"}

    active_key = f"nc:mines:active:{user_id}"

    if execute_one(["EXISTS", active_key]):
        return {"success": False, "error": "game_already_active"}

    positions = secrets.SystemRandom().sample(
        range(25), mines_count
    )

    game_id = uuid.uuid4().hex

    game = {
        "id": game_id,
        "user_id": user_id,
        "bet": bet,
        "mines_count": mines_count,
        "mines": positions,
        "opened": [],
        "status": "active",
        "created_at": int(time.time())
    }

    execute_one([
        "SET",
        active_key,
        json.dumps(game),
        "EX",
        "3600",
        "NX"
    ])

    saved = execute_one(["GET", active_key])

    if not saved:
        return {"success": False, "error": "game_already_active"}

    return {
        "success": True,
        "game_id": game_id,
        "bet": bet,
        "mines_count": mines_count,
        "cells": 25,
        "status": "active"
    }


def open_cell(user_id, cell):
    user_id = str(int(user_id))
    cell = int(cell)

    if not 0 <= cell < 25:
        return {"success": False, "error": "invalid_cell"}

    key = f"nc:mines:active:{user_id}"
    raw = execute_one(["GET", key])

    if not raw:
        return {"success": False, "error": "game_not_found"}

    game = json.loads(raw)

    if game["status"] != "active":
        return {"success": False, "error": "game_finished"}

    if cell in game["opened"]:
        return {"success": False, "error": "cell_already_opened"}

    game["opened"].append(cell)

    if cell in game["mines"]:
        game["status"] = "lost"
        execute_one(["DEL", key])

        return {
            "success": True,
            "result": "mine",
            "mines": game["mines"],
            "status": "lost"
        }

    safe_count = len(game["opened"])

    probability = 1.0

    for i in range(safe_count):
        probability *= (
            (25 - game["mines_count"] - i) /
            (25 - i)
        )

    multiplier = round(1 / probability, 4)

    game["multiplier"] = multiplier
    game["potential_win"] = math.floor(
        game["bet"] * multiplier
    )

    execute_one([
        "SET",
        key,
        json.dumps(game),
        "EX",
        "3600"
    ])

    return {
        "success": True,
        "result": "safe",
        "opened": safe_count,
        "multiplier": multiplier,
        "potential_win": game["potential_win"],
        "status": "active"
    }


def cashout(user_id):
    user_id = str(int(user_id))
    key = f"nc:mines:active:{user_id}"

    raw = execute_one(["GET", key])

    if not raw:
        return {"success": False, "error": "game_not_found"}

    game = json.loads(raw)

    if game["status"] != "active":
        return {"success": False, "error": "game_finished"}

    if not game["opened"]:
        return {"success": False, "error": "open_a_cell_first"}

    game["status"] = "cashed_out"
    game["payout"] = game["potential_win"]

    execute_one(["DEL", key])

    return {
        "success": True,
        "payout": game["payout"],
        "bet": game["bet"],
        "multiplier": game["multiplier"],
        "status": "cashed_out"
    }

