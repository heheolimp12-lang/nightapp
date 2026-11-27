
import os
import time
import uuid

from core.database import execute_one, get_user


def _run(script, keys, args):
    command = [
        "EVAL",
        script,
        str(len(keys)),
        *keys,
        *[str(value) for value in args]
    ]
    return execute_one(command)


def _save_transaction(tx):
    import json

    encoded = json.dumps(tx, ensure_ascii=False)

    execute_one(["LPUSH", "nc:transactions:all", encoded])
    execute_one([
        "LPUSH",
        f"nc:transactions:{tx['sender']}",
        encoded
    ])

    if tx.get("receiver"):
        execute_one([
            "LPUSH",
            f"nc:transactions:{tx['receiver']}",
            encoded
        ])


TRANSFER_SCRIPT = """
if redis.call('EXISTS', KEYS[3]) == 1 then
    return 2
end

if redis.call('EXISTS', KEYS[1]) == 0 then
    return -1
end

if redis.call('EXISTS', KEYS[2]) == 0 then
    return -2
end

local amount = tonumber(ARGV[1])

if not amount or amount <= 0 or amount ~= math.floor(amount) then
    return -4
end

local balance = tonumber(
    redis.call('HGET', KEYS[1], 'balance') or '0'
)

if balance < amount then
    return -3
end

redis.call('HINCRBY', KEYS[1], 'balance', -amount)
redis.call('HINCRBY', KEYS[2], 'balance', amount)

local sender_id = ARGV[2]
local receiver_id = ARGV[3]
local txid = ARGV[4]
local now = ARGV[5]

local sender_balance = tonumber(
    redis.call('HGET', KEYS[1], 'balance')
)

local receiver_balance = tonumber(
    redis.call('HGET', KEYS[2], 'balance')
)

redis.call('ZADD', KEYS[4], sender_balance, sender_id)
redis.call('ZADD', KEYS[4], receiver_balance, receiver_id)

local tx = cjson.encode({
    id = txid,
    sender = sender_id,
    receiver = receiver_id,
    amount = amount,
    currency = 'NC',
    type = 'transfer',
    created_at = now
})

redis.call('SET', KEYS[3], tx)
redis.call('LPUSH', KEYS[5], tx)
redis.call('LPUSH', 'nc:transactions:' .. sender_id, tx)
redis.call('LPUSH', 'nc:transactions:' .. receiver_id, tx)

return 1
"""


def transfer(sender_id, receiver_id, amount, request_id=None):
    try:
        sender_id = str(int(sender_id))
        receiver_id = str(int(receiver_id))
        amount = int(amount)

        if amount <= 0:
            return {"success": False, "error": "invalid_amount"}

        if sender_id == receiver_id:
            return {"success": False, "error": "self_transfer"}

        request_id = request_id or uuid.uuid4().hex

        if not request_id.replace("-", "").isalnum():
            return {"success": False, "error": "invalid_request_id"}

        txid = f"transfer:{request_id}"

        result = _run(
            TRANSFER_SCRIPT,
            [
                f"nc:user:{sender_id}",
                f"nc:user:{receiver_id}",
                f"nc:idempotency:{txid}",
                "nc:leaderboard",
                "nc:transactions:all"
            ],
            [
                amount,
                sender_id,
                receiver_id,
                txid,
                int(time.time())
            ]
        )

        if result == 1:
            return {
                "success": True,
                "amount": amount,
                "transaction_id": txid
            }

        if result == 2:
            return {
                "success": True,
                "duplicate": True,
                "transaction_id": txid
            }

        errors = {
            -1: "sender_not_found",
            -2: "receiver_not_found",
            -3: "insufficient_balance",
            -4: "invalid_amount"
        }

        return {
            "success": False,
            "error": errors.get(result, "unknown_error")
        }

    except (ValueError, TypeError):
        return {"success": False, "error": "invalid_amount"}


CREDIT_SCRIPT = """
if redis.call('EXISTS', KEYS[2]) == 1 then
    return 2
end

if redis.call('EXISTS', KEYS[1]) == 0 then
    return -1
end

local amount = tonumber(ARGV[1])

if not amount or amount <= 0 or amount ~= math.floor(amount) then
    return -2
end

redis.call('HINCRBY', KEYS[1], 'balance', amount)

local balance = tonumber(
    redis.call('HGET', KEYS[1], 'balance')
)

redis.call('ZADD', KEYS[3], balance, ARGV[2])

local tx = cjson.encode({
    id = ARGV[3],
    sender = 'SYSTEM',
    receiver = ARGV[2],
    amount = amount,
    currency = 'NC',
    type = 'admin_credit',
    reason = ARGV[4],
    created_at = ARGV[5]
})

redis.call('SET', KEYS[2], tx)
redis.call('LPUSH', KEYS[4], tx)
redis.call('LPUSH', 'nc:transactions:' .. ARGV[2], tx)

return 1
"""


def admin_credit(admin_id, user_id, amount, request_id, reason="Admin credit"):
    admins = {
        x.strip()
        for x in os.getenv("ADMIN_IDS", "").split(",")
        if x.strip()
    }

    if str(admin_id) not in admins:
        return {"success": False, "error": "not_authorized"}

    try:
        user_id = str(int(user_id))
        amount = int(amount)

        if amount <= 0:
            return {"success": False, "error": "invalid_amount"}

        if not request_id or not request_id.replace("-", "").isalnum():
            return {"success": False, "error": "invalid_request_id"}

        txid = f"credit:{request_id}"

        result = _run(
            CREDIT_SCRIPT,
            [
                f"nc:user:{user_id}",
                f"nc:idempotency:{txid}",
                "nc:leaderboard",
                "nc:transactions:all"
            ],
            [
                amount,
                user_id,
                txid,
                str(reason)[:120],
                int(time.time())
            ]
        )

        if result == 1:
            return {
                "success": True,
                "amount": amount,
                "transaction_id": txid
            }

        if result == 2:
            return {
                "success": True,
                "duplicate": True,
                "transaction_id": txid
            }

        errors = {
            -1: "user_not_found",
            -2: "invalid_amount"
        }

        return {
            "success": False,
            "error": errors.get(result, "unknown_error")
        }

    except (ValueError, TypeError):
        return {"success": False, "error": "invalid_input"}


def get_transactions(user_id, limit=20):
    limit = max(1, min(int(limit), 100))

    data = execute_one([
        "LRANGE",
        f"nc:transactions:{int(user_id)}",
        "0",
        str(limit - 1)
    ])

    import json

    return [json.loads(item) for item in (data or [])]

