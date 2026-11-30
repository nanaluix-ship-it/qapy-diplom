# pages/payment_page.py

"""Page Object страницы покупки (форма оплаты по карте)."""

import pytest
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from config import DB
from helpers.ui_helpers import dump_page_texts

SHORT_WAIT = 15


class PaymentPage:
    """Локаторы и методы формы оплаты. Тесты не знают о селекторах."""

    BUY_BUTTON = (By.XPATH, "//*[normalize-space(text())='Купить']")
    BUY_CREDIT_BUTTON = (By.XPATH, "//*[normalize-space(text())='Купить в кредит']")
    CONTINUE_BUTTON = (
        By.XPATH,
        "//button[contains(., 'Продолжить')] | //*[contains(text(), 'Продолжить')]"
    )
    CARD_INPUT = (By.CSS_SELECTOR, "input[placeholder='0000 0000 0000 0000']")
    MONTH_INPUT = (By.CSS_SELECTOR, "input[placeholder='08']")
    YEAR_INPUT = (By.CSS_SELECTOR, "input[placeholder='22']")
    CVC_INPUT = (By.CSS_SELECTOR, "input[placeholder='999']")
    INVALID_FIELD = (By.CSS_SELECTOR, ".input_invalid")
    ERROR_NOTIFICATION = (By.XPATH, "//*[contains(text(), 'отказал')]")
    SUCCESS_NOTIFICATION = (By.XPATH, "//*[contains(text(), 'Успешно')]")
    OWNER_PLACEHOLDERS = ("input[placeholder*='Дмитрий']",
                          "input[placeholder*='John']",
                          "input[placeholder*='Ivan']")

    def __init__(self, driver):
        self.driver = driver
        self.wait = WebDriverWait(driver, SHORT_WAIT)

    def open_buy(self):
        """Открывает главную и переходит на форму оплаты по карте."""
        self.driver.get(DB["app_url"])
        self.wait.until(EC.element_to_be_clickable(self.BUY_BUTTON)).click()
        return self

    def open_credit(self):
        """Открывает главную и переходит на форму кредита."""
        self.driver.get(DB["app_url"])
        self.wait.until(
            EC.element_to_be_clickable(self.BUY_CREDIT_BUTTON)).click()
        return self

    def _find_owner(self):
        """Ищет поле «Владелец»: по плейсхолдеру, затем по позиции в форме."""
        for selector in self.OWNER_PLACEHOLDERS:
            fields = self.driver.find_elements(By.CSS_SELECTOR, selector)
            if fields:
                return fields[0]
        inputs = self.driver.find_elements(By.CSS_SELECTOR, "form input")
        if len(inputs) >= 4:
            return inputs[3]
        raise NoSuchElementException("Не удалось найти поле владельца карты")

    def fill(self, card=None, month=None, year=None, owner=None, cvc=None):
        """Заполняет только переданные поля и нажимает «Продолжить».
        Незаполненные остаются пустыми — так тестируется валидация."""
        fields = [
            (self.wait.until(
                EC.presence_of_element_located(self.CARD_INPUT)), card),
            (self.driver.find_element(*self.MONTH_INPUT), month),
            (self.driver.find_element(*self.YEAR_INPUT), year),
            (self._find_owner(), owner),
            (self.driver.find_element(*self.CVC_INPUT), cvc),
        ]
        for element, value in fields:
            if value is not None:
                element.clear()
                element.send_keys(value)
        self.wait.until(
            EC.element_to_be_clickable(self.CONTINUE_BUTTON)).click()

    def card_value(self) -> str:
        """Фактическое значение поля номера карты."""
        return self.driver.find_element(
            *self.CARD_INPUT).get_attribute("value")

    def has_invalid_fields(self) -> bool:
        return bool(self.driver.find_elements(*self.INVALID_FIELD))

    def validation_error_texts(self) -> list:
        """Тексты видимых подполевых ошибок."""
        return [el.text.strip()
                for el in self.driver.find_elements(
                By.CSS_SELECTOR, ".input__sub")
                if el.is_displayed() and el.text.strip()]

    def wait_validation_errors(self):
        """Явное ожидание появления ошибок валидации."""
        self.wait.until(EC.presence_of_element_located(self.INVALID_FIELD))

    def notification_text(self) -> str:
        """Текст видимого уведомления (успех или ошибка), если есть."""
        for locator in (self.SUCCESS_NOTIFICATION, self.ERROR_NOTIFICATION):
            elements = self.driver.find_elements(*locator)
            for element in elements:
                if element.is_displayed():
                    return element.text
        return ""

    def wait_error_notification(self, timeout):
        """Ждёт уведомление об отказе. timeout — в миллисекундах."""
        return WebDriverWait(self.driver, timeout / 1000).until(
            EC.visibility_of_element_located(self.ERROR_NOTIFICATION))

    def wait_success_notification(self, timeout):
        """Ждёт уведомление «Успешно». timeout — в секундах."""
        return WebDriverWait(self.driver, timeout).until(
            EC.visibility_of_element_located(self.SUCCESS_NOTIFICATION))

    def wait_success_or_dump(self, timeout, label: str):
        """Ждёт уведомление об успехе; при таймауте дамповит диагностику
        (лог + скриншот) и роняет тест с понятным сообщением.
        timeout — в секундах, как у wait_success_notification."""
        try:
            return self.wait_success_notification(timeout)
        except TimeoutException:
            dump_page_texts(self.driver, label)
            pytest.fail(f"{label}: уведомление «Успешно» не появилось "
                        f"за {timeout} с. Диагностика в логе и скриншоте.")

    def success_shown(self, timeout) -> bool:
        """Ждёт уведомление «Успешно»; False — если не дождались."""
        try:
            self.wait_success_notification(timeout)
            return True
        except TimeoutException:
            return False

    def click_continue(self):
        """Нажимает «Продолжить» без заполнения полей."""
        self.wait.until(
            EC.element_to_be_clickable(self.CONTINUE_BUTTON)).click()
