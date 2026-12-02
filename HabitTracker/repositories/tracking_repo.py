"""Слой доступа к данным для фичи 2 (только SQL, без бизнес-правил)."""

from datetime import date

from weekdays import parse_weekdays


def get_habit(conn, habit_id, user_id):
    """Привычка пользователя или None."""
    return conn.execute(
        """
        SELECT id, user_id, name, description, weekdays, is_archived
        FROM habits
        WHERE id = ? AND user_id = ?
        """,
        (habit_id, user_id),
    ).fetchone()


def get_active_habits(conn, user_id):
    """Неархивные привычки пользователя."""
    return conn.execute(
        """
        SELECT id, name, description
        FROM habits
        WHERE user_id = ? AND is_archived = 0
        ORDER BY id
        """,
        (user_id,),
    ).fetchall()


def get_schedule_history(conn, habit_id):
    """История расписаний: [(действует с даты, дни недели), ...] по возрастанию.

    Основной источник - таблица habit_schedules. Если в ней для привычки
    нет строк, берём habits.weekdays с даты создания привычки.
    """
    rows = conn.execute(
        """
        SELECT effective_from, weekdays
        FROM habit_schedules
        WHERE habit_id = ?
        ORDER BY effective_from
        """,
        (habit_id,),
    ).fetchall()

    if rows:
        return [
            (date.fromisoformat(r["effective_from"]),
             parse_weekdays(r["weekdays"]))
            for r in rows
        ]

    row = conn.execute(
        """
        SELECT weekdays, date(created_at, 'localtime') AS created
        FROM habits
        WHERE id = ?
        """,
        (habit_id,),
    ).fetchone()

    if row is None:
        return []

    return [(date.fromisoformat(row["created"]),
             parse_weekdays(row["weekdays"]))]


def get_log_dates(conn, habit_id):
    """Множество дат, за которые привычка отмечена."""
    rows = conn.execute(
        "SELECT log_date FROM habit_logs WHERE habit_id = ?",
        (habit_id,),
    ).fetchall()

    return {date.fromisoformat(r["log_date"]) for r in rows}


def log_exists(conn, habit_id, log_date):
    row = conn.execute(
        "SELECT 1 FROM habit_logs WHERE habit_id = ? AND log_date = ?",
        (habit_id, log_date.isoformat()),
    ).fetchone()

    return row is not None


def add_log(conn, habit_id, log_date):
    """Добавить отметку. Повтор за ту же дату игнорируется (UNIQUE)."""
    conn.execute(
        "INSERT OR IGNORE INTO habit_logs (habit_id, log_date) VALUES (?, ?)",
        (habit_id, log_date.isoformat()),
    )


def remove_log(conn, habit_id, log_date):
    """Снять отметку."""
    conn.execute(
        "DELETE FROM habit_logs WHERE habit_id = ? AND log_date = ?",
        (habit_id, log_date.isoformat()),
    )
