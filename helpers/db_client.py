# helpers/db_client.py

"""Универсальный раннер SQL-запросов с поддержкой mysql и postgres.

Возвращает stdout в табличном формате «заголовок + строки»,
совместимом с parse_rows из db_helper. Выбор СУБД — через config.DB_ENGINE
(переменная окружения DB_ENGINE, "mysql" | "postgres").
"""

import subprocess

from config import DB_ENGINE, MYSQL, POSTGRES


class MySQLRunner:
    """Запросы через docker exec mysql внутри контейнера."""

    def __init__(self, settings=MYSQL):
        self.settings = settings

    def run(self, sql: str) -> str:
        s = self.settings
        result = subprocess.run(
            ["docker", "exec", s["container"], "mysql",
             "-u" + s["user"], "-p" + s["password"],
             "-e", sql, s["db"]],
            capture_output=True, text=True, check=True)
        return result.stdout


class PostgresRunner:
    """Запросы через docker exec psql внутри контейнера."""

    def __init__(self, settings=POSTGRES):
        self.settings = settings

    def run(self, sql: str) -> str:
        s = self.settings
        result = subprocess.run(
            ["docker", "exec", s["container"], "psql",
             "-U", s["user"], "-d", s["db"],
             "-A", "-F", "\t", "-c", sql],
            capture_output=True, text=True, check=True)
        # psql добавляет футер "(N rows)" — чистим его,
        # чтобы вывод совпадал по формату с mysql
        lines = [l for l in result.stdout.splitlines()
                 if l.strip() and not l.startswith("(")]
        return "\n".join(lines)


def make_runner():
    """Возвращает раннер активного движка (config.DB_ENGINE)."""
    if DB_ENGINE == "postgres":
        return PostgresRunner(POSTGRES)
    return MySQLRunner(MYSQL)
