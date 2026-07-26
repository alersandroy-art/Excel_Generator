"""
Генерация случайного отчёта и запись в Google Таблицу
с документным оформлением (цвета, шрифты, объединение ячеек).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from google_sheets import GoogleSheets

# Цветовая схема «документа» (спокойный корпоративный стиль).
COLOR_TITLE_BG = "#1B4F72"
COLOR_TITLE_FG = "#FFFFFF"
COLOR_SECTION_BG = "#2874A6"
COLOR_HEADER_BG = "#D4E6F1"
COLOR_ALT_ROW = "#F4F6F7"
COLOR_SUMMARY_BG = "#E8F5E9"
COLOR_BORDER = "#85929E"
COLOR_LABEL = "#1C2833"


@dataclass
class ReportParams:
    """Параметры, которые вводит пользователь в GUI."""

    date_from: date
    date_to: date
    employee: str
    department: str
    report_type: str = "Контрольные измерения"


@dataclass
class ReportData:
    """Сгенерированные данные отчёта."""

    params: ReportParams
    created_at: datetime
    summary: dict[str, float]
    rows: list[dict[str, Any]] = field(default_factory=list)
    comment: str = ""


def generate_random_report(params: ReportParams) -> ReportData:
    """
    Симулирует отчёт: по каждому дню периода — случайные показатели.
    """
    if params.date_to < params.date_from:
        raise ValueError("Дата «по» не может быть раньше даты «с».")

    metric_names = (
        "Вес (кг)",
        "ИМТ",
        "% жира",
        "Мышцы (кг)",
        "Вода (%)",
    )
    rows: list[dict[str, Any]] = []
    current = params.date_from

    # Базовые значения — от них «гуляют» дневные показатели.
    base = {
        "Вес (кг)": random.uniform(68.0, 92.0),
        "ИМТ": random.uniform(21.0, 28.0),
        "% жира": random.uniform(15.0, 28.0),
        "Мышцы (кг)": random.uniform(28.0, 42.0),
        "Вода (%)": random.uniform(50.0, 62.0),
    }

    while current <= params.date_to:
        day: dict[str, Any] = {
            "Дата": current.strftime("%d.%m.%Y"),
        }
        for name in metric_names:
            noise = random.uniform(-0.8, 0.8)
            value = round(base[name] + noise, 2)
            day[name] = value
            # Небольшой дрейф базы, чтобы ряд выглядел живым.
            base[name] = value
        rows.append(day)
        current += timedelta(days=1)

    # Сводка: среднее по каждой метрике.
    summary: dict[str, float] = {}
    for name in metric_names:
        values = [float(r[name]) for r in rows]
        summary[name] = round(sum(values) / len(values), 2)

    comments = [
        "Показатели в пределах нормы, динамика стабильная.",
        "Зафиксировано умеренное улучшение ключевых метрик.",
        "Рекомендуется повторить контроль через 2 недели.",
        "Отклонений критического уровня не обнаружено.",
    ]
    return ReportData(
        params=params,
        created_at=datetime.now(),
        summary=summary,
        rows=rows,
        comment=random.choice(comments),
    )


def _sheet_title(params: ReportParams) -> str:
    """Короткое уникальное имя листа под отчёт."""
    stamp = datetime.now().strftime("%d.%m %H:%M")
    safe_emp = params.employee[:18].strip() or "Отчёт"
    return f"Отчёт {safe_emp} {stamp}"


def write_formatted_report(
    sheets: GoogleSheets,
    data: ReportData,
) -> str:
    """
    Создаёт новый лист и записывает отчёт «как документ».

    Returns:
        Имя созданного листа.
    """
    title = _sheet_title(data.params)
    sheet_id = sheets.ensure_sheet(title)
    sheets.sheet_name = title

    metric_keys = list(data.summary.keys())
    # Колонки: Дата + метрики.
    col_count = 1 + len(metric_keys)

    # ---------- Содержимое (значения) ----------
    values: list[list[Any]] = []

    # Строка 1 — заголовок документа.
    values.append(
        [f"ОТЧЁТ: {data.params.report_type}".upper()]
        + [""] * (col_count - 1)
    )
    # Строка 2 — пустой разделитель.
    values.append([""] * col_count)

    # Блок реквизитов.
    p = data.params
    values.append(
        [
            "Период:",
            f"{p.date_from.strftime('%d.%m.%Y')} — "
            f"{p.date_to.strftime('%d.%m.%Y')}",
        ]
        + [""] * (col_count - 2)
    )
    values.append(
        ["Сотрудник:", p.employee]
        + [""] * (col_count - 2)
    )
    values.append(
        ["Отдел:", p.department]
        + [""] * (col_count - 2)
    )
    values.append(
        [
            "Сформирован:",
            data.created_at.strftime("%d.%m.%Y %H:%M"),
        ]
        + [""] * (col_count - 2)
    )
    values.append([""] * col_count)

    # Секция «Сводка».
    summary_title_row = len(values)
    values.append(
        ["СВОДКА ЗА ПЕРИОД"] + [""] * (col_count - 1)
    )
    summary_header_row = len(values)
    values.append(
        ["Показатель", "Среднее значение"]
        + [""] * (col_count - 2)
    )
    summary_start = len(values)
    for name, avg in data.summary.items():
        values.append([name, avg] + [""] * (col_count - 2))
    summary_end = len(values)
    values.append([""] * col_count)

    # Секция «Детализация».
    detail_title_row = len(values)
    values.append(
        ["ДЕТАЛИЗАЦИЯ ПО ДНЯМ"] + [""] * (col_count - 1)
    )
    detail_header_row = len(values)
    header = ["Дата"] + metric_keys
    values.append(header)
    detail_start = len(values)
    for row in data.rows:
        values.append(
            [row["Дата"]] + [row[k] for k in metric_keys]
        )
    detail_end = len(values)
    values.append([""] * col_count)

    # Секция «Заключение».
    concl_row = len(values)
    values.append(
        ["ЗАКЛЮЧЕНИЕ"] + [""] * (col_count - 1)
    )
    comment_row = len(values)
    values.append(
        [data.comment] + [""] * (col_count - 1)
    )

    # Запись значений на лист.
    sheets.write_range("A1", values)

    # ---------- Оформление (одним batch) ----------
    requests: list[dict[str, Any]] = []

    def merge(r0: int, r1: int, c0: int, c1: int) -> None:
        requests.append(
            {
                "mergeCells": {
                    "range": {
                        "sheetId": sheet_id,
                        "startRowIndex": r0,
                        "endRowIndex": r1,
                        "startColumnIndex": c0,
                        "endColumnIndex": c1,
                    },
                    "mergeType": "MERGE_ALL",
                }
            }
        )

    def fmt(
        r0: int,
        r1: int,
        c0: int,
        c1: int,
        *,
        bg: str | None = None,
        fg: str | None = None,
        size: int | None = None,
        bold: bool | None = None,
        italic: bool | None = None,
        h: str | None = None,
        v: str | None = None,
        wrap: bool | None = None,
    ) -> None:
        user_format: dict[str, Any] = {
            "textFormat": {"fontFamily": "Arial"},
        }
        fields = ["userEnteredFormat.textFormat.fontFamily"]
        tf = user_format["textFormat"]

        if bg is not None:
            user_format["backgroundColor"] = GoogleSheets._rgb(bg)
            fields.append("userEnteredFormat.backgroundColor")
        if size is not None:
            tf["fontSize"] = size
            fields.append("userEnteredFormat.textFormat.fontSize")
        if bold is not None:
            tf["bold"] = bold
            fields.append("userEnteredFormat.textFormat.bold")
        if italic is not None:
            tf["italic"] = italic
            fields.append("userEnteredFormat.textFormat.italic")
        if fg is not None:
            tf["foregroundColor"] = GoogleSheets._rgb(fg)
            fields.append(
                "userEnteredFormat.textFormat.foregroundColor"
            )
        if h is not None:
            user_format["horizontalAlignment"] = h
            fields.append("userEnteredFormat.horizontalAlignment")
        if v is not None:
            user_format["verticalAlignment"] = v
            fields.append("userEnteredFormat.verticalAlignment")
        if wrap is not None:
            user_format["wrapStrategy"] = (
                "WRAP" if wrap else "OVERFLOW_CELL"
            )
            fields.append("userEnteredFormat.wrapStrategy")

        requests.append(
            {
                "repeatCell": {
                    "range": {
                        "sheetId": sheet_id,
                        "startRowIndex": r0,
                        "endRowIndex": r1,
                        "startColumnIndex": c0,
                        "endColumnIndex": c1,
                    },
                    "cell": {"userEnteredFormat": user_format},
                    "fields": ",".join(fields),
                }
            }
        )

    def borders(r0: int, r1: int, c0: int, c1: int) -> None:
        border = {
            "style": "SOLID",
            "width": 1,
            "color": GoogleSheets._rgb(COLOR_BORDER),
        }
        requests.append(
            {
                "updateBorders": {
                    "range": {
                        "sheetId": sheet_id,
                        "startRowIndex": r0,
                        "endRowIndex": r1,
                        "startColumnIndex": c0,
                        "endColumnIndex": c1,
                    },
                    "top": border,
                    "bottom": border,
                    "left": border,
                    "right": border,
                    "innerHorizontal": border,
                    "innerVertical": border,
                }
            }
        )

    # Ширина колонок.
    widths = [120] + [110] * len(metric_keys)
    for i, width in enumerate(widths):
        requests.append(
            {
                "updateDimensionProperties": {
                    "range": {
                        "sheetId": sheet_id,
                        "dimension": "COLUMNS",
                        "startIndex": i,
                        "endIndex": i + 1,
                    },
                    "properties": {"pixelSize": width},
                    "fields": "pixelSize",
                }
            }
        )

    # Высота шапки.
    requests.append(
        {
            "updateDimensionProperties": {
                "range": {
                    "sheetId": sheet_id,
                    "dimension": "ROWS",
                    "startIndex": 0,
                    "endIndex": 1,
                },
                "properties": {"pixelSize": 42},
                "fields": "pixelSize",
            }
        }
    )

    # Заголовок документа.
    merge(0, 1, 0, col_count)
    fmt(
        0, 1, 0, col_count,
        bg=COLOR_TITLE_BG,
        fg=COLOR_TITLE_FG,
        size=16,
        bold=True,
        h="CENTER",
        v="MIDDLE",
    )

    # Подписи реквизитов (колонка A) — жирным.
    fmt(2, 6, 0, 1, bold=True, fg=COLOR_LABEL, size=10)
    fmt(2, 6, 1, 2, size=10)
    merge(2, 3, 1, col_count)
    merge(3, 4, 1, col_count)
    merge(4, 5, 1, col_count)
    merge(5, 6, 1, col_count)

    # Секция «Сводка».
    merge(summary_title_row, summary_title_row + 1, 0, col_count)
    fmt(
        summary_title_row,
        summary_title_row + 1,
        0,
        col_count,
        bg=COLOR_SECTION_BG,
        fg=COLOR_TITLE_FG,
        size=12,
        bold=True,
        h="CENTER",
        v="MIDDLE",
    )
    fmt(
        summary_header_row,
        summary_header_row + 1,
        0,
        2,
        bg=COLOR_HEADER_BG,
        bold=True,
        h="CENTER",
    )
    fmt(
        summary_start,
        summary_end,
        0,
        2,
        bg=COLOR_SUMMARY_BG,
        size=10,
    )
    borders(summary_header_row, summary_end, 0, 2)

    # Секция «Детализация».
    merge(detail_title_row, detail_title_row + 1, 0, col_count)
    fmt(
        detail_title_row,
        detail_title_row + 1,
        0,
        col_count,
        bg=COLOR_SECTION_BG,
        fg=COLOR_TITLE_FG,
        size=12,
        bold=True,
        h="CENTER",
        v="MIDDLE",
    )
    fmt(
        detail_header_row,
        detail_header_row + 1,
        0,
        col_count,
        bg=COLOR_HEADER_BG,
        bold=True,
        h="CENTER",
        size=10,
    )
    # Чередование строк детализации.
    for r in range(detail_start, detail_end):
        if (r - detail_start) % 2 == 1:
            fmt(
                r, r + 1, 0, col_count,
                bg=COLOR_ALT_ROW, size=10,
            )
        else:
            fmt(r, r + 1, 0, col_count, size=10)
    borders(detail_header_row, detail_end, 0, col_count)

    # Заключение.
    merge(concl_row, concl_row + 1, 0, col_count)
    fmt(
        concl_row,
        concl_row + 1,
        0,
        col_count,
        bg=COLOR_SECTION_BG,
        fg=COLOR_TITLE_FG,
        size=12,
        bold=True,
        h="CENTER",
        v="MIDDLE",
    )
    merge(comment_row, comment_row + 1, 0, col_count)
    fmt(
        comment_row,
        comment_row + 1,
        0,
        col_count,
        bg=COLOR_SUMMARY_BG,
        italic=True,
        size=11,
        h="LEFT",
        v="MIDDLE",
        wrap=True,
    )
    requests.append(
        {
            "updateDimensionProperties": {
                "range": {
                    "sheetId": sheet_id,
                    "dimension": "ROWS",
                    "startIndex": comment_row,
                    "endIndex": comment_row + 1,
                },
                "properties": {"pixelSize": 48},
                "fields": "pixelSize",
            }
        }
    )

    sheets.batch_update(requests)
    return title


if __name__ == "__main__":
    # Симулятор с окном находится в app.py —
    # при прямом запуске этого файла открываем GUI.
    from app import main

    main()
