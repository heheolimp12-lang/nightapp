import json
import math
import secrets
import time
import uuid

from core.database import execute_one


def _run(script, keys, args):
    command = [
        "EVAL",
        script,
        str(len(keys)),
        *keys,
        *[str(value) for value in args]
    ]

    raw = execute_one(command)

    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")

    if isinstance(raw, str):
        return json.loads(raw)

    if isinstance(raw, dict):
        return raw

    raise RuntimeError("Invalid Redis script response")


START_SCRIPT = """
local user = KEYS[1]
local active = KEYS[2]
local leaderboard = KEYS[3]
local alltx = KEYS[4]
local usertx = KEYS[5]

if redis.call('EXISTS', user) == 0 then
    return cjson.encode({success=false,error='user_not_found'})
end

if redis.call('EXISTS', active) == 1 then
    return cjson.encode({success=false,error='game_already_active'})
end

local bet = tonumber(ARGV[2])
local balance = tonumber(redis.call('HGET', user, 'balance') or '0')

if balance < bet then
    return cjson.encode({success=false,error='insufficient_balance'})
end

local saved = redis.call('SET', active, ARGV[1], 'EX', 3600, 'NX')

if not saved then
    return cjson.encode({success=false,error='game_already_active'})
end

redis.call('HINCRBY', user, 'balance', -bet)

local new_balance = tonumber(redis.call('HGET', user, 'balance'))
redis.call('ZADD', leaderboard, new_balance, ARGV[3])

local tx = cjson.encode({
    id = 'mines_bet:' .. ARGV[4],
    sender = ARGV[3],
    receiver = 'SYSTEM',
    amount = bet,
    currency = 'NC',
    type = 'mines_bet',
    created_at = ARGV[5]
})

redis.call('LPUSH', alltx, tx)
redis.call('LPUSH', usertx, tx)

return cjson.encode({
    success=true,
    game_id=ARGV[4],
    bet=bet,
    balance=new_balance,
    status='active'
})
"""


OPEN_SCRIPT = """
local active = KEYS[1]
local alltx = KEYS[2]
local usertx = KEYS[3]

local raw = redis.call('GET', active)

if not raw then
    return cjson.encode({success=false,error='game_not_found'})
end

local game = cjson.decode(raw)
local cell = tonumber(ARGV[1])

if cell < 0 or cell > 24 then
    return cjson.encode({success=false,error='invalid_cell'})
end

for _, opened_cell in ipairs(game.opened) do
    if opened_cell == cell then
        return cjson.encode({
            success=false,
            error='cell_already_opened'
        })
    end
end

local is_mine = false

for _, mine in ipairs(game.mines) do
    if mine == cell then
        is_mine = true
        break
    end
end

if is_mine then
    redis.call('DEL', active)

    local tx = cjson.encode({
        id = 'mines_loss:' .. game.id,
        sender = game.user_id,
        receiver = 'SYSTEM',
        amount = 0,
        currency = 'NC',
        type = 'mines_loss',
        bet = game.bet,
        created_at = ARGV[2]
    })

    redis.call('LPUSH', alltx, tx)
    redis.call('LPUSH', usertx, tx)

    return cjson.encode({
        success=true,
        result='mine',
        mines=game.mines,
        status='lost'
    })
end

table.insert(game.opened, cell)

local safe_count = #game.opened
local probability = 1

for i = 0, safe_count - 1 do
    probability = probability *
        ((25 - game.mines_count - i) / (25 - i))
end

local multiplier = math.floor((1 / probability) * 10000 + 0.5) / 10000
local potential_win = math.floor(game.bet * multiplier)

game.multiplier = multiplier
game.potential_win = potential_win

redis.call('SET', active, cjson.encode(game), 'EX', 3600)

return cjson.encode({
    success=true,
    result='safe',
    opened=safe_count,
    multiplier=multiplier,
    potential_win=potential_win,
    status='active'
})
"""


