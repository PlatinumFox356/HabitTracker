import customtkinter as ctk
from tkinter import messagebox, Canvas
from datetime import date, timedelta
import calendar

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
        self.current_screen = "Сегодня"
        self.selected_date = date.today()
        self.user_login = "Гость"

        # состояние статистики и календаря
        self.stats_period = "Неделя"
        self.calendar_month = date.today().month
        self.calendar_year = date.today().year
        self.showing_archive = False

        # тестовые привычки, чтоб приложение не было пустым при запуске
        self.habits = [
            {
                "id": 1,
                "name": "Читать книгу",
                "description": "Хотя бы 10 страниц",
                "days": [0, 1, 2, 3, 4, 5, 6],
                "done": set(),
                "streak": 5,
                "archived": False
            },
            {
                "id": 2,
                "name": "Заниматься спортом",
                "description": "Немного движения каждый день",
                "days": [0, 2, 4],
                "done": set(),
                "streak": 7,
                "archived": False
            },
            {
                "id": 3,
                "name": "Пить воду",
                "description": "Следить за водным балансом",
                "days": [0, 1, 2, 3, 4, 5, 6],
                "done": set(),
                "streak": 5,
                "archived": False
            },
            {
                "id": 4,
                "name": "Изучать английский",
                "description": "Минимум 20 минут",
                "days": [1, 3, 5],
                "done": set(),
                "streak": 3,
                "archived": False
            },
            {
                "id": 5,
                "name": "Рано ложиться спать",
                "description": "Соблюдать режим сна",
                "days": [0, 1, 2, 3, 4, 5, 6],
                "done": set(),
                "streak": 2,
                "archived": True
            }
        ]

        self.next_habit_id = 6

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
        self.show_screen("Сегодня")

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
        ]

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

        self.button(
            self.sidebar,
            "Выйти",
            self.show_login
        ).pack(side="bottom", fill="x", padx=16, pady=20)

    def toggle_theme(self):

        self.dark_mode = bool(self.theme_switch.get())

        # перекрашиваем контейнеры и пересобираем всё заново
        self.configure(fg_color=self.c("app"))
        self.sidebar.configure(fg_color=self.c("sidebar"))
        self.content.configure(fg_color=self.c("app"))

        self.build_sidebar()
        self.show_screen(self.current_screen)

    # роутинг между экранами

    def show_screen(self, name):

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
            if selected_day.weekday() in h["days"]
        ]

    def completed_count(self, habits, selected_day):

        key = selected_day.isoformat()

        return sum(
            key in h["done"]
            for h in habits
        )

    def scheduled_count_between(self, start, end):

        total = 0
        current = start

        while current <= end:

            for habit in self.active_habits():

                if current.weekday() in habit["days"]:
                    total += 1

            current += timedelta(days=1)

        return total

    def completed_count_between(self, start, end):

        total = 0
        current = start

        while current <= end:

            key = current.isoformat()

            for habit in self.active_habits():

                if (
                    current.weekday() in habit["days"]
                    and key in habit["done"]
                ):
                    total += 1

            current += timedelta(days=1)

        return total

    def period_percentage(self, start, end):

        planned = self.scheduled_count_between(start, end)
        completed = self.completed_count_between(start, end)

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

        key = self.selected_date.isoformat()

        if key in habit["done"]:
            habit["done"].remove(key)
        else:
            habit["done"].add(key)

        # проще перерисовать экран, чем возиться с отдельным виджетом
        self.show_screen("Сегодня")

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

            if editing:

                habit["name"] = name
                habit["description"] = desc_entry.get().strip()
                habit["days"] = selected

            else:

                self.habits.append({
                    "id": self.next_habit_id,
                    "name": name,
                    "description": desc_entry.get().strip(),
                    "days": selected,
                    "done": set(),
                    "streak": 0,
                    "archived": False
                })

                self.next_habit_id += 1

            dialog.destroy()
            self.show_screen("Мои привычки")

        self.button(
            dialog,
            "Сохранить",
            save,
            primary=True
        ).pack(fill="x", padx=25, pady=25)

    def archive_habit(self, habit):

        habit["archived"] = True
        self.show_screen("Мои привычки")

    def delete_habit(self, habit):

        if messagebox.askyesno(
            "Удаление",
            f"Удалить привычку «{habit['name']}»?"
        ):

            self.habits.remove(habit)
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

        habit["archived"] = False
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

            done = sum(
                1 for key in habit["done"]
                if start.isoformat() <= key <= end.isoformat()
            )

            habit_card = self.card(page)
            habit_card.pack(fill="x", pady=5)

            self.label(
                habit_card,
                habit["name"],
                14,
                True
            ).pack(anchor="w", padx=16, pady=(12, 2))

            self.label(
                habit_card,
                f"Выполнено отметок: {done}",
                12,
                color=self.c("muted")
            ).pack(anchor="w", padx=16, pady=(0, 12))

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