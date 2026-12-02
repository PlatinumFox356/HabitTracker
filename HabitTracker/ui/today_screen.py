"""Экран «Сегодня»: привычки на выбранный день, отметка, серия."""

from datetime import date, timedelta
from tkinter import messagebox

import customtkinter as ctk

from config import MAX_PAST_DAYS
from database import get_connection
from services import tracking_service as svc
from services.tracking_service import TrackingError

WEEKDAY_NAMES = [
    "Понедельник", "Вторник", "Среда", "Четверг",
    "Пятница", "Суббота", "Воскресенье",
]


class TodayScreen(ctk.CTkFrame):

    def __init__(self, parent, user_id, db_path, on_marked=None):
        """on_marked(habit_id) вызывается после новой отметки
        (сюда подключается фича 3 - достижения)."""
        super().__init__(parent, fg_color="transparent")

        self.user_id = user_id
        self.db_path = db_path
        self.on_marked = on_marked
        self.selected = date.today()

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", pady=(0, 8))

        self.prev_btn = ctk.CTkButton(
            top, text="‹", width=36, command=lambda: self.shift(-1)
        )
        self.prev_btn.pack(side="left")

        self.date_label = ctk.CTkLabel(
            top, text="", font=ctk.CTkFont(size=18, weight="bold")
        )
        self.date_label.pack(side="left", padx=12)

        self.next_btn = ctk.CTkButton(
            top, text="›", width=36, command=lambda: self.shift(1)
        )
        self.next_btn.pack(side="left")

        ctk.CTkButton(
            top, text="Сегодня", width=90, command=self.go_today
        ).pack(side="right")

        self.summary = ctk.CTkLabel(self, text="", anchor="w")
        self.summary.pack(fill="x", pady=(0, 6))

        self.list_frame = ctk.CTkScrollableFrame(self)
        self.list_frame.pack(fill="both", expand=True)

        self.refresh()

    # навигация по дням 

    def shift(self, days):
        new_day = self.selected + timedelta(days=days)
        today = date.today()

        if new_day > today or new_day < today - timedelta(days=MAX_PAST_DAYS):
            return

        self.selected = new_day
        self.refresh()

    def go_today(self):
        self.selected = date.today()
        self.refresh()

    # отрисовка

    def refresh(self):
        today = date.today()
        day = self.selected

        title = f"{WEEKDAY_NAMES[day.weekday()]}, {day:%d.%m.%Y}"
        if day == today:
            title += " · сегодня"
        self.date_label.configure(text=title)

        oldest = today - timedelta(days=MAX_PAST_DAYS)
        self.prev_btn.configure(state="normal" if day > oldest else "disabled")
        self.next_btn.configure(state="normal" if day < today else "disabled")

        with get_connection(self.db_path) as conn:
            items = svc.get_habits_for_day(conn, self.user_id, day)

        for widget in self.list_frame.winfo_children():
            widget.destroy()

        done = sum(1 for item in items if item["is_done"])
        self.summary.configure(text=f"Выполнено {done} из {len(items)}")

        if not items:
            ctk.CTkLabel(
                self.list_frame, text="На этот день привычек нет"
            ).pack(pady=20)
            return

        for item in items:
            self._add_row(item)

    def _add_row(self, item):
        row = ctk.CTkFrame(self.list_frame)
        row.pack(fill="x", pady=4, padx=2)

        var = ctk.BooleanVar(value=item["is_done"])

        ctk.CTkCheckBox(
            row,
            text=item["name"],
            variable=var,
            font=ctk.CTkFont(size=15),
            command=lambda habit_id=item["id"]: self.toggle(habit_id),
        ).pack(side="left", padx=12, pady=12)

        ctk.CTkLabel(
            row, text=f"🔥 {item['streak']} дн."
        ).pack(side="right", padx=12)

    # действие

    def toggle(self, habit_id):
        try:
            with get_connection(self.db_path) as conn:
                marked = svc.toggle_mark(
                    conn, self.user_id, habit_id, self.selected
                )
        except TrackingError as error:
            messagebox.showerror("Ошибка", str(error))
            self.refresh()
            return

        if marked and self.on_marked:
            self.on_marked(habit_id)

        self.refresh()
