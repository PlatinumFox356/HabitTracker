
import json
from datetime import date, timedelta

import pytest

from database import init_database, get_connection
from achievements import (
    check_achievements,
    get_achievements
)


# Фиксированная дата для воспроизводимости тестов
TODAY = date(2026, 11, 29)


@pytest.fixture
def db(tmp_path):
    """Создание отдельной тестовой БД."""

    db_path = tmp_path / "test.db"

    init_database(db_path)

    with get_connection(db_path) as connection:
        connection.execute("""
            INSERT INTO users (login, password_hash)
            VALUES (?, ?)
        """, ("test_user", "test_hash"))

    return db_path


def add_habit(db, name="Тестовая привычка",
              days=None, created=None, user_id=1):

    if days is None:
        days = list(range(7))

    if created is None:
        created = TODAY

    weekdays = json.dumps(days)

    with get_connection(db) as connection:

        cursor = connection.execute("""
            INSERT INTO habits (
                user_id, name, weekdays, created_at
            )
            VALUES (?, ?, ?, ?)
        """, (
            user_id,
            name,
            weekdays,
            created.isoformat()
        ))

        habit_id = cursor.lastrowid

        connection.execute("""
            INSERT INTO habit_schedules (
                habit_id, weekdays, effective_from
            )
            VALUES (?, ?, ?)
        """, (
            habit_id,
            weekdays,
            created.isoformat()
        ))

    return habit_id


def add_logs(db, habit_id, start, count):

    with get_connection(db) as connection:

        for i in range(count):

            current = start + timedelta(days=i)

            connection.execute("""
                INSERT INTO habit_logs (
                    habit_id, log_date
                )
                VALUES (?, ?)
            """, (
                habit_id,
                current.isoformat()
            ))


def unlocked_codes(db, user_id=1):

    check_achievements(user_id, db, TODAY)

    return {
        item["code"]
        for item in get_achievements(
            user_id, db, TODAY
        )
        if item["unlocked"]
    }


# Тест 1. Новый пользователь без привычек

def test_empty_user(db):

    achievements = get_achievements(1, db, TODAY)

    assert len(achievements) == 6
    assert all(
        not a["unlocked"] for a in achievements
    )
    assert all(
        a["progress"] == 0 for a in achievements
    )
    assert unlocked_codes(db) == set()


# Тест 2. Первый шаг

def test_first_step(db):

    habit_id = add_habit(db)

    add_logs(db, habit_id, TODAY, 1)

    assert "first_step" in unlocked_codes(db)


# Тест 3. Неделя без пропусков

def test_streak_7(db):

    start = TODAY - timedelta(days=6)

    habit_id = add_habit(db, created=start)

    add_logs(db, habit_id, start, 7)

    codes = unlocked_codes(db)

    assert "streak_7" in codes
    assert "streak_30" not in codes


# Тест 4. Месяц силы воли

def test_streak_30(db):

    start = TODAY - timedelta(days=29)

    habit_id = add_habit(db, created=start)

    add_logs(db, habit_id, start, 30)

    assert "streak_30" in unlocked_codes(db)


# Тест 5. Сотня

def test_total_100(db):

    start = TODAY - timedelta(days=19)

    for i in range(5):

        habit_id = add_habit(
            db,
            name=f"Привычка {i + 1}",
            created=start
        )

        add_logs(db, habit_id, start, 20)

    assert "total_100" in unlocked_codes(db)


# Тест 6. Коллекционер

def test_collector(db):

    for i in range(5):

        add_habit(
            db,
            name=f"Привычка {i + 1}"
        )

    assert "collector" in unlocked_codes(db)


# Тест 7. Идеальная неделя

def test_perfect_week(db):

    monday = TODAY - timedelta(days=6)

    for i in range(2):

        habit_id = add_habit(
            db,
            name=f"Привычка {i + 1}",
            created=monday
        )

        add_logs(db, habit_id, monday, 7)

    assert "perfect_week" in unlocked_codes(db)


# Тест 8. Защита от повторной выдачи

def test_no_duplicate_achievements(db):

    habit_id = add_habit(db)

    add_logs(db, habit_id, TODAY, 1)

    first = check_achievements(1, db, TODAY)
    second = check_achievements(1, db, TODAY)

    assert len(first) > 0
    assert second == []

    with get_connection(db) as connection:

        count = connection.execute("""
            SELECT COUNT(*)
            FROM user_achievements
            WHERE user_id = 1
        """).fetchone()[0]

    assert count == len(first)


# Тест 9. Сохранение даты получения

def test_unlock_date(db):

    habit_id = add_habit(db)

    add_logs(db, habit_id, TODAY, 1)

    check_achievements(1, db, TODAY)

    achievements = get_achievements(1, db, TODAY)

    first_step = next(
        a for a in achievements
        if a["code"] == "first_step"
    )

    assert first_step["unlocked"]
    assert first_step["unlocked_at"] is not None


# Тест 10. Прогресс достижения

def test_progress(db):

    for i in range(3):

        add_habit(
            db,
            name=f"Привычка {i + 1}"
        )

    achievements = get_achievements(1, db, TODAY)

    collector = next(
        a for a in achievements
        if a["code"] == "collector"
    )

    assert collector["current"] == 3
    assert collector["threshold"] == 5
    assert collector["progress"] == pytest.approx(0.6)
    assert not collector["unlocked"]


# Тест 11. Разделение аккаунтов

def test_user_isolation(db):

    with get_connection(db) as connection:

        connection.execute("""
            INSERT INTO users (login, password_hash)
            VALUES (?, ?)
        """, ("second_user", "test_hash"))

    habit_id = add_habit(db, user_id=1)

    add_logs(db, habit_id, TODAY, 1)

    assert "first_step" in unlocked_codes(db, 1)
    assert unlocked_codes(db, 2) == set()


# Тест 12. Прерванная серия

def test_broken_streak(db):

    start = TODAY - timedelta(days=7)

    habit_id = add_habit(db, created=start)

    add_logs(db, habit_id, start, 4)

    add_logs(
        db,
        habit_id,
        start + timedelta(days=5),
        3
    )

    assert "streak_7" not in unlocked_codes(db)


# Тест 13. Незавершённая неделя

def test_unfinished_week(db):

    monday = TODAY - timedelta(days=6)

    habit_id = add_habit(db, created=monday)

    add_logs(db, habit_id, monday, 3)

    wednesday = monday + timedelta(days=2)

    check_achievements(1, db, wednesday)

    achievements = get_achievements(
        1, db, wednesday
    )

    perfect_week = next(
        a for a in achievements
        if a["code"] == "perfect_week"
    )

    assert not perfect_week["unlocked"]


# Тест 14. Серия по расписанию

def test_scheduled_streak(db):

    start = TODAY - timedelta(days=20)

    habit_id = add_habit(
        db,
        days=[0, 2, 4],
        created=start
    )

    current = start

    while current <= TODAY:

        if current.weekday() in [0, 2, 4]:

            add_logs(db, habit_id, current, 1)

        current += timedelta(days=1)

    assert "streak_7" in unlocked_codes(db)


# Тест 15. Сохранение полученной награды

def test_achievement_persistence(db):

    habit_id = add_habit(db)

    add_logs(db, habit_id, TODAY, 1)

    check_achievements(1, db, TODAY)

    with get_connection(db) as connection:

        connection.execute("""
            DELETE FROM habit_logs
            WHERE habit_id = ?
        """, (habit_id,))

    assert "first_step" in unlocked_codes(db)
