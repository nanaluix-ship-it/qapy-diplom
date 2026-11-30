# helpers/api_client.py

"""HTTP-клиент для API приложения и эмулятора шлюза."""

import requests

from config import APP_URL, GATE_URL
from data.cards import Card, to_api_body


class ApiClient:
    """Оборачивает запросы к приложению и шлюзу."""

    def __init__(self, app_url: str = APP_URL, gate_url: str = GATE_URL):
        self.app_url = app_url
        self.gate_url = gate_url

    def pay(self, card: Card) -> requests.Response:
        """POST /api/v1/pay — покупка по дебетовой карте."""
        return requests.post(
            f"{self.app_url}/api/v1/pay", json=to_api_body(card), timeout=30)

    def credit(self, card: Card) -> requests.Response:
        """POST /api/v1/credit — покупка в кредит."""
        return requests.post(
            f"{self.app_url}/api/v1/credit", json=to_api_body(card), timeout=30)

    def gate_payment(self, card: Card) -> requests.Response:
        """POST /payment на эмуляторе шлюза (порт 9999)."""
        return requests.post(
            f"{self.gate_url}/payment", json=to_api_body(card), timeout=30)

    def credit_invalid_body(self, body: dict) -> requests.Response:
        """POST /api/v1/credit с произвольным (невалидным) телом."""
        return requests.post(
            f"{self.app_url}/api/v1/credit", json=body, timeout=30)
