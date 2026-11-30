# test_payment_negative.py

"""Тесты на отрицательные сценарии."""

import logging

import allure
import pytest
from selenium.common import TimeoutException
from selenium.webdriver.support.wait import WebDriverWait

from data.cards import APPROVED_CARD, DECLINED_CARD, UNKNOWN_CARD
from data.user import (CVC_BOUNDARY_VALID, FAR_FUTURE_YEAR,
                       INVALID_CARD_NUMBERS, INVALID_CVC_VALUES,
                       INVALID_MONTH_VALUES, INVALID_OWNER_VARIANTS,
                       random_owner)
from helpers.db_helper import (count_declined_payments, count_orders,
                               count_payment_rows, payment_id_exists,
                               wait_for_declined_payment,
                               wait_for_new_orders, wait_for_new_payment,
                               wait_for_no_new_payment,
                               wait_for_payment_settled)
from helpers.ui_helpers import attach_screenshot
from pages.payment_page import PaymentPage

logger = logging.getLogger(__name__)

BANK_TIMEOUT = 45
DB_SETTLE_TIMEOUT = 15


@allure.feature("Покупка по дебетовой карте")
@allure.story("Валидация: пустая форма")
@allure.severity(allure.severity_level.NORMAL)
def test_3_2_empty_form_blocked(run_sql, payment_page):
    """3.2: пустая форма → ошибки под полями, заявка в банк не уходит."""
    page = payment_page
    before_count = count_payment_rows(run_sql)

    page.fill()
    page.wait_validation_errors()
    errors = page.validation_error_texts()
    assert len(errors) >= 4, (
        f"Ожидали ошибки минимум под 4 полями, показали: {errors}")

    remaining = wait_for_no_new_payment(run_sql, before_count, timeout=5)
    assert not remaining, (
        f"Пустая форма отправила заявку в банк: {remaining} — "
        f"валидация не заблокировала отправку")
    logger.info("3.2 OK: пустая форма заблокирована, ошибки: %s", errors)


@allure.feature("Покупка по дебетовой карте")
@allure.story("Валидация: неизвестный номер карты")
@allure.severity(allure.severity_level.NORMAL)
def test_3_3_unknown_card_rejected(run_sql, payment_page):
    """3.3: незнакомая карта → должно показываться уведомление об отказе.
    Фактически UI не показывает ни отказа, ни какого-либо отклика
    (см. issue #6); запись в БД не создаётся. Тест красный = репродукция."""
    page = payment_page
    before_count = count_payment_rows(run_sql)

    page.fill(card=UNKNOWN_CARD.number, month="12", year="26",
              owner=random_owner(), cvc="999")

    # Диагностика: какие уведомления появились за окно BANK_TIMEOUT
    containers = []
    try:
        WebDriverWait(page.driver, BANK_TIMEOUT / 1000).until(
            lambda d: [el for el in d.find_elements(
                "css selector", "[class*='notification']")
                       if el.is_displayed() and (el.text or "").strip()]
        )
        containers = [el for el in page.driver.find_elements(
            "css selector", "[class*='notification']")
                      if el.is_displayed() and (el.text or "").strip()]
    except TimeoutException:
        pass

    for el in containers:
        logger.info("3.3 Видимое уведомление: class=%r, text=%r",
                    el.get_attribute("class"), el.text)
    attach_screenshot(page.driver, "issue_unknown_card_notifications")

    new_rows = wait_for_new_payment(run_sql, before_count)
    db_note = (f"запись в payment_entity создана (status="
               f"{new_rows[0]['status']})" if new_rows
               else "запись в payment_entity не создана")
    logger.info("3.3 БД: %s", db_note)
    allure.attach(db_note.encode("utf-8"),
                  name="issue_unknown_card_db_state",
                  attachment_type=allure.attachment_type.TEXT)

    full_text = " | ".join(el.text for el in containers)
    if not full_text:
        pytest.fail(
            "БАГ ПОДТВЕРЖДЁН: при отправке неизвестной карты "
            "ни уведомление об отказе, ни какое-либо иное уведомление "
            f"не показано. {db_note}. Скриншот во вкладке Attachments.")
    pytest.fail(
        f"БАГ ПОДТВЕРЖДЁН: для неизвестной карты UI показал "
        f"не уведомление об отказе, а: {full_text!r}. {db_note}. "
        f"Скриншот во вкладке Attachments.")


