# tests/test_credit_negative.py

"""Тесты отрицательных сценариев покупки в кредит."""

import logging

import allure
import pytest
from selenium.common.exceptions import TimeoutException

from config import BANK_TIMEOUT
from data.cards import DECLINED_CARD
from data.user import random_owner
from helpers.db_helper import (count_credit_requests,
                               wait_for_new_credit_requests,
                               wait_for_order_by_payment_id)
from helpers.ui_helpers import attach_screenshot, dump_page_texts
from pages.payment_page import PaymentPage

logger = logging.getLogger(__name__)


@allure.feature("Покупка в кредит")
@allure.story("Обработка отклонённой заявки (issue #1)")
@allure.severity(allure.severity_level.CRITICAL)
@pytest.mark.xfail(
    reason="issue #1: declined-кредит обрабатывается как успешный, "
           "уведомление об отказе не показывается",
    strict=False,
)
def test_5_1_credit_declined_shows_error(credit_page):
    """5.1: кредит по отклонённой карте → должно появиться уведомление
    об отказе. Упадёт и станет x — это документированное ожидание бага #1."""
    page = credit_page
    page.fill(card=DECLINED_CARD.number, month="12", year="26",
              owner=random_owner(), cvc="999")

    try:
        error_msg = page.wait_error_notification(BANK_TIMEOUT)
        assert "отказал" in error_msg.text, (
            f"Текст уведомления не содержит 'отказал': {error_msg.text!r}")
        logger.info("5.1 Уведомление об отказе найдено: %r", error_msg.text)
    except TimeoutException:
        dump_page_texts(page.driver, "issue1_credit_no_error_notification")
        raise


@allure.feature("Покупка в кредит")
@allure.story("Обработка отклонённой заявки (issue #1)")
@allure.severity(allure.severity_level.CRITICAL)
def test_5_2_credit_declined_does_not_show_success(credit_page):
    """5.2: баг-репродукция (issue #1, кредит) — UI не должен показывать
    «Успешно» при отклонённой кредитной операции. Красный = доказательство."""
    page = credit_page
    page.fill(card=DECLINED_CARD.number, month="12", year="26",
              owner=random_owner(), cvc="999")

    success_msg = page.wait_success_notification(BANK_TIMEOUT)  # баг: дождались

    attach_screenshot(page.driver, "issue1_credit_success_on_declined")

    containers = [
        el for el in page.driver.find_elements(
            "css selector", "[class*='notification']")
        if el.is_displayed() and (el.text or "").strip()
    ]
    for el in containers:
        logger.info("5.2 Видимое уведомление: class=%r, text=%r",
                    el.get_attribute("class"), el.text)

    full_text = " | ".join(el.text for el in containers) or success_msg.text
    pytest.fail(
        f"БАГ ПОДТВЕРЖДЁН (issue #1, кредитный сценарий): UI показал "
        f"уведомление успешной операции (текст: {full_text!r}) "
        f"при отклонённой кредитной операции. Скриншот прикреплён "
        f"во вкладке Attachments.")


@allure.feature("Покупка в кредит")
@allure.story("Статус кредитной заявки в БД")
@allure.severity(allure.severity_level.CRITICAL)
def test_5_3_credit_request_declined_in_db(run_sql, credit_page):
    """5.3: после отклонённого кредита в credit_request_entity создаётся
    запись со статусом DECLINED (слой данных корректен)."""
    page = credit_page
    before_count = count_credit_requests(run_sql)

    page.fill(card=DECLINED_CARD.number, month="12", year="26",
              owner=random_owner(), cvc="999")

    page.wait_success_notification(BANK_TIMEOUT)

    new_rows = wait_for_new_credit_requests(run_sql, before_count)
    assert new_rows, "В credit_request_entity не появилась новая запись"

    for row in new_rows:
        assert row["status"] == "DECLINED", (
            f"Ожидали DECLINED, получили {row['status']!r} (id={row['id']})")
    logger.info("5.3 OK: %d заявок со статусом DECLINED (id=%s, bank_id=%s)",
                len(new_rows), new_rows[0]["id"], new_rows[0]["bank_id"])


@allure.feature("Покупка в кредит")
@allure.story("Заказ при отклонённой заявке (issue #2)")
@allure.severity(allure.severity_level.CRITICAL)
@pytest.mark.xfail(
    reason="issue #2: order_entity получает запись даже для отклонённой "
           "кредитной операции",
    strict=False,
)
def test_5_4_no_order_for_declined_credit(run_sql, credit_page):
    """5.4: после отклонённого кредита заказа в order_entity быть не должно.
    Упадёт и станет x — это документированное ожидание бага #2."""
    page = credit_page
    before_count = count_credit_requests(run_sql)

    page.fill(card=DECLINED_CARD.number, month="12", year="26",
              owner=random_owner(), cvc="999")

    page.wait_success_notification(BANK_TIMEOUT)

    new_rows = wait_for_new_credit_requests(run_sql, before_count)
    assert new_rows, "В credit_request_entity не появилась новая запись"
    latest = new_rows[-1]
    assert latest["status"] == "DECLINED", (
        f"Ожидали DECLINED, получили {latest['status']!r}")
    bank_id = latest["bank_id"]

    # Ожидание с окном на поздний заказ вместо слепого sleep(3)
    orders = wait_for_order_by_payment_id(run_sql, bank_id)
    if orders:
        attach_screenshot(page.driver, f"issue2_credit_order_{latest['id'][:8]}")
        pytest.fail(
            f"БАГ ПОДТВЕРЖДЁН (issue #2): для отклонённой кредитной заявки "
            f"{latest['id']} (bank_id={bank_id}) создана запись в "
            f"order_entity: {orders}. Скриншот во вкладке Attachments.")
    logger.info("5.4 OK: заказов для отклонённой заявки %s нет",
                latest["id"])


@allure.feature("Покупка в кредит")
@allure.story("Валидация: пустые поля кредитной формы")
@allure.severity(allure.severity_level.NORMAL)
def test_5_5_credit_empty_fields_validation(credit_page):
    """5.5: пустая кредитная форма → ошибки валидации под полями,
    заявка в банк не отправляется."""
    page = credit_page
    page.click_continue()

    page.wait_validation_errors()
    errors = page.validation_error_texts()
    assert errors, "Подполевые подсказки об ошибках не показаны"
    assert len(errors) >= 4, (
        f"Ожидали ошибки минимум под 4 полями, показали: {errors}")
    logger.info("5.5 OK: валидация пустой кредитной формы: %s", errors)
