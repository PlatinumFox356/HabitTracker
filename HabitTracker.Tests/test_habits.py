
"""Автоматические тесты управления привычками."""

import pytest
import json

from datetime import date, timedelta

from auth import register_user
from database import get_connection

from habits import (
    create_habit,
    get_habits,
    update_habit,
    archive_habit,
    restore_habit,
    delete_habit
)


@pytest.fixture
def habit_id(db_path, user_id):
    """Создание привычки для проведения тестов."""

    return create_habit(
        user_id,
        "Читать книгу",
        "10 страниц в день",
        [0, 2, 4],
        db_path=db_path
    )


def test_create_habit(db_path, user_id):
    """HAB-01. Создание привычки с корректными данными."""

    habit_id = create_habit(
        user_id,
        "Читать книгу",
        "10 страниц в день",
        [0, 2, 4],
        db_path=db_path
    )

    # Получение сохранённых привычек
    habits = get_habits(user_id, db_path=db_path)

    assert len(habits) == 1

    habit = habits[0]

    # Проверка сохранённых данных
    assert habit["id"] == habit_id
    assert habit["name"] == "Читать книгу"
    assert habit["description"] == "10 страниц в день"
    assert habit["days"] == [0, 2, 4]
    assert habit["archived"] is False
    assert habit["done"] == set()

    # Проверка начального расписания
    assert len(habit["schedules"]) == 1
    assert habit["schedules"][0]["days"] == [0, 2, 4]

    assert habit["schedules"][0]["effective_from"] == (
        date.today().isoformat()
    )


def test_empty_habit_name(db_path, user_id):
    """HAB-02. Создание привычки без названия."""

    with pytest.raises(ValueError):
        create_habit(
            user_id,
            "",
            "",
            [0],
            db_path=db_path
        )

    assert get_habits(user_id, db_path=db_path) == []


def test_whitespace_habit_name(db_path, user_id):
    """HAB-03. Название привычки состоит из пробелов."""

    with pytest.raises(ValueError):
        create_habit(
            user_id,
            "   ",
            "",
            [0],
            db_path=db_path
        )

    assert get_habits(user_id, db_path=db_path) == []


def test_maximum_habit_name_length(db_path, user_id):
    """HAB-04. Проверка максимальной длины названия."""

    name = "а" * 50

    habit_id = create_habit(
        user_id,
        name,
        "",
        [0],
        db_path=db_path
    )

    habits = get_habits(user_id, db_path=db_path)

    assert habit_id > 0
    assert habits[0]["name"] == name
    assert len(habits[0]["name"]) == 50


def test_long_habit_name(db_path, user_id):
    """HAB-05. Превышение допустимой длины названия."""

    with pytest.raises(ValueError):
        create_habit(
            user_id,
            "а" * 51,
            "",
            [0],
            db_path=db_path
        )

    assert get_habits(user_id, db_path=db_path) == []


def test_habit_without_description(db_path, user_id):
    """HAB-06. Создание привычки без описания."""

    create_habit(
        user_id,
        "Пить воду",
        "",
        [0, 1, 2, 3, 4, 5, 6],
        db_path=db_path
    )

    habits = get_habits(user_id, db_path=db_path)

    assert len(habits) == 1
    assert habits[0]["description"] == ""


def test_empty_schedule(db_path, user_id):
    """HAB-07. Создание привычки без расписания."""

    with pytest.raises(ValueError):
        create_habit(
            user_id,
            "Читать книгу",
            "",
            [],
            db_path=db_path
        )

    assert get_habits(user_id, db_path=db_path) == []


def test_invalid_weekday(db_path, user_id):
    """HAB-08. Недопустимый номер дня недели."""

    with pytest.raises(ValueError):
        create_habit(
            user_id,
            "Читать книгу",
            "",
            [0, 7],
            db_path=db_path
        )

    assert get_habits(user_id, db_path=db_path) == []


def test_update_habit(db_path, user_id, habit_id):
    """HAB-09. Редактирование названия и описания."""

    update_habit(
        user_id,
        habit_id,
        "Читать каждый день",
        "20 страниц в день",
        [0, 2, 4],
        db_path=db_path
    )

    habit = get_habits(
        user_id,
        db_path=db_path
    )[0]

    # Проверка обновлённых данных
    assert habit["id"] == habit_id
    assert habit["name"] == "Читать каждый день"
    assert habit["description"] == "20 страниц в день"

    # Расписание не изменялось
    assert habit["days"] == [0, 2, 4]
    assert len(habit["schedules"]) == 1


