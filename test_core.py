from core.database import (
    register_user,
    get_user,
    get_balance,
    format_balance,
    get_leaders
)

user_id = 999999991

created = register_user(
    user_id,
    "test_player",
    "Test Player"
)

print("Регистрация:", "OK" if created else "Уже существует")

user = get_user(user_id)

print("Пользователь:", user)
print("Баланс:", format_balance(get_balance(user_id)), "NC")
print("Топ:", get_leaders(5))
