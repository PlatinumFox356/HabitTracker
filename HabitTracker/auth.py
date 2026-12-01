
import sqlite3
import bcrypt

from database import get_connection
from config import (
    MIN_LOGIN_LENGTH,
    MAX_LOGIN_LENGTH,
    MIN_PASSWORD_LENGTH
)


def register_user(login, password):
    """Регистрация нового пользователя."""

    login = login.strip()

    if not MIN_LOGIN_LENGTH <= len(login) <= MAX_LOGIN_LENGTH:
        raise ValueError(
            "Логин должен содержать от 3 до 30 символов."
        )

    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(
            "Пароль должен содержать не менее 8 символов."
        )

    if len(password.encode("utf-8")) > 72:
        raise ValueError("Пароль слишком длинный.")

    password_hash = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    try:
        with get_connection() as connection:

            cursor = connection.execute(
                """
                INSERT INTO users (login, password_hash)
                VALUES (?, ?)
                """,
                (login, password_hash)
            )

            return cursor.lastrowid

    except sqlite3.IntegrityError as error:
        raise ValueError(
            "Пользователь с таким логином уже существует."
        ) from error


def authenticate_user(login, password):
    """Проверка логина и пароля."""

    login = login.strip()

    if not login or not password:
        return None

    if len(password.encode("utf-8")) > 72:
        return None

    with get_connection() as connection:

        user = connection.execute(
            """
            SELECT id, login, password_hash
            FROM users
            WHERE login = ?
            """,
            (login,)
        ).fetchone()

    if user is None:
        return None

    if not bcrypt.checkpw(
        password.encode("utf-8"),
        user["password_hash"].encode("utf-8")
    ):
        return None

    return {
        "id": user["id"],
        "login": user["login"]
    }
