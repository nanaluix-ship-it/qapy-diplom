"""Тесты API приложения и шлюза."""
import logging

import allure
import pytest

from data.cards import APPROVED_CARD, DECLINED_CARD, UNKNOWN_CARD
from helpers.api_client import ApiClient
from helpers.assertions import assert_status_code, assert_operation_status
from helpers.db_helper import (count_payment_rows, parse_rows,
                               wait_for_new_payment)

logger = logging.getLogger(__name__)

pytestmark = allure.feature("API-проверки")

INVALID_BODY = {"foo": "bar"}


@pytest.fixture
def api():
    return ApiClient()


@allure.story("Собственное API приложения: /api/v1/pay")
@allure.severity(allure.severity_level.NORMAL)
def test_8_1_api_pay_approved(run_sql, api):
    """8.1: POST /api/v1/pay с APPROVED-картой — 200, статус APPROVED,
    запись в payment_entity создана."""
    before_count = count_payment_rows(run_sql)

    r = api.pay(APPROVED_CARD)
    assert_status_code(r, 200)
    assert_operation_status(r, "APPROVED")

    new_rows = wait_for_new_payment(run_sql, before_count)
    assert new_rows, (
        "Ответ 200/APPROVED получен, но запись в payment_entity не создана — "
        "API-ответ не подтверждён сохранением")
    logger.info("8.1 OK: 200 APPROVED, запись в БД создана (status=%s)",
                new_rows[0].get("status"))


@allure.story("Собственное API приложения: /api/v1/credit")
@allure.severity(allure.severity_level.NORMAL)
def test_8_2_api_credit_approved(api):
    """8.2: POST /api/v1/credit с APPROVED-картой — 200, статус APPROVED."""
    r = api.credit(APPROVED_CARD)
    assert_status_code(r, 200)
    assert_operation_status(r, "APPROVED")
    logger.info("8.2 OK: 200 APPROVED")


@allure.story("Заглушка шлюза: DECLINED-карта")
@allure.severity(allure.severity_level.NORMAL)
def test_8_3_gate_payment_declined(api):
    """8.3: POST /payment (9999) с DECLINED-картой — 200, статус DECLINED
    в теле ответа (код HTTP остаётся 200 — отказ отражается не кодом,
    а полем status)."""
    r = api.gate_payment(DECLINED_CARD)
    assert_status_code(r, 200)
    assert_operation_status(r, "DECLINED")
    logger.info("8.3 OK: 200 DECLINED (статус в теле, не в коде)")


@allure.story("Заглушка шлюза: незнакомая карта")
@allure.severity(allure.severity_level.NORMAL)
def test_8_4_gate_unknown_card(api):
    """8.4: POST /payment (9999) с незнакомой картой — 400, пустое тело.
    Документированное отличие от сценария 3.3: незнакомая карта
    отклоняется на уровне шлюза кодом ошибки, а не статусом в теле."""
    r = api.gate_payment(UNKNOWN_CARD)
    assert_status_code(r, 400)
    logger.info("8.4 OK: 400, тело пустое — незнакомая карта отклонена шлюзом")


@allure.story("Обработка невалидного тела запроса")
@allure.severity(allure.severity_level.MINOR)
def test_8_5_api_invalid_body(api):
    """8.5: POST /api/v1/credit с невалидным телом — ожидается ошибка
    клиентского класса (4xx). Фактически приложение возвращает 500
    с message '400 Bad Request'. См. issue #5. Тест — репродукция."""
    r = api.credit_invalid_body(INVALID_BODY)

    # Доказательство для Allure: полный ответ сервера
    allure.attach(
        f"HTTP {r.status_code}\n{r.text}".encode("utf-8"),
        name="issue5_invalid_body_response",
        attachment_type=allure.attachment_type.TEXT,
    )
    assert 400 <= r.status_code < 500, (
        f"БАГ ПОДТВЕРЖДЁН (issue #5): невалидное тело запроса "
        f"вернуло {r.status_code} вместо ошибки клиентского класса (4xx). "
        f"Тело ответа: {r.text[:300]!r}.")
    logger.info("8.5 OK: %s — ошибка клиентского класса", r.status_code)
