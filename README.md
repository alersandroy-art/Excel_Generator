# Excel Generator — Google Sheets CRUD + отчёты

Модуль для работы с Google Таблицами через **Google Sheets API**
и сервисный аккаунт, плюс простое Tkinter-приложение, которое
формирует оформленный отчёт и записывает его на новый лист таблицы.

## Возможности

### CRUD (`google_sheets.py`)

| Операция | Методы |
|---|---|
| **Read** | `read_all()`, `read_range()`, `read_cell()`, `read_records()` |
| **Create** | `create_row()`, `create_rows()`, `write_range()` |
| **Update** | `update_cell()`, `update_range()`, `update_row()` |
| **Delete** | `clear_range()`, `clear_all()`, `delete_row()`, `delete_rows()` |
| **Format** | `merge_cells()`, `format_cells()`, `set_borders()`, |
| | `set_column_widths()`, `set_row_heights()`, `ensure_sheet()` |

### GUI-отчёты

- поля: дата с / по, сотрудник, отдел, тип отчёта;
- симуляция дневных показателей за период;
- запись на **новый лист** с оформлением «как документ»
  (заголовок, секции, цвета, шрифты, объединение ячеек, рамки).

## Структура проекта

```
Excel_Generator/
├── app.py                 # Tkinter-приложение
├── report_builder.py      # генерация и оформление отчёта
├── google_sheets.py       # CRUD + форматирование Sheets API
├── config.py              # чтение настроек из .env
├── .env.example           # пример настроек
├── requirements.txt
└── README.md
```

## Подготовка

### 1. Клонирование и окружение

```powershell
git clone <URL_РЕПОЗИТОРИЯ>
cd Excel_Generator
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Google Cloud и доступ к таблице

1. Включите **Google Sheets API** в Google Cloud Console.
2. Создайте сервисный аккаунт и скачайте JSON-ключ в корень проекта.
3. Расшарьте таблицу на email из поля `client_email` (роль **Редактор**).
4. Скопируйте пример настроек и заполните:

```powershell
copy .env.example .env
```

Пример `.env`:

```env
GOOGLE_CREDENTIALS_PATH=your-service-account.json
GOOGLE_SPREADSHEET_ID=your_spreadsheet_id_here
```

ID таблицы берётся из URL:  
`https://docs.google.com/spreadsheets/d/<ID>/edit`

> Файлы `.env` и JSON-ключ **не коммитятся** в git.

## Запуск

### GUI — сформировать отчёт

```powershell
python app.py
```

или

```powershell
python report_builder.py
```

### Проверка CRUD

```powershell
python google_sheets.py
```

## Использование модуля в другом приложении

```python
from google_sheets import GoogleSheets

sheets = GoogleSheets(
    credentials_path="path/to/service_account.json",
    spreadsheet_id="YOUR_SPREADSHEET_ID",
)

rows = sheets.read_all()
sheets.create_row(["A", "B", "C"])
sheets.format_cells(
    0, 1, 0, 3,
    bg_color="#1B4F72",
    font_color="#FFFFFF",
    bold=True,
    h_align="CENTER",
)
```

## Возможные ошибки

| Ошибка | Что проверить |
|---|---|
| `FileNotFoundError` | Путь к JSON в `.env` |
| `HttpError 403 / 404` | Таблица расшарена, Sheets API включён |
| `ModuleNotFoundError: google` | Запуск не из `.venv` |
| Пустой `GOOGLE_SPREADSHEET_ID` | Заполнен ли файл `.env` |
