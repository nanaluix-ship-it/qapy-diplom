# data/cards.py

"""Модуль с данными банковских карт."""

from dataclasses import dataclass

@dataclass(frozen=True)
class Card:
    """Данные банковской карты."""
    number: str
    month: str
    year: str
    owner: str
    cvc: str


# Карты из data.json эмулятора gate-simulator
APPROVED_CARD = Card(
    number="4444 4444 4444 4441",
    month="12",
    year="26",
    owner="APPROVED",
    cvc="999",
)

DECLINED_CARD = Card(
    number="4444 4444 4444 4442",
    month="12",
    year="26",
    owner="DECLINED",
    cvc="999",
)

# Незнакомая симулятору карта — для проверок «банка не существует»
UNKNOWN_CARD = Card(
    number="5555 5555 5555 5555",
    month="12",
    year="26",
    owner="UNKNOWN",
    cvc="999",
)


def to_api_body(card: Card) -> dict:
    """Собирает тело запроса для API из DTO карты."""
    return {
        "number": card.number,
        "year": card.year,
        "month": card.month,
        "card-holder": card.owner,
        "cvc": card.cvc,
    }
