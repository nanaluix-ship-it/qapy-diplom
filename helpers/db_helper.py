# helpers/db_helper.py

"""Утилиты работы с БД: разбор вывода mysql, подсчёты и ожидания."""

import time

import allure

from config import DB_TIMEOUT


def parse_rows(raw_output: str) -> list[dict]:
    """Разбирает табличный вывод SQL-запроса в список словарей.

    Поддерживает таб-формат (mysql -e) и ASCII-таблицу с рамками + - |.
    """
    lines = raw_output.splitlines()
    rows_text = [
        line for line in lines
        if line.strip() and not line.startswith("mysql:")
    ]
    if len(rows_text) < 2:
        return []

    def split_columns(line: str) -> list:
        if "|" in line:
            return [c.strip() for c in line.strip("|").split("|")]
        return line.split("\t")

    # Убираем разделители ASCII-таблицы ДО разбора заголовка,
    # иначе заголовком ошибочно станет строка вида +----+----+
    rows_text = [
        line for line in rows_text
        if not set(line.strip()) <= {"+", "-", "|", " "}
    ]
    if len(rows_text) < 2:
        return []

    header = [h.strip() for h in split_columns(rows_text[0])]
    rows = []
    for line in rows_text[1:]:
        values = split_columns(line)
        if len(values) != len(header):
            continue
        rows.append(dict(zip(header, values)))
    return rows


@allure.step("Подсчитать записи в payment_entity")
def count_payment_rows(run_sql) -> int:
    """Возвращает текущее число записей в payment_entity."""
    return len(parse_rows(run_sql("SELECT * FROM payment_entity;")))


@allure.step("Подсчитать DECLINED-записи в payment_entity")
def count_declined_payments(run_sql) -> int:
    """Возвращает текущее число DECLINED-записей в payment_entity."""
    return len(parse_rows(run_sql(
        "SELECT * FROM payment_entity WHERE status = 'DECLINED';")))


@allure.step("Подсчитать записи в order_entity")
def count_orders(run_sql) -> int:
    """Возвращает текущее число записей в order_entity."""
    return len(parse_rows(run_sql("SELECT * FROM order_entity;")))


@allure.step("Проверить существование платежа: id={payment_id}")
def payment_id_exists(run_sql, payment_id: str) -> bool:
    """Проверяет существование платежа по идентификатору."""
    rows = parse_rows(run_sql(
        f"SELECT id FROM payment_entity WHERE id = '{payment_id}';"))
    return bool(rows)


