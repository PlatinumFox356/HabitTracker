
import sqlite3

from contextlib import contextmanager
from config import DATABASE_PATH


@contextmanager
def get_connection(db_path=DATABASE_PATH):
    """Подключение к базе данных."""

    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def init_database(db_path=DATABASE_PATH):
    """Создание таблиц базы данных."""

    with get_connection(db_path) as connection:

        connection.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                login TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS habits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL
                    CHECK(length(trim(name)) BETWEEN 1 AND 50),
                description TEXT DEFAULT '',
                weekdays TEXT NOT NULL,
                is_archived INTEGER NOT NULL DEFAULT 0
                    CHECK(is_archived IN (0, 1)),
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (user_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS habit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                habit_id INTEGER NOT NULL,
                log_date TEXT NOT NULL,
                note TEXT DEFAULT '',
                marked_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                UNIQUE (habit_id, log_date),

                FOREIGN KEY (habit_id)
                    REFERENCES habits(id)
                    ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS achievements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                condition_type TEXT NOT NULL,
                threshold INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_achievements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                achievement_id INTEGER NOT NULL,
                unlocked_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                UNIQUE (user_id, achievement_id),

                FOREIGN KEY (user_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE,

                FOREIGN KEY (achievement_id)
                    REFERENCES achievements(id)
                    ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS habit_schedules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                habit_id INTEGER NOT NULL,
                weekdays TEXT NOT NULL,
                effective_from TEXT NOT NULL,

                UNIQUE (habit_id, effective_from),

                FOREIGN KEY (habit_id)
                    REFERENCES habits(id)
                    ON DELETE CASCADE
            );
        """)

        seed_achievements(connection)


def seed_achievements(connection):
    """Заполнение справочника достижений."""

    achievements = [
        (
            "first_step",
            "Первый шаг",
            "Первая отметка выполнения",
            "total_logs",
            1
        ),
        (
            "streak_7",
            "Неделя без пропусков",
            "Серия из 7 запланированных дней",
            "streak",
            7
        ),
        (
            "streak_30",
            "Месяц силы воли",
            "Серия из 30 запланированных дней",
            "streak",
            30
        ),
        (
            "total_100",
            "Сотня",
            "100 выполнений привычек",
            "total_logs",
            100
        ),
        (
            "collector",
            "Коллекционер",
            "Создано 5 привычек",
            "habit_count",
            5
        ),
        (
            "perfect_week",
            "Идеальная неделя",
            "100% выполнения привычек за неделю",
            "weekly_percentage",
            100
        )
    ]

    connection.executemany("""
        INSERT OR IGNORE INTO achievements (
            code,
            title,
            description,
            condition_type,
            threshold
        )
        VALUES (?, ?, ?, ?, ?)
    """, achievements)


if __name__ == "__main__":
    init_database()
    print("База данных успешно создана.")
    print(f"Расположение: {DATABASE_PATH}")
