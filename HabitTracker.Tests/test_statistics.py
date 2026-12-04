
"""Автоматические тесты расчёта статистики привычек."""

import pytest

from datetime import date, timedelta

from HabitTracker import HabitTracker
from habits import create_habit, get_habits
from database import get_connection


# Фиксированные границы тестового периода
START = date(2026, 11, 2)
END = date(2026, 11, 8)


class StatisticsTestContext:
    """Контекст для тестирования статистики без запуска GUI."""

    # Используем оригинальные методы приложения
    active_habits = HabitTracker.active_habits

    scheduled_habits = HabitTracker.scheduled_habits

    completed_count = HabitTracker.completed_count

    scheduled_count_between = (
        HabitTracker.scheduled_count_between
    )

    completed_count_between = (
        HabitTracker.completed_count_between
    )

    period_percentage = HabitTracker.period_percentage

    def __init__(self, habits=None):

        self.habits = habits if habits is not None else []


def make_habit(
    name="Тестовая привычка",
    weekdays=None,
    completed=None,
    created=START,
    archived=False
):
    """Подготовка тестовой привычки."""

    if weekdays is None:
        weekdays = list(range(7))

    if completed is None:
        completed = []

    return {
        "name": name,
        "description": "",
        "days": weekdays,
        "done": {
            day.isoformat() for day in completed
        },
        "archived": archived,
        "created_at": created.isoformat(),
        "streak": 0,
        "best_streak": 0,
        "schedules": [
            {
                "days": weekdays,
                "effective_from": created.isoformat()
            }
        ]
    }


def test_empty_statistics():
    """STAT-01. Статистика при отсутствии привычек."""

    app = StatisticsTestContext()

    # При отсутствии привычек все показатели равны нулю
    assert app.scheduled_count_between(
        START, END
    ) == 0

    assert app.completed_count_between(
        START, END
    ) == 0

    # Проверяем отсутствие деления на ноль
    assert app.period_percentage(
        START, END
    ) == 0


def test_scheduled_count():
    """STAT-02. Подсчёт запланированных выполнений."""

    # Первая привычка выполняется ежедневно
    habit1 = make_habit(
        name="Читать книгу"
    )

    # Вторая привычка выполняется три раза в неделю
    habit2 = make_habit(
        name="Заниматься спортом",
        weekdays=[0, 2, 4]
    )

    app = StatisticsTestContext([
        habit1,
        habit2
    ])

    # За неделю запланировано 7 + 3 выполнения
    assert app.scheduled_count_between(
        START, END
    ) == 10


def test_completed_count():
    """STAT-03. Подсчёт выполненных привычек."""

    habit1 = make_habit(
        name="Читать книгу",
        completed=[
            date(2026, 11, 2),
            date(2026, 11, 3),
            date(2026, 11, 4)
        ]
    )

    habit2 = make_habit(
        name="Заниматься спортом",
        weekdays=[0, 2, 4],
        completed=[
            date(2026, 11, 2),
            date(2026, 11, 4)
        ]
    )

    app = StatisticsTestContext([
        habit1,
        habit2
    ])

    # Всего выполнено 3 + 2 привычки
    assert app.completed_count_between(
        START, END
    ) == 5


def test_completion_percentage():
    """STAT-04. Расчёт процента выполнения."""

    habit = make_habit(
        completed=[
            date(2026, 11, 2),
            date(2026, 11, 3),
            date(2026, 11, 4)
        ]
    )

    app = StatisticsTestContext([habit])

    # Запланировано семь выполнений
    assert app.scheduled_count_between(
        START, END
    ) == 7

    # Выполнено три из семи
    assert app.completed_count_between(
        START, END
    ) == 3

    # Проверяем округление: 3 / 7 * 100 = 43%
    assert app.period_percentage(
        START, END
    ) == 43


def test_full_completion():
    """STAT-05. Статистика при полном выполнении плана."""

    completed = [
        START + timedelta(days=i)
        for i in range(7)
    ]

    habit = make_habit(
        completed=completed
    )

    app = StatisticsTestContext([habit])

    assert app.scheduled_count_between(
        START, END
    ) == 7

    assert app.completed_count_between(
        START, END
    ) == 7

    # Все запланированные выполнения отмечены
    assert app.period_percentage(
        START, END
    ) == 100


def test_archived_habits_statistics():
    """STAT-06. Исключение архивных привычек из статистики."""

    active = make_habit(
        name="Активная привычка",
        completed=[START]
    )

    archived = make_habit(
        name="Архивная привычка",
        completed=[
            START + timedelta(days=i)
            for i in range(7)
        ],
        archived=True
    )

    app = StatisticsTestContext([
        active,
        archived
    ])

    # Учитывается только активная привычка
    assert len(app.active_habits()) == 1

    assert app.scheduled_count_between(
        START, END
    ) == 7

    assert app.completed_count_between(
        START, END
    ) == 1

    assert app.period_percentage(
        START, END
    ) == 14


def test_statistics_period_boundaries():
    """STAT-07. Проверка границ периода расчёта."""

    today = date.today()

    # Привычка создана три дня назад
    created = today - timedelta(days=3)

    habit = make_habit(
        created=created,
        completed=[
            created,
            today
        ]
    )

    app = StatisticsTestContext([habit])

    # Период начинается до создания привычки
    # и заканчивается в будущем
    start = today - timedelta(days=7)
    end = today + timedelta(days=7)

    # Дни до создания и будущие дни не учитываются
    assert app.scheduled_count_between(
        start, end
    ) == 4

    assert app.completed_count_between(
        start, end
    ) == 2

    assert app.period_percentage(
        start, end
    ) == 50

    # Проверяем период, состоящий только из будущих дат
    assert app.scheduled_count_between(
        today + timedelta(days=1),
        today + timedelta(days=7)
    ) == 0


def test_statistics_from_database(db_path, user_id):
    """STAT-08. Расчёт статистики по данным из SQLite."""

    # Создаём привычку в изолированной тестовой базе
    habit_id = create_habit(
        user_id,
        "Читать книгу",
        "10 страниц в день",
        list(range(7)),
        db_path=db_path
    )

    with get_connection(db_path) as connection:

        # Устанавливаем дату создания привычки
        connection.execute("""
            UPDATE habits
            SET created_at = ?
            WHERE id = ?
        """, (
            START.isoformat(),
            habit_id
        ))

        # Устанавливаем дату начала расписания
        connection.execute("""
            UPDATE habit_schedules
            SET effective_from = ?
            WHERE habit_id = ?
        """, (
            START.isoformat(),
            habit_id
        ))

        # Добавляем четыре отметки выполнения
        for offset in range(4):

            log_date = (
                START + timedelta(days=offset)
            ).isoformat()

            connection.execute("""
                INSERT INTO habit_logs (
                    habit_id,
                    log_date
                )
                VALUES (?, ?)
            """, (
                habit_id,
                log_date
            ))

    # Загружаем реальные данные из тестовой базы
    habits = get_habits(
        user_id,
        db_path=db_path
    )

    app = StatisticsTestContext(habits)

    assert app.scheduled_count_between(
        START, END
    ) == 7

    assert app.completed_count_between(
        START, END
    ) == 4

    # Четыре выполнения из семи составляют 57%
    assert app.period_percentage(
        START, END
    ) == 57
