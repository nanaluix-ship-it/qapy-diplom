# tests/test_declined_card.py

"""Тесты для проверки обработки отклонённой карты."""

import logging

import allure
import pytest
from selenium.common.exceptions import TimeoutException

from config import BANK_TIMEOUT
from data.cards import DECLINED_CARD
from data.user import random_owner
from helpers.db_helper import count_payment_rows, wait_for_new_payment
from helpers.ui_helpers import attach_screenshot, dump_page_texts
from pages.payment_page import PaymentPage

logger = logging.getLogger(__name__)


@allure.feature("Покупка по дебетовой карте")
@allure.story("Обработка отклонённой карты (issue #1)")
@allure.severity(allure.severity_level.CRITICAL)
@pytest.mark.xfail(
    reason="issue #1: declined-оплата обрабатывается как успешная, "
           "уведомление об отказе не показывается",
    strict=False,
)
def test_3_1_declined_shows_error(payment_page):
    """При оплате отклонённой картой должно появиться уведомление об отказе."""
    page = payment_page
    page.fill(card=DECLINED_CARD.number, month="12", year="26",
              owner=random_owner(), cvc="999")

    try:
        error_msg = page.wait_error_notification(BANK_TIMEOUT)
        assert error_msg.is_displayed(), "Уведомление об ошибке не стало видимым"
        assert "отказал" in error_msg.text, (
            f"Текст уведомления не содержит 'отказал': {error_msg.text!r}")
        logger.info("Уведомление об ошибке найдено: %r", error_msg.text)
    except TimeoutException:
        dump_page_texts(page.driver, "issue1_no_error_notification")
        raise


@allure.feature("Покупка по дебетовой карте")
@allure.story("Обработка отклонённой карты (issue #1)")
@allure.severity(allure.severity_level.CRITICAL)
def test_3_1_declined_does_not_show_success(payment_page):
    """Баг-репродукция (issue #1): UI не должен показывать «Успешно»
    при оплате отклонённой картой. FAILED = баг подтверждён."""
    page = payment_page
    page.fill(card=DECLINED_CARD.number, month="12", year="26",
              owner=random_owner(), cvc="999")

    try:
        success_msg = page.wait_success_notification(BANK_TIMEOUT)
    except TimeoutException:
        logger.info("«Успешно» не появилось — баг не воспроизвёлся "
                    "(или уже исправлен)")
        return

    attach_screenshot(page.driver, "issue1_success_on_declined")

    containers = [
        el for el in page.driver.find_elements(
            "css selector", "[class*='notification']")
        if el.is_displayed() and (el.text or "").strip()
    ]
    for el in containers:
        logger.info("Видимое уведомление: class=%r, text=%r",
                    el.get_attribute("class"), el.text)

    full_text = " | ".join(el.text for el in containers) or success_msg.text
    pytest.fail(
        f"БАГ ПОДТВЕРЖДЁН: UI показал уведомление успешной операции "
        f"(текст: {full_text!r}) при оплате отклонённой картой. "
        f"См. issue #1, скриншот прикреплён во вкладке Attachments.")


@allure.feature("Покупка по дебетовой карте")
@allure.story("Статус отклонённой операции в БД")
@allure.severity(allure.severity_level.CRITICAL)
def test_3_1_declined_db_state(run_sql, payment_page):
    """Блок 3.8: после оплаты отклонённой картой новая запись в
    payment_entity имеет статус DECLINED (не APPROVED). Проверка
    срезом «до/после» отправки — не зависит от истории БД."""
    page = payment_page
    before_count = count_payment_rows(run_sql)

    page.fill(card=DECLINED_CARD.number, month="12", year="26",
              owner=random_owner(), cvc="999")

    new_rows = wait_for_new_payment(run_sql, before_count,
                                    timeout=BANK_TIMEOUT)
    assert new_rows, "Новая запись в payment_entity не появилась"
    statuses = {r["status"] for r in new_rows}
    assert statuses == {"DECLINED"}, (
        f"Ожидали только DECLINED для отклонённой операции, "
        f"получили {statuses}: {new_rows}. См. issue #1")
    logger.info("3.1/3.8 OK: отклонённая операция сохранена со статусом "
                "DECLINED (id=%s)", new_rows[0]["id"])
