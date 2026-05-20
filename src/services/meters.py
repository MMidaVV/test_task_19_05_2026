"""Сервис учёта показаний приборов."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any


class MeterNotFoundError(Exception):
    """Счётчик не найден или не привязан к лицевому счёту."""


class InvalidReadingError(Exception):
    """Показания не прошли валидацию."""


class MetersService:
    """Мок-сервис передачи показаний счётчиков."""

    def __init__(self, data_dir: Path) -> None:
        self._data_path = data_dir / "meters.json"
        self._meters: dict[str, list[dict[str, Any]]] = {}
        self._load()

    def _load(self) -> None:
        with open(self._data_path, encoding="utf-8") as f:
            self._meters = json.load(f)

    def _save(self) -> None:
        with open(self._data_path, "w", encoding="utf-8") as f:
            json.dump(self._meters, f, ensure_ascii=False, indent=2)

    def list_meters(self, account_id: str) -> list[dict[str, Any]]:
        """Список счётчиков абонента."""
        account_id = str(account_id).strip()
        if account_id not in self._meters:
            return []
        return [
            {
                "meter_id": m["meter_id"],
                "type": m["type"],
                "description": m["description"],
                "last_reading": m["last_reading"],
            }
            for m in self._meters[account_id]
        ]

    def submit_reading(
        self, account_id: str, meter_id: str, value: float
    ) -> dict[str, Any]:
        """Принять и сохранить показания счётчика."""
        account_id = str(account_id).strip()
        meter_id = str(meter_id).strip()

        if value < 0:
            raise InvalidReadingError("Показания не могут быть отрицательными")

        if account_id not in self._meters:
            raise MeterNotFoundError(
                f"Счётчик {meter_id} не найден для лицевого счёта {account_id}"
            )

        meter = None
        for m in self._meters[account_id]:
            if m["meter_id"] == meter_id:
                meter = m
                break

        if meter is None:
            raise MeterNotFoundError(
                f"Счётчик {meter_id} не привязан к лицевому счёту {account_id}"
            )

        if value < meter["last_reading"]:
            raise InvalidReadingError(
                f"Новые показания ({value}) меньше предыдущих ({meter['last_reading']})"
            )

        meter["last_reading"] = value
        meter["last_reading_date"] = datetime.now().strftime("%Y-%m-%d")
        self._save()

        return {
            "accepted": True,
            "meter_id": meter_id,
            "value": value,
            "message": f"Показания {value} по счётчику {meter_id} успешно приняты",
        }
