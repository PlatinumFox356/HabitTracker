
"""Тестирование системы достижений HabitTracker."""

import json
import pytest

from datetime import date, datetime, timedelta

from database import get_connection
from achievements import check_achievements, get_achievements


# Начало тестового периода, понедельник
START = date(2026, 11, 2)


# Вспомогательные функции


def add_habit(
    db_path,
    user_id,
    name="Тестовая привычка",
    created=START,
    weekdays=None,
    archived=False
):
    """Создаёт привычку в тестовой базе данных."""

    if weekdays is None:
        weekdays = list(range(7))

    weekdays_json = json.dumps(weekdays)

    with get_connection(db_path) as connection:

        cursor = connection.execute("""
            INSERT INTO habits (
                user_id,
                name,
                description,
                weekdays,
                created_at,
                is_archived
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            name,
            "",
            weekdays_json,
            created.isoformat(),
            int(archived)
        ))

        habit_id = cursor.lastrowid

        # Сохраняем начальное расписание привычки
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
            created.isoformat()
        ))

    return habit_id


def add_logs(db_path, habit_id, days):
    """Добавляет отметки выполнения за указанные даты."""

    with get_connection(db_path) as connection:

        for day in days:

            # Имитируем своевременную отметку выполнения
            connection.execute("""
                INSERT INTO habit_logs (
                    habit_id,
                    log_date,
                    marked_at
                )
                VALUES (?, ?, ?)
            """, (
                habit_id,
                day.isoformat(),
                day.isoformat() + " 12:00:00"
            ))


def consecutive_days(start, count):
    """Возвращает последовательность календарных дней."""

    return [
        start + timedelta(days=i)
        for i in range(count)
    ]


def get_reward(db_path, user_id, code, today):
    """Возвращает информацию о конкретном достижении."""

    achievements = get_achievements(
        user_id,
        db_path=db_path,
        today=today
    )

    return next(
        item for item in achievements
        if item["code"] == code
    )


def award_codes(db_path, user_id, today):
    """Возвращает коды новых полученных достижений."""

    achievements = check_achievements(
        user_id,
        db_path=db_path,
        today=today
    )

    return {
        item["code"]
        for item in achievements
    }


# Тесты системы достижений


def test_new_user_achievements(db_path, user_id):
    """ACH-01. Достижения нового пользователя."""

    achievements = get_achievements(
        user_id,
        db_path=db_path,
        today=START
    )

    # Проверяем наличие всех достижений
    assert len(achievements) == 6

    assert {
        item["code"] for item in achievements
    } == {
        "first_step",
        "streak_7",
        "streak_30",
        "total_100",
        "collector",
        "perfect_week"
    }

    # У нового пользователя нет наград и прогресса
    for item in achievements:

        assert item["unlocked"] is False
        assert item["unlocked_at"] is None
        assert item["progress"] == 0

    assert award_codes(
        db_path, user_id, START
    ) == set()


def test_first_step(db_path, user_id):
    """ACH-02. Получение достижения «Первый шаг»."""

    habit_id = add_habit(
        db_path,
        user_id
    )

    # До первого выполнения награда недоступна
    assert "first_step" not in award_codes(
        db_path, user_id, START
    )

    add_logs(
        db_path,
        habit_id,
        [START]
    )

    # После первой отметки пользователь получает награду
    assert "first_step" in award_codes(
        db_path, user_id, START
    )

    reward = get_reward(
        db_path,
        user_id,
        "first_step",
        START
    )

    assert reward["unlocked"] is True
    assert reward["progress"] == 1.0


def test_streak_7(db_path, user_id):
    """ACH-03. Получение достижения «Неделя без пропусков»."""

    habit_id = add_habit(
        db_path,
        user_id
    )

    # Шести выполнений подряд недостаточно
    add_logs(
        db_path,
        habit_id,
        consecutive_days(START, 6)
    )

    assert "streak_7" not in award_codes(
        db_path,
        user_id,
        START + timedelta(days=5)
    )

    seventh_day = START + timedelta(days=6)

    add_logs(
        db_path,
        habit_id,
        [seventh_day]
    )

    # Награда выдаётся после седьмого выполнения
    assert "streak_7" in award_codes(
        db_path,
        user_id,
        seventh_day
    )


def test_streak_30(db_path, user_id):
    """ACH-04. Получение достижения «Месяц силы воли»."""

    habit_id = add_habit(
        db_path,
        user_id
    )

    # Проверяем серию до достижения нужного порога
    add_logs(
        db_path,
        habit_id,
        consecutive_days(START, 29)
    )

    assert "streak_30" not in award_codes(
        db_path,
        user_id,
        START + timedelta(days=28)
    )

    last_day = START + timedelta(days=29)

    add_logs(
        db_path,
        habit_id,
        [last_day]
    )

    # После тридцатого выполнения награда становится доступной
    assert "streak_30" in award_codes(
        db_path,
        user_id,
        last_day
    )


def test_total_100(db_path, user_id):
    """ACH-05. Получение достижения «Сотня»."""

    habit_ids = []

    # Распределяем 99 выполнений между пятью привычками
    for i in range(5):

        habit_id = add_habit(
            db_path,
            user_id,
            name=f"Привычка {i + 1}"
        )

        habit_ids.append(habit_id)

        count = 20 if i < 4 else 19

        add_logs(
            db_path,
            habit_id,
            consecutive_days(START, count)
        )

    today = START + timedelta(days=19)

    assert "total_100" not in award_codes(
        db_path, user_id, today
    )

    reward = get_reward(
        db_path,
        user_id,
        "total_100",
        today
    )

    assert reward["current"] == 99

    # Добавляем недостающее выполнение
    add_logs(
        db_path,
        habit_ids[-1],
        [today]
    )

    assert "total_100" in award_codes(
        db_path, user_id, today
    )


def test_collector(db_path, user_id):
    """ACH-06. Получение достижения «Коллекционер»."""

    for i in range(4):

        add_habit(
            db_path,
            user_id,
            name=f"Привычка {i + 1}"
        )

    # Четырёх привычек недостаточно для получения награды
    assert "collector" not in award_codes(
        db_path, user_id, START
    )

    add_habit(
        db_path,
        user_id,
        name="Пятая привычка"
    )

    # После создания пятой привычки выдаётся награда
    assert "collector" in award_codes(
        db_path, user_id, START
    )


def test_perfect_week(db_path, user_id):
    """ACH-07. Получение достижения «Идеальная неделя»."""

    habit1 = add_habit(
        db_path,
        user_id,
        name="Читать книгу"
    )

    habit2 = add_habit(
        db_path,
        user_id,
        name="Заниматься спортом"
    )

    # Первая привычка выполнена полностью
    add_logs(
        db_path,
        habit1,
        consecutive_days(START, 7)
    )

    # У второй привычки отсутствует последнее выполнение
    add_logs(
        db_path,
        habit2,
        consecutive_days(START, 6)
    )

    sunday = START + timedelta(days=6)

    assert "perfect_week" not in award_codes(
        db_path, user_id, sunday
    )

    add_logs(
        db_path,
        habit2,
        [sunday]
    )

    # Все запланированные выполнения за неделю отмечены
    assert "perfect_week" in award_codes(
        db_path, user_id, sunday
    )


def test_unfinished_week(db_path, user_id):
    """ACH-08. Проверка незавершённой недели."""

    habit_id = add_habit(
        db_path,
        user_id
    )

    # Привычка выполнена с понедельника по среду
    add_logs(
        db_path,
        habit_id,
        consecutive_days(START, 3)
    )

    wednesday = START + timedelta(days=2)

    # До окончания недели награда не выдаётся
    assert "perfect_week" not in award_codes(
        db_path,
        user_id,
        wednesday
    )

    reward = get_reward(
        db_path,
        user_id,
        "perfect_week",
        wednesday
    )

    assert reward["unlocked"] is False
    assert reward["progress"] < 1.0


def test_streak_with_rest_days(db_path, user_id):
    """ACH-09. Получение достижения при наличии дней отдыха."""

    # Привычка запланирована на понедельник, среду и пятницу
    habit_id = add_habit(
        db_path,
        user_id,
        weekdays=[0, 2, 4]
    )

    completed = [
        START + timedelta(days=offset)
        for offset in [0, 2, 4, 7, 9, 11, 14]
    ]

    add_logs(
        db_path,
        habit_id,
        completed
    )

    # Дни отдыха не мешают получению награды за серию
    assert "streak_7" in award_codes(
        db_path,
        user_id,
        completed[-1]
    )


def test_broken_streak(db_path, user_id):
    """ACH-10. Проверка достижения при прерванной серии."""

    habit_id = add_habit(
        db_path,
        user_id
    )

    # Четыре выполнения подряд, пропуск и ещё три выполнения
    completed = [
        START + timedelta(days=offset)
        for offset in [0, 1, 2, 3, 5, 6, 7]
    ]

    add_logs(
        db_path,
        habit_id,
        completed
    )

    today = START + timedelta(days=7)

    # Семь отдельных выполнений не образуют непрерывную серию
    assert "streak_7" not in award_codes(
        db_path, user_id, today
    )

    reward = get_reward(
        db_path,
        user_id,
        "streak_7",
        today
    )

    assert reward["current"] == 4


def test_achievement_progress(db_path, user_id):
    """ACH-11. Проверка прогресса достижения."""

    for i in range(3):

        add_habit(
            db_path,
            user_id,
            name=f"Привычка {i + 1}"
        )

    reward = get_reward(
        db_path,
        user_id,
        "collector",
        START
    )

    assert reward["current"] == 3
    assert reward["threshold"] == 5

    # Три созданные привычки составляют 60 процентов прогресса
    assert reward["progress"] == pytest.approx(0.6)
    assert reward["unlocked"] is False


def test_no_duplicate_achievements(db_path, user_id):
    """ACH-12. Проверка защиты от повторной выдачи награды."""

    habit_id = add_habit(
        db_path,
        user_id
    )

    add_logs(
        db_path,
        habit_id,
        [START]
    )

    first = award_codes(
        db_path, user_id, START
    )

    assert "first_step" in first

    # Повторная проверка не должна выдавать ту же награду
    second = award_codes(
        db_path, user_id, START
    )

    assert second == set()

    with get_connection(db_path) as connection:

        count = connection.execute("""
            SELECT COUNT(*)
            FROM user_achievements AS ua
            JOIN achievements AS a
                ON a.id = ua.achievement_id
            WHERE ua.user_id = ?
                AND a.code = ?
        """, (
            user_id,
            "first_step"
        )).fetchone()[0]

    # Проверяем отсутствие дубликатов в базе данных
    assert count == 1


def test_achievement_unlock_date(db_path, user_id):
    """ACH-13. Проверка даты получения достижения."""

    habit_id = add_habit(
        db_path,
        user_id
    )

    add_logs(
        db_path,
        habit_id,
        [START]
    )

    award_codes(
        db_path, user_id, START
    )

    reward = get_reward(
        db_path,
        user_id,
        "first_step",
        START
    )

    # Дата получения должна существовать и иметь корректный формат
    assert reward["unlocked_at"] is not None

    datetime.fromisoformat(
        reward["unlocked_at"]
    )

    original_date = reward["unlocked_at"]

    award_codes(
        db_path,
        user_id,
        START + timedelta(days=1)
    )

    reward = get_reward(
        db_path,
        user_id,
        "first_step",
        START + timedelta(days=1)
    )

    # Повторная проверка не изменяет первоначальную дату получения
    assert reward["unlocked_at"] == original_date


def test_achievements_user_isolation(db_path, user_id):
    """ACH-14. Проверка изоляции достижений пользователей."""

    with get_connection(db_path) as connection:

        cursor = connection.execute("""
            INSERT INTO users (
                login,
                password_hash
            )
            VALUES (?, ?)
        """, (
            "second_achievement_user",
            "test_hash"
        ))

        second_user_id = cursor.lastrowid

    # Первый пользователь выполняет привычку
    habit_id = add_habit(
        db_path,
        user_id
    )

    add_logs(
        db_path,
        habit_id,
        [START]
    )

    assert "first_step" in award_codes(
        db_path, user_id, START
    )

    # Выполнения первого пользователя не учитываются у второго
    assert award_codes(
        db_path,
        second_user_id,
        START
    ) == set()

    reward = get_reward(
        db_path,
        second_user_id,
        "first_step",
        START
    )

    assert reward["unlocked"] is False
    assert reward["progress"] == 0
    assert reward["unlocked_at"] is None


def test_achievement_persistence(db_path, user_id):
    """ACH-15. Проверка сохранения полученных достижений."""

    habit_id = add_habit(
        db_path,
        user_id
    )

    add_logs(
        db_path,
        habit_id,
        [START]
    )

    assert "first_step" in award_codes(
        db_path, user_id, START
    )

    with get_connection(db_path) as connection:

        # Удаляем отметку, за которую была получена награда
        connection.execute("""
            DELETE FROM habit_logs
            WHERE habit_id = ?
        """, (habit_id,))

    reward = get_reward(
        db_path,
        user_id,
        "first_step",
        START
    )

    assert reward["unlocked"] is True
    assert reward["progress"] == 1.0

    with get_connection(db_path) as connection:

        # Удаляем саму привычку
        connection.execute("""
            DELETE FROM habits
            WHERE id = ?
        """, (habit_id,))

    award_codes(
        db_path, user_id, START
    )

    reward = get_reward(
        db_path,
        user_id,
        "first_step",
        START
    )

    # Полученная награда сохраняется независимо от удаления привычки
    assert reward["unlocked"] is True
    assert reward["progress"] == 1.0
    assert reward["unlocked_at"] is not None