CASHOUT_SCRIPT = """
local active = KEYS[1]
local user = KEYS[2]
local leaderboard = KEYS[3]
local alltx = KEYS[4]
local usertx = KEYS[5]

local raw = redis.call('GET', active)

if not raw then
    return cjson.encode({success=false,error='game_not_found'})
end

local game = cjson.decode(raw)

if #game.opened == 0 then
    return cjson.encode({
        success=false,
        error='open_a_cell_first'
    })
end

if redis.call('EXISTS', user) == 0 then
    return cjson.encode({success=false,error='user_not_found'})
end

local payout = tonumber(game.potential_win or 0)

if payout <= 0 then
    return cjson.encode({success=false,error='invalid_payout'})
end

redis.call('HINCRBY', user, 'balance', payout)

local balance = tonumber(redis.call('HGET', user, 'balance'))

redis.call('ZADD', leaderboard, balance, game.user_id)

local tx = cjson.encode({
    id = 'mines_payout:' .. game.id,
    sender = 'SYSTEM',
    receiver = game.user_id,
    amount = payout,
    currency = 'NC',
    type = 'mines_payout',
    bet = game.bet,
    multiplier = game.multiplier,
    created_at = ARGV[1]
})

redis.call('LPUSH', alltx, tx)
redis.call('LPUSH', usertx, tx)
redis.call('DEL', active)

return cjson.encode({
    success=true,
    payout=payout,
    bet=game.bet,
    multiplier=game.multiplier,
    balance=balance,
    status='cashed_out'
})
"""


def start_game(user_id, bet, mines_count=5):
    try:
        if isinstance(bet, bool) or isinstance(mines_count, bool):
            return {"success": False, "error": "invalid_parameters"}

        user_id = str(int(user_id))
        bet = int(bet)
        mines_count = int(mines_count)

        if bet <= 0 or bet > 1_000_000_000:
            return {"success": False, "error": "invalid_bet"}

        if not 1 <= mines_count <= 24:
            return {"success": False, "error": "invalid_mines_count"}

        game_id = uuid.uuid4().hex

        game = {
            "id": game_id,
            "user_id": user_id,
            "bet": bet,
            "mines_count": mines_count,
            "mines": secrets.SystemRandom().sample(
                range(25), mines_count
            ),
            "opened": [],
            "status": "active",
            "created_at": int(time.time())
        }

        result = _run(
            START_SCRIPT,
            [
                f"nc:user:{user_id}",
                f"nc:mines:active:{user_id}",
                "nc:leaderboard",
                "nc:transactions:all",
                f"nc:transactions:{user_id}"
            ],
            [
                json.dumps(game),
                bet,
                user_id,
                game_id,
                int(time.time())
            ]
        )

        if result.get("success"):
            result.update({
                "mines_count": mines_count,
                "cells": 25
            })

        return result

    except (ValueError, TypeError):
        return {"success": False, "error": "invalid_parameters"}


def open_cell(user_id, cell):
    try:
        if isinstance(cell, bool):
            return {"success": False, "error": "invalid_cell"}

        user_id = str(int(user_id))
        cell = int(cell)

        if not 0 <= cell < 25:
            return {"success": False, "error": "invalid_cell"}

        return _run(
            OPEN_SCRIPT,
            [
                f"nc:mines:active:{user_id}",
                "nc:transactions:all",
                f"nc:transactions:{user_id}"
            ],
            [
                cell,
                int(time.time())
            ]
        )

    except (ValueError, TypeError):
        return {"success": False, "error": "invalid_parameters"}


def cashout(user_id):
    try:
        user_id = str(int(user_id))

        return _run(
            CASHOUT_SCRIPT,
            [
                f"nc:mines:active:{user_id}",
                f"nc:user:{user_id}",
                "nc:leaderboard",
                "nc:transactions:all",
                f"nc:transactions:{user_id}"
            ],
            [int(time.time())]
        )

    except (ValueError, TypeError):
        return {"success": False, "error": "invalid_parameters"}
