# tests/test_approved_card.py

"""Тесты покупки тура по одобренной карте."""

import logging
from datetime import date

import allure
import pytest
from selenium.common.exceptions import TimeoutException

from config import BANK_TIMEOUT, TOUR_PRICE_KOP
from data.cards import APPROVED_CARD
from data.user import VALID_CVC, VALID_MONTH, VALID_YEAR, random_owner
from helpers.db_helper import (count_orders, count_payment_rows,
                               wait_for_new_orders, wait_for_new_payment)
from helpers.ui_helpers import dump_page_texts
from pages.payment_page import PaymentPage

logger = logging.getLogger(__name__)


def _yy(year: int) -> str:
    """Поле «Год» ограничено двумя символами — четырёхзначный ввод
    обрезается до '20' и дата превращается в 2020-й."""
    return f"{year % 100:02d}"


@allure.feature("Покупка по дебетовой карте")
@allure.story("Оплата одобренной картой")
@allure.severity(allure.severity_level.CRITICAL)
def test_2_1_approved_card_payment(run_sql, payment_page):
    """2.1: одобренная карта → «Успешно», в payment_entity запись APPROVED."""
    page = payment_page
    before_count = count_payment_rows(run_sql)  # срез ДО отправки формы
    page.fill(card=APPROVED_CARD.number, month=VALID_MONTH, year=VALID_YEAR,
              owner=random_owner(), cvc=VALID_CVC)

    try:
        page.wait_success_notification(BANK_TIMEOUT)
    except TimeoutException:
        dump_page_texts(page.driver, "2.1")
        pytest.fail("2.1: уведомление «Успешно» не появилось "
                    f"за {BANK_TIMEOUT} с. Диагностика в логе и скриншоте.")

    rows = wait_for_new_payment(run_sql, before_count)
    assert rows, "В payment_entity не появилась новая запись"
    latest = rows[-1]  # самая свежая запись — наш платёж
    assert latest["status"] == "APPROVED", (
        f"Ожидали APPROVED, получили {latest['status']!r}")
    assert latest["amount"] == str(TOUR_PRICE_KOP), (
        f"Сумма не совпадает с ценой тура: {latest['amount']!r} "
        f"(ожидали {TOUR_PRICE_KOP})")
    logger.info("2.1 OK: payment %s, status=%s, amount=%s",
                latest["id"], latest["status"], latest["amount"])


@allure.feature("Покупка по дебетовой карте")
@allure.story("Граничные значения срока действия карты")
@allure.severity(allure.severity_level.NORMAL)
def test_2_2_boundary_december(run_sql, payment_page):
    """2.2a: граничный месяц 12 текущего года — форма отправляется,
    банк отвечает."""
    page = payment_page
    before_count = count_payment_rows(run_sql)
    month, year = "12", _yy(date.today().year)
    page.fill(card=APPROVED_CARD.number, month=month, year=year,
              owner=random_owner(), cvc=VALID_CVC)

    try:
        page.wait_success_notification(BANK_TIMEOUT)
    except TimeoutException:
        dump_page_texts(page.driver, f"2.2a_{month}{year}")
        pytest.fail(f"2.2a: срок {month}/{year} не принят банком "
                    f"за {BANK_TIMEOUT} с.")
    # Дожидаемся записи платежа в БД, чтобы он не «дозрел»
    # в окне следующего теста и не исказил его срезы
    wait_for_new_payment(run_sql, before_count)
    logger.info("2.2a OK: срок %s/%s принят банком", month, year)


@allure.feature("Покупка по дебетовой карте")
@allure.story("Граничные значения срока действия карты")
@allure.severity(allure.severity_level.NORMAL)
def test_2_2_boundary_january_next_year(run_sql, payment_page):
    """2.2b: срок 01 следующего года — валидная дата на границе года,
    принята банком."""
    page = payment_page
    before_count = count_payment_rows(run_sql)
    month, year = "01", _yy(date.today().year + 1)
    page.fill(card=APPROVED_CARD.number, month=month, year=year,
              owner=random_owner(), cvc=VALID_CVC)

    try:
        page.wait_success_notification(BANK_TIMEOUT)
    except TimeoutException:
        dump_page_texts(page.driver, "2.2b")
        pytest.fail(f"2.2b: срок {month}/{year} не принят банком "
                    f"за {BANK_TIMEOUT} с.")
    wait_for_new_payment(run_sql, before_count)
    logger.info("2.2b OK: срок %s/%s принят банком", month, year)


@allure.feature("Покупка по дебетовой карте")
@allure.story("Связь заказа с платежом в БД")
@allure.severity(allure.severity_level.CRITICAL)
def test_2_3_order_linked_to_payment(run_sql, payment_page):
    """2.3: после успешной оплаты в order_entity появляется запись,
    связанная с payment_entity (полем payment_id)."""
    page = payment_page
    before_payments = count_payment_rows(run_sql)
    before_orders = count_orders(run_sql)

    page.fill(card=APPROVED_CARD.number, month=VALID_MONTH, year=VALID_YEAR,
              owner=random_owner(), cvc=VALID_CVC)

    payments = wait_for_new_payment(run_sql, before_payments,
                                    timeout=BANK_TIMEOUT)
    assert payments, (
        f"За {BANK_TIMEOUT} с в payment_entity не появилась запись — "
        "оплата не дошла до БД")
    payment = payments[-1]  # самая свежая запись — наш платёж
    logger.info("2.3 Новый платёж: id=%s, transaction_id=%r",
                payment["id"], payment.get("transaction_id"))

    orders = wait_for_new_orders(run_sql, before_orders,
                                 timeout=BANK_TIMEOUT)
    assert orders, ("order_entity не получил новых записей — "
                    "оплата не создала заказ")

    # Схема связи не задокументирована однозначно: payment_id заказа может
    # ссылаться и на id платежа, и на transaction_id — принимаем оба варианта
    link_candidates = {payment["id"], payment.get("transaction_id")}
    matched = [o for o in orders if o.get("payment_id") in link_candidates]
    assert matched, (
        f"Заказ не связан с платежом нашего теста. Наш платёж: "
        f"id={payment['id']}, transaction_id={payment.get('transaction_id')!r}. "
        f"Новые заказы: {orders}")
    logger.info("2.3 OK: заказ %s связан с платежом (payment_id=%s)",
                matched[0]["id"], matched[0]["payment_id"])