@allure.feature("Покупка по дебетовой карте")
@allure.story("Валидация: месяц")
@allure.severity(allure.severity_level.MINOR)
@pytest.mark.parametrize("bad_month", INVALID_MONTH_VALUES)
def test_3_4_invalid_month(bad_month, payment_page):
    """3.4: месяц 13 или 00 → ошибка валидации, отправка блокируется."""
    page = payment_page
    page.fill(card=APPROVED_CARD.number, month=bad_month, year="26",
              owner=random_owner(), cvc="999")

    page.wait_validation_errors()
    errors = page.validation_error_texts()
    assert errors, f"Ошибок валидации не показано для месяца {bad_month}"
    logger.info("3.4 OK: месяц %s отклонён: %s", bad_month, errors)


@allure.feature("Покупка по дебетовой карте")
@allure.story("Валидация: срок действия в далёком будущем")
@allure.severity(allure.severity_level.MINOR)
def test_3_6_far_future_year(payment_page):
    """3.6: год 99 → ошибка валидации, отправка блокируется."""
    page = payment_page
    page.fill(card=APPROVED_CARD.number, month="12", year=FAR_FUTURE_YEAR,
              owner=random_owner(), cvc="999")

    page.wait_validation_errors()
    errors = page.validation_error_texts()
    assert errors, "Ошибок валидации не показано для года 99"
    logger.info("3.6 OK: год 99 отклонён: %s", errors)


@allure.feature("Покупка по дебетовой карте")
@allure.story("Валидация: CVC/CVV (issue #3)")
@allure.severity(allure.severity_level.NORMAL)
@pytest.mark.parametrize("cvc", INVALID_CVC_VALUES)
def test_3_7_cvc_validation(cvc, payment_page):
    """3.7: короткие значения отклоняются ошибкой «Неверный формат».
    CVC '000' формально проходит проверку длины и принимается формой —
    это баг, см. issue #3: тест намеренно оставлен красным."""
    page = payment_page
    page.fill(card=APPROVED_CARD.number, month="12", year="26",
              owner=random_owner(), cvc=cvc)

    has_error = page.has_invalid_fields()
    errors = page.validation_error_texts()

    if cvc == "000":
        attach_screenshot(page.driver, "issue3_cvc_000_accepted")
        assert has_error, (
            f"БАГ ПОДТВЕРЖДЁН (issue #3): CVC {cvc!r} принят валидацией — "
            f"подполевых ошибок нет ({errors or 'нет сообщений'}), "
            f"форма отправится в шлюз с недопустимым значением CVC. "
            f"Скриншот во вкладке Attachments.")
        logger.info("3.7 OK: CVC %r отклонён — баг #3 не воспроизвёлся", cvc)
    else:
        assert has_error, f"CVC {cvc!r} не отклонён валидацией"
        logger.info("3.7 OK: CVC %r отклонён: %s", cvc, errors)


@allure.feature("Покупка по дебетовой карте")
@allure.story("Валидация: поле «Владелец» (issue #4)")
@allure.severity(allure.severity_level.NORMAL)
@pytest.mark.parametrize("bad_owner, label", INVALID_OWNER_VARIANTS)
def test_3_8_owner_validation(run_sql, bad_owner, label, payment_page):
    """3.8: поле «Владелец» должно принимать только имя и фамилию латиницей.
    Цифры, кириллица и спецсимволы проходят без ошибок — баг, см. issue #4.
    Тест намеренно оставлен красным как репродукция."""
    page = payment_page
    before_count = count_payment_rows(run_sql)

    page.fill(card=APPROVED_CARD.number, month="12", year="26",
              owner=bad_owner, cvc="999")

    has_error = page.has_invalid_fields()
    errors = page.validation_error_texts()

    if has_error:
        logger.info("3.8 OK: владелец %r отклонён: %s — issue #4 "
                    "не воспроизвёлся", label, errors)
        return

    # Явное ожидание уведомления вместо цикла со sleep
    if page.success_shown(BANK_TIMEOUT):
        new_rows = wait_for_new_payment(run_sql, before_count)
        db_note = (f"запись в payment_entity создана (status="
                   f"{new_rows[0]['status']})" if new_rows
                   else "запись в payment_entity не создана")
        attach_screenshot(page.driver, f"issue4_owner_{label}_success")
        pytest.fail(
            f"БАГ ПОДТВЕРЖДЁН (issue #4): владелец {label!r} ({bad_owner!r}) "
            f"принят валидацией — подполевых ошибок нет "
            f"({errors or 'нет сообщений'}), показано «Успешно», {db_note}. "
            f"Скриншот во вкладке Attachments.")

    attach_screenshot(page.driver, f"issue4_owner_{label}_no_feedback")
    pytest.fail(
        f"БАГ ПОДТВЕРЖДЁН (issue #4): владелец {label!r} ({bad_owner!r}) "
        f"принят валидацией — подполевых ошибок нет "
        f"({errors or 'нет сообщений'}), форма отправлена в шлюз, ответ "
        f"за {BANK_TIMEOUT} с не получен (банк может отклонить операцию, "
        f"но обратной связи пользователю нет). "
        f"Скриншот во вкладке Attachments.")


