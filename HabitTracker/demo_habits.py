"""ВРЕМЕННО: демо-привычки для показа фичи 2, пока нет фичи 1."""

from datetime import date, timedelta

from config import DATABASE_PATH
from database import get_connection
from weekdays import format_weekdays


def add_demo_habits(user_id, db_path=DATABASE_PATH):
    """Создаёт пользователю три привычки с историей отметок."""
    today = date.today()
    start = today - timedelta(days=19)

    # название, дни недели, за сколько дней назад пропуски
    habits = [
        ("Зарядка", {1, 2, 3, 4, 5, 6, 7}, {9}),
        ("Чтение", {1, 3, 5}, {10}),
        ("Бег", {2, 4, 6}, set(range(1, 15, 2))),
    ]

    with get_connection(db_path) as conn:

        for name, weekdays, skipped in habits:

            habit_id = conn.execute(
                "INSERT INTO habits (user_id, name, weekdays) VALUES (?, ?, ?)",
                (user_id, name, format_weekdays(weekdays)),
            ).lastrowid

            conn.execute(
                "INSERT INTO habit_schedules (habit_id, weekdays, effective_from)"
                " VALUES (?, ?, ?)",
                (habit_id, format_weekdays(weekdays), start.isoformat()),
            )

            # отметки за последние 19 дней (сегодня не отмечаем)
            for back in range(1, 20):

                day = today - timedelta(days=back)

                if day.isoweekday() in weekdays and back not in skipped:
                    conn.execute(
                        "INSERT OR IGNORE INTO habit_logs (habit_id, log_date)"
                        " VALUES (?, ?)",
                        (habit_id, day.isoformat()),
                    )