def test_update_schedule(db_path, user_id, habit_id):
    """HAB-10. Изменение расписания привычки."""

    yesterday = (
        date.today() - timedelta(days=1)
    ).isoformat()

    tomorrow = (
        date.today() + timedelta(days=1)
    ).isoformat()

    # Имитируем создание привычки вчера
    with get_connection(db_path) as connection:

        connection.execute("""
            UPDATE habits
            SET created_at = ?
            WHERE id = ?
        """, (yesterday, habit_id))

        connection.execute("""
            UPDATE habit_schedules
            SET effective_from = ?
            WHERE habit_id = ?
        """, (yesterday, habit_id))

    # Изменение расписания
    update_habit(
        user_id,
        habit_id,
        "Читать книгу",
        "10 страниц в день",
        [1, 3, 5],
        db_path=db_path
    )

    habit = get_habits(
        user_id,
        db_path=db_path
    )[0]

    schedules = habit["schedules"]

    # Проверка сохранения истории расписаний
    assert len(schedules) == 2

    assert schedules[0]["days"] == [0, 2, 4]
    assert schedules[0]["effective_from"] == yesterday

    # Новое расписание должно действовать с завтра
    assert schedules[1]["days"] == [1, 3, 5]
    assert schedules[1]["effective_from"] == tomorrow


def test_archive_habit(db_path, user_id, habit_id):
    """HAB-11. Архивация привычки."""

    archive_habit(
        user_id,
        habit_id,
        db_path=db_path
    )

    habits = get_habits(user_id, db_path=db_path)

    # Привычка остаётся в базе данных
    assert len(habits) == 1
    assert habits[0]["id"] == habit_id

    # Проверка статуса архивации
    assert habits[0]["archived"] is True

    # Расписание сохраняется
    assert len(habits[0]["schedules"]) == 1


def test_restore_habit(db_path, user_id, habit_id):
    """HAB-12. Восстановление привычки из архива."""

    archive_habit(
        user_id,
        habit_id,
        db_path=db_path
    )

    restore_habit(
        user_id,
        habit_id,
        db_path=db_path
    )

    habits = get_habits(user_id, db_path=db_path)

    assert len(habits) == 1
    assert habits[0]["id"] == habit_id
    assert habits[0]["archived"] is False


def test_delete_habit(db_path, user_id, habit_id):
    """HAB-13. Удаление привычки и связанных записей."""

    # Создание отметки выполнения
    with get_connection(db_path) as connection:

        connection.execute("""
            INSERT INTO habit_logs (
                habit_id,
                log_date
            )
            VALUES (?, ?)
        """, (
            habit_id,
            date.today().isoformat()
        ))

    # Удаление привычки
    delete_habit(
        user_id,
        habit_id,
        db_path=db_path
    )

    assert get_habits(user_id, db_path=db_path) == []

    # Проверка каскадного удаления связанных данных
    with get_connection(db_path) as connection:

        logs_count = connection.execute("""
            SELECT COUNT(*)
            FROM habit_logs
            WHERE habit_id = ?
        """, (habit_id,)).fetchone()[0]

        schedules_count = connection.execute("""
            SELECT COUNT(*)
            FROM habit_schedules
            WHERE habit_id = ?
        """, (habit_id,)).fetchone()[0]

    assert logs_count == 0
    assert schedules_count == 0


def test_modify_another_user_habit(
    db_path,
    user_id,
    habit_id
):
    """HAB-14. Защита привычек другого пользователя."""

    second_user_id = register_user(
        "second_user",
        "Second12345"
    )

    # Попытка редактирования чужой привычки
    with pytest.raises(ValueError):
        update_habit(
            second_user_id,
            habit_id,
            "Чужая привычка",
            "",
            [1],
            db_path=db_path
        )

    # Попытка архивации чужой привычки
    with pytest.raises(ValueError):
        archive_habit(
            second_user_id,
            habit_id,
            db_path=db_path
        )

    # Попытка восстановления чужой привычки
    with pytest.raises(ValueError):
        restore_habit(
            second_user_id,
            habit_id,
            db_path=db_path
        )

    # Попытка удаления чужой привычки
    with pytest.raises(ValueError):
        delete_habit(
            second_user_id,
            habit_id,
            db_path=db_path
        )

    # Проверка сохранности данных владельца
    habits = get_habits(user_id, db_path=db_path)

    assert len(habits) == 1
    assert habits[0]["name"] == "Читать книгу"
    assert habits[0]["description"] == "10 страниц в день"
    assert habits[0]["days"] == [0, 2, 4]
    assert habits[0]["archived"] is False


def test_user_habits_isolation(db_path, user_id):
    """HAB-15. Изоляция привычек пользователей."""

    second_user_id = register_user(
        "second_user",
        "Second12345"
    )

    # Создание привычки первого пользователя
    first_habit_id = create_habit(
        user_id,
        "Читать книгу",
        "",
        [0, 2, 4],
        db_path=db_path
    )

    # Создание привычки второго пользователя
    second_habit_id = create_habit(
        second_user_id,
        "Заниматься спортом",
        "",
        [1, 3, 5],
        db_path=db_path
    )

    first_habits = get_habits(
        user_id,
        db_path=db_path
    )

    second_habits = get_habits(
        second_user_id,
        db_path=db_path
    )

    # Каждый пользователь видит только свои привычки
    assert len(first_habits) == 1
    assert len(second_habits) == 1

    assert first_habits[0]["id"] == first_habit_id
    assert second_habits[0]["id"] == second_habit_id

    assert first_habits[0]["name"] == "Читать книгу"
    assert second_habits[0]["name"] == "Заниматься спортом"

    assert first_habit_id != second_habit_id