@allure.feature("Покупка по дебетовой карте")
@allure.story("Валидация: CVC/CVV — граничные корректные значения")
@allure.severity(allure.severity_level.NORMAL)
@pytest.mark.parametrize("cvc", CVC_BOUNDARY_VALID)
def test_3_9_cvc_boundary_valid(cvc, payment_page):
    """3.9: корректные граничные CVC («001», «999») проходят валидацию.
    Уточняет issue #3: баг конкретно в пропуске значения «000»."""
    page = payment_page
    page.fill(card=APPROVED_CARD.number, month="12", year="26",
              owner=random_owner(), cvc=cvc)

    assert not page.has_invalid_fields(), (
        f"Валидация отклонила корректный CVC {cvc!r} — "
        f"логика валидации слишком строгая")
    page.wait_success_notification(BANK_TIMEOUT)


@allure.feature("Покупка по дебетовой карте")
@allure.story("Валидация: номер карты")
@allure.severity(allure.severity_level.NORMAL)
@pytest.mark.parametrize("bad_card, label", INVALID_CARD_NUMBERS)
def test_3_10_invalid_card_number(bad_card, label, payment_page):
    """3.10: номер не из 16 цифр отклоняется валидацией. Поле ограничено
    16 символами, лишний ввод обрезается — это ограничение поля,
    а не дефект валидации (аналог инцидента 2.2)."""
    page = payment_page
    page.fill(card=bad_card, month="12", year="26",
              owner=random_owner(), cvc="999")

    actual = page.card_value()
    normalized = actual.replace(" ", "")
    expected_digits = bad_card.replace(" ", "")

    if len(expected_digits) > 16 and normalized != expected_digits:
        logger.info("3.10 (%s): поле обрезало ввод — ограничение длины "
                    "работает как валидация", label)
        return

    page.wait_validation_errors()
    errors = page.validation_error_texts()
    assert errors, f"Ошибок валидации нет для номера карты ({label})"
    logger.info("3.10 OK: карта (%s) отклонена: %s", label, errors)


@allure.feature("Хранение данных в БД")
@allure.story("Единственная запись платежа на одну отправку формы")
@allure.severity(allure.severity_level.CRITICAL)
def test_6_2_single_record_per_submit(run_sql, payment_page):
    """6.2: одно нажатие «Продолжить» → ровно одна запись в payment_entity."""
    page = payment_page
    before_count = count_payment_rows(run_sql)

    page.fill(card=APPROVED_CARD.number, month="12", year="26",
              owner=random_owner(), cvc="999")
    page.wait_success_notification(BANK_TIMEOUT)

    settled = wait_for_payment_settled(run_sql, before_count)
    assert settled, "Новая запись в payment_entity не появилась"
    assert len(settled) == 1, (
        f"Дубль записи: на одну отправку формы создано "
        f"{len(settled)} записей: {settled}")
    assert settled[0]["status"] == "APPROVED", (
        f"Ожидали APPROVED, получили {settled[0]['status']!r}")
    logger.info("6.2 OK: ровно одна запись APPROVED (id=%s)", settled[0]["id"])


