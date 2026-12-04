
"""Автоматические тесты отметок выполнения и расчёта серий."""

import pytest

from datetime import date, timedelta

from auth import register_user
from database import get_connection
from config import MAX_PAST_DAYS

from habits import (
    create_habit,
    get_habits,
    update_habit,
    archive_habit,
    toggle_habit_completion,
    calculate_streaks,
    is_scheduled
)


@pytest.fixture
def today():
    """Получение текущей даты."""

    return date.today()


@pytest.fixture
def habit_id(db_path, user_id, today):
    """Создание ежедневной привычки с историей за 14 дней."""

    habit_id = create_habit(
        user_id,
        "Читать книгу",
        "10 страниц в день",
        list(range(7)),
        db_path=db_path
    )

    created = (
        today - timedelta(days=14)
    ).isoformat()

    # Имитируем создание привычки две недели назад
    with get_connection(db_path) as connection:

        connection.execute("""
            UPDATE habits
            SET created_at = ?
            WHERE id = ?
        """, (created, habit_id))

        connection.execute("""
            UPDATE habit_schedules
            SET effective_from = ?
            WHERE habit_id = ?
        """, (created, habit_id))

    return habit_id


def make_habit(created, weekdays, completed):
    """Подготовка данных для изолированного расчёта серий."""

    return {
        "created_at": created.isoformat(),
        "days": weekdays,
        "done": {
            day.isoformat() for day in completed
        },
        "schedules": [
            {
                "days": weekdays,
                "effective_from": created.isoformat()
            }
        ]
    }


def test_add_completion(db_path, user_id, habit_id, today):
    """TRK-01. Добавление отметки выполнения."""

    result = toggle_habit_completion(
        user_id,
        habit_id,
        today,
        db_path=db_path
    )

    assert result is True

    # Проверка сохранения отметки в базе данных
    habit = get_habits(user_id, db_path=db_path)[0]

    assert today.isoformat() in habit["done"]
    assert habit["streak"] == 1
    assert habit["best_streak"] == 1


def test_remove_completion(db_path, user_id, habit_id, today):
    """TRK-02. Снятие отметки выполнения."""

    toggle_habit_completion(
        user_id,
        habit_id,
        today,
        db_path=db_path
    )

    result = toggle_habit_completion(
        user_id,
        habit_id,
        today,
        db_path=db_path
    )

    assert result is False

    habit = get_habits(user_id, db_path=db_path)[0]

    assert today.isoformat() not in habit["done"]
    assert habit["streak"] == 0


def test_no_duplicate_completions(
    db_path, user_id, habit_id, today
):
    """TRK-03. Отсутствие повторяющихся отметок."""

    # Добавляем, снимаем и снова добавляем отметку
    for _ in range(3):

        toggle_habit_completion(
            user_id,
            habit_id,
            today,
            db_path=db_path
        )

    with get_connection(db_path) as connection:

        count = connection.execute("""
            SELECT COUNT(*)
            FROM habit_logs
            WHERE habit_id = ? AND log_date = ?
        """, (
            habit_id,
            today.isoformat()
        )).fetchone()[0]

    assert count == 1


def test_future_completion(
    db_path, user_id, habit_id, today
):
    """TRK-04. Запрет отметки за будущую дату."""

    tomorrow = today + timedelta(days=1)

    with pytest.raises(ValueError):

        toggle_habit_completion(
            user_id,
            habit_id,
            tomorrow,
            db_path=db_path
        )

    habit = get_habits(user_id, db_path=db_path)[0]

    assert habit["done"] == set()


def test_allowed_past_completion(
    db_path, user_id, habit_id, today
):
    """TRK-05. Отметка на границе допустимого периода."""

    selected_day = today - timedelta(
        days=MAX_PAST_DAYS
    )

    result = toggle_habit_completion(
        user_id,
        habit_id,
        selected_day,
        db_path=db_path
    )

    assert result is True

    habit = get_habits(user_id, db_path=db_path)[0]

    assert selected_day.isoformat() in habit["done"]


def test_old_completion(
    db_path, user_id, habit_id, today
):
    """TRK-06. Запрет отметки за пределами периода."""

    selected_day = today - timedelta(
        days=MAX_PAST_DAYS + 1
    )

    with pytest.raises(ValueError):

        toggle_habit_completion(
            user_id,
            habit_id,
            selected_day,
            db_path=db_path
        )

    habit = get_habits(user_id, db_path=db_path)[0]

    assert habit["done"] == set()


def test_unscheduled_completion(db_path, user_id, today):
    """TRK-07. Запрет отметки в незапланированный день."""

    # Выбираем другой день недели
    weekday = (today.weekday() + 1) % 7

    habit_id = create_habit(
        user_id,
        "Заниматься спортом",
        "",
        [weekday],
        db_path=db_path
    )

    with pytest.raises(ValueError):

        toggle_habit_completion(
            user_id,
            habit_id,
            today,
            db_path=db_path
        )

    habit = get_habits(user_id, db_path=db_path)[0]

    assert habit["done"] == set()


