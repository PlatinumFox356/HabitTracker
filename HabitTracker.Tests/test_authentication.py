
"""Автоматические тесты авторизации пользователей."""

from auth import register_user, authenticate_user


def test_authentication_success(db_path, user_id):
    """AUTH-01. Успешная авторизация пользователя."""

    # Вход с корректным логином и паролем
    user = authenticate_user(
        "test_user",
        "Test12345"
    )

    # Проверка данных авторизованного пользователя
    assert user is not None
    assert user["id"] == user_id
    assert user["login"] == "test_user"

    # Пароль и его хеш не должны возвращаться
    assert "password" not in user
    assert "password_hash" not in user


def test_wrong_password(db_path, user_id):
    """AUTH-02. Авторизация с неверным паролем."""

    user = authenticate_user(
        "test_user",
        "Wrong12345"
    )

    assert user is None


def test_nonexistent_user(db_path):
    """AUTH-03. Авторизация несуществующего пользователя."""

    user = authenticate_user(
        "unknown_user",
        "Test12345"
    )

    assert user is None


def test_empty_login(db_path, user_id):
    """AUTH-04. Авторизация с пустым логином."""

    user = authenticate_user(
        "",
        "Test12345"
    )

    assert user is None


def test_empty_password(db_path, user_id):
    """AUTH-05. Авторизация с пустым паролем."""

    user = authenticate_user(
        "test_user",
        ""
    )

    assert user is None


def test_long_password(db_path, user_id):
    """AUTH-06. Превышение допустимой длины пароля."""

    user = authenticate_user(
        "test_user",
        "a" * 73
    )

    assert user is None


def test_multiple_users_authentication(db_path):
    """AUTH-07. Независимая авторизация разных пользователей."""

    # Регистрация двух пользователей
    first_id = register_user(
        "first_user",
        "First12345"
    )

    second_id = register_user(
        "second_user",
        "Second12345"
    )

    # Авторизация первого пользователя
    first_user = authenticate_user(
        "first_user",
        "First12345"
    )

    # Авторизация второго пользователя
    second_user = authenticate_user(
        "second_user",
        "Second12345"
    )

    # Проверка успешной авторизации
    assert first_user is not None
    assert second_user is not None

    # Проверка соответствия идентификаторов
    assert first_user["id"] == first_id
    assert second_user["id"] == second_id

    # Проверка соответствия логинов
    assert first_user["login"] == "first_user"
    assert second_user["login"] == "second_user"

    # Идентификаторы пользователей должны различаться
    assert first_user["id"] != second_user["id"]

    # Пароль другого пользователя не подходит
    assert authenticate_user(
        "first_user",
        "Second12345"
    ) is None

    assert authenticate_user(
        "second_user",
        "First12345"
    ) is None
