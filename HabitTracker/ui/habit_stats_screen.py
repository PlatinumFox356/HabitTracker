"""Экран «Статистика привычки»: серии, проценты, календарь."""

from datetime import date

import customtkinter as ctk

from database import get_connection
from services import tracking_service as svc

MONTHS = [
    "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
]
DAY_HEADERS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

COLOR_DONE = "#2FA572"
COLOR_MISSED = "#C0504D"
COLOR_PENDING = ("#C8C8C8", "#4A4A4A")


class StatsScreen(ctk.CTkFrame):

    def __init__(self, parent, user_id, db_path):
        super().__init__(parent, fg_color="transparent")

        self.user_id = user_id
        self.db_path = db_path
        self.habit_id = None
        self.labels = {}  # подпись в списке -> id привычки

        today = date.today()
        self.year, self.month = today.year, today.month

        self.menu = ctk.CTkOptionMenu(
            self, values=["—"], command=self.on_pick
        )
        self.menu.pack(fill="x", pady=(0, 10))

        self.streak_label = ctk.CTkLabel(
            self, text="", anchor="w", font=ctk.CTkFont(size=15, weight="bold")
        )
        self.streak_label.pack(fill="x")

        self.week_label = ctk.CTkLabel(self, text="", anchor="w")
        self.week_label.pack(fill="x", pady=(8, 2))
        self.week_bar = ctk.CTkProgressBar(self, height=10)
        self.week_bar.pack(fill="x")

        self.month_label = ctk.CTkLabel(self, text="", anchor="w")
        self.month_label.pack(fill="x", pady=(8, 2))
        self.month_bar = ctk.CTkProgressBar(self, height=10)
        self.month_bar.pack(fill="x")

        nav = ctk.CTkFrame(self, fg_color="transparent")
        nav.pack(fill="x", pady=(14, 4))

        ctk.CTkButton(
            nav, text="‹", width=36, command=lambda: self.change_month(-1)
        ).pack(side="left")
        self.month_title = ctk.CTkLabel(
            nav, text="", font=ctk.CTkFont(size=16, weight="bold")
        )
        self.month_title.pack(side="left", padx=12)
        ctk.CTkButton(
            nav, text="›", width=36, command=lambda: self.change_month(1)
        ).pack(side="left")

        self.grid_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.grid_frame.pack()

        legend = ctk.CTkFrame(self, fg_color="transparent")
        legend.pack(pady=(8, 0))
        for text, color in (
            ("выполнено", COLOR_DONE),
            ("пропущено", COLOR_MISSED),
            ("запланировано", COLOR_PENDING),
        ):
            ctk.CTkLabel(
                legend, text=f" {text} ", fg_color=color,
                corner_radius=6, text_color="white"
            ).pack(side="left", padx=4)

        self.refresh()

    def on_pick(self, label):
        self.habit_id = self.labels.get(label)
        self.refresh()

    def change_month(self, delta):
        month = self.month + delta
        self.year += (month - 1) // 12
        self.month = (month - 1) % 12 + 1
        self.refresh()

    def refresh(self):
        with get_connection(self.db_path) as conn:
            habits = svc.list_habits(conn, self.user_id)

            # подписи; если названия повторяются - добавляем номер
            names = [name for _, name in habits]
            self.labels = {
                (f"{name} #{hid}" if names.count(name) > 1 else name): hid
                for hid, name in habits
            }

            if not habits:
                self.menu.configure(values=["—"])
                self.menu.set("—")
                self._clear_grid()
                self.streak_label.configure(text="Нет привычек")
                return

            if self.habit_id not in self.labels.values():
                self.habit_id = habits[0][0]

            current_label = next(
                label for label, hid in self.labels.items()
                if hid == self.habit_id
            )
            self.menu.configure(values=list(self.labels))
            self.menu.set(current_label)

            stats = svc.get_habit_stats(conn, self.user_id, self.habit_id)
            calendar = svc.get_month_calendar(
                conn, self.user_id, self.habit_id, self.year, self.month
            )

        self.streak_label.configure(
            text=f"🔥 Текущая серия: {stats['current_streak']} дн."
                 f"     🏆 Рекорд: {stats['best_streak']} дн."
        )

        for key, label, bar, title in (
            ("week", self.week_label, self.week_bar, "Неделя"),
            ("month", self.month_label, self.month_bar, "Месяц"),
        ):
            part = stats[key]
            label.configure(
                text=f"{title}: {part['done']} из {part['planned']} "
                     f"({part['percent']}%)"
            )
            bar.set(part["percent"] / 100)

        self.month_title.configure(
            text=f"{MONTHS[self.month - 1]} {self.year}"
        )
        self._draw_calendar(calendar)

    def _clear_grid(self):
        for widget in self.grid_frame.winfo_children():
            widget.destroy()

    def _draw_calendar(self, calendar):
        self._clear_grid()

        for col, name in enumerate(DAY_HEADERS):
            ctk.CTkLabel(
                self.grid_frame, text=name, width=44
            ).grid(row=0, column=col, padx=2, pady=2)

        first = date(self.year, self.month, 1)
        row, col = 1, first.weekday()
        today = date.today()

        colors = {
            "done": COLOR_DONE,
            "missed": COLOR_MISSED,
            "pending": COLOR_PENDING,
            "off": "transparent",
        }
        text_colors = {
            "done": "white",
            "missed": "white",
            "pending": ("gray20", "gray80"),
            "off": "gray50",
        }

        for day, status in calendar.items():

            ctk.CTkLabel(
                self.grid_frame,
                text=str(day.day),
                width=44,
                height=34,
                corner_radius=8,
                fg_color=colors[status],
                text_color=text_colors[status],
                font=ctk.CTkFont(
                    size=13, weight="bold" if day == today else "normal"
                ),
            ).grid(row=row, column=col, padx=2, pady=2)

            col += 1
            if col == 7:
                col = 0
                row += 1
