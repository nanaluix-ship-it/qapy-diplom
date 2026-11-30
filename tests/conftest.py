# tests/conftest.py

"""Общие фикстуры для тестов."""

import pytest
from helpers.db_client import make_runner
from pages.payment_page import PaymentPage


@pytest.fixture(scope="session")
def run_sql():
    """Выполняет SQL-запрос к активной СУБД (mysql или postgres),
    возвращает stdout в табличном формате."""
    return make_runner().run


@pytest.fixture
def driver():
    """Headless Chrome на время одного теста."""
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.common.exceptions import WebDriverException

    options = Options()
    options.add_argument("--headless=new")
    d = webdriver.Chrome(options=options)
    try:
        yield d
    finally:
        try:
            d.quit()
        except WebDriverException:
            pass  # сессия уже умерла — это не ошибка теста


@pytest.fixture
def payment_page(driver):
    """Страница покупки, открытая до формы оплаты."""
    return PaymentPage(driver).open_buy()


@pytest.fixture
def credit_page(driver):
    """Страница покупки, открытая до формы кредита."""
    return PaymentPage(driver).open_credit()