def test_archived_habit_completion(
    db_path, user_id, habit_id, today
):
    """TRK-08. Запрет выполнения архивной привычки."""

    archive_habit(
        user_id,
        habit_id,
        db_path=db_path
    )

    with pytest.raises(ValueError):

        toggle_habit_completion(
            user_id,
            habit_id,
            today,
            db_path=db_path
        )

    habit = get_habits(user_id, db_path=db_path)[0]

    assert habit["archived"] is True
    assert habit["done"] == set()


def test_another_user_completion(
    db_path, user_id, habit_id, today
):
    """TRK-09. Запрет отметки чужой привычки."""

    second_user_id = register_user(
        "second_user",
        "Second12345"
    )

    with pytest.raises(ValueError):

        toggle_habit_completion(
            second_user_id,
            habit_id,
            today,
            db_path=db_path
        )

    # Данные владельца не должны измениться
    habit = get_habits(user_id, db_path=db_path)[0]

    assert habit["done"] == set()


def test_empty_streak():
    """TRK-10. Расчёт серии без отметок выполнения."""

    today = date(2026, 11, 9)

    habit = make_habit(
        created=date(2026, 11, 2),
        weekdays=list(range(7)),
        completed=[]
    )

    result = calculate_streaks(habit, today)

    assert result["current_streak"] == 0
    assert result["best_streak"] == 0


def test_consecutive_streak():
    """TRK-11. Расчёт последовательной серии."""

    created = date(2026, 11, 2)
    today = date(2026, 11, 8)

    # Семь последовательных выполнений
    completed = [
        created + timedelta(days=i)
        for i in range(7)
    ]

    habit = make_habit(
        created,
        list(range(7)),
        completed
    )

    result = calculate_streaks(habit, today)

    assert result["current_streak"] == 7
    assert result["best_streak"] == 7


def test_today_does_not_break_streak():
    """TRK-12. Сегодняшний день не прерывает серию."""

    created = date(2026, 11, 2)
    today = date(2026, 11, 5)

    # Привычка выполнена три предыдущих дня
    completed = [
        created + timedelta(days=i)
        for i in range(3)
    ]

    habit = make_habit(
        created,
        list(range(7)),
        completed
    )

    result = calculate_streaks(habit, today)

    assert result["current_streak"] == 3
    assert result["best_streak"] == 3


def test_missed_day_breaks_streak():
    """TRK-13. Пропуск дня прерывает текущую серию."""

    created = date(2026, 11, 2)
    today = date(2026, 11, 6)

    # Три выполнения, затем пропущенный день
    completed = [
        created + timedelta(days=i)
        for i in range(3)
    ]

    habit = make_habit(
        created,
        list(range(7)),
        completed
    )

    result = calculate_streaks(habit, today)

    # Текущая серия обнуляется, рекорд сохраняется
    assert result["current_streak"] == 0
    assert result["best_streak"] == 3


def test_rest_days_do_not_break_streak():
    """TRK-14. Дни отдыха не прерывают серию."""

    # Расписание: понедельник, среда, пятница
    habit = make_habit(
        created=date(2026, 11, 2),
        weekdays=[0, 2, 4],
        completed=[
            date(2026, 11, 2),
            date(2026, 11, 4),
            date(2026, 11, 6)
        ]
    )

    result = calculate_streaks(
        habit,
        date(2026, 11, 8)
    )

    assert result["current_streak"] == 3
    assert result["best_streak"] == 3


def test_streak_after_schedule_change(
    db_path, user_id, habit_id, today
):
    """TRK-15. Сохранение серии при изменении расписания."""

    # Отмечаем три последовательных дня
    for offset in range(3):

        toggle_habit_completion(
            user_id,
            habit_id,
            today - timedelta(days=offset),
            db_path=db_path
        )

    habit_before = get_habits(
        user_id,
        db_path=db_path
    )[0]

    assert habit_before["streak"] == 3

    # Меняем расписание, исключая сегодняшний день
    tomorrow = today + timedelta(days=1)

    update_habit(
        user_id,
        habit_id,
        "Читать книгу",
        "10 страниц в день",
        [tomorrow.weekday()],
        db_path=db_path
    )

    habit_after = get_habits(
        user_id,
        db_path=db_path
    )[0]

    # Старые отметки должны сохраниться
    assert habit_after["done"] == habit_before["done"]

    # Сегодня действует старое расписание
    assert is_scheduled(habit_after, today) is True

    # Завтра начинает действовать новое расписание
    assert is_scheduled(habit_after, tomorrow) is True

    # Проверяем день, исключённый из нового расписания
    assert is_scheduled(
        habit_after,
        tomorrow + timedelta(days=1)
    ) is False

    assert habit_after["streak"] == 3
    assert habit_after["best_streak"] == 3
