# tests/test_shop_page.py

"""Тесты главной страницы магазина."""

import logging

import allure
import pytest
import requests

logger = logging.getLogger(__name__)

BASE_URL = "http://localhost:8081"


@allure.feature("Главная страница")
@allure.story("Доступность страницы магазина")
@allure.severity(allure.severity_level.CRITICAL)
def test_1_1_shop_page_is_available():
    """Главная страница отвечает со статусом 200."""
    try:
        response = requests.get(BASE_URL, timeout=10)
        assert response.status_code == 200, (
            f"Ожидался статус 200, получен {response.status_code}. "
            "Проверьте, запущен ли контейнер приложения."
        )
        logger.info("1.1 OK: страница доступна (status=%d)", response.status_code)
    except requests.exceptions.ConnectionError:
        pytest.fail(
            "Не удалось соединиться с приложением. Убедитесь, что контейнер "
            "запущен и слушает порт 8080."
        )


@allure.feature("Главная страница")
@allure.story("Корректность заголовка страницы")
@allure.severity(allure.severity_level.MINOR)
def test_1_2_shop_page_title_is_correct():
    """Заголовок страницы — «AQA: Заявка на карту»."""
    response = requests.get(BASE_URL, timeout=10)
    assert response.status_code == 200, (
        f"Страница не отвечает (status={response.status_code}). "
        "Проверка заголовка невозможна."
    )
    response.encoding = "utf-8"
    assert "AQA: Заявка на карту" in response.text, (
        "Заголовок страницы не найден в HTML. Ожидалось: "
        "'AQA: Заявка на карту'."
    )
    logger.info("1.2 OK: заголовок страницы корректен")
