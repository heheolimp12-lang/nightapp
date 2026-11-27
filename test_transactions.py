from core.transactions import transfer, get_transactions
from core.database import get_user

print("Проверка несуществующего отправителя:")

result = transfer(
    999999991,
    999999992,
    100,
    "test-transfer-001"
)

print(result)

print("\nИстория тестового пользователя:")
print(get_transactions(999999991))

print("\nПроверка завершена.")
