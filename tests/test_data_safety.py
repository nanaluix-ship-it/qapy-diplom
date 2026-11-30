# tests/test_data_safety.py

"""Тесты для проверки безопасности данных."""

import logging

import allure
import pytest

from config import BANK_TIMEOUT
from data.cards import APPROVED_CARD
from data.user import VALID_CVC, VALID_MONTH, VALID_YEAR, random_owner
from helpers.db_helper import (collect_values_after, count_credit_requests,
                               count_payment_rows, max_created_across_tables,
                               wait_for_new_credit_requests,
                               wait_for_new_payment)
from helpers.ui_helpers import dump_page_texts
from pages.payment_page import PaymentPage

logger = logging.getLogger(__name__)

CARD_DIGITS = "4444444444444441"
CARD_WITH_SPACES = "4444 4444 4444 4441"


@allure.feature("Безопасность данных")
@allure.story("Номер карты не сохраняется в БД — дебет")
@allure.severity(allure.severity_level.CRITICAL)
def test_7_1_card_number_not_stored_debit(run_sql, payment_page):
    """7.1: после успешной оплаты номер карты нигде не сохраняется
    в открытом виде (требование задания)."""
    page = payment_page
    tables = ["payment_entity", "order_entity"]
    before_created = max_created_across_tables(run_sql, tables)
    before_count = count_payment_rows(run_sql)

    page.fill(card=APPROVED_CARD.number, month=VALID_MONTH, year=VALID_YEAR,
              owner=random_owner(), cvc=VALID_CVC)

    try:
        page.wait_success_notification(BANK_TIMEOUT)
    except Exception:
        dump_page_texts(page.driver, "7.1")
        pytest.fail("7.1: уведомление «Успешно» не появилось "
                    f"за {BANK_TIMEOUT} с. Диагностика в логе и скриншоте.")

    # Платёж обязан дойти до БД, иначе проверка пустая
    assert wait_for_new_payment(run_sql, before_count), (
        "Платёж не зафиксирован в БД — проверка безопасности данных "
        "в этом прогоне неинформативна")

    blob = collect_values_after(run_sql, before_created, tables)
    assert CARD_DIGITS not in blob and CARD_WITH_SPACES not in blob, (
        "БАГ ПОДТВЕРЖДЁН (issue #5): номер карты найден в БД "
        "в открытом виде. Пробелы/без пробелов проверены по всем "
        "колонкам payment_entity и order_entity. "
        "Это серьёзное нарушение безопасности платёжных данных.")
    logger.info("7.1 OK: номер карты в БД не найден "
                "(в открытом виде не сохраняется)")


@allure.feature("Безопасность данных")
@allure.story("Номер карты не сохраняется в БД — кредит")
@allure.severity(allure.severity_level.CRITICAL)
def test_7_2_card_number_not_stored_credit(run_sql, credit_page):
    """7.2: то же требование для кредитного сценария."""
    page = credit_page
    tables = ["credit_request_entity", "order_entity"]
    before_created = max_created_across_tables(run_sql, tables)
    before_count = count_credit_requests(run_sql)

    page.fill(card=APPROVED_CARD.number, month=VALID_MONTH, year=VALID_YEAR,
              owner=random_owner(), cvc=VALID_CVC)

    try:
        page.wait_success_notification(BANK_TIMEOUT)
    except Exception:
        dump_page_texts(page.driver, "7.2")
        pytest.fail("7.2: уведомление «Успешно» не появилось "
                    f"за {BANK_TIMEOUT} с. Диагностика в логе и скриншоте.")

    # Дожидаемся записи кредитной заявки, чтобы проверка
    # охватила её данные, а не бегала по пустому окну
    assert wait_for_new_credit_requests(run_sql, before_count), (
        "Кредитная заявка не зафиксирована в БД — проверка неинформативна")

    blob = collect_values_after(run_sql, before_created, tables)
    assert CARD_DIGITS not in blob and CARD_WITH_SPACES not in blob, (
        "БАГ ПОДТВЕРЖДЁН (issue #5, кредит): номер карты найден "
        "в БД в открытом виде")
    logger.info("7.2 OK: номер карты в кредитной ветке БД не найден")
