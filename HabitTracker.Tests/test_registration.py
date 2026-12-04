
"""Автоматические тесты регистрации пользователей."""

import pytest

from auth import register_user
from database import get_connection


def test_registration_success(db_path):
    """REG-01. Успешная регистрация пользователя."""

    user_id = register_user("test_user", "Test12345")

    # Получение зарегистрированного пользователя из БД
    with get_connection(db_path) as connection:
        user = connection.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()

    # Проверка сохранения данных пользователя
    assert user is not None
    assert user["login"] == "test_user"

    # Проверка отсутствия пароля в открытом виде
    assert user["password_hash"] != "Test12345"


def test_empty_login(db_path):
    """REG-02. Регистрация с пустым логином."""

    with pytest.raises(ValueError):
        register_user("", "Test12345")


def test_short_login(db_path):
    """REG-03. Регистрация со слишком коротким логином."""

    with pytest.raises(ValueError):
        register_user("ab", "Test12345")


def test_minimum_login_length(db_path):
    """REG-04. Проверка минимальной длины логина."""

    assert register_user("abc", "Test12345") > 0


def test_maximum_login_length(db_path):
    """REG-05. Проверка максимальной длины логина."""

    assert register_user("a" * 30, "Test12345") > 0


def test_long_login(db_path):
    """REG-06. Превышение допустимой длины логина."""

    with pytest.raises(ValueError):
        register_user("a" * 31, "Test12345")


def test_short_password(db_path):
    """REG-07. Регистрация со слишком коротким паролем."""

    with pytest.raises(ValueError):
        register_user("test_user", "1234567")


def test_minimum_password_length(db_path):
    """REG-08. Проверка минимальной длины пароля."""

    assert register_user("test_user", "12345678") > 0


def test_duplicate_login(db_path):
    """REG-09. Регистрация с уже существующим логином."""

    # Регистрация первого пользователя
    register_user("test_user", "Test12345")

    # Попытка повторной регистрации с тем же логином
    with pytest.raises(ValueError):
        register_user("test_user", "Other12345")


def test_long_password(db_path):
    """REG-10. Превышение допустимой длины пароля."""

    with pytest.raises(ValueError):
        register_user("test_user", "a" * 73)
