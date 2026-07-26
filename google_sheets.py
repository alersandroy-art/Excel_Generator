"""
CRUD-обёртка над Google Sheets API (сервисный аккаунт).

Модуль можно импортировать в любое приложение и вызывать
методы класса GoogleSheets для работы с таблицей.

Пример подключения:

    from google_sheets import GoogleSheets

    sheets = GoogleSheets(
        credentials_path="path/to/service_account.json",
        spreadsheet_id="YOUR_SPREADSHEET_ID",
        sheet_name="Лист1",  # опционально
    )
    rows = sheets.read_all()
    sheets.create_row(["A", "B", "C"])
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# Область доступа: только Google Таблицы (чтение и запись).
DEFAULT_SCOPES = ("https://www.googleapis.com/auth/spreadsheets",)


class GoogleSheets:
    """CRUD-операции с Google Таблицей через сервисный аккаунт."""

    def __init__(
        self,
        credentials_path: str | Path,
        spreadsheet_id: str,
        sheet_name: str | None = None,
        scopes: Sequence[str] = DEFAULT_SCOPES,
    ) -> None:
        """
        Инициализирует клиент Sheets API.

        Args:
            credentials_path: путь к JSON-ключу сервисного аккаунта.
            spreadsheet_id: ID таблицы из URL Google Sheets.
            sheet_name: имя листа; если None — берётся первый лист.
            scopes: список OAuth-областей доступа.
        """
        self.credentials_path = Path(credentials_path)
        self.spreadsheet_id = spreadsheet_id
        self._sheet_name = sheet_name
        self._scopes = tuple(scopes)

        # Проверяем, что файл ключа существует на диске.
        if not self.credentials_path.is_file():
            raise FileNotFoundError(
                f"JSON-ключ не найден: {self.credentials_path}"
            )

        # Авторизация по сервисному аккаунту.
        credentials = Credentials.from_service_account_file(
            str(self.credentials_path),
            scopes=self._scopes,
        )
        # cache_discovery=False — без кэша discovery-документа на диске.
        self._service = build(
            "sheets",
            "v4",
            credentials=credentials,
            cache_discovery=False,
        )
        self._sheet = self._service.spreadsheets()

        # Если лист не указан — работаем с первым в книге.
        if self._sheet_name is None:
            self._sheet_name = self._get_first_sheet_title()

    @property
    def sheet_name(self) -> str:
        """Имя активного листа."""
        return self._sheet_name

    @sheet_name.setter
    def sheet_name(self, value: str) -> None:
        """Переключает активный лист по имени."""
        self._sheet_name = value

    # ------------------------------------------------------------------
    # Вспомогательные методы
    # ------------------------------------------------------------------

    def _a1(self, range_name: str | None = None) -> str:
        """
        Собирает A1-адрес с именем листа.

        Примеры: 'Лист1', 'Лист1!A1:C10'.
        Если в range_name уже есть '!', имя листа не добавляется.
        """
        if range_name is None:
            return self._sheet_name
        if "!" in range_name:
            return range_name
        return f"{self._sheet_name}!{range_name}"

    def _get_first_sheet_title(self) -> str:
        """Возвращает название первого листа в таблице."""
        meta = self._sheet.get(
            spreadsheetId=self.spreadsheet_id,
        ).execute()
        sheets = meta.get("sheets", [])
        if not sheets:
            raise RuntimeError("В таблице нет ни одного листа.")
        return sheets[0]["properties"]["title"]

    def _get_sheet_id(self, title: str | None = None) -> int:
        """
        Возвращает числовой sheetId листа (нужен для batchUpdate).

        Args:
            title: имя листа; по умолчанию — активный.
        """
        title = title or self._sheet_name
        meta = self._sheet.get(
            spreadsheetId=self.spreadsheet_id,
        ).execute()
        for sheet in meta.get("sheets", []):
            props = sheet["properties"]
            if props["title"] == title:
                return int(props["sheetId"])
        raise ValueError(f"Лист не найден: {title!r}")

    # ------------------------------------------------------------------
    # Чтение (READ)
    # ------------------------------------------------------------------

    def read_all(self) -> list[list[Any]]:
        """Читает все заполненные ячейки активного листа."""
        result = (
            self._sheet.values()
            .get(
                spreadsheetId=self.spreadsheet_id,
                range=self._a1(),
            )
            .execute()
        )
        return result.get("values", [])

    def read_range(self, range_name: str) -> list[list[Any]]:
        """
        Читает указанный диапазон.

        Args:
            range_name: например 'A1:C10' или 'Лист2!A1:B2'.
        """
        result = (
            self._sheet.values()
            .get(
                spreadsheetId=self.spreadsheet_id,
                range=self._a1(range_name),
            )
            .execute()
        )
        return result.get("values", [])

    def read_cell(self, cell: str) -> Any | None:
        """
        Читает одну ячейку.

        Args:
            cell: адрес ячейки, например 'B3'.
        """
        values = self.read_range(cell)
        if not values or not values[0]:
            return None
        return values[0][0]

    def read_records(
        self,
        range_name: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Читает данные как список словарей.

        Первая строка считается заголовками колонок.
        Короткие строки дополняются пустыми строками.
        """
        if range_name is None:
            rows = self.read_all()
        else:
            rows = self.read_range(range_name)

        if not rows:
            return []

        headers = [str(h) for h in rows[0]]
        records: list[dict[str, Any]] = []

        for row in rows[1:]:
            # Выравниваем длину строки под число заголовков.
            padded = list(row) + [""] * (len(headers) - len(row))
            records.append(
                dict(zip(headers, padded[: len(headers)]))
            )
        return records

    # ------------------------------------------------------------------
    # Создание (CREATE)
    # ------------------------------------------------------------------

    def create_row(
        self,
        values: Sequence[Any],
        range_name: str = "A1",
    ) -> dict[str, Any]:
        """
        Добавляет одну строку в конец таблицы (append).

        Args:
            values: значения ячеек строки.
            range_name: якорь диапазона для поиска конца данных.
        """
        body = {"values": [list(values)]}
        return (
            self._sheet.values()
            .append(
                spreadsheetId=self.spreadsheet_id,
                range=self._a1(range_name),
                valueInputOption="USER_ENTERED",
                insertDataOption="INSERT_ROWS",
                body=body,
            )
            .execute()
        )

    def create_rows(
        self,
        rows: Sequence[Sequence[Any]],
        range_name: str = "A1",
    ) -> dict[str, Any]:
        """
        Добавляет несколько строк в конец таблицы.

        Args:
            rows: список строк (каждая строка — последовательность значений).
            range_name: якорь диапазона для поиска конца данных.
        """
        body = {"values": [list(row) for row in rows]}
        return (
            self._sheet.values()
            .append(
                spreadsheetId=self.spreadsheet_id,
                range=self._a1(range_name),
                valueInputOption="USER_ENTERED",
                insertDataOption="INSERT_ROWS",
                body=body,
            )
            .execute()
        )

    def write_range(
        self,
        range_name: str,
        values: Sequence[Sequence[Any]],
    ) -> dict[str, Any]:
        """
        Записывает значения в диапазон (перезаписывает).

        Args:
            range_name: начальная ячейка или диапазон, например 'A1'.
            values: двумерный список значений.
        """
        body = {"values": [list(row) for row in values]}
        return (
            self._sheet.values()
            .update(
                spreadsheetId=self.spreadsheet_id,
                range=self._a1(range_name),
                valueInputOption="USER_ENTERED",
                body=body,
            )
            .execute()
        )

    # ------------------------------------------------------------------
    # Обновление (UPDATE)
    # ------------------------------------------------------------------

    def update_cell(self, cell: str, value: Any) -> dict[str, Any]:
        """Обновляет одну ячейку."""
        return self.write_range(cell, [[value]])

    def update_range(
        self,
        range_name: str,
        values: Sequence[Sequence[Any]],
    ) -> dict[str, Any]:
        """Обновляет диапазон ячеек (алиас write_range)."""
        return self.write_range(range_name, values)

    def update_row(
        self,
        row_number: int,
        values: Sequence[Any],
        start_col: str = "A",
    ) -> dict[str, Any]:
        """
        Обновляет строку по номеру (нумерация с 1).

        Args:
            row_number: номер строки (1-based).
            values: новые значения ячеек.
            start_col: буква начальной колонки, по умолчанию 'A'.
        """
        range_name = f"{start_col.upper()}{row_number}"
        return self.write_range(range_name, [list(values)])

    # ------------------------------------------------------------------
    # Удаление / очистка (DELETE)
    # ------------------------------------------------------------------

    def clear_range(self, range_name: str) -> dict[str, Any]:
        """
        Очищает значения в диапазоне.

        Сами ячейки и форматирование остаются на месте.
        """
        return (
            self._sheet.values()
            .clear(
                spreadsheetId=self.spreadsheet_id,
                range=self._a1(range_name),
            )
            .execute()
        )

    def clear_all(self) -> dict[str, Any]:
        """Очищает все значения на активном листе."""
        return self.clear_range(self._sheet_name)

    def delete_row(self, row_number: int) -> dict[str, Any]:
        """
        Удаляет строку целиком по номеру (нумерация с 1).

        В отличие от clear_*, строка физически удаляется,
        а нижние строки сдвигаются вверх.
        """
        sheet_id = self._get_sheet_id()
        # Индексы в API — с нуля; endIndex не включается.
        body = {
            "requests": [
                {
                    "deleteDimension": {
                        "range": {
                            "sheetId": sheet_id,
                            "dimension": "ROWS",
                            "startIndex": row_number - 1,
                            "endIndex": row_number,
                        }
                    }
                }
            ]
        }
        return (
            self._sheet.batchUpdate(
                spreadsheetId=self.spreadsheet_id,
                body=body,
            ).execute()
        )

    def delete_rows(
        self,
        start_row: int,
        end_row: int,
    ) -> dict[str, Any]:
        """
        Удаляет строки с start_row по end_row включительно (1-based).

        Пример: delete_rows(2, 4) удалит строки 2, 3 и 4.
        """
        if end_row < start_row:
            raise ValueError("end_row должен быть >= start_row")

        sheet_id = self._get_sheet_id()
        body = {
            "requests": [
                {
                    "deleteDimension": {
                        "range": {
                            "sheetId": sheet_id,
                            "dimension": "ROWS",
                            "startIndex": start_row - 1,
                            "endIndex": end_row,
                        }
                    }
                }
            ]
        }
        return (
            self._sheet.batchUpdate(
                spreadsheetId=self.spreadsheet_id,
                body=body,
            ).execute()
        )

    # ------------------------------------------------------------------
    # Метаданные
    # ------------------------------------------------------------------

    def list_sheets(self) -> list[str]:
        """Возвращает названия всех листов в таблице."""
        meta = self._sheet.get(
            spreadsheetId=self.spreadsheet_id,
        ).execute()
        return [
            s["properties"]["title"]
            for s in meta.get("sheets", [])
        ]

    def batch_update(self, requests: list[dict[str, Any]]) -> dict[str, Any]:
        """Выполняет пакет запросов batchUpdate к Sheets API."""
        return (
            self._sheet.batchUpdate(
                spreadsheetId=self.spreadsheet_id,
                body={"requests": requests},
            ).execute()
        )

    def ensure_sheet(self, title: str) -> int:
        """
        Создаёт лист с именем title, если его ещё нет.

        Returns:
            Числовой sheetId листа.
        """
        try:
            return self._get_sheet_id(title)
        except ValueError:
            body = {
                "requests": [
                    {
                        "addSheet": {
                            "properties": {"title": title},
                        }
                    }
                ]
            }
            result = self._sheet.batchUpdate(
                spreadsheetId=self.spreadsheet_id,
                body=body,
            ).execute()
            props = result["replies"][0]["addSheet"]["properties"]
            return int(props["sheetId"])

    # ------------------------------------------------------------------
    # Форматирование (цвета, шрифты, объединение)
    # ------------------------------------------------------------------

    @staticmethod
    def _rgb(hex_color: str) -> dict[str, float]:
        """Переводит HEX-цвет (#RRGGBB) в словарь RGB 0..1 для API."""
        hex_color = hex_color.lstrip("#")
        r = int(hex_color[0:2], 16) / 255.0
        g = int(hex_color[2:4], 16) / 255.0
        b = int(hex_color[4:6], 16) / 255.0
        return {"red": r, "green": g, "blue": b}

    def merge_cells(
        self,
        start_row: int,
        end_row: int,
        start_col: int,
        end_col: int,
        sheet_id: int | None = None,
    ) -> dict[str, Any]:
        """
        Объединяет ячейки (индексы с 0, end не включается).

        Пример: merge_cells(0, 1, 0, 6) → A1:F1.
        """
        sid = sheet_id if sheet_id is not None else self._get_sheet_id()
        return self.batch_update(
            [
                {
                    "mergeCells": {
                        "range": {
                            "sheetId": sid,
                            "startRowIndex": start_row,
                            "endRowIndex": end_row,
                            "startColumnIndex": start_col,
                            "endColumnIndex": end_col,
                        },
                        "mergeType": "MERGE_ALL",
                    }
                }
            ]
        )

    def format_cells(
        self,
        start_row: int,
        end_row: int,
        start_col: int,
        end_col: int,
        *,
        bg_color: str | None = None,
        font_family: str = "Arial",
        font_size: int | None = None,
        bold: bool | None = None,
        italic: bool | None = None,
        font_color: str | None = None,
        h_align: str | None = None,
        v_align: str | None = None,
        wrap: bool | None = None,
        sheet_id: int | None = None,
    ) -> dict[str, Any]:
        """
        Применяет оформление к диапазону ячеек (индексы с 0).

        Args:
            bg_color: фон в HEX, например '#1F4E79'.
            h_align: LEFT / CENTER / RIGHT.
            v_align: TOP / MIDDLE / BOTTOM.
        """
        sid = sheet_id if sheet_id is not None else self._get_sheet_id()
        user_format: dict[str, Any] = {
            "textFormat": {"fontFamily": font_family},
        }
        fields = ["userEnteredFormat.textFormat.fontFamily"]

        if bg_color is not None:
            user_format["backgroundColor"] = self._rgb(bg_color)
            fields.append("userEnteredFormat.backgroundColor")

        text_fmt = user_format["textFormat"]
        if font_size is not None:
            text_fmt["fontSize"] = font_size
            fields.append("userEnteredFormat.textFormat.fontSize")
        if bold is not None:
            text_fmt["bold"] = bold
            fields.append("userEnteredFormat.textFormat.bold")
        if italic is not None:
            text_fmt["italic"] = italic
            fields.append("userEnteredFormat.textFormat.italic")
        if font_color is not None:
            text_fmt["foregroundColor"] = self._rgb(font_color)
            fields.append(
                "userEnteredFormat.textFormat.foregroundColor"
            )

        if h_align is not None:
            user_format["horizontalAlignment"] = h_align
            fields.append("userEnteredFormat.horizontalAlignment")
        if v_align is not None:
            user_format["verticalAlignment"] = v_align
            fields.append("userEnteredFormat.verticalAlignment")
        if wrap is not None:
            user_format["wrapStrategy"] = (
                "WRAP" if wrap else "OVERFLOW_CELL"
            )
            fields.append("userEnteredFormat.wrapStrategy")

        return self.batch_update(
            [
                {
                    "repeatCell": {
                        "range": {
                            "sheetId": sid,
                            "startRowIndex": start_row,
                            "endRowIndex": end_row,
                            "startColumnIndex": start_col,
                            "endColumnIndex": end_col,
                        },
                        "cell": {"userEnteredFormat": user_format},
                        "fields": ",".join(fields),
                    }
                }
            ]
        )

    def set_borders(
        self,
        start_row: int,
        end_row: int,
        start_col: int,
        end_col: int,
        *,
        style: str = "SOLID",
        color: str = "#B0B0B0",
        sheet_id: int | None = None,
    ) -> dict[str, Any]:
        """Рисует рамки вокруг и внутри диапазона."""
        sid = sheet_id if sheet_id is not None else self._get_sheet_id()
        border = {
            "style": style,
            "width": 1,
            "color": self._rgb(color),
        }
        return self.batch_update(
            [
                {
                    "updateBorders": {
                        "range": {
                            "sheetId": sid,
                            "startRowIndex": start_row,
                            "endRowIndex": end_row,
                            "startColumnIndex": start_col,
                            "endColumnIndex": end_col,
                        },
                        "top": border,
                        "bottom": border,
                        "left": border,
                        "right": border,
                        "innerHorizontal": border,
                        "innerVertical": border,
                    }
                }
            ]
        )

    def set_column_widths(
        self,
        widths: Sequence[int],
        start_col: int = 0,
        sheet_id: int | None = None,
    ) -> dict[str, Any]:
        """
        Задаёт ширину колонок в пикселях.

        Args:
            widths: список ширин начиная с start_col.
        """
        sid = sheet_id if sheet_id is not None else self._get_sheet_id()
        requests = []
        for offset, width in enumerate(widths):
            col = start_col + offset
            requests.append(
                {
                    "updateDimensionProperties": {
                        "range": {
                            "sheetId": sid,
                            "dimension": "COLUMNS",
                            "startIndex": col,
                            "endIndex": col + 1,
                        },
                        "properties": {"pixelSize": width},
                        "fields": "pixelSize",
                    }
                }
            )
        return self.batch_update(requests)

    def set_row_heights(
        self,
        start_row: int,
        end_row: int,
        height: int,
        sheet_id: int | None = None,
    ) -> dict[str, Any]:
        """Задаёт высоту строк (пиксели; end_row не включается)."""
        sid = sheet_id if sheet_id is not None else self._get_sheet_id()
        return self.batch_update(
            [
                {
                    "updateDimensionProperties": {
                        "range": {
                            "sheetId": sid,
                            "dimension": "ROWS",
                            "startIndex": start_row,
                            "endIndex": end_row,
                        },
                        "properties": {"pixelSize": height},
                        "fields": "pixelSize",
                    }
                }
            ]
        )


def main() -> None:
    """Точка входа: читает все ячейки и печатает их в консоль."""
    from config import CREDENTIALS_FILE, SPREADSHEET_ID

    if not SPREADSHEET_ID:
        raise SystemExit(
            "Укажите GOOGLE_SPREADSHEET_ID в файле .env "
            "(см. .env.example)."
        )

    credentials_file = CREDENTIALS_FILE
    spreadsheet_id = SPREADSHEET_ID

    try:
        sheets = GoogleSheets(
            credentials_path=credentials_file,
            spreadsheet_id=spreadsheet_id,
        )
        print(f"Лист: {sheets.sheet_name}")
        print(f"Доступные листы: {sheets.list_sheets()}")
        print("-" * 40)

        all_values = sheets.read_all()
        if not all_values:
            print("Таблица пуста.")
            return

        # Печатаем каждую строку с её номером.
        for i, row in enumerate(all_values, start=1):
            print(f"{i:3} | {row}")

        print("-" * 40)
        print(f"Всего строк: {len(all_values)}")
    except HttpError as exc:
        raise SystemExit(f"Ошибка Google API: {exc}") from exc


if __name__ == "__main__":
    main()
