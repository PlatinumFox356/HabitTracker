
"""Общие настройки и фикстуры автоматических тестов."""

import sys
from pathlib import Path

import pytest


# Путь к основному проекту
PROJECT_DIR = (
    Path(__file__).resolve().parent.parent
    / "HabitTracker"
)

sys.path.insert(0, str(PROJECT_DIR))

import auth

from database import init_database, get_connection


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    """Создание изолированной тестовой базы данных."""

    test_db = tmp_path / "test.db"

    init_database(test_db)

    # Перенаправление регистрации и авторизации
    # на тестовую базу данных
    monkeypatch.setattr(
        auth,
        "get_connection",
        lambda: get_connection(test_db)
    )

    return test_db


@pytest.fixture
def user_id(db_path):
    """Создание тестового пользователя."""

    return auth.register_user(
        "test_user",
        "Test12345"
    )
