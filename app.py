"""
Простое Tkinter-приложение для формирования отчёта
и записи его в Google Таблицу.
"""

from __future__ import annotations

import tkinter as tk
from datetime import date, timedelta
from tkinter import messagebox, ttk

from config import CREDENTIALS_FILE, SPREADSHEET_ID
from google_sheets import GoogleSheets
from report_builder import (
    ReportParams,
    generate_random_report,
    write_formatted_report,
)

# Типы отчётов для выпадающего списка.
REPORT_TYPES = (
    "Контрольные измерения",
    "Промежуточный контроль",
    "Итоговый отчёт периода",
)


class ReportApp(tk.Tk):
    """Главное окно генератора отчётов."""

    def __init__(self) -> None:
        super().__init__()
        self.title("Генератор отчётов → Google Sheets")
        self.resizable(False, False)
        self.configure(bg="#F5F7FA")

        # Стили ttk.
        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        style.configure("TFrame", background="#F5F7FA")
        style.configure(
            "TLabel",
            background="#F5F7FA",
            font=("Segoe UI", 10),
        )
        style.configure(
            "Header.TLabel",
            font=("Segoe UI", 14, "bold"),
        )
        style.configure("TButton", font=("Segoe UI", 10))
        style.configure("Status.TLabel", foreground="#1B4F72")

        self._build_ui()
        self._center_window()

    def _center_window(self) -> None:
        """Центрирует окно на экране."""
        self.update_idletasks()
        w = self.winfo_width()
        h = self.winfo_height()
        x = (self.winfo_screenwidth() // 2) - (w // 2)
        y = (self.winfo_screenheight() // 2) - (h // 2)
        self.geometry(f"+{x}+{y}")

    def _build_ui(self) -> None:
        """Собирает форму ввода параметров отчёта."""
        pad = {"padx": 16, "pady": 6}
        root = ttk.Frame(self, padding=20)
        root.grid(row=0, column=0, sticky="nsew")

        ttk.Label(
            root,
            text="Параметры отчёта",
            style="Header.TLabel",
        ).grid(row=0, column=0, columnspan=2, sticky="w", **pad)

        ttk.Label(root, text="Дата с:").grid(
            row=1, column=0, sticky="w", **pad
        )
        self.date_from = ttk.Entry(root, width=28)
        today = date.today()
        self.date_from.insert(
            0, (today - timedelta(days=6)).strftime("%d.%m.%Y")
        )
        self.date_from.grid(row=1, column=1, sticky="ew", **pad)

        ttk.Label(root, text="Дата по:").grid(
            row=2, column=0, sticky="w", **pad
        )
        self.date_to = ttk.Entry(root, width=28)
        self.date_to.insert(0, today.strftime("%d.%m.%Y"))
        self.date_to.grid(row=2, column=1, sticky="ew", **pad)

        ttk.Label(root, text="Сотрудник:").grid(
            row=3, column=0, sticky="w", **pad
        )
        self.employee = ttk.Entry(root, width=28)
        self.employee.insert(0, "Иванов И.И.")
        self.employee.grid(row=3, column=1, sticky="ew", **pad)

        ttk.Label(root, text="Отдел:").grid(
            row=4, column=0, sticky="w", **pad
        )
        self.department = ttk.Entry(root, width=28)
        self.department.insert(0, "Контроль качества")
        self.department.grid(row=4, column=1, sticky="ew", **pad)

        ttk.Label(root, text="Тип отчёта:").grid(
            row=5, column=0, sticky="w", **pad
        )
        self.report_type = ttk.Combobox(
            root,
            values=REPORT_TYPES,
            state="readonly",
            width=26,
        )
        self.report_type.set(REPORT_TYPES[0])
        self.report_type.grid(row=5, column=1, sticky="ew", **pad)

        hint = ttk.Label(
            root,
            text="Формат дат: ДД.ММ.ГГГГ  ·  данные симулируются",
            foreground="#7F8C8D",
        )
        hint.grid(row=6, column=0, columnspan=2, sticky="w", **pad)

        self.btn = ttk.Button(
            root,
            text="Сформировать отчёт",
            command=self._on_generate,
        )
        self.btn.grid(row=7, column=0, columnspan=2, pady=14)

        self.status = ttk.Label(
            root,
            text="Готово к работе",
            style="Status.TLabel",
            wraplength=360,
        )
        self.status.grid(
            row=8, column=0, columnspan=2, sticky="w", **pad
        )

    @staticmethod
    def _parse_date(text: str) -> date:
        """Парсит дату из строки ДД.ММ.ГГГГ."""
        day, month, year = text.strip().split(".")
        return date(int(year), int(month), int(day))

    def _on_generate(self) -> None:
        """Обработчик кнопки: генерация + запись в таблицу."""
        try:
            date_from = self._parse_date(self.date_from.get())
            date_to = self._parse_date(self.date_to.get())
        except (ValueError, TypeError):
            messagebox.showerror(
                "Ошибка",
                "Проверьте даты. Нужен формат ДД.ММ.ГГГГ.",
            )
            return

        employee = self.employee.get().strip()
        department = self.department.get().strip()
        if not employee or not department:
            messagebox.showerror(
                "Ошибка",
                "Заполните поля «Сотрудник» и «Отдел».",
            )
            return

        if date_to < date_from:
            messagebox.showerror(
                "Ошибка",
                "Дата «по» не может быть раньше даты «с».",
            )
            return

        # Ограничение, чтобы не раздувать таблицу случайно.
        if (date_to - date_from).days > 60:
            messagebox.showerror(
                "Ошибка",
                "Период не должен превышать 60 дней.",
            )
            return

        params = ReportParams(
            date_from=date_from,
            date_to=date_to,
            employee=employee,
            department=department,
            report_type=self.report_type.get(),
        )

        self.btn.configure(state="disabled")
        self.status.configure(text="Формирование отчёта…")
        self.update_idletasks()

        try:
            report = generate_random_report(params)
            sheets = GoogleSheets(
                credentials_path=CREDENTIALS_FILE,
                spreadsheet_id=SPREADSHEET_ID,
            )
            sheet_name = write_formatted_report(sheets, report)
        except Exception as exc:
            self.status.configure(text="Ошибка при записи")
            messagebox.showerror("Ошибка Google API", str(exc))
        else:
            msg = (
                f"Отчёт записан на лист «{sheet_name}».\n"
                f"Строк детализации: {len(report.rows)}."
            )
            self.status.configure(text=msg)
            messagebox.showinfo("Готово", msg)
        finally:
            self.btn.configure(state="normal")


def main() -> None:
    """Точка входа GUI."""
    app = ReportApp()
    app.mainloop()


if __name__ == "__main__":
    main()
