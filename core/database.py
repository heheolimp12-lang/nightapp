
import os
import requests
from dotenv import load_dotenv

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "").rstrip("/")
REDIS_TOKEN = os.getenv("REDIS_TOKEN", "")

HEADERS = {
    "Authorization": f"Bearer {REDIS_TOKEN}",
    "Content-Type": "application/json"
}


def execute(commands):
    if not REDIS_URL or not REDIS_TOKEN:
        raise RuntimeError("Redis credentials are missing")

    response = requests.post(
        f"{REDIS_URL}/pipeline",
        headers=HEADERS,
        json=commands,
        timeout=15
    )
    response.raise_for_status()

    result = response.json()

    for item in result:
        if item.get("error"):
            raise RuntimeError(item["error"])

    return [item.get("result") for item in result]


def execute_one(command):
    return execute([command])[0]


def register_user(user_id, username, first_name):
    script = """
    local key = KEYS[1]
    local top = KEYS[2]

    if redis.call('EXISTS', key) == 1 then
        return 0
    end

    redis.call('HSET', key,
        'user_id', ARGV[1],
        'username', ARGV[2],
        'first_name', ARGV[3],
        'balance', '0',
        'reputation', '0',
        'created_at', ARGV[4]
    )

    redis.call('ZADD', top, 0, ARGV[1])

    return 1
    """

    import time

    result = execute_one([
        "EVAL", script, "2",
        f"nc:user:{user_id}",
        "nc:leaderboard",
        str(user_id),
        username or "",
        first_name or "",
        str(int(time.time()))
    ])

    return bool(result)


def get_user(user_id):
    data = execute_one([
        "HGETALL", f"nc:user:{user_id}"
    ])

    if not data:
        return None

    return dict(zip(data[::2], data[1::2]))


def get_balance(user_id):
    user = get_user(user_id)

    if not user:
        return None

    return int(user["balance"])


def format_balance(amount):
    return f"{int(amount):,}".replace(",", " ")


def transfer(sender_id, receiver_id, amount):
    amount = int(amount)

    if amount <= 0:
        return {"success": False, "error": "invalid_amount"}

    if str(sender_id) == str(receiver_id):
        return {"success": False, "error": "self_transfer"}

    script = """
    local sender = KEYS[1]
    local receiver = KEYS[2]
    local txkey = KEYS[3]
    local top = KEYS[4]

    local amount = tonumber(ARGV[1])
    local txid = ARGV[2]
    local now = ARGV[3]

    if redis.call('EXISTS', sender) == 0 then
        return -1
    end

    if redis.call('EXISTS', receiver) == 0 then
        return -2
    end

    local balance = tonumber(redis.call('HGET', sender, 'balance') or '0')

    if balance < amount then
        return -3
    end

    redis.call('HINCRBY', sender, 'balance', -amount)
    redis.call('HINCRBY', receiver, 'balance', amount)

    local sender_balance = tonumber(redis.call('HGET', sender, 'balance'))
    local receiver_balance = tonumber(redis.call('HGET', receiver, 'balance'))

    redis.call('ZADD', top, sender_balance, string.match(sender, 'nc:user:(.+)'))
    redis.call('ZADD', top, receiver_balance, string.match(receiver, 'nc:user:(.+)'))

    local tx = cjson.encode({
        id = txid,
        sender = string.match(sender, 'nc:user:(.+)'),
        receiver = string.match(receiver, 'nc:user:(.+)'),
        amount = amount,
        currency = 'NC',
        created_at = now,
        type = 'transfer'
    })

    redis.call('LPUSH', txkey, tx)
    redis.call('LPUSH', 'nc:transactions:' .. string.match(sender, 'nc:user:(.+)'), tx)
    redis.call('LPUSH', 'nc:transactions:' .. string.match(receiver, 'nc:user:(.+)'), tx)

    return 1
    """

    import time
    import uuid

    result = execute_one([
        "EVAL", script, "4",
        f"nc:user:{sender_id}",
        f"nc:user:{receiver_id}",
        "nc:transactions:all",
        "nc:leaderboard",
        str(amount),
        uuid.uuid4().hex,
        str(int(time.time()))
    ])

    errors = {
        -1: "sender_not_found",
        -2: "receiver_not_found",
        -3: "insufficient_balance"
    }

    if result != 1:
        return {
            "success": False,
            "error": errors.get(result, "unknown_error")
        }

    return {"success": True, "amount": amount}


def get_leaders(limit=30):
    data = execute_one([
        "ZREVRANGE", "nc:leaderboard",
        "0", str(limit - 1), "WITHSCORES"
    ])

    leaders = []

    for i in range(0, len(data), 2):
        user_id = data[i]
        balance = int(float(data[i + 1]))
        user = get_user(user_id)

        if user:
            leaders.append({
                "user_id": user_id,
                "username": user.get("username", ""),
                "first_name": user.get("first_name", ""),
                "balance": balance
            })

    return leaders

