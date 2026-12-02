"""Фичи 2: отметка выполнения, серии, статистика.

Чистые функции (weekdays_on, current_streak, best_streak, period_progress)
не знают ни про БД, ни про окна - их тестируем напрямую.
Функции с параметром conn работают с БД через repositories.tracking_repo.

history - история расписания привычки: [(дата начала, {дни недели}), ...].
done_dates - множество дат с отметкой выполнения.
"""

from calendar import monthrange
from datetime import date, timedelta

from config import MAX_PAST_DAYS
from repositories import tracking_repo as repo


class TrackingError(Exception):
    """Нарушено правило; текст можно показать пользователю."""


# Чистая функции

def weekdays_on(history, day):
    """Дни недели, действовавшие в указанную дату (пусто до создания)."""
    result = frozenset()

    for effective_from, weekdays in history:
        if effective_from <= day:
            result = weekdays
        else:
            break

    return result


def is_scheduled(history, day):
    return day.isoweekday() in weekdays_on(history, day)


def current_streak(history, done_dates, today):
    """Текущая серия.

    Считаются только запланированные дни; незапланированный день серию
    не прерывает, пропуск запланированного - обнуляет. Если сегодня ещё
    не отмечено, серия считается до вчерашнего дня.
    """
    if not done_dates:
        return 0

    day = today

    if is_scheduled(history, day) and day not in done_dates:
        day -= timedelta(days=1)

    earliest = min(done_dates)
    streak = 0

    while day >= earliest:

        if is_scheduled(history, day):

            if day in done_dates:
                streak += 1
            else:
                break

        day -= timedelta(days=1)

    return streak


def best_streak(history, done_dates, today):
    """Рекордная серия за всё время."""
    if not done_dates:
        return 0

    day = min(done_dates)
    best = run = 0

    while day <= today:

        if is_scheduled(history, day):

            if day in done_dates:
                run += 1
                best = max(best, run)
            else:
                run = 0

        day += timedelta(days=1)

    return best


def period_progress(history, done_dates, start, end):
    """(выполнено, запланировано, процент) за период [start, end]."""
    planned = done = 0
    day = start

    while day <= end:

        if is_scheduled(history, day):
            planned += 1

            if day in done_dates:
                done += 1

        day += timedelta(days=1)

    percent = round(done / planned * 100) if planned else 0

    return done, planned, percent


def week_start(today):
    """Понедельник текущей недели."""
    return today - timedelta(days=today.weekday())


def month_start(today):
    return today.replace(day=1)


# Сценарии (работа с БД)

def _get_own_habit(conn, user_id, habit_id):
    habit = repo.get_habit(conn, habit_id, user_id)

    if habit is None:
        raise TrackingError("Привычка не найдена")

    return habit


def toggle_mark(conn, user_id, habit_id, day, today=None):
    """Поставить или снять отметку. True - отметка стоит, False - снята.

    После True интерфейс запускает проверку достижений (фича 3).
    """
    today = today or date.today()

    habit = _get_own_habit(conn, user_id, habit_id)

    if habit["is_archived"]:
        raise TrackingError("Привычка в архиве")

    if day > today:
        raise TrackingError("Нельзя отметить выполнение за будущую дату")

    if day < today - timedelta(days=MAX_PAST_DAYS):
        raise TrackingError(
            f"Отметить можно только за сегодня и {MAX_PAST_DAYS} прошлых дней"
        )

    if repo.log_exists(conn, habit_id, day):
        repo.remove_log(conn, habit_id, day)
        return False

    history = repo.get_schedule_history(conn, habit_id)

    if not is_scheduled(history, day):
        raise TrackingError("Эта привычка не запланирована на выбранный день")

    repo.add_log(conn, habit_id, day)
    return True


def list_habits(conn, user_id):
    """Список активных привычек [(id, название), ...] для выпадающего списка."""
    return [(h["id"], h["name"]) for h in repo.get_active_habits(conn, user_id)]


def get_habits_for_day(conn, user_id, day, today=None):
    """Привычки, запланированные на день, с отметкой и текущей серией."""
    today = today or date.today()
    items = []

    for habit in repo.get_active_habits(conn, user_id):

        history = repo.get_schedule_history(conn, habit["id"])

        if not is_scheduled(history, day):
            continue

        done = repo.get_log_dates(conn, habit["id"])

        items.append({
            "id": habit["id"],
            "name": habit["name"],
            "description": habit["description"],
            "is_done": day in done,
            "streak": current_streak(history, done, today),
        })

    return items


def get_habit_stats(conn, user_id, habit_id, today=None):
    """Серии и проценты за неделю и месяц для экрана статистики."""
    today = today or date.today()

    habit = _get_own_habit(conn, user_id, habit_id)
    history = repo.get_schedule_history(conn, habit_id)
    done = repo.get_log_dates(conn, habit_id)

    def progress(start):
        d, planned, percent = period_progress(history, done, start, today)
        return {"done": d, "planned": planned, "percent": percent}

    return {
        "name": habit["name"],
        "current_streak": current_streak(history, done, today),
        "best_streak": best_streak(history, done, today),
        "week": progress(week_start(today)),
        "month": progress(month_start(today)),
    }


def get_month_calendar(conn, user_id, habit_id, year, month, today=None):
    """Календарь месяца: {дата: статус}.

    done - выполнено, missed - пропущено, pending - запланировано
    (сегодня и дальше, ещё не отмечено), off - не по расписанию.
    """
    today = today or date.today()

    _get_own_habit(conn, user_id, habit_id)
    history = repo.get_schedule_history(conn, habit_id)
    done = repo.get_log_dates(conn, habit_id)

    calendar = {}

    for number in range(1, monthrange(year, month)[1] + 1):

        day = date(year, month, number)

        if not is_scheduled(history, day):
            calendar[day] = "off"
        elif day in done:
            calendar[day] = "done"
        elif day < today:
            calendar[day] = "missed"
        else:
            calendar[day] = "pending"

    return calendar
