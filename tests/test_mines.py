import pytest

from games.mines import start_game, open_cell, cashout
from core.database import get_balance, execute_one


TEST_USER = 999999991


def test_invalid_bet():
    result = start_game(TEST_USER, 0, 5)
    assert result["success"] is False
    assert result["error"] == "invalid_bet"


def test_invalid_mines_count():
    result = start_game(TEST_USER, 100, 25)
    assert result["success"] is False
    assert result["error"] == "invalid_mines_count"


def test_insufficient_balance():
    result = start_game(TEST_USER, 100, 5)

    assert result["success"] is False
    assert result["error"] == "insufficient_balance"


def test_no_active_game():
    key = f"nc:mines:active:{TEST_USER}"

    execute_one(["DEL", key])

    result = open_cell(TEST_USER, 0)

    assert result["success"] is False
    assert result["error"] == "game_not_found"


def test_cashout_without_game():
    key = f"nc:mines:active:{TEST_USER}"

    execute_one(["DEL", key])

    result = cashout(TEST_USER)

    assert result["success"] is False
    assert result["error"] == "game_not_found"

def test_game_already_active():
    from core.database import execute_one

    key = f"nc:mines:active:{TEST_USER}"
    execute_one(["SET", key, '{"status":"active"}', "EX", "60"])

    result = start_game(TEST_USER, 100, 5)

    assert result["success"] is False
    assert result["error"] == "game_already_active"

    execute_one(["DEL", key])

def test_invalid_cell():
    result = open_cell(TEST_USER, 25)

    assert result["success"] is False
    assert result["error"] == "invalid_cell"
