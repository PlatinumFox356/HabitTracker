
"""Интеграционные тесты приложения"""

from datetime import date, timedelta

from auth import register_user, authenticate_user

from habits import (
    create_habit,
    get_habits,
    update_habit,
    delete_habit,
    toggle_habit_completion,
    is_scheduled
)

from achievements import (
    check_achievements,
    get_achievements
)


def test_registration_and_authentication(db_path):
    """INT-01. Регистрация и последующая авторизация."""

    user_id = register_user(
        "integration_user",
        "Test12345"
    )

    user = authenticate_user(
        "integration_user",
        "Test12345"
    )

    assert user is not None
    assert user["id"] == user_id
    assert user["login"] == "integration_user"

    # У нового пользователя нет привычек
    assert get_habits(
        user_id,
        db_path=db_path
    ) == []

    achievements = get_achievements(
        user_id,
        db_path=db_path
    )

    # Все достижения доступны, но ещё не получены
    assert len(achievements) == 6

    assert all(
        not item["unlocked"]
        for item in achievements
    )


def test_completion_and_achievement(db_path, user_id):
    """INT-02. Получение награды после первого выполнения."""

    habit_id = create_habit(
        user_id,
        "Читать книгу",
        "10 страниц в день",
        list(range(7)),
        db_path=db_path
    )

    # До первого выполнения награда отсутствует
    assert check_achievements(
        user_id,
        db_path=db_path
    ) == []

    today = date.today()

    toggle_habit_completion(
        user_id,
        habit_id,
        today,
        db_path=db_path
    )

    habit = get_habits(
        user_id,
        db_path=db_path
    )[0]

    assert today.isoformat() in habit["done"]
    assert habit["streak"] == 1

    # Проверяем выдачу награды после сохранения отметки
    new_achievements = check_achievements(
        user_id,
        db_path=db_path
    )

    assert "first_step" in {
        item["code"] for item in new_achievements
    }

    achievements = get_achievements(
        user_id,
        db_path=db_path
    )

    reward = next(
        item for item in achievements
        if item["code"] == "first_step"
    )

    assert reward["unlocked"] is True
    assert reward["unlocked_at"] is not None
    assert reward["progress"] == 1.0

    # Повторная проверка не выдаёт ту же награду
    assert check_achievements(
        user_id,
        db_path=db_path
    ) == []


def test_creation_and_collector(db_path, user_id):
    """INT-03. Получение награды за создание пяти привычек."""

    for i in range(5):

        create_habit(
            user_id,
            f"Привычка {i + 1}",
            "",
            list(range(7)),
            db_path=db_path
        )

        new_achievements = check_achievements(
            user_id,
            db_path=db_path
        )

        codes = {
            item["code"] for item in new_achievements
        }

        # Награда выдаётся только после пятой привычки
        if i < 4:
            assert "collector" not in codes
        else:
            assert "collector" in codes

    habits = get_habits(
        user_id,
        db_path=db_path
    )

    assert len(habits) == 5

    achievements = get_achievements(
        user_id,
        db_path=db_path
    )

    reward = next(
        item for item in achievements
        if item["code"] == "collector"
    )

    assert reward["unlocked"] is True
    assert reward["progress"] == 1.0
    assert reward["unlocked_at"] is not None


def test_schedule_change_and_streak(db_path, user_id):
    """INT-04. Сохранение серии после изменения расписания."""

    today = date.today()
    tomorrow = today + timedelta(days=1)

    habit_id = create_habit(
        user_id,
        "Утренняя зарядка",
        "",
        list(range(7)),
        db_path=db_path
    )

    toggle_habit_completion(
        user_id,
        habit_id,
        today,
        db_path=db_path
    )

    check_achievements(
        user_id,
        db_path=db_path
    )

    # Меняем расписание после выполнения привычки
    update_habit(
        user_id,
        habit_id,
        "Утренняя зарядка",
        "",
        [tomorrow.weekday()],
        db_path=db_path
    )

    habit = get_habits(
        user_id,
        db_path=db_path
    )[0]

    # Сегодняшнее выполнение и серия должны сохраниться
    assert today.isoformat() in habit["done"]
    assert habit["streak"] == 1
    assert habit["best_streak"] == 1

    # Новое расписание действует с завтрашнего дня
    assert is_scheduled(habit, today) is True
    assert is_scheduled(habit, tomorrow) is True

    assert is_scheduled(
        habit,
        tomorrow + timedelta(days=1)
    ) is False

    achievements = get_achievements(
        user_id,
        db_path=db_path
    )

    reward = next(
        item for item in achievements
        if item["code"] == "first_step"
    )

    assert reward["unlocked"] is True


def test_deletion_and_achievement(db_path, user_id):
    """INT-05. Сохранение награды после удаления привычки."""

    habit_id = create_habit(
        user_id,
        "Пить воду",
        "",
        list(range(7)),
        db_path=db_path
    )

    toggle_habit_completion(
        user_id,
        habit_id,
        date.today(),
        db_path=db_path
    )

    check_achievements(
        user_id,
        db_path=db_path
    )

    achievements = get_achievements(
        user_id,
        db_path=db_path
    )

    reward_before = next(
        item for item in achievements
        if item["code"] == "first_step"
    )

    assert reward_before["unlocked"] is True

    # Удаляем привычку, за которую получена награда
    delete_habit(
        user_id,
        habit_id,
        db_path=db_path
    )

    assert get_habits(
        user_id,
        db_path=db_path
    ) == []

    check_achievements(
        user_id,
        db_path=db_path
    )

    achievements = get_achievements(
        user_id,
        db_path=db_path
    )

    reward_after = next(
        item for item in achievements
        if item["code"] == "first_step"
    )

    # Удаление привычки не влияет на полученную награду
    assert reward_after["unlocked"] is True
    assert reward_after["progress"] == 1.0

    assert (
        reward_after["unlocked_at"]
        == reward_before["unlocked_at"]
    )


def test_accounts_data_isolation(db_path):
    """INT-06. Изоляция привычек и наград разных аккаунтов."""

    first_id = register_user(
        "first_user",
        "First12345"
    )

    second_id = register_user(
        "second_user",
        "Second12345"
    )

    first_user = authenticate_user(
        "first_user",
        "First12345"
    )

    second_user = authenticate_user(
        "second_user",
        "Second12345"
    )

    assert first_user is not None
    assert second_user is not None
    assert first_user["id"] == first_id
    assert second_user["id"] == second_id
    assert first_id != second_id

    # Первый пользователь создаёт и выполняет привычку
    habit_id = create_habit(
        first_id,
        "Читать книгу",
        "",
        list(range(7)),
        db_path=db_path
    )

    toggle_habit_completion(
        first_id,
        habit_id,
        date.today(),
        db_path=db_path
    )

    check_achievements(
        first_id,
        db_path=db_path
    )

    first_habits = get_habits(
        first_id,
        db_path=db_path
    )

    second_habits = get_habits(
        second_id,
        db_path=db_path
    )

    assert len(first_habits) == 1
    assert second_habits == []

    first_achievements = get_achievements(
        first_id,
        db_path=db_path
    )

    second_achievements = get_achievements(
        second_id,
        db_path=db_path
    )

    # Награда принадлежит только первому пользователю
    assert any(
        item["code"] == "first_step"
        and item["unlocked"]
        for item in first_achievements
    )

    assert all(
        not item["unlocked"]
        for item in second_achievements
    )

    assert check_achievements(
        second_id,
        db_path=db_path
    ) == []
