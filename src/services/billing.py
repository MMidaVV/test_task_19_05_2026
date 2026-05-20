"""Сервис биллинга — работа с лицевыми счетами и балансами."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class AccountNotFoundError(Exception):
    """Лицевой счёт не найден в базе."""


class BillingService:
    """Мок-сервис биллинга. Читает данные из accounts.json."""

    def __init__(self, data_dir: Path) -> None:
        self._data_path = data_dir / "accounts.json"
        self._accounts: dict[str, dict[str, Any]] = {}
        self._load()

    def _load(self) -> None:
        with open(self._data_path, encoding="utf-8") as f:
            self._accounts = json.load(f)

    def _get_account(self, account_id: str) -> dict[str, Any]:
        """Получить запись абонента с проверкой сбоя для счёта 9999."""
        account_id = str(account_id).strip()
        if not account_id:
            raise ValueError("Лицевой счёт не может быть пустым")

        if account_id == "9999":
            raise ConnectionError("Database offline - HTTP 500")

        if account_id not in self._accounts:
            raise AccountNotFoundError(f"Лицевой счёт {account_id} не найден")

        return self._accounts[account_id]

    def get_account_info(self, account_id: str) -> dict[str, Any]:
        """ФИО, адрес и тарифы по лицевому счёту."""
        account = self._get_account(account_id)
        return {
            "account_id": account["account_id"],
            "full_name": account["full_name"],
            "address": account["address"],
            "tariffs": account["tariffs"],
        }

    def get_balance(self, account_id: str) -> dict[str, Any]:
        """Текущий баланс и дата последней оплаты."""
        account = self._get_account(account_id)
        return {
            "account_id": account["account_id"],
            "balance": account["balance"],
            "last_payment_date": account.get("last_payment_date"),
        }
