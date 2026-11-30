# tests/test_credit_purchase.py

"""Тесты покупки в кредит."""

import logging

import allure
import pytest

from config import BANK_TIMEOUT
from data.cards import APPROVED_CARD
from data.user import VALID_CVC, VALID_MONTH, VALID_YEAR, random_owner
from helpers.assertions import assert_status_is
from helpers.db_helper import (count_credit_requests, latest_credit_requests,
                               latest_orders,
                               wait_for_credit_requests_settled,
                               wait_for_payment_settled,
                               wait_for_order_by_payment_id)
from pages.payment_page import PaymentPage

logger = logging.getLogger(__name__)


@allure.feature("Покупка в кредит")
@allure.story("Диагностика состояния БД")
@allure.severity(allure.severity_level.MINOR)
@pytest.mark.skip(reason="диагностический тест, запускать вручную")
def test_4_0_diagnostic_credit_state(run_sql, credit_page):
    """Диагностика: одна кредитная покупка и полный дамп состояния БД.
    Запуск вручную:
    pytest tests/test_credit_purchase.py::test_4_0_diagnostic_credit_state -v -s
    """
    page = credit_page
    page.fill(card=APPROVED_CARD.number, month=VALID_MONTH, year=VALID_YEAR,
              owner=random_owner(), cvc=VALID_CVC)

    page.wait_success_or_dump(BANK_TIMEOUT, "4.0")

    # Дожидаемся стабилизации записей вместо фиксированной паузы
    before = count_credit_requests(run_sql)
    wait_for_payment_settled(run_sql, before, settle=3)

    logger.info("credit_request_entity, последние 3:\n%s",
                latest_credit_requests(run_sql))
    logger.info("payment_entity, последние 3:\n%s",
                latest_payments(run_sql))
    logger.info("order_entity, последние 3:\n%s",
                latest_orders(run_sql, n=3))
    logger.info("ВЫВОД: order_entity.payment_id хранит идентификатор "
                "банковской операции (для кредита это bank_id из "
                "credit_request_entity); колонка credit_id не заполняется")


@allure.feature("Покупка в кредит")
@allure.story("Оплата одобренной картой")
@allure.severity(allure.severity_level.CRITICAL)
def test_4_1_credit_approved_card(run_sql, credit_page):
    """4.1: «Купить в кредит», одобренная карта → «Успешно»,
    в credit_request_entity запись со статусом APPROVED."""
    page = credit_page
    before_count = count_credit_requests(run_sql)

    page.fill(card=APPROVED_CARD.number, month=VALID_MONTH, year=VALID_YEAR,
              owner=random_owner(), cvc=VALID_CVC)

    page.wait_success_or_dump(BANK_TIMEOUT, "4.1")

    # Дожидаемся записи в БД, чтобы она не «дозрела» в окне
    # следующего теста (та же причина, что дестабилизировала 2.3)
    new_rows = wait_for_credit_requests_settled(run_sql, before_count)
    assert new_rows, "В credit_request_entity не появилась новая запись"
    assert_status_is(new_rows[-1], "APPROVED", context="4.1 credit_request")
    logger.info("4.1 OK: credit_request %s, status=%s",
                new_rows[-1]["id"], new_rows[-1]["status"])


@allure.feature("Покупка в кредит")
@allure.story("Связь заказа с кредитным запросом в БД")
@allure.severity(allure.severity_level.CRITICAL)
def test_4_2_order_linked_to_credit(run_sql, credit_page):
    """4.2: после успешного кредита в order_entity появляется запись,
    связанная с кредитной операцией через идентификатор банковской операции
    (order_entity.payment_id == credit_request_entity.bank_id).

    Примечание: order_entity.credit_id не заполняется — связность
    обеспечивается через bank_id. Зафиксировано как наблюдение по схеме данных.
    """
    page = credit_page
    before_count = count_credit_requests(run_sql)

    page.fill(card=APPROVED_CARD.number, month=VALID_MONTH, year=VALID_YEAR,
              owner=random_owner(), cvc=VALID_CVC)

    page.wait_success_or_dump(BANK_TIMEOUT, "4.2")

    new_rows = wait_for_credit_requests_settled(run_sql, before_count)
    assert new_rows, "Нет записи в credit_request_entity"
    latest = new_rows[-1]
    bank_id = latest["bank_id"]
    assert bank_id and bank_id != "NULL", (
        f"bank_id пуст у заявки {latest['id']} — нечем связать заказ")

    orders = wait_for_order_by_payment_id(run_sql, bank_id)
    if not orders:
        logger.error("Диагностика 4.2: заказ с payment_id=%s не найден. "
                     "Последние записи order_entity:\n%s", bank_id,
                     latest_orders(run_sql))
        pytest.fail(
            f"В order_entity нет записи, связанной с банковской операцией "
            f"{bank_id} (заявка {latest['id']}) — окно ожидания истекло. "
            f"Диагностика в логе.")
    order = orders[0]
    logger.info("4.2 OK: заказ %s связан с операцией %s; "
                "credit_id в заказе = %s (не заполняется)",
                order["id"], bank_id, order["credit_id"])


@allure.feature("Покупка в кредит")
@allure.story("Заполнение bank_id в заявке")
@allure.severity(allure.severity_level.NORMAL)
def test_4_3_credit_bank_id_filled(run_sql, credit_page):
    """4.3: в approved-заявке заполнен bank_id — банк подтвердил операцию.
    Сумму заявки проверить нельзя: в credit_request_entity колонки amount нет
    (сумма подтверждается на стороне debit-сценария, пункт 2.1)."""
    page = credit_page
    before_count = count_credit_requests(run_sql)

    page.fill(card=APPROVED_CARD.number, month=VALID_MONTH, year=VALID_YEAR,
              owner=random_owner(), cvc=VALID_CVC)

    page.wait_success_or_dump(BANK_TIMEOUT, "4.3")

    new_rows = wait_for_credit_requests_settled(run_sql, before_count)
    assert new_rows, "Нет записи в credit_request_entity"
    latest = new_rows[-1]
    assert_status_is(latest, "APPROVED", context="4.3 credit_request")
    assert latest.get("bank_id"), (
        f"bank_id пуст у заявки {latest['id']} — банк не подтвердил операцию")
    logger.info("4.3 OK: credit_request %s, status=APPROVED, bank_id=%s",
                latest["id"], latest["bank_id"])
