# data/user.py

"""Тестовые данные формы оплаты: DTO и граничные значения."""

from dataclasses import dataclass

from faker import Faker

_fake = Faker(locale="ru_RU")


def random_owner() -> str:
    """Случайное имя владельца латиницей."""
    return f"{_fake.first_name()} {_fake.last_name()}"


@dataclass(frozen=True)
class PaymentData:
    """Валидные значения полей формы (карта передаётся отдельно)."""
    month: str = "12"
    year: str = "26"
    owner: str = "Ivan Ivanov"
    cvc: str = "999"


VALID_MONTH = "12"
VALID_YEAR = "26"
VALID_CVC = "999"
FAR_FUTURE_YEAR = "99"

INVALID_MONTH_VALUES = ["13", "00"]
INVALID_CVC_VALUES = ["1", "99", "00", "000", "abc"]
CVC_BOUNDARY_VALID = ["001", "999"]
INVALID_OWNER_VARIANTS = [
    ("123456", "цифры"),
    ("Иванов Иван", "кириллица"),
    ("!@#$%^&", "спецсимволы"),
    ("A" * 300, "длинная строка"),
]
# Намеренно невалидные номера карт — это не данные из data.json симулятора,
# а граничные значения для проверки валидации, поэтому живут здесь
INVALID_CARD_NUMBERS = [
    ("4444 4444 4444 444", "15 цифр"),
    ("4444 4444 4444 444A", "буква в номере"),
    ("4444 4444 4444 44419", "17 цифр"),
]
