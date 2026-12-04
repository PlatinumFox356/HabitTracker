
import json
from datetime import date, timedelta

from database import get_connection
from config import DATABASE_PATH
from habits import calculate_streaks, is_scheduled

# Иконки достижений
ACHIEVEMENT_ICONS = {
    "first_step": "🌱",
    "streak_7": "🔥",
    "streak_30": "🏆",
    "total_100": "💯",
    "collector": "📚",
    "perfect_week": "⭐"
}


def get_metrics(connection, user_id, today):
    """Расчёт показателей пользователя."""

    habits = connection.execute("""
        SELECT *
        FROM habits
        WHERE user_id = ?
    """, (user_id,)).fetchall()

    total_logs = 0
    best_streak = 0
    weeks = {}

    for habit in habits:

        created = date.fromisoformat(
            habit["created_at"][:10]
        )

        logs = connection.execute("""
            SELECT log_date
            FROM habit_logs
            WHERE habit_id = ?
        """, (habit["id"],)).fetchall()

        completed = {
            row["log_date"] for row in logs
            if created.isoformat()
            <= row["log_date"]
            <= today.isoformat()
        }

        total_logs += len(completed)

        schedules = connection.execute("""
            SELECT weekdays, effective_from
            FROM habit_schedules
            WHERE habit_id = ?
            ORDER BY effective_from
        """, (habit["id"],)).fetchall()

        habit_data = {
            "created_at": habit["created_at"],
            "days": json.loads(habit["weekdays"]),
            "done": completed,
            "schedules": [
                {
                    "days": json.loads(row["weekdays"]),
                    "effective_from": row["effective_from"]
                }
                for row in schedules
            ]
        }

        # Используем общий алгоритм расчёта серий
        streaks = calculate_streaks(
            habit_data,
            today
        )

        best_streak = max(
            best_streak,
            streaks["best_streak"]
        )

        # Архивированные привычки не учитываем
        # при расчёте идеальной недели
        if habit["is_archived"]:
            continue

        current = created

        while current <= today:

            if is_scheduled(habit_data, current):

                monday = current - timedelta(
                    days=current.weekday()
                )

                week = weeks.setdefault(
                    monday,
                    {"planned": 0, "completed": 0}
                )

                week["planned"] += 1

                if current.isoformat() in completed:
                    week["completed"] += 1

            current += timedelta(days=1)

    weekly_percentage = 0

    for monday, week in weeks.items():

        sunday = monday + timedelta(days=6)

        if not week["planned"]:
            continue

        percentage = (
            week["completed"] * 100
            // week["planned"]
        )

        if sunday > today:
            percentage = min(percentage, 99)

        weekly_percentage = max(
            weekly_percentage,
            percentage
        )

    return {
        "total_logs": total_logs,
        "streak": best_streak,
        "habit_count": len(habits),
        "weekly_percentage": weekly_percentage
    }



def check_achievements(
    user_id,
    db_path=DATABASE_PATH,
    today=None
):
    """Проверка условий и выдача новых наград."""

    if user_id is None:
        return []

    today = today or date.today()

    new_achievements = []

    with get_connection(db_path) as connection:

        metrics = get_metrics(
            connection,
            user_id,
            today
        )

        achievements = connection.execute("""
            SELECT *
            FROM achievements
            ORDER BY id
        """).fetchall()

        for achievement in achievements:

            current = metrics.get(
                achievement["condition_type"], 0
            )

            if current < achievement["threshold"]:
                continue

            cursor = connection.execute("""
                INSERT INTO user_achievements (
                    user_id,
                    achievement_id
                )
                VALUES (?, ?)
                ON CONFLICT(
                    user_id,
                    achievement_id
                ) DO NOTHING
            """, (
                user_id,
                achievement["id"]
            ))

            if cursor.rowcount == 1:

                new_achievements.append({
                    "code": achievement["code"],
                    "title": achievement["title"],
                    "description": achievement["description"],
                    "icon": ACHIEVEMENT_ICONS.get(
                        achievement["code"], "🏅"
                    )
                })

    return new_achievements


def get_achievements(
    user_id,
    db_path=DATABASE_PATH,
    today=None
):
    """Получение достижений и их прогресса."""

    today = today or date.today()

    with get_connection(db_path) as connection:

        metrics = get_metrics(
            connection,
            user_id,
            today
        )

        rows = connection.execute("""
            SELECT
                a.*,
                ua.unlocked_at
            FROM achievements AS a
            LEFT JOIN user_achievements AS ua
                ON a.id = ua.achievement_id
                AND ua.user_id = ?
            ORDER BY a.id
        """, (user_id,)).fetchall()

        result = []

        for row in rows:

            current = metrics.get(
                row["condition_type"], 0
            )

            threshold = row["threshold"]

            unlocked = row["unlocked_at"] is not None

            progress = (
                1.0 if unlocked
                else min(current / threshold, 1.0)
            )

            result.append({
                "id": row["id"],
                "code": row["code"],
                "icon": ACHIEVEMENT_ICONS.get(
                    row["code"], "🏅"
                ),
                "title": row["title"],
                "description": row["description"],
                "unlocked": unlocked,
                "unlocked_at": row["unlocked_at"],
                "current": current,
                "threshold": threshold,
                "progress": progress
            })

        return result
