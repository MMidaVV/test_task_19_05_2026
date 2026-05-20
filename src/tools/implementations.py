"""Реализации инструментов — адаптер между LLM и сервисами."""

from __future__ import annotations

from pathlib import Path

from src.services.billing import AccountNotFoundError, BillingService
from src.embeddings.base import BaseEmbedder
from src.embeddings.factory import create_embedder
from src.services.knowledge_base import KnowledgeBaseService
from src.services.meters import InvalidReadingError, MeterNotFoundError, MetersService
from src.services.service_requests import ServiceRequestsService
from src.tools.registry import tool
from src.tools.schemas import (
    CREATE_SERVICE_REQUEST_SCHEMA,
    GET_ACCOUNT_INFO_SCHEMA,
    GET_BALANCE_SCHEMA,
    SEARCH_KNOWLEDGE_BASE_SCHEMA,
    SUBMIT_METER_READING_SCHEMA,
)

# Синглтоны сервисов (инициализируются при первом импорте)
_data_dir: Path | None = None
_billing: BillingService | None = None
_meters: MetersService | None = None
_requests: ServiceRequestsService | None = None
_kb: KnowledgeBaseService | None = None


def init_services(data_dir: Path, embedder: BaseEmbedder | None = None) -> None:
    """Инициализация сервисов с указанием каталога данных."""
    global _data_dir, _billing, _meters, _requests, _kb
    _data_dir = data_dir
    _billing = BillingService(data_dir)
    _meters = MetersService(data_dir)
    _requests = ServiceRequestsService(data_dir)
    if embedder is None:
        from src.config import settings

        embedder = create_embedder(settings)
    _kb = KnowledgeBaseService(data_dir, embedder=embedder)


def _ensure_services() -> None:
    if _billing is None:
        from src.config import settings

        init_services(settings.data_dir_path)


@tool(GET_ACCOUNT_INFO_SCHEMA)
def get_account_info(account_id: str) -> dict:
    """Получить ФИО, адрес и тарифы."""
    _ensure_services()
    try:
        data = _billing.get_account_info(account_id)  # type: ignore[union-attr]
        return {"status": "ok", "data": data}
    except ValueError as exc:
        return {"status": "error", "message": str(exc)}
    except ConnectionError as exc:
        return {"status": "error", "message": str(exc), "code": 500}
    except AccountNotFoundError as exc:
        return {"status": "error", "message": str(exc)}
    except Exception as exc:
        return {"status": "error", "message": f"Внутренняя ошибка: {exc}"}


@tool(GET_BALANCE_SCHEMA)
def get_balance(account_id: str) -> dict:
    """Получить баланс лицевого счёта."""
    _ensure_services()
    try:
        data = _billing.get_balance(account_id)  # type: ignore[union-attr]
        return {"status": "ok", "data": data}
    except ValueError as exc:
        return {"status": "error", "message": str(exc)}
    except ConnectionError as exc:
        return {"status": "error", "message": str(exc), "code": 500}
    except AccountNotFoundError as exc:
        return {"status": "error", "message": str(exc)}
    except Exception as exc:
        return {"status": "error", "message": f"Внутренняя ошибка: {exc}"}


@tool(SUBMIT_METER_READING_SCHEMA)
def submit_meter_reading(account_id: str, meter_id: str, value: float) -> dict:
    """Передать показания счётчика."""
    _ensure_services()
    try:
        data = _meters.submit_reading(account_id, meter_id, value)  # type: ignore[union-attr]
        return {"status": "ok", "data": data}
    except (InvalidReadingError, MeterNotFoundError, ValueError) as exc:
        return {"status": "error", "message": str(exc)}
    except Exception as exc:
        return {"status": "error", "message": f"Внутренняя ошибка: {exc}"}


@tool(CREATE_SERVICE_REQUEST_SCHEMA)
def create_service_request(
    account_id: str, request_type: str, description: str
) -> dict:
    """Создать заявку в службу обслуживания."""
    _ensure_services()
    try:
        data = _requests.create_request(account_id, request_type, description)  # type: ignore[union-attr]
        return {"status": "ok", "data": data}
    except ValueError as exc:
        return {"status": "error", "message": str(exc)}
    except Exception as exc:
        return {"status": "error", "message": f"Внутренняя ошибка: {exc}"}


@tool(SEARCH_KNOWLEDGE_BASE_SCHEMA)
def search_knowledge_base(query: str) -> dict:
    """Поиск в базе знаний FAQ."""
    _ensure_services()
    try:
        data = _kb.search(query)  # type: ignore[union-attr]
        return {"status": "ok", "data": data}
    except ValueError as exc:
        return {"status": "error", "message": str(exc)}
    except Exception as exc:
        return {"status": "error", "message": f"Внутренняя ошибка: {exc}"}