def _poll(run_sql, sql: str, before_count: int, timeout: int) -> list:
    """Опрашивает запрос, пока записей не станет больше before_count.

    SQL обязан содержать детерминированный ORDER BY: срез
    rows[before_count:] корректен только при стабильном порядке строк
    (в MySQL порядок без ORDER BY зависит от индекса PK-UUID).
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        rows = parse_rows(run_sql(sql))
        if len(rows) > before_count:
            return rows[before_count:]
        time.sleep(0.5)
    return []


@allure.step("Дождаться новой записи в payment_entity")
def wait_for_new_payment(run_sql, before_count: int,
                         timeout: int = DB_TIMEOUT) -> list[dict]:
    """Ждёт появления новых записей в payment_entity."""
    return _poll(run_sql,
                 "SELECT * FROM payment_entity ORDER BY created;",
                 before_count, timeout)


@allure.step("Убедиться, что новых записей в payment_entity нет")
def wait_for_no_new_payment(run_sql, before_count: int,
                            timeout: int = DB_TIMEOUT) -> list[dict]:
    """Следит заданное время: не должна появиться ни одна новая запись.
    Возвращает найденные новые записи (пустой список = проверка пройдена)."""
    return _poll(run_sql,
                 "SELECT * FROM payment_entity ORDER BY created;",
                 before_count, timeout)


@allure.step("Дождаться новой DECLINED-записи в payment_entity")
def wait_for_declined_payment(run_sql, before_count: int,
                              timeout: int = DB_TIMEOUT) -> list[dict]:
    """Ждёт появления новых DECLINED-записей в payment_entity.

    ORDER BY created обязателен: без него срез [before_count:]
    в MySQL может вернуть старые строки (недетерминированный порядок
    выдачи при PK-UUID).
    """
    return _poll(
        run_sql,
        "SELECT id, status, created FROM payment_entity "
        "WHERE status = 'DECLINED' ORDER BY created;",
        before_count, timeout)


@allure.step("Дождаться новых записей в order_entity")
def wait_for_new_orders(run_sql, before_count: int,
                        timeout: int = DB_TIMEOUT) -> list[dict]:
    """Ждёт появления новых записей в order_entity."""
    return _poll(
        run_sql,
        "SELECT id, created, payment_id, credit_id FROM order_entity "
        "ORDER BY created;",
        before_count, timeout)


@allure.step("Дождаться стабилизации записей payment_entity")
def wait_for_payment_settled(run_sql, before_count: int, settle: int = 3,
                             timeout: int = DB_TIMEOUT) -> list[dict]:
    """Ждёт появления новых записей и их стабилизации (settle секунд
    без прироста счётчика). Порядок строк фиксируем ORDER BY created:
    срез [before_count:] корректен только при детерминированной
    сортировке (в MySQL порядок без ORDER BY зависит от PK-UUID)."""
    deadline = time.monotonic() + timeout
    rows = []
    prev = before_count
    last_change = time.monotonic()
    while time.monotonic() < deadline:
        rows = parse_rows(run_sql(
            "SELECT * FROM payment_entity ORDER BY created;"))
        current = len(rows)
        if current != prev:
            prev = current
            last_change = time.monotonic()
        elif current > before_count and time.monotonic() - last_change >= settle:
            return rows[before_count:]
        time.sleep(0.5)
    return rows[before_count:]


@allure.step("Подсчитать записи в credit_request_entity")
def count_credit_requests(run_sql) -> int:
    """Возвращает текущее число записей в credit_request_entity."""
    return len(parse_rows(run_sql("SELECT * FROM credit_request_entity;")))


@allure.step("Дождаться новых записей в credit_request_entity")
def wait_for_new_credit_requests(run_sql, before_count: int,
                                 timeout: int = DB_TIMEOUT) -> list[dict]:
    """Ждёт появления новых записей в credit_request_entity."""
    return _poll(
        run_sql,
        "SELECT id, status, bank_id, created FROM credit_request_entity "
        "ORDER BY created;",
        before_count, timeout)


@allure.step("Искать заказы по payment_id: {payment_id}")
def wait_for_order_by_payment_id(run_sql, payment_id: str, settle: int = 3,
                                 timeout: int = DB_TIMEOUT) -> list[dict]:
    """Следит за заказами с данным payment_id и возвращает найденные.
    Дожидается стабилизации (settle секунд без прироста), чтобы не
    пропустить поздний заказ. Пустой список = заказов нет."""
    deadline = time.monotonic() + timeout
    rows = []
    prev = None
    last_change = time.monotonic()
    while time.monotonic() < deadline:
        rows = parse_rows(run_sql(
            f"SELECT id, credit_id, payment_id, created FROM order_entity "
            f"WHERE payment_id = '{payment_id}' ORDER BY created;"))
        current = len(rows)
        if current != prev:
            prev = current
            last_change = time.monotonic()
        elif prev and time.monotonic() - last_change >= settle:
            return rows
        time.sleep(0.5)
    return rows if prev else []


@allure.step("Дождаться стабилизации записей credit_request_entity")
def wait_for_credit_requests_settled(run_sql, before_count: int,
                                     settle: int = 3,
                                     timeout: int = DB_TIMEOUT) -> list[dict]:
    """Ждёт новые записи credit_request_entity и их стабилизацию
    (settle секунд без прироста счётчика). Возвращает новые записи."""
    deadline = time.monotonic() + timeout
    rows = []
    prev = before_count
    last_change = time.monotonic()
    while time.monotonic() < deadline:
        rows = parse_rows(run_sql(
            "SELECT id, status, bank_id, created "
            "FROM credit_request_entity ORDER BY created;"))
        current = len(rows)
        if current != prev:
            prev = current
            last_change = time.monotonic()
        elif current > before_count and time.monotonic() - last_change >= settle:
            return rows[before_count:]
        time.sleep(0.5)
    return rows[before_count:]


def max_created_across_tables(run_sql, tables: list[str]) -> str:
    """Максимальный created по нескольким таблицам — временной срез
    «до начала теста». Пустая строка, если таблицы пусты."""
    unions = " UNION ALL SELECT created FROM ".join(tables)
    rows = parse_rows(run_sql(
        f"SELECT MAX(created) AS max_created FROM "
        f"(SELECT created FROM {unions}) t;"))
    return rows[0]["max_created"] if rows and rows[0]["max_created"] else ""


def collect_values_after(run_sql, before_created: str,
                         tables: list[str]) -> str:
    """Собирает все значения всех колонок записей всех таблиц,
    созданных после before_created, в одну строку для поиска."""
    parts = []
    for table in tables:
        rows = parse_rows(run_sql(
            f"SELECT * FROM {table} WHERE created > '{before_created}';"))
        for row in rows:
            parts.extend(str(v) for v in row.values())
    return "\n".join(parts)


def latest_credit_requests(run_sql, n=3):
    """Последние n записей credit_request_entity для диагностики."""
    return parse_rows(run_sql(
        "SELECT id, bank_id, created, status FROM credit_request_entity "
        f"ORDER BY created DESC LIMIT {n};"))


def latest_orders(run_sql, n=5):
    """Последние n записей order_entity для диагностики."""
    return parse_rows(run_sql(
        "SELECT id, credit_id, payment_id, created FROM order_entity "
        f"ORDER BY created DESC LIMIT {n};"))


def latest_payments(run_sql, n: int = 3) -> list:
    """Последние n записей payment_entity (для диагностики)."""
    return parse_rows(run_sql(
        "SELECT id, status, transaction_id, created FROM payment_entity "
        f"ORDER BY created DESC LIMIT {n};"))