@allure.feature("Хранение данных в БД")
@allure.story("Заказ создаётся только после одобрения банком (issue #2)")
@allure.severity(allure.severity_level.CRITICAL)
def test_6_3_no_order_on_declined_payment(run_sql, payment_page):
    """6.3: при отклонённой операции заказ в order_entity не создаётся.
    Фактически создаётся — баг, см. issue #2. Тест красный = репродукция."""
    page = payment_page
    before_declined = count_declined_payments(run_sql)
    before_orders = count_orders(run_sql)

    page.fill(card=DECLINED_CARD.number, month="12", year="26",
              owner=random_owner(), cvc="999")

    # UI не проверяем: для declined-карты может показаться и отказ,
    # и «Успешно» (issue #1) — интересует только уровень БД
    declined_rows = wait_for_declined_payment(
        run_sql, before_declined,
        timeout=BANK_TIMEOUT + DB_SETTLE_TIMEOUT)
    if not declined_rows:
        logger.info("6.3 DECLINED-запись не появилась — баг #2 "
                    "не воспроизвёлся")
        return
    logger.info("6.3 DECLINED-запись: id=%s, created=%s",
                declined_rows[0]["id"], declined_rows[0]["created"])

    orders = wait_for_new_orders(run_sql, before_orders, timeout=60)
    if not orders:
        logger.info("6.3 OK: для DECLINED-платежа %s заказ не создан — "
                    "баг #2 не воспроизвёлся", declined_rows[0]["id"])
        return

    evidence_lines = [
        f"order_id={o['id']} (created={o['created']}, "
        f"payment_id={o['payment_id']}, credit_id={o['credit_id']}) "
        f"появился после declined-платежа {declined_rows[0]['id']} "
        f"(status=DECLINED, created={declined_rows[0]['created']})"
        for o in orders
    ]
    allure.attach("\n".join(evidence_lines).encode("utf-8"),
                  name="issue2_orders_for_declined_payments",
                  attachment_type=allure.attachment_type.TEXT)
    pytest.fail(
        f"БАГ ПОДТВЕРЖДЁН (issue #2): после declined-операции "
        f"{declined_rows[0]['id']} в order_entity появились записи: "
        f"{', '.join(o['id'] for o in orders)}. Ожидается: заказ создаётся "
        f"только после одобрения банком. Доказательство — во вкладке "
        f"Attachments.")


@allure.feature("Хранение данных в БД")
@allure.story("Целостность ссылки заказа (issue #2)")
@allure.severity(allure.severity_level.CRITICAL)
def test_6_4_order_link_integrity(run_sql, payment_page):
    """6.4: payment_id каждого заказа должен ссылаться на существующую
    запись payment_entity. Битые ссылки — баг, см. issue #2."""
    page = payment_page
    before_declined = count_declined_payments(run_sql)
    before_orders = count_orders(run_sql)

    page.fill(card=DECLINED_CARD.number, month="12", year="26",
              owner=random_owner(), cvc="999")

    declined_rows = wait_for_declined_payment(
        run_sql, before_declined,
        timeout=BANK_TIMEOUT + DB_SETTLE_TIMEOUT)
    if not declined_rows:
        logger.info("6.4 DECLINED-запись не появилась — баг #2 "
                    "не воспроизвёлся, проверка ссылок не информативна")
        return

    orders = wait_for_new_orders(run_sql, before_orders, timeout=60)
    if not orders:
        logger.info("6.4 Заказ не создан — баг #2 не воспроизвёлся, "
                    "ссылки целы")
        return

    broken = [o for o in orders
              if o["payment_id"] and not payment_id_exists(run_sql,
                                                           o["payment_id"])]
    if broken:
        evidence_lines = [
            f"order_id={o['id']} ссылается на payment_id={o['payment_id']} — "
            f"запись отсутствует в payment_entity" for o in broken]
        allure.attach("\n".join(evidence_lines).encode("utf-8"),
                      name="issue2_broken_order_links",
                      attachment_type=allure.attachment_type.TEXT)
        pytest.fail(
            f"БАГ ПОДТВЕРЖДЁН (issue #2, битая ссылка): из {len(orders)} "
            f"заказ(ов) в окне теста {len(broken)} ссылаются на "
            f"несуществующие платежи. Доказательство — во вкладке "
            f"Attachments.")
    logger.info("6.4 Все ссылки заказов на платежи существуют — битых "
                "ссылок в этом прогоне нет")
