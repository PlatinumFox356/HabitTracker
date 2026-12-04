import customtkinter as ctk
from tkinter import messagebox, Canvas
from datetime import date, timedelta
import calendar

from database import init_database
from auth import register_user, authenticate_user
from achievements import check_achievements, get_achievements
from habits import (
    create_habit,
    get_habits,
    update_habit,
    is_scheduled,
    archive_habit,
    restore_habit,
    delete_habit,
    toggle_habit_completion
)


ctk.set_appearance_mode("light")
ctk.set_default_color_theme("green")


# названия месяцев и дней
MONTHS_RU = [
    "Январь", "Февраль", "Март", "Апрель",
    "Май", "Июнь", "Июль", "Август",
    "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"
]

WEEKDAYS_RU = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]


class HabitTracker(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("HabitTracker")
        self.geometry("1180x760")
        self.minsize(980, 650)

        # что сейчас открыто и на какую дату смотрим
        self.current_screen = "Вход"
        self.selected_date = date.today()
        self.user_login = "Гость"
        self.user_id = None

        # состояние статистики и календаря
        self.stats_period = "Неделя"
        self.calendar_month = date.today().month
        self.calendar_year = date.today().year
        self.showing_archive = False

        # Привычки авторизованного пользователя
        self.habits = []

        # палитра под светлую и тёмную тему
        self.colors = {
            "light": {
                "app": "#F5F7F2",
                "sidebar": "#DCE7D8",
                "surface": "#FFFFFF",
                "surface_alt": "#EDF2E9",
                "text": "#26382B",
                "muted": "#718071",
                "accent": "#789477",
                "accent_hover": "#668466",
                "accent_text": "#FFFFFF",
                "border": "#DCE5D8",
                "success": "#4F8A61",
                "danger": "#B85C5C",
                "input": "#FFFFFF"
            },
            "dark": {
                "app": "#202B24",
                "sidebar": "#293A2E",
                "surface": "#2C3930",
                "surface_alt": "#35463A",
                "text": "#E7EEE5",
                "muted": "#AAB8A8",
                "accent": "#88A887",
                "accent_hover": "#9BB99A",
                "accent_text": "#17231A",
                "border": "#435548",
                "success": "#9BC69D",
                "danger": "#E08A8A",
                "input": "#35463A"
            }
        }

        self.dark_mode = False

        # сетка окна: слева меню, справа контент
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar = ctk.CTkFrame(
            self,
            width=225,
            corner_radius=0,
            fg_color=self.c("sidebar")
        )
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        self.content = ctk.CTkFrame(
            self,
            corner_radius=0,
            fg_color=self.c("app")
        )
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)

        self.build_sidebar()
        self.show_login()

    # мелкие хелперы, чтоб не повторять одни и те же параметры

    def c(self, key):
        theme = "dark" if self.dark_mode else "light"
        return self.colors[theme][key]

    def label(
        self,
        parent,
        text,
        size=14,
        bold=False,
        color=None,
        **kwargs
    ):
        return ctk.CTkLabel(
            parent,
            text=text,
            font=("Arial", size, "bold" if bold else "normal"),
            text_color=color or self.c("text"),
            **kwargs
        )

    def button(
        self,
        parent,
        text,
        command,
        primary=False,
        **kwargs
    ):
        options = {
            "height": 38,
            "corner_radius": 10,
            "fg_color": self.c("accent") if primary
            else self.c("surface_alt"),
            "hover_color": self.c("accent_hover")
            if primary else self.c("border"),
            "text_color": self.c("accent_text")
            if primary else self.c("text"),
            "border_width": 0,
        }

        # то, что передали явно, перекрывает дефолты выше
        options.update(kwargs)

        return ctk.CTkButton(
            parent,
            text=text,
            command=command,
            **options
        )

    def card(self, parent, **kwargs):
        return ctk.CTkFrame(
            parent,
            fg_color=self.c("surface"),
            corner_radius=16,
            border_width=1,
            border_color=self.c("border"),
            **kwargs
        )

    def clear_content(self):
        for child in self.content.winfo_children():
            child.destroy()

    def page_header(self, parent, title, subtitle=""):

        self.label(
            parent,
            title,
            28,
            True
        ).pack(anchor="w", pady=(0, 5))

        if subtitle:
            self.label(
                parent,
                subtitle,
                14,
                color=self.c("muted")
            ).pack(anchor="w", pady=(0, 22))

    # боковое меню

    def build_sidebar(self):

        # перерисовываем с нуля, чтобы тема применилась ко всем виджетам
        for child in self.sidebar.winfo_children():
            child.destroy()

        self.label(
            self.sidebar,
            "🌿 HabitTracker",
            23,
            True
        ).pack(anchor="w", padx=22, pady=(30, 4))

        self.label(
            self.sidebar,
            "маленькие шаги каждый день",
            11,
            color=self.c("muted")
        ).pack(anchor="w", padx=23, pady=(0, 30))

        items = [
            "Сегодня",
            "Мои привычки",
            "Достижения",
            "Статистика",
            "Справка"
        ] if self.user_id is not None else []

        for name in items:

            active = name == self.current_screen

            b = ctk.CTkButton(
                self.sidebar,
                text=name,
                anchor="w",
                height=43,
                corner_radius=10,
                fg_color=self.c("accent")
                if active else "transparent",
                hover_color=self.c("accent_hover")
                if active else self.c("surface_alt"),
                text_color=self.c("accent_text")
                if active else self.c("text"),
                command=lambda n=name: self.show_screen(n)
            )

            b.pack(fill="x", padx=14, pady=4)

        ctk.CTkFrame(
            self.sidebar,
            height=2,
            fg_color=self.c("border")
        ).pack(fill="x", padx=18, pady=(22, 14))

        self.label(
            self.sidebar,
            f"Пользователь: {self.user_login}",
            12,
            color=self.c("muted")
        ).pack(anchor="w", padx=22, pady=(0, 12))

        self.theme_switch = ctk.CTkSwitch(
            self.sidebar,
            text="Тёмная тема",
            command=self.toggle_theme,
            progress_color=self.c("accent"),
            button_color=self.c("surface"),
            text_color=self.c("text")
        )

        self.theme_switch.pack(anchor="w", padx=20, pady=8)

        if self.dark_mode:
            self.theme_switch.select()

        if self.user_id is not None:
            self.button(
                self.sidebar,
                "Выйти",
                self.show_login
            ).pack(side="bottom", fill="x", padx=16, pady=20)

    def toggle_theme(self):

        self.dark_mode = bool(self.theme_switch.get())

        ctk.set_appearance_mode(
            "dark" if self.dark_mode else "light"
        )

        self.configure(fg_color=self.c("app"))
        self.sidebar.configure(fg_color=self.c("sidebar"))
        self.content.configure(fg_color=self.c("app"))

        if self.user_id is None:

            self.build_sidebar()

            if self.current_screen == "Регистрация":
                self.show_register()
            else:
                self.show_login()

        else:
            self.show_screen(self.current_screen)


    # роутинг между экранами

    def show_screen(self, name):

        if self.user_id is None:
            self.show_login()
            return

        self.current_screen = name
        self.build_sidebar()
        self.clear_content()

        # каждая страница — скроллящийся фрейм
        page = ctk.CTkScrollableFrame(
            self.content,
            fg_color="transparent",
            scrollbar_button_color=self.c("accent")
        )

        page.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=34,
            pady=28
        )

        page.grid_columnconfigure(0, weight=1)

        screens = {
            "Сегодня": self.screen_today,
            "Мои привычки": self.screen_habits,
            "Статистика": self.screen_statistics,
            "Достижения": self.screen_achievements,
            "Справка": self.screen_help
        }

        screens.get(name, self.screen_today)(page)

    # логика привычек и подсчётов

    def active_habits(self):
        return [
            h for h in self.habits
            if not h["archived"]
        ]

    def scheduled_habits(self, selected_day):

        return [
            h for h in self.active_habits()
            if is_scheduled(h, selected_day)
        ]


    def completed_count(self, habits, selected_day):

        key = selected_day.isoformat()

        return sum(
            key in h["done"]
            for h in habits
        )

    def scheduled_count_between(self, start, end):

        end = min(end, date.today())

        total = 0
        current = start

        while current <= end:

            for habit in self.active_habits():

                if is_scheduled(habit, current):
                    total += 1

            current += timedelta(days=1)

        return total

    def completed_count_between(self, start, end):

        end = min(end, date.today())

        total = 0
        current = start

        while current <= end:

            key = current.isoformat()

            for habit in self.active_habits():

                if (
                    is_scheduled(habit, current)
                    and key in habit["done"]
                ):
                    total += 1

            current += timedelta(days=1)

        return total


    def period_percentage(self, start, end):

        planned = self.scheduled_count_between(
            start, end
        )

        completed = self.completed_count_between(
            start, end
        )

        if planned == 0:
            return 0

        return round(completed / planned * 100)

    # экран "Сегодня"

    def screen_today(self, page):

        self.page_header(
            page,
            "Сегодня",
            "Твои небольшие шаги к большим результатам"
        )

        today_card = self.card(page)
        today_card.pack(fill="x", pady=(0, 18))

        row = ctk.CTkFrame(
            today_card,
            fg_color="transparent"
        )

        row.pack(fill="x", padx=20, pady=18)

        left = ctk.CTkFrame(
            row,
            fg_color="transparent"
        )

        left.pack(side="left", fill="x", expand=True)

        self.label(
            left,
            "План на день",
            17,
            True
        ).pack(anchor="w")

        self.label(
            left,
            self.selected_date.strftime("%d.%m.%Y"),
            13,
            color=self.c("muted")
        ).pack(anchor="w", pady=(4, 0))

        self.button(
            row,
            "Выбрать дату",
            self.choose_date
        ).pack(side="right")

        todays = self.scheduled_habits(self.selected_date)

        completed = self.completed_count(
            todays,
            self.selected_date
        )

        progress_card = self.card(page)
        progress_card.pack(fill="x", pady=(0, 18))

        self.label(
            progress_card,
            f"Выполнено: {completed} из {len(todays)}",
            16,
            True
        ).pack(anchor="w", padx=20, pady=(17, 8))

        progress = ctk.CTkProgressBar(
            progress_card,
            height=12,
            progress_color=self.c("accent")
        )

        progress.pack(fill="x", padx=20, pady=(0, 18))

        # делим на ноль аккуратно
        progress.set(
            completed / len(todays) if todays else 0
        )

        self.label(
            page,
            "Привычки на выбранный день",
            18,
            True
        ).pack(anchor="w", pady=(2, 10))

        if not todays:

            self.label(
                page,
                "На этот день привычек пока нет.",
                14,
                color=self.c("muted")
            ).pack(anchor="w", pady=15)

        for habit in todays:
            self.habit_row(page, habit)

        streak_card = self.card(page)
        streak_card.pack(fill="x", pady=(18, 0))

        self.label(
            streak_card,
            "🔥 Продолжай в своём темпе",
            16,
            True
        ).pack(anchor="w", padx=20, pady=(16, 4))

        self.label(
            streak_card,
            "Регулярность важнее идеальности. "
            "Даже маленький шаг имеет значение.",
            13,
            color=self.c("muted"),
            wraplength=700
        ).pack(anchor="w", padx=20, pady=(0, 16))

    def habit_row(self, parent, habit):

        row = self.card(parent)
        row.pack(fill="x", pady=6)

        inner = ctk.CTkFrame(
            row,
            fg_color="transparent"
        )

        inner.pack(fill="x", padx=16, pady=13)

        done = self.selected_date.isoformat() in habit["done"]

        cb = ctk.CTkCheckBox(
            inner,
            text=habit["name"],
            font=("Arial", 15, "bold"),
            checkbox_width=22,
            checkbox_height=22,
            fg_color=self.c("accent"),
            hover_color=self.c("accent_hover"),
            text_color=self.c("text"),
            command=lambda h=habit: self.toggle_habit(h)
        )

        cb.pack(side="left")

        if done:
            cb.select()

        self.label(
            inner,
            f"🔥 {habit['streak']} дн.",
            12,
            color=self.c("muted")
        ).pack(side="right")

        if habit["description"]:

            self.label(
                row,
                habit["description"],
                12,
                color=self.c("muted")
            ).pack(anchor="w", padx=48, pady=(0, 12))

    def toggle_habit(self, habit):

        if self.user_id is None:

            messagebox.showwarning(
                "Выполнение привычки",
                "Войдите в аккаунт."
            )
            return

        try:

            completed = toggle_habit_completion(
                self.user_id,
                habit["id"],
                self.selected_date
            )

        except ValueError as error:

            messagebox.showwarning(
                "Ошибка",
                str(error)
            )
            return

        # Загружаем обновлённые данные из БД
        self.habits = get_habits(self.user_id)

        # Обновляем экран
        self.show_screen("Сегодня")

        # Проверяем новые достижения
        if completed:
            self.refresh_achievements()


    def choose_date(self):

        dialog = ctk.CTkInputDialog(
            text="Введите дату в формате ГГГГ-ММ-ДД:",
            title="Выбор даты"
        )

        value = dialog.get_input()

        if not value:
            return

        try:

            chosen = date.fromisoformat(value.strip())

            if chosen > date.today():

                messagebox.showwarning(
                    "Дата",
                    "Нельзя отмечать будущие даты."
                )

                return

            self.selected_date = chosen
            self.show_screen("Сегодня")

        except ValueError:

            messagebox.showerror(
                "Ошибка",
                "Проверьте формат даты: ГГГГ-ММ-ДД."
            )

    # экран "Мои привычки"

    def screen_habits(self, page):

        active = self.active_habits()

        archived = [
            h for h in self.habits
            if h["archived"]
        ]

        self.page_header(
            page,
            "Мои привычки",
            f"Активных: {len(active)} · "
            f"В архиве: {len(archived)}"
        )

        # верхняя панель с кнопками
        toolbar = ctk.CTkFrame(
            page,
            fg_color="transparent"
        )

        toolbar.pack(fill="x", pady=(0, 18))

        self.button(
            toolbar,
            "+ Добавить привычку",
            self.habit_dialog,
            primary=True
        ).pack(side="left")

        self.button(
            toolbar,
            "Показать архив",
            self.show_archive
        ).pack(side="right")

        if not active:

            empty_card = self.card(page)
            empty_card.pack(fill="x", pady=10)

            self.label(
                empty_card,
                "🌱",
                35
            ).pack(pady=(22, 5))

            self.label(
                empty_card,
                "Пока нет активных привычек",
                17,
                True
            ).pack(pady=5)

            self.label(
                empty_card,
                "Добавь первую привычку, чтобы начать.",
                13,
                color=self.c("muted")
            ).pack(pady=(0, 22))

            return

        # карточки в три колонки
        cards_frame = ctk.CTkFrame(
            page,
            fg_color="transparent"
        )

        cards_frame.pack(fill="x")

        columns = 3

        for col in range(columns):
            cards_frame.grid_columnconfigure(
                col,
                weight=1,
                uniform="habit_cols"
            )

        for index, habit in enumerate(active):

            habit_card = self.card(cards_frame)

            habit_card.grid(
                row=index // columns,
                column=index % columns,
                sticky="nsew",
                padx=5,
                pady=5
            )

            # шапка карточки: название и серия
            top = ctk.CTkFrame(
                habit_card,
                fg_color="transparent"
            )

            top.pack(fill="x", padx=12, pady=(10, 3))

            self.label(
                top,
                habit["name"],
                14,
                True,
                wraplength=170,
                justify="left"
            ).pack(side="left", anchor="w")

            self.label(
                top,
                f"🔥 {habit['streak']}",
                11,
                True,
                color=self.c("accent")
            ).pack(side="right", padx=(4, 0))

            self.label(
                habit_card,
                habit["description"] or "Описание не добавлено",
                11,
                color=self.c("muted"),
                wraplength=240,
                justify="left"
            ).pack(anchor="w", padx=12, pady=(0, 6))

            days = (
                "Каждый день"
                if len(habit["days"]) == 7
                else ", ".join(
                    WEEKDAYS_RU[d]
                    for d in sorted(habit["days"])
                )
            )

            schedule_frame = ctk.CTkFrame(
                habit_card,
                fg_color=self.c("surface_alt"),
                corner_radius=8
            )

            schedule_frame.pack(fill="x", padx=10, pady=(0, 8))

            self.label(
                schedule_frame,
                f"📅 {days}",
                10,
                color=self.c("muted"),
                wraplength=230,
                justify="left"
            ).pack(anchor="w", padx=8, pady=5)

            actions = ctk.CTkFrame(
                habit_card,
                fg_color="transparent"
            )

            actions.pack(fill="x", padx=7, pady=(0, 10))

            self.button(
                actions,
                "Изменить",
                lambda h=habit: self.habit_dialog(h),
                width=72,
                height=28
            ).pack(side="left", padx=2)

            self.button(
                actions,
                "В архив",
                lambda h=habit: self.archive_habit(h),
                width=64,
                height=28
            ).pack(side="left", padx=2)

            self.button(
                actions,
                "Удалить",
                lambda h=habit: self.delete_habit(h),
                width=64,
                height=28,
                text_color=self.c("danger")
            ).pack(side="right", padx=2)

    def habit_dialog(self, habit=None):

        editing = habit is not None

        dialog = ctk.CTkToplevel(self)

        dialog.title(
            "Редактирование привычки"
            if editing else "Новая привычка"
        )

        dialog.geometry("440x510")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()
        dialog.configure(fg_color=self.c("app"))

        self.label(
            dialog,
            "Название привычки",
            15,
            True
        ).pack(anchor="w", padx=25, pady=(22, 6))

        name_entry = ctk.CTkEntry(
            dialog,
            placeholder_text="Например, читать 10 страниц",
            height=38
        )

        name_entry.pack(fill="x", padx=25)

        if editing:
            name_entry.insert(0, habit["name"])

        self.label(
            dialog,
            "Описание (необязательно)",
            15,
            True
        ).pack(anchor="w", padx=25, pady=(16, 6))

        desc_entry = ctk.CTkEntry(
            dialog,
            placeholder_text="Короткое пояснение",
            height=38
        )

        desc_entry.pack(fill="x", padx=25)

        if editing:
            desc_entry.insert(0, habit["description"])

        self.label(
            dialog,
            "Расписание",
            15,
            True
        ).pack(anchor="w", padx=25, pady=(16, 8))

        day_vars = []

        days_frame = ctk.CTkFrame(
            dialog,
            fg_color="transparent"
        )

        days_frame.pack(fill="x", padx=20)

        for i, day_name in enumerate(WEEKDAYS_RU):

            var = ctk.BooleanVar(
                value=(i in habit["days"])
                if editing else True
            )

            day_vars.append(var)

            ctk.CTkCheckBox(
                days_frame,
                text=day_name,
                variable=var,
                width=48,
                checkbox_width=18,
                checkbox_height=18
            ).pack(side="left", padx=3)

        def save():

            name = name_entry.get().strip()

            selected = [
                i for i, var in enumerate(day_vars)
                if var.get()
            ]

            # маленькие проверки перед сохранением
            if not name:

                messagebox.showwarning(
                    "Проверка",
                    "Введите название привычки.",
                    parent=dialog
                )

                return

            if len(name) > 50:

                messagebox.showwarning(
                    "Проверка",
                    "Название должно содержать не более 50 символов.",
                    parent=dialog
                )

                return

            if not selected:

                messagebox.showwarning(
                    "Проверка",
                    "Выберите хотя бы один день недели.",
                    parent=dialog
                )

                return

            
            if self.user_id is None:

                messagebox.showwarning(
                    "Привычки",
                    "Войдите в аккаунт для сохранения привычки.",
                    parent=dialog
                )
                return

            try:

                if editing:

                    update_habit(
                        self.user_id,
                        habit["id"],
                        name,
                        desc_entry.get().strip(),
                        selected
                    )

                else:

                    create_habit(
                        self.user_id,
                        name,
                        desc_entry.get().strip(),
                        selected
                    )

            except ValueError as error:

                messagebox.showwarning(
                    "Ошибка",
                    str(error),
                    parent=dialog
                )
                return

            self.habits = get_habits(self.user_id)

            dialog.destroy()

            self.show_screen("Мои привычки")

            self.refresh_achievements()


        self.button(
            dialog,
            "Сохранить",
            save,
            primary=True
        ).pack(fill="x", padx=25, pady=25)

    def archive_habit(self, habit):

        if not messagebox.askyesno(
            "Архивация",
            f"Переместить привычку «{habit['name']}» в архив?"
        ):
            return

        try:

            archive_habit(
                self.user_id,
                habit["id"]
            )

        except ValueError as error:

            messagebox.showwarning(
                "Ошибка",
                str(error)
            )
            return

        self.habits = get_habits(self.user_id)

        self.show_screen("Мои привычки")


    def delete_habit(self, habit):

        if not messagebox.askyesno(
            "Удаление привычки",
            f"Удалить привычку «{habit['name']}»?\n\n"
            "История выполнения и расписания будет удалена.\n"
            "Полученные достижения сохранятся.\n\n"
            "Это действие нельзя отменить."
        ):
            return

        try:

            delete_habit(
                self.user_id,
                habit["id"]
            )

        except ValueError as error:

            messagebox.showwarning(
                "Ошибка",
                str(error)
            )
            return

        self.habits = get_habits(self.user_id)

        self.show_screen("Мои привычки")


    def show_archive(self):

        archived = [
            h for h in self.habits
            if h["archived"]
        ]

        dialog = ctk.CTkToplevel(self)

        dialog.title("Архив привычек")
        dialog.geometry("440x380")
        dialog.transient(self)

        self.label(
            dialog,
            "Архив привычек",
            22,
            True
        ).pack(pady=18)

        if not archived:

            self.label(
                dialog,
                "Архив пока пуст.",
                13,
                color=self.c("muted")
            ).pack(pady=10)

        for habit in archived:

            row = ctk.CTkFrame(
                dialog,
                fg_color=self.c("surface_alt"),
                corner_radius=10
            )

            row.pack(fill="x", padx=18, pady=5)

            self.label(
                row,
                habit["name"],
                14,
                True
            ).pack(side="left", padx=10, pady=10)

            self.button(
                row,
                "Восстановить",
                lambda h=habit, w=dialog: self.restore_habit(h, w)
            ).pack(side="right", padx=8, pady=6)

    def restore_habit(self, habit, dialog):

        try:

            restore_habit(
                self.user_id,
                habit["id"]
            )

        except ValueError as error:

            messagebox.showwarning(
                "Ошибка",
                str(error),
                parent=dialog
            )
            return

        self.habits = get_habits(self.user_id)

        dialog.destroy()

        self.show_screen("Мои привычки")


    # экран "Статистика"

    def screen_statistics(self, page):

        self.page_header(
            page,
            "Статистика",
            "Следи за своим прогрессом и результатами"
        )

        today = date.today()

        # переключатель периода
        period_frame = ctk.CTkFrame(
            page,
            fg_color="transparent"
        )

        period_frame.pack(fill="x", pady=(0, 16))

        for period in ["Неделя", "Месяц", "Год"]:

            self.button(
                period_frame,
                period,
                lambda p=period: self.change_stats_period(p),
                primary=self.stats_period == period
            ).pack(side="left", padx=(0, 8))

        start, end = self.get_period_dates()

        percentage = self.period_percentage(start, end)

        completed = self.completed_count_between(start, end)
        planned = self.scheduled_count_between(start, end)

        # две сводные карточки
        summary = ctk.CTkFrame(
            page,
            fg_color="transparent"
        )

        summary.pack(fill="x", pady=(0, 18))

        summary.grid_columnconfigure((0, 1), weight=1)

        card1 = self.card(summary)
        card1.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=(0, 6)
        )

        self.label(
            card1,
            f"{percentage}%",
            28,
            True,
            color=self.c("accent")
        ).pack(anchor="center", pady=(14, 2))

        self.label(
            card1,
            "Выполнение за период",
            12,
            color=self.c("muted")
        ).pack(anchor="center", pady=(0, 14))

        card2 = self.card(summary)
        card2.grid(
            row=0,
            column=1,
            sticky="nsew",
            padx=(6, 0)
        )

        self.label(
            card2,
            f"{completed}/{planned}",
            28,
            True
        ).pack(anchor="center", pady=(14, 2))

        self.label(
            card2,
            "Выполнено привычек",
            12,
            color=self.c("muted")
        ).pack(anchor="center", pady=(0, 14))

        # график
        chart_card = self.card(page)
        chart_card.pack(fill="x", pady=(0, 18))

        self.label(
            chart_card,
            "Выполнение привычек",
            18,
            True
        ).pack(anchor="w", padx=18, pady=(16, 4))

        self.label(
            chart_card,
            "Посмотри, как меняется твоя активность",
            12,
            color=self.c("muted")
        ).pack(anchor="w", padx=18, pady=(0, 8))

        self.draw_statistics_chart(chart_card)

        # календарь (по левому краю, без растягивания)
        calendar_card = self.card(page)
        calendar_card.pack(anchor="w", pady=(0, 18))

        self.draw_calendar(calendar_card)

        self.label(
            page,
            "Результаты по привычкам",
            18,
            True
        ).pack(anchor="w", pady=(0, 10))

        for habit in self.active_habits():

            if not self.active_habits():

                self.label(
                    page,
                    "Пока нет активных привычек.",
                    13,
                    color=self.c("muted")
                ).pack(anchor="w", pady=10)

        for habit in self.active_habits():

            planned = 0
            done = 0

            current = start

            while current <= end:

                if is_scheduled(habit, current):

                    planned += 1

                    if current.isoformat() in habit["done"]:
                        done += 1

                current += timedelta(days=1)

            percentage = (
                round(done / planned * 100)
                if planned else 0
            )

            habit_card = self.card(page)
            habit_card.pack(fill="x", pady=5)

            self.label(
                habit_card,
                habit["name"],
                15,
                True
            ).pack(
                anchor="w",
                padx=16,
                pady=(12, 4)
            )

            self.label(
                habit_card,
                f"Выполнено: {done} из {planned} "
                f"({percentage}%)",
                12,
                color=self.c("muted")
            ).pack(
                anchor="w",
                padx=16,
                pady=(0, 6)
            )

            progress = ctk.CTkProgressBar(
                habit_card,
                height=8,
                progress_color=self.c("accent")
            )

            progress.pack(
                fill="x",
                padx=16,
                pady=(4, 10)
            )

            progress.set(
                done / planned if planned else 0
            )

            self.label(
                habit_card,
                f"🔥 Текущая серия: {habit['streak']}",
                12
            ).pack(
                anchor="w",
                padx=16,
                pady=(0, 4)
            )

            self.label(
                habit_card,
                f"🏆 Рекордная серия: "
                f"{habit.get('best_streak', 0)}",
                12
            ).pack(
                anchor="w",
                padx=16,
                pady=(0, 12)
            )

    def change_stats_period(self, period):

        self.stats_period = period
        self.show_screen("Статистика")

    def get_period_dates(self):

        today = date.today()

        if self.stats_period == "Неделя":

            start = today - timedelta(days=today.weekday())
            end = min(start + timedelta(days=6), today)

        elif self.stats_period == "Месяц":

            start = date(today.year, today.month, 1)
            end = today

        else:

            start = date(today.year, 1, 1)
            end = today

        return start, end

    def draw_statistics_chart(self, parent):

        today = date.today()

        # сначала собираем интервалы для столбиков
        periods = []

        if self.stats_period == "Неделя":

            start = today - timedelta(days=today.weekday())

            for i in range(7):

                current = start + timedelta(days=i)

                periods.append({
                    "start": current,
                    "end": current,
                    "label": WEEKDAYS_RU[current.weekday()]
                })

        elif self.stats_period == "Месяц":

            month_start = date(today.year, today.month, 1)

            days_in_month = calendar.monthrange(
                today.year,
                today.month
            )[1]

            current = month_start

            # разбиваем месяц на куски по неделям
            while current.month == today.month:

                week_end = min(
                    current + timedelta(days=6),
                    date(today.year, today.month, days_in_month)
                )

                periods.append({
                    "start": current,
                    "end": week_end,
                    "label": f"{current.day}–{week_end.day}"
                })

                current = week_end + timedelta(days=1)

        else:

            for month in range(1, 13):

                month_start = date(today.year, month, 1)

                if month == 12:
                    month_end = date(today.year, 12, 31)
                else:
                    month_end = (
                        date(today.year, month + 1, 1)
                        - timedelta(days=1)
                    )

                periods.append({
                    "start": month_start,
                    "end": min(month_end, today),
                    "label": MONTHS_RU[month - 1][:3]
                })

        # считаем процент по каждому интервалу
        values = []
        for period in periods:

            if period["start"] > today:
                value = 0
            else:

                end = min(period["end"], today)

                value = self.period_percentage(
                    period["start"],
                    end
                )

            values.append(value)


        # Заголовок диаграммы


        chart_top = ctk.CTkFrame(
            parent,
            fg_color="transparent"
        )

        chart_top.pack(
            fill="x",
            padx=20,
            pady=(8, 5)
        )

        self.label(
            chart_top,
            "Динамика выполнения",
            17,
            True
        ).pack(side="left")

        start, end = self.get_period_dates()

        average = self.period_percentage(
            start, end
        )

        self.label(
            chart_top,
            f"Выполнение за период: {average}%",
            12,
            True,
            color=self.c("accent")
        ).pack(side="right")

        self.label(
            parent,
            "Процент выполненных запланированных привычек",
            12,
            color=self.c("muted")
        ).pack(
            anchor="w",
            padx=20,
            pady=(0, 10)
        )


        # Область диаграммы


        chart_frame = ctk.CTkFrame(
            parent,
            fg_color="transparent"
        )

        chart_frame.pack(
            fill="x",
            padx=15,
            pady=(0, 18)
        )

        chart_canvas = Canvas(
            chart_frame,
            height=275,
            bg=self.c("surface"),
            highlightthickness=0,
            bd=0
        )

        chart_canvas.pack(
            fill="x",
            expand=True
        )


        # Рисование диаграммы


        def draw(event=None):

            chart_canvas.delete("all")

            width = chart_canvas.winfo_width()

            if width < 100:
                return

            height = 275

            left = 48
            right = width - 15
            top = 15
            bottom = 225

            graph_height = bottom - top
            graph_width = right - left

            # Горизонтальная сетка
            for level in [100, 75, 50, 25, 0]:

                y = bottom - graph_height * level / 100

                chart_canvas.create_line(
                    left,
                    y,
                    right,
                    y,
                    fill=self.c("border"),
                    width=1,
                    dash=(3, 5)
                )

                chart_canvas.create_text(
                    30,
                    y,
                    text=f"{level}%",
                    fill=self.c("muted"),
                    font=("Arial", 9),
                    anchor="e"
                )

            count = len(periods)

            if count == 0:
                return

            slot_width = graph_width / count

            bar_width = min(
                34,
                max(9, slot_width * 0.48)
            )

            for index, value in enumerate(values):

                center_x = (
                    left
                    + slot_width * index
                    + slot_width / 2
                )

                bar_height = graph_height * value / 100

                x1 = center_x - bar_width / 2
                x2 = center_x + bar_width / 2

                y2 = bottom
                y1 = bottom - bar_height

                # Фоновый столбец
                chart_canvas.create_rectangle(
                    x1,
                    top,
                    x2,
                    bottom,
                    fill=self.c("surface_alt"),
                    outline=""
                )

                # Заполненная часть
                if value > 0:

                    chart_canvas.create_rectangle(
                        x1,
                        y1,
                        x2,
                        y2,
                        fill=self.c("accent"),
                        outline=""
                    )

                    # Закруглённая верхняя часть
                    chart_canvas.create_oval(
                        x1,
                        y1 - bar_width / 2,
                        x2,
                        y1 + bar_width / 2,
                        fill=self.c("accent"),
                        outline=""
                    )

                # Значение над столбцом
                if value > 0:

                    chart_canvas.create_text(
                        center_x,
                        max(top + 9, y1 - 13),
                        text=f"{value}%",
                        fill=self.c("text"),
                        font=("Arial", 9, "bold")
                    )

                # Подпись периода
                chart_canvas.create_text(
                    center_x,
                    bottom + 22,
                    text=periods[index]["label"],
                    fill=self.c("muted"),
                    font=("Arial", 9)
                )

        chart_canvas.bind(
            "<Configure>",
            draw
        )

        chart_canvas.after(100, draw)

    def draw_calendar(self, parent):

        header = ctk.CTkFrame(
            parent,
            fg_color="transparent"
        )

        header.pack(fill="x", padx=14, pady=(10, 6))

        def previous_month():

            self.calendar_month -= 1

            if self.calendar_month < 1:
                self.calendar_month = 12
                self.calendar_year -= 1

            self.show_screen("Статистика")

        def next_month():

            if (
                self.calendar_year == date.today().year
                and self.calendar_month == date.today().month
            ):
                return

            self.calendar_month += 1

            if self.calendar_month > 12:
                self.calendar_month = 1
                self.calendar_year += 1

            self.show_screen("Статистика")

        self.button(
            header,
            "‹",
            previous_month,
            width=30,
            height=26
        ).pack(side="left")

        self.label(
            header,
            f"{MONTHS_RU[self.calendar_month - 1]} "
            f"{self.calendar_year}",
            14,
            True
        ).pack(side="left", expand=True, padx=12)

        self.button(
            header,
            "›",
            next_month,
            width=30,
            height=26
        ).pack(side="right")

        grid = ctk.CTkFrame(
            parent,
            fg_color="transparent"
        )

        grid.pack(padx=14, pady=(0, 12))

        for col, name in enumerate(WEEKDAYS_RU):

            self.label(
                grid,
                name,
                10,
                color=self.c("muted")
            ).grid(
                row=0,
                column=col,
                pady=2
            )

        month_calendar = calendar.monthcalendar(
            self.calendar_year,
            self.calendar_month
        )

        for row_index, week in enumerate(month_calendar, start=1):

            for col_index, day_number in enumerate(week):

                if day_number == 0:
                    continue

                current = date(
                    self.calendar_year,
                    self.calendar_month,
                    day_number
                )

                is_today = current == date.today()

                scheduled = (
                    self.scheduled_habits(current)
                    if current <= date.today()
                    else []
                )

                completed = self.completed_count(
                    scheduled,
                    current
                )

                if scheduled and completed == len(scheduled):
                    color = self.c("success")
                elif completed > 0:
                    color = self.c("accent")
                else:
                    color = self.c("surface_alt")

                if current > date.today():

                    text_color = self.c("muted")

                elif completed > 0:

                    text_color = "#FFFFFF"

                else:

                    text_color = self.c("text")

                cell = ctk.CTkFrame(
                    grid,
                    width=32,
                    height=26,
                    corner_radius=6,
                    fg_color=color,
                    border_width=1 if is_today else 0,
                    border_color=self.c("text")
                )

                cell.grid(
                    row=row_index,
                    column=col_index,
                    padx=2,
                    pady=2
                )

                cell.grid_propagate(False)

                self.label(
                    cell,
                    str(day_number),
                    10,
                    color=text_color
                ).place(
                    relx=0.5,
                    rely=0.5,
                    anchor="center"
                )

                legend = ctk.CTkFrame(
            parent,
            fg_color="transparent"
        )

        legend.pack(
            anchor="w",
            padx=14,
            pady=(0, 12)
        )

        for color, title in [
            ("success", "Всё выполнено"),
            ("accent", "Частично выполнено"),
            ("surface_alt", "Нет выполнений")
        ]:

            row = ctk.CTkFrame(
                legend,
                fg_color="transparent"
            )

            row.pack(anchor="w", pady=2)

            marker = ctk.CTkFrame(
                row,
                width=12,
                height=12,
                corner_radius=3,
                fg_color=self.c(color)
            )

            marker.pack(
                side="left",
                padx=(0, 8)
            )

            self.label(
                row,
                title,
                11,
                color=self.c("muted")
            ).pack(side="left")


    # экран 4 достижения
    
    def screen_achievements(self, page):

        self.page_header(
            page,
            "Достижения",
            "Отмечай прогресс и радуйся каждому результату"
        )

        if self.user_id is None:

            self.label(
                page,
                "Войдите в аккаунт, чтобы получать достижения.",
                14,
                color=self.c("muted")
            ).pack(anchor="w", pady=(0, 15))

        else:
            self.refresh_achievements()

        achievements = get_achievements(self.user_id)

        unlocked_count = sum(
            a["unlocked"] for a in achievements
        )

        total_count = len(achievements)

        # Общий прогресс достижений
        summary = self.card(page)
        summary.pack(fill="x", pady=(0, 16))

        self.label(
            summary,
            "Твой прогресс",
            18,
            True
        ).pack(anchor="w", padx=20, pady=(16, 5))

        self.label(
            summary,
            f"Получено {unlocked_count} из {total_count} достижений",
            14,
            color=self.c("muted")
        ).pack(anchor="w", padx=20, pady=(0, 10))

        overall_progress = ctk.CTkProgressBar(
            summary,
            height=12,
            progress_color=self.c("accent")
        )

        overall_progress.pack(
            fill="x",
            padx=20,
            pady=(0, 18)
        )

        overall_progress.set(
            unlocked_count / total_count
            if total_count else 0
        )

        # Карточки отдельных достижений
        for item in achievements:

            unlocked = item["unlocked"]

            achievement = self.card(page)
            achievement.pack(fill="x", pady=6)

            row = ctk.CTkFrame(
                achievement,
                fg_color="transparent"
            )

            row.pack(fill="x", padx=16, pady=14)

            self.label(
                row,
                item["icon"],
                28
            ).pack(side="left", padx=(0, 14))

            body = ctk.CTkFrame(
                row,
                fg_color="transparent"
            )

            body.pack(
                side="left",
                fill="x",
                expand=True
            )

            self.label(
                body,
                item["title"],
                15,
                True
            ).pack(anchor="w")

            self.label(
                body,
                item["description"],
                12,
                color=self.c("muted")
            ).pack(anchor="w", pady=3)

            # Полоса прогресса
            progress_bar = ctk.CTkProgressBar(
                body,
                height=8,
                progress_color=self.c("success")
                if unlocked else self.c("accent")
            )

            progress_bar.pack(
                fill="x",
                pady=(7, 5)
            )

            progress_bar.set(item["progress"])

            # Статус достижения
            if unlocked:

                unlocked_date = date.fromisoformat(
                    item["unlocked_at"][:10]
                ).strftime("%d.%m.%Y")

                status = f"✓ Получено {unlocked_date}"

            elif item["code"] == "perfect_week":

                status = f"Прогресс: {item['current']}%"

            else:

                current = min(
                    item["current"],
                    item["threshold"]
                )

                status = (
                    f"Прогресс: {current}"
                    f" / {item['threshold']}"
                )

            self.label(
                body,
                status,
                11,
                color=self.c("success")
                if unlocked else self.c("muted")
            ).pack(anchor="w")


    def refresh_achievements(self):
        """Проверка и уведомление о новых достижениях."""

        if self.user_id is None:
            return

        new_achievements = check_achievements(
            self.user_id
        )

        if not new_achievements:
            return

        messages = []

        for item in new_achievements:

            messages.append(
                f"{item['icon']} {item['title']}\n"
                f"{item['description']}"
            )

        messagebox.showinfo(
            "Новое достижение!",
            "Поздравляем!\n\n" + "\n\n".join(messages)
        )



    # экран 5 справка


    def screen_help(self, page):

        self.page_header(
            page,
            "Справка",
            "Краткое руководство по HabitTracker"
        )

        sections = [
            (
                "Как создать привычку?",
                "Открой раздел «Мои привычки» и нажми "
                "«Добавить привычку». Укажи название, "
                "описание и дни недели."
            ),
            (
                "Как отметить выполнение?",
                "На экране «Сегодня» нажми на галочку "
                "рядом с привычкой. Повторное нажатие "
                "снимает отметку."
            ),
            (
                "Можно ли изменить прошлые отметки?",
                "Отметки можно изменять за текущий день "
                "и предыдущие 7 дней. Отмечать выполнение "
                "за будущие даты нельзя."
            ),
            (
                "Что такое расписание?",
                "Привычка появляется на экране «Сегодня» "
                "только в запланированные дни. "
                "История изменений расписания сохраняется."
            ),
            (
                "Как рассчитываются серии?",
                "Серия — количество последовательных "
                "выполненных запланированных дней. "
                "Дни отдыха не прерывают серию. "
                "Пропущенный запланированный день "
                "обнуляет текущую серию."
            ),
            (
                "Как работает архив?",
                "Архив позволяет временно скрыть привычку "
                "без удаления истории. Архивированную "
                "привычку можно восстановить."
            ),
            (
                "Что происходит при удалении привычки?",
                "Привычка, её расписание и история выполнения "
                "удаляются без возможности восстановления. "
                "Полученные достижения сохраняются."
            ),
            (
                "Как получить достижения?",
                "Достижения выдаются автоматически "
                "при выполнении определённых условий. "
                "Каждая награда выдаётся только один раз."
            ),
            (
                "Где посмотреть достижения?",
                "В разделе «Достижения» отображаются "
                "все шесть наград, прогресс их получения "
                "и даты получения открытых наград."
            ),
            (
                "Где посмотреть результаты?",
                "В разделе «Статистика» доступны показатели "
                "за неделю, месяц и год, серии привычек "
                "и календарь выполнения."
            ),
            (
                "Сохраняются ли мои данные?",
                "Привычки, отметки и достижения сохраняются "
                "в локальной базе данных SQLite. "
                "Каждый аккаунт имеет собственные данные."
            )
        ]


        for title, description in sections:

            card = self.card(page)
            card.pack(fill="x", pady=6)

            self.label(
                card,
                title,
                15,
                True
            ).pack(anchor="w", padx=17, pady=(14, 5))

            self.label(
                card,
                description,
                13,
                color=self.c("muted"),
                wraplength=760,
                justify="left"
            ).pack(anchor="w", padx=17, pady=(0, 14))


    # вход и регистрация


    def show_login(self):

        # Очистка данных предыдущего пользователя
        self.user_id = None
        self.user_login = "Не авторизован"
        self.habits = []

        # Сброс состояния интерфейса
        self.current_screen = "Вход"
        self.selected_date = date.today()
        self.stats_period = "Неделя"
        self.calendar_month = date.today().month
        self.calendar_year = date.today().year
        self.showing_archive = False

        # Закрытие дополнительных окон
        for child in self.winfo_children():
            if isinstance(child, ctk.CTkToplevel):
                child.destroy()

        self.build_sidebar()
        self.clear_content()

        page = ctk.CTkFrame(
            self.content,
            fg_color="transparent"
        )

        page.grid(
            row=0,
            column=0,
            sticky="nsew"
        )

        panel = self.card(page, width=410)

        panel.place(
            relx=0.5,
            rely=0.5,
            anchor="center"
        )

        self.label(
            panel,
            "🌿 HabitTracker",
            27,
            True
        ).pack(pady=(30, 8))

        self.label(
            panel,
            "Рады видеть тебя снова",
            14,
            color=self.c("muted")
        ).pack(pady=(0, 22))

        login = ctk.CTkEntry(
            panel,
            width=310,
            height=40,
            placeholder_text="Логин"
        )

        login.pack(padx=35, pady=7)

        password = ctk.CTkEntry(
            panel,
            width=310,
            height=40,
            placeholder_text="Пароль",
            show="•"
        )

        password.pack(padx=35, pady=7)

        self.button(
            panel,
            "Войти в приложение",
            lambda: self.login_action(login.get(), password.get()),
            primary=True,
            width=310
        ).pack(padx=35, pady=(18, 8))

        self.button(
            panel,
            "Создать аккаунт",
            self.show_register,
            width=310
        ).pack(padx=35, pady=(0, 10))


    def login_action(self, login, password):

        if not login.strip() or not password:
            messagebox.showwarning(
                "Вход",
                "Введите логин и пароль."
            )
            return

        user = authenticate_user(login, password)

        if user is None:
            messagebox.showerror(
                "Ошибка входа",
                "Неверный логин или пароль."
            )
            return

        self.user_id = user["id"]
        self.user_login = user["login"]
        self.habits = get_habits(self.user_id)
        self.selected_date = date.today()

        messagebox.showinfo(
            "Вход",
            f"Добро пожаловать, {self.user_login}!"
        )

        self.show_screen("Сегодня")
        self.refresh_achievements()

    def show_register(self):

        self.current_screen = "Регистрация"
        self.clear_content()

        page = ctk.CTkFrame(
            self.content,
            fg_color="transparent"
        )

        page.grid(
            row=0,
            column=0,
            sticky="nsew"
        )

        panel = self.card(page, width=430)

        panel.place(
            relx=0.5,
            rely=0.5,
            anchor="center"
        )

        self.label(
            panel,
            "Создание аккаунта",
            25,
            True
        ).pack(pady=(25, 18))

        login = ctk.CTkEntry(
            panel,
            width=330,
            height=40,
            placeholder_text="Логин (3–30 символов)"
        )

        login.pack(padx=35, pady=7)

        password = ctk.CTkEntry(
            panel,
            width=330,
            height=40,
            placeholder_text="Пароль (не менее 8 символов)",
            show="•"
        )

        password.pack(padx=35, pady=7)

        confirm = ctk.CTkEntry(
            panel,
            width=330,
            height=40,
            placeholder_text="Повторите пароль",
            show="•"
        )

        confirm.pack(padx=35, pady=7)

        def register():

            username = login.get().strip()

            if password.get() != confirm.get():
                messagebox.showwarning(
                    "Регистрация",
                    "Пароли не совпадают."
                )
                return

            try:
                register_user(
                    username,
                    password.get()
                )

            except ValueError as error:
                messagebox.showwarning(
                    "Регистрация",
                    str(error)
                )
                return

            messagebox.showinfo(
                "Регистрация",
                "Аккаунт успешно создан!"
            )

            self.show_login()



        self.button(
            panel,
            "Зарегистрироваться",
            register,
            primary=True,
            width=330
        ).pack(padx=35, pady=(18, 8))

        self.button(
            panel,
            "Назад ко входу",
            self.show_login,
            width=330
        ).pack(padx=35, pady=(0, 25))


# запуск приложения

if __name__ == "__main__":

    init_database()
    app = HabitTracker()
    app.mainloop()