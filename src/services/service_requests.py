"""Сервис заявок абонентов (аварии, поверка, консультации)."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any


# Время жизни ключа идемпотентности (5 минут)
_IDEMPOTENCY_TTL_SEC = 300

# ETA по типам заявок (рабочие дни)
_ETA_BY_TYPE: dict[str, str] = {
    "авария": "в течение 4 часов",
    "поверка": "5–10 рабочих дней",
    "консультация": "1–2 рабочих дня",
    "ремонт": "3–7 рабочих дней",
}


class ServiceRequestsService:
    """Мок-сервис создания заявок с идемпотентностью."""

    def __init__(self, data_dir: Path) -> None:
        self._store_path = data_dir / "service_requests_store.json"
        self._tickets: list[dict[str, Any]] = []
        self._idempotency_cache: dict[str, tuple[str, float]] = {}
        self._ticket_counter = 10000
        self._load()

    def _load(self) -> None:
        if self._store_path.exists():
            with open(self._store_path, encoding="utf-8") as f:
                data = json.load(f)
                self._tickets = data.get("tickets", [])
                self._idempotency_cache = {
                    k: (v["ticket_id"], v["timestamp"])
                    for k, v in data.get("idempotency", {}).items()
                }
                if self._tickets:
                    max_id = max(int(t["ticket_id"].split("-")[1]) for t in self._tickets)
                    self._ticket_counter = max(self._ticket_counter, max_id + 1)

    def _save(self) -> None:
        self._store_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._store_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "tickets": self._tickets,
                    "idempotency": {
                        k: {"ticket_id": v[0], "timestamp": v[1]}
                        for k, v in self._idempotency_cache.items()
                    },
                },
                f,
                ensure_ascii=False,
                indent=2,
            )

    @staticmethod
    def _make_idempotency_key(
        account_id: str, request_type: str, description: str
    ) -> str:
        raw = f"{account_id}|{request_type.lower().strip()}|{description.strip().lower()}"
        return hashlib.sha256(raw.encode()).hexdigest()

    def _cleanup_expired_keys(self) -> None:
        now = time.time()
        expired = [
            k for k, (_, ts) in self._idempotency_cache.items()
            if now - ts > _IDEMPOTENCY_TTL_SEC
        ]
        for k in expired:
            del self._idempotency_cache[k]

    def create_request(
        self, account_id: str, request_type: str, description: str
    ) -> dict[str, Any]:
        """Создать заявку или вернуть существующую при повторном вызове."""
        account_id = str(account_id).strip()
        request_type = str(request_type).strip()
        description = str(description).strip()

        if not account_id:
            raise ValueError("Лицевой счёт обязателен для создания заявки")
        if not request_type:
            raise ValueError("Тип заявки обязателен")
        if not description:
            raise ValueError("Описание заявки обязательно")

        self._cleanup_expired_keys()
        key = self._make_idempotency_key(account_id, request_type, description)
        now = time.time()

        if key in self._idempotency_cache:
            ticket_id, _ = self._idempotency_cache[key]
            return {
                "ticket_id": ticket_id,
                "eta": _ETA_BY_TYPE.get(request_type.lower(), "3–5 рабочих дней"),
                "duplicate": True,
                "message": "Заявка с такими параметрами уже создана ранее",
            }

        self._ticket_counter += 1
        ticket_id = f"TKT-{self._ticket_counter}"
        eta = _ETA_BY_TYPE.get(request_type.lower(), "3–5 рабочих дней")

        ticket = {
            "ticket_id": ticket_id,
            "account_id": account_id,
            "request_type": request_type,
            "description": description,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "eta": eta,
        }
        self._tickets.append(ticket)
        self._idempotency_cache[key] = (ticket_id, now)
        self._save()

        return {
            "ticket_id": ticket_id,
            "eta": eta,
            "duplicate": False,
            "message": f"Заявка {ticket_id} создана. Ожидаемый срок: {eta}",
        }
