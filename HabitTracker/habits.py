
"""
Модуль управления привычками пользователей.
"""

import json
from datetime import date, timedelta

from database import get_connection
from config import (
    DATABASE_PATH,
    MAX_HABIT_NAME_LENGTH,
    MAX_PAST_DAYS
)


def create_habit(
    user_id,
    name,
    description,
    weekdays,
    db_path=DATABASE_PATH
):
    """Создание привычки и её начального расписания."""

    if user_id is None:
        raise ValueError("Необходимо войти в аккаунт.")

    name = name.strip()
    description = description.strip()

    if not 1 <= len(name) <= MAX_HABIT_NAME_LENGTH:
        raise ValueError(
            "Название должно содержать от 1 до 50 символов."
        )

    if not weekdays or any(
        type(day) is not int or day not in range(7)
        for day in weekdays
    ):
        raise ValueError("Некорректное расписание.")

    weekdays = sorted(set(weekdays))
    weekdays_json = json.dumps(weekdays)

    # Дата создания привычки и начального расписания
    today = date.today().isoformat()

    with get_connection(db_path) as connection:

        cursor = connection.execute("""
            INSERT INTO habits (
                user_id,
                name,
                description,
                weekdays,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            user_id,
            name,
            description,
            weekdays_json,
            today
        ))

        habit_id = cursor.lastrowid

        # Сохранение начального расписания
        connection.execute("""
            INSERT INTO habit_schedules (
                habit_id,
                weekdays,
                effective_from
            )
            VALUES (?, ?, ?)
        """, (
            habit_id,
            weekdays_json,
            today
        ))

    return habit_id

def get_habits(user_id, db_path=DATABASE_PATH):
    """Получение привычек конкретного пользователя."""

    if user_id is None:
        return []

    with get_connection(db_path) as connection:

        rows = connection.execute("""
            SELECT *
            FROM habits
            WHERE user_id = ?
            ORDER BY id
        """, (user_id,)).fetchall()

        habits = []

        for row in rows:

            logs = connection.execute("""
                SELECT log_date
                FROM habit_logs
                WHERE habit_id = ?
            """, (row["id"],)).fetchall()

            schedules = connection.execute("""
                SELECT weekdays, effective_from
                FROM habit_schedules
                WHERE habit_id = ?
                ORDER BY effective_from
            """, (row["id"],)).fetchall()

            habit = {
                "id": row["id"],
                "name": row["name"],
                "description": row["description"] or "",
                "days": json.loads(row["weekdays"]),
                "done": {
                    log["log_date"] for log in logs
                },
                "streak": 0,
                "best_streak": 0,
                "archived": bool(row["is_archived"]),
                "created_at": row["created_at"],
                "schedules": [
                    {
                        "days": json.loads(
                            schedule["weekdays"]
                        ),
                        "effective_from": schedule[
                            "effective_from"
                        ]
                    }
                    for schedule in schedules
                ]
            }

            # Рассчитываем серии привычки
            streaks = calculate_streaks(habit)

            habit["streak"] = streaks["current_streak"]

            habit["best_streak"] = streaks["best_streak"]

            habits.append(habit)

    return habits


def update_habit(
    user_id,
    habit_id,
    name,
    description,
    weekdays,
    db_path=DATABASE_PATH
):
    """Редактирование привычки и сохранение истории расписания."""

    if user_id is None:
        raise ValueError("Необходимо войти в аккаунт.")

    name = name.strip()
    description = description.strip()

    if not 1 <= len(name) <= MAX_HABIT_NAME_LENGTH:
        raise ValueError(
            "Название должно содержать от 1 до 50 символов."
        )

    if not weekdays or any(
        type(day) is not int or day not in range(7)
        for day in weekdays
    ):
        raise ValueError("Некорректное расписание.")

    weekdays = sorted(set(weekdays))
    weekdays_json = json.dumps(weekdays)

    # Новое расписание вступает в силу завтра
    tomorrow = (
        date.today() + timedelta(days=1)
    ).isoformat()

    with get_connection(db_path) as connection:

        # Получение редактируемой привычки
        habit = connection.execute("""
            SELECT *
            FROM habits
            WHERE id = ? AND user_id = ?
        """, (habit_id, user_id)).fetchone()

        if habit is None:
            raise ValueError("Привычка не найдена.")

        old_weekdays = sorted(
            json.loads(habit["weekdays"])
        )

        # Обновление основных данных привычки
        connection.execute("""
            UPDATE habits
            SET
                name = ?,
                description = ?,
                weekdays = ?
            WHERE id = ? AND user_id = ?
        """, (
            name,
            description,
            weekdays_json,
            habit_id,
            user_id
        ))

        # Сохраняем историю только при изменении расписания
        if old_weekdays != weekdays:

            connection.execute("""
                INSERT INTO habit_schedules (
                    habit_id,
                    weekdays,
                    effective_from
                )
                VALUES (?, ?, ?)
                ON CONFLICT(
                    habit_id,
                    effective_from
                )
                DO UPDATE SET
                    weekdays = excluded.weekdays
            """, (
                habit_id,
                weekdays_json,
                tomorrow
            ))
         
def is_scheduled(habit, selected_day):
    """Проверка расписания привычки на указанную дату."""

    key = selected_day.isoformat()

    created_at = habit.get("created_at")

    # До создания привычки она не была запланирована
    if created_at and key < created_at[:10]:
        return False

    schedules = habit.get("schedules", [])

    days = habit["days"]

    if schedules:

        days = schedules[0]["days"]

        for schedule in schedules:

            if schedule["effective_from"] <= key:

                days = schedule["days"]

            else:
                break

    return selected_day.weekday() in days

def set_habit_archived(
    user_id,
    habit_id,
    archived,
    db_path=DATABASE_PATH
):
    """Изменение статуса архивации привычки."""

    if user_id is None:
        raise ValueError("Необходимо войти в аккаунт.")

    with get_connection(db_path) as connection:

        cursor = connection.execute("""
            UPDATE habits
            SET is_archived = ?
            WHERE id = ? AND user_id = ?
        """, (
            int(archived),
            habit_id,
            user_id
        ))

        if cursor.rowcount == 0:
            raise ValueError("Привычка не найдена.")


def archive_habit(
    user_id,
    habit_id,
    db_path=DATABASE_PATH
):
    """Перемещение привычки в архив."""

    set_habit_archived(
        user_id,
        habit_id,
        True,
        db_path
    )


def restore_habit(
    user_id,
    habit_id,
    db_path=DATABASE_PATH
):
    """Восстановление привычки из архива."""

    set_habit_archived(
        user_id,
        habit_id,
        False,
        db_path
    )


def delete_habit(
    user_id,
    habit_id,
    db_path=DATABASE_PATH
):
    """Окончательное удаление привычки."""

    if user_id is None:
        raise ValueError("Необходимо войти в аккаунт.")

    with get_connection(db_path) as connection:

        cursor = connection.execute("""
            DELETE FROM habits
            WHERE id = ? AND user_id = ?
        """, (
            habit_id,
            user_id
        ))

        if cursor.rowcount == 0:
            raise ValueError("Привычка не найдена.")

def toggle_habit_completion(
    user_id,
    habit_id,
    selected_day,
    db_path=DATABASE_PATH
):
    """Добавление или снятие отметки выполнения привычки."""

    if user_id is None:
        raise ValueError("Необходимо войти в аккаунт.")

    today = date.today()

    if selected_day > today:
        raise ValueError(
            "Нельзя отмечать привычки за будущие даты."
        )

    if selected_day < today - timedelta(days=MAX_PAST_DAYS):
        raise ValueError(
            "Можно изменять отметки только за последние 7 дней."
        )

    key = selected_day.isoformat()

    with get_connection(db_path) as connection:

        habit = connection.execute("""
            SELECT *
            FROM habits
            WHERE id = ? AND user_id = ?
        """, (
            habit_id,
            user_id
        )).fetchone()

        if habit is None:
            raise ValueError("Привычка не найдена.")

        if habit["is_archived"]:
            raise ValueError(
                "Нельзя отмечать архивированную привычку."
            )

        schedules = connection.execute("""
            SELECT weekdays, effective_from
            FROM habit_schedules
            WHERE habit_id = ?
            ORDER BY effective_from
        """, (habit_id,)).fetchall()

        habit_data = {
            "days": json.loads(habit["weekdays"]),
            "created_at": habit["created_at"],
            "schedules": [
                {
                    "days": json.loads(row["weekdays"]),
                    "effective_from": row["effective_from"]
                }
                for row in schedules
            ]
        }

        # Проверяем наличие отметки
        existing_log = connection.execute("""
            SELECT id
            FROM habit_logs
            WHERE habit_id = ? AND log_date = ?
        """, (
            habit_id,
            key
        )).fetchone()

        if existing_log is not None:

            # Снимаем существующую отметку
            connection.execute("""
                DELETE FROM habit_logs
                WHERE habit_id = ? AND log_date = ?
            """, (
                habit_id,
                key
            ))

            return False

        # Проверяем расписание перед добавлением отметки
        if not is_scheduled(habit_data, selected_day):
            raise ValueError(
                "Привычка не запланирована на эту дату."
            )

        # Сохраняем новую отметку
        connection.execute("""
            INSERT INTO habit_logs (
                habit_id,
                log_date
            )
            VALUES (?, ?)
        """, (
            habit_id,
            key
        ))

        return True
def calculate_streaks(habit, today=None):
    """Расчёт текущей и рекордной серии привычки."""

    today = today or date.today()

    created = date.fromisoformat(
        habit["created_at"][:10]
    )

    completed = habit["done"]

    current_streak = 0
    best_streak = 0

    current = created

    while current <= today:

        if is_scheduled(habit, current):

            key = current.isoformat()

            if key in completed:

                current_streak += 1

                best_streak = max(
                    best_streak,
                    current_streak
                )

            elif current < today:

                # Пропущенный запланированный день
                current_streak = 0

        current += timedelta(days=1)

    return {
        "current_streak": current_streak,
        "best_streak": best_streak
    }
