
"""Тестирование структуры базы данных."""

from database import get_connection
from config import DATABASE_PATH


def test_database_created(db_path):
    """Проверка создания тестовой базы данных."""

    assert db_path.exists()


def test_database_isolation(db_path):
    """Проверка изоляции от рабочей базы данных."""

    assert db_path.resolve() != DATABASE_PATH.resolve()


def test_database_tables(db_path):
    """Проверка наличия необходимых таблиц."""

    expected_tables = {
        "users",
        "habits",
        "habit_logs",
        "achievements",
        "user_achievements",
        "habit_schedules"
    }

    with get_connection(db_path) as connection:

        rows = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
        """).fetchall()

        actual_tables = {
            row["name"] for row in rows
        }

    assert expected_tables.issubset(actual_tables)


def test_achievement_catalog(db_path):
    """Проверка заполнения справочника достижений."""

    with get_connection(db_path) as connection:

        rows = connection.execute("""
            SELECT code
            FROM achievements
        """).fetchall()

    actual_codes = {
        row["code"] for row in rows
    }

    expected_codes = {
        "first_step",
        "streak_7",
        "streak_30",
        "total_100",
        "collector",
        "perfect_week"
    }

    assert actual_codes == expected_codes


def test_foreign_keys_enabled(db_path):
    """Проверка включения внешних ключей."""

    with get_connection(db_path) as connection:

        result = connection.execute(
            "PRAGMA foreign_keys"
        ).fetchone()[0]

    assert result == 1


def test_new_database_empty(db_path):
    """Проверка отсутствия пользовательских данных."""

    with get_connection(db_path) as connection:

        for table in (
            "users",
            "habits",
            "habit_logs",
            "user_achievements"
        ):

            count = connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            assert count == 0


def test_test_user_created(db_path, user_id):
    """Проверка создания тестового пользователя."""

    with get_connection(db_path) as connection:

        user = connection.execute("""
            SELECT id, login
            FROM users
            WHERE id = ?
        """, (user_id,)).fetchone()

    assert user is not None
    assert user["login"] == "test_user"
