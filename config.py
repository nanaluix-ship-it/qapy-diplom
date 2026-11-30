# config.py

"""Конфигурация тестового фреймворка: окружение, СУБД, таймауты."""

import os

# --- Бизнес-данные ---

TOUR_PRICE_KOP = 4500000  # стоимость тура в копейках (45 000 руб.)

# --- СУБД ---

DB_ENGINE = os.getenv("DB_ENGINE", "postgres")  # "mysql" | "postgres"

MYSQL = {
    "container": os.getenv("MYSQL_CONTAINER", "qapy-diplom-mysql-1"),
    "app_url": os.getenv("MYSQL_APP_URL", "http://localhost:8082"),
    "user": os.getenv("MYSQL_USER", "app"),
    "password": os.getenv("MYSQL_PASSWORD", "pass"),
    "db": os.getenv("MYSQL_DB", "app"),
}

POSTGRES = {
    "container": os.getenv("POSTGRES_CONTAINER", "qapy-diplom-postgres-1"),
    "app_url": os.getenv("POSTGRES_APP_URL", "http://localhost:8081"),
    "user": os.getenv("POSTGRES_USER", "app"),
    "password": os.getenv("POSTGRES_PASSWORD", "pass"),
    "db": os.getenv("POSTGRES_DB", "app"),
}

ENGINES = {"mysql": MYSQL, "postgres": POSTGRES}

if DB_ENGINE not in ENGINES:
    raise ValueError(
        f"Неизвестный DB_ENGINE: {DB_ENGINE!r}. Допустимо: mysql, postgres"
    )

DB = ENGINES[DB_ENGINE]

# --- Приложение ---

# URL приложения строго из активного движка: UI и API всегда
# смотрят на один и тот же экземпляр (8081 = postgres, 8082 = mysql).
APP_URL = os.getenv("APP_URL", DB["app_url"])
GATE_URL = os.getenv("GATE_URL", "http://localhost:9999")

# --- Таймауты ---

BANK_TIMEOUT = 15000        # ожидание ответа банка-эмулятора (мс)
DB_TIMEOUT = 10             # ожидание записи в БД (с)
DB_SETTLE_TIMEOUT = 5       # время на фиксацию записи после ответа банка (с)
ELEMENT_TIMEOUT = 10        # ожидание элементов интерфейса (мс)
