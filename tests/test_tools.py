"""Unit-тесты сервисов и адаптеров tools."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.services.billing import AccountNotFoundError, BillingService
from src.services.meters import InvalidReadingError, MetersService
from src.services.service_requests import ServiceRequestsService
from src.tools.registry import ToolRegistry
from src.tools.implementations import (
    init_services,
    get_account_info,
    get_balance,
    submit_meter_reading,
    create_service_request,
)


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    """Временная копия mock-данных для изолированных тестов."""
    import shutil

    src = Path(__file__).resolve().parent.parent / "data"
    dest = tmp_path / "data"
    shutil.copytree(src, dest)
    return dest


@pytest.fixture
def billing(data_dir: Path) -> BillingService:
    return BillingService(data_dir)


@pytest.fixture
def meters(data_dir: Path) -> MetersService:
    return MetersService(data_dir)


@pytest.fixture
def requests_svc(data_dir: Path) -> ServiceRequestsService:
    return ServiceRequestsService(data_dir)


class TestBillingService:
    def test_get_account_info_success(self, billing: BillingService) -> None:
        info = billing.get_account_info("1001")
        assert info["full_name"] == "Иванов Петр Сергеевич"
        assert "tariffs" in info

    def test_account_not_found(self, billing: BillingService) -> None:
        with pytest.raises(AccountNotFoundError):
            billing.get_account_info("0000")

    def test_account_9999_raises_connection_error(self, billing: BillingService) -> None:
        with pytest.raises(ConnectionError, match="HTTP 500"):
            billing.get_account_info("9999")

    def test_empty_account_id(self, billing: BillingService) -> None:
        with pytest.raises(ValueError, match="пустым"):
            billing.get_account_info("")


class TestMetersService:
    def test_negative_reading_rejected(self, meters: MetersService) -> None:
        with pytest.raises(InvalidReadingError, match="отрицательными"):
            meters.submit_reading("1001", "CW-1001-01", -5)

    def test_reading_lower_than_previous(self, meters: MetersService) -> None:
        with pytest.raises(InvalidReadingError, match="меньше предыдущих"):
            meters.submit_reading("1001", "CW-1001-01", 100.0)

    def test_valid_reading_accepted(self, meters: MetersService) -> None:
        result = meters.submit_reading("1001", "CW-1001-01", 260.0)
        assert result["accepted"] is True
        assert result["value"] == 260.0

    def test_wrong_meter_for_account(self, meters: MetersService) -> None:
        from src.services.meters import MeterNotFoundError

        with pytest.raises(MeterNotFoundError):
            meters.submit_reading("1001", "CW-1002-01", 300.0)


class TestServiceRequestsIdempotency:
    def test_duplicate_request_returns_same_ticket(
        self, requests_svc: ServiceRequestsService
    ) -> None:
        r1 = requests_svc.create_request("1001", "поверка", "Поверка счётчика холодной воды")
        r2 = requests_svc.create_request("1001", "поверка", "Поверка счётчика холодной воды")
        assert r1["ticket_id"] == r2["ticket_id"]
        assert r2["duplicate"] is True


class TestToolAdapters:
    def test_get_balance_tool_error_on_9999(self, data_dir: Path) -> None:
        init_services(data_dir)
        result = get_balance("9999")
        assert result["status"] == "error"
        assert "500" in result.get("message", "") or "offline" in result.get("message", "").lower()

    def test_submit_meter_negative_via_tool(self, data_dir: Path) -> None:
        init_services(data_dir)
        result = submit_meter_reading("1001", "CW-1001-01", -10)
        assert result["status"] == "error"
        assert "отрицательн" in result["message"].lower()

    def test_get_account_info_not_found(self, data_dir: Path) -> None:
        init_services(data_dir)
        result = get_account_info("0000")
        assert result["status"] == "error"


class TestToolRegistry:
    def test_unknown_tool_returns_error(self) -> None:
        registry = ToolRegistry()
        result = registry.execute("nonexistent_tool", {})
        assert result["status"] == "error"

    def test_manual_registration(self) -> None:
        registry = ToolRegistry()
        schema = {
            "type": "function",
            "function": {
                "name": "test_echo",
                "description": "test",
                "parameters": {
                    "type": "object",
                    "properties": {"msg": {"type": "string"}},
                },
            },
        }

        def echo_fn(msg: str = "hi") -> dict:
            return {"status": "ok", "data": msg}

        registry.register("test_echo", schema, echo_fn)
        assert "test_echo" in [s["function"]["name"] for s in registry.list_schemas()]
        result = registry.execute("test_echo", {"msg": "hello"})
        assert result["status"] == "ok"
        assert result["data"] == "hello"
