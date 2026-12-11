# helpers/assertions.py

"""Общие проверки: API-ответы, БД, карточки в данных."""

import allure
import pytest


# --- API ---

@allure.step("Проверить код ответа: ожидался {expected}")
def assert_status_code(response, expected: int):
    actual = response.status_code
    assert actual == expected, (
        f"Ожидался {expected}, получен {actual}: {response.text[:200]!r}")


@allure.step("Проверить статус операции в теле ответа: ожидался {expected}")
def assert_operation_status(response, expected: str):
    actual = response.json().get("status")
    assert actual == expected, (
        f"Ожидался статус {expected!r}, получен {actual!r}")


# --- БД ---

@allure.step("Проверить появление новой записи в таблице платежей")
def assert_payment_saved(rows, context=""):
    """В таблице платежей должна появиться новая запись."""
    assert rows, f"Новая запись в payment_entity не появилась. {context}"
    return rows


@allure.step("Проверить статусы новых записей: ожидался {expected_status}")
def assert_single_status(rows, expected_status, context=""):
    """Все новые записи должны иметь ожидаемый статус."""
    statuses = {r["status"] for r in rows}
    assert statuses == {expected_status}, (
        f"Ожидали только {expected_status}, получили {statuses}. "
        f"{context}: {rows}")


@allure.step("Проверить статус записи: ожидался {expected}")
def assert_status_is(row: dict, expected: str, context: str = ""):
    """Статус конкретной записи должен равняться ожидаемому."""
    actual = row.get("status")
    assert actual == expected, (
        f"Ожидался статус {expected!r}, получен {actual!r} "
        f"(id={row.get('id')}). {context}")


@allure.step("Проверить, что номер карты не сохранён в БД")
def assert_card_not_in_blob(blob, card_digits, card_spaced, issue_note):
    """Номер карты (с пробелами и без) не должен встречаться в данных БД."""
    assert card_digits not in blob and card_spaced not in blob, issue_note


@allure.step("Зафиксировать доказательство и завершить тест: баг подтверждён")
def attach_and_fail(message, evidence=None, evidence_name="evidence"):
    """Прикрепляет текстовое доказательство и падает с сообщением
    о подтверждённом баге (для репродукций issues)."""
    if evidence:
        allure.attach(evidence.encode("utf-8"), name=evidence_name,
                      attachment_type=allure.attachment_type.TEXT)
    pytest.fail(message)
