# helpers/ui_helpers.py

"""Вспомогательные функции для Allure-вложений и диагностики."""

import logging
import os

import allure

logger = logging.getLogger(__name__)


@allure.step("Прикрепить скриншот: {name}")
def attach_screenshot(driver, name: str):
    """Сохраняет скриншот локально и прикрепляет к отчёту Allure."""
    os.makedirs("screenshots", exist_ok=True)
    path = f"screenshots/{name}.png"
    driver.save_screenshot(path)
    with open(path, "rb") as f:
        allure.attach(f.read(), name=name,
                      attachment_type=allure.attachment_type.PNG)


@allure.step("Выгрузить тексты страницы: {label}")
def dump_page_texts(driver, label: str):
    """Диагностика при падении: логгирует видимые тексты страницы
    и сохраняет скриншот."""
    texts = []
    for el in driver.find_elements("css selector", "span, div, p"):
        text = (el.text or "").strip()
        if el.is_displayed() and 0 < len(text) < 80:
            texts.append(f"{text!r} | class={el.get_attribute('class')}")
    logger.error("Диагностика %s: видимые тексты страницы:\n%s",
                 label, "\n".join(texts))
    safe_label = label.replace("/", "")
    attach_screenshot(driver, f"diag_{safe_label}")
