"""Запуск: вход / регистрация -> вкладки «Сегодня» и «Статистика».
Использует auth.py (вход) и экраны фичи 2. Работает с app.db.
Это временное окно для показа.
"""

import customtkinter as ctk

from auth import authenticate_user, register_user
from config import DATABASE_PATH
from database import init_database
from demo_habits import add_demo_habits  # ВРЕМЕННО, пока нет фичи 1
from services import tracking_service as svc
from database import get_connection
from ui.habit_stats_screen import StatsScreen
from ui.today_screen import TodayScreen

ERROR_COLOR = "#C0504D"


class App(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("Трекер привычек")
        self.geometry("560x760")
        self.minsize(520, 640)

        init_database()

        self.current = None
        self.show_login()

    def _new_page(self):
        if self.current is not None:
            self.current.destroy()

        self.current = ctk.CTkFrame(self, fg_color="transparent")
        self.current.pack(fill="both", expand=True, padx=14, pady=14)

        return self.current

    # Вход и регистрация

    def show_login(self):
        page = self._new_page()

        box = ctk.CTkFrame(page)
        box.place(relx=0.5, rely=0.4, anchor="center")

        ctk.CTkLabel(
            box, text="Трекер привычек",
            font=ctk.CTkFont(size=24, weight="bold")
        ).pack(padx=40, pady=(28, 4))

        ctk.CTkLabel(
            box, text="Войдите или создайте аккаунт"
        ).pack(pady=(0, 16))

        self.login_entry = ctk.CTkEntry(
            box, placeholder_text="Логин", width=260
        )
        self.login_entry.pack(pady=6)

        self.password_entry = ctk.CTkEntry(
            box, placeholder_text="Пароль", show="•", width=260
        )
        self.password_entry.pack(pady=6)
        self.password_entry.bind("<Return>", lambda event: self.do_login())

        self.error_label = ctk.CTkLabel(
            box, text="", text_color=ERROR_COLOR, wraplength=260
        )
        self.error_label.pack(pady=(4, 0))

        ctk.CTkButton(
            box, text="Войти", width=260, command=self.do_login
        ).pack(pady=(10, 6))

        ctk.CTkButton(
            box, text="Зарегистрироваться", width=260,
            fg_color="transparent", border_width=1,
            text_color=("gray20", "gray90"),
            command=self.do_register
        ).pack(pady=(0, 28))

    def do_login(self):
        user = authenticate_user(
            self.login_entry.get(), self.password_entry.get()
        )

        if user is None:
            self.error_label.configure(text="Неверный логин или пароль")
            return

        self.show_main(user)

    def do_register(self):
        try:
            register_user(self.login_entry.get(), self.password_entry.get())
        except ValueError as error:
            self.error_label.configure(text=str(error))
            return

        self.do_login()  # после регистрации сразу входим

    # Основное окно: вкладки фичи 2

    def show_main(self, user):
        page = self._new_page()
        user_id = user["id"]

        status = ctk.CTkLabel(page, text="", anchor="w")
        status.pack(side="bottom", fill="x", pady=(6, 0))

        bar = ctk.CTkFrame(page, fg_color="transparent")
        bar.pack(fill="x", pady=(0, 6))

        ctk.CTkLabel(
            bar, text=f"👤 {user['login']}",
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(side="left")

        ctk.CTkButton(
            bar, text="Выйти", width=80, command=self.show_login
        ).pack(side="right")

        banner = ctk.CTkFrame(page)

        tabs = ctk.CTkTabview(page)
        tabs.pack(fill="both", expand=True)

        def on_marked(habit_id):
            # сюда подключится фича 3 (проверка достижений)
            status.configure(
                text="Отметка сохранена. Здесь запустится фича 3 (достижения)."
            )

        today_screen = TodayScreen(
            tabs.add("Сегодня"), user_id, DATABASE_PATH, on_marked=on_marked
        )
        today_screen.pack(fill="both", expand=True)

        stats_screen = StatsScreen(tabs.add("Статистика"), user_id, DATABASE_PATH)
        stats_screen.pack(fill="both", expand=True)

        def on_tab_change():
            if tabs.get() == "Статистика":
                stats_screen.refresh()
            else:
                today_screen.refresh()

        tabs.configure(command=on_tab_change)

        # временно: пока нет фичи 1, предлагаем демо-привычки
        with get_connection(DATABASE_PATH) as conn:
            has_habits = bool(svc.list_habits(conn, user_id))

        if not has_habits:

            def add_demo():
                add_demo_habits(user_id, DATABASE_PATH)
                banner.destroy()
                today_screen.refresh()
                stats_screen.refresh()

            ctk.CTkLabel(
                banner, text="У вас пока нет привычек", anchor="w"
            ).pack(side="left", padx=12, pady=10)

            ctk.CTkButton(
                banner, text="Добавить демо-привычки", command=add_demo
            ).pack(side="right", padx=12, pady=10)

            banner.pack(fill="x", pady=(0, 6), before=tabs)

        self.main_widgets = {
            "tabs": tabs, "today": today_screen, "stats": stats_screen,
            "banner": banner, "status": status,
        }


if __name__ == "__main__":
    App().mainloop()
